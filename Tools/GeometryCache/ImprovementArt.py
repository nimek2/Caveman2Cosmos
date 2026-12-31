"""Convert improvement NIFs and their animated parts into shared AMR streams."""
import io
import math
import struct

from PIL import Image
from MapModels import N, key, tree_cuts


# Animation codes occupy whole atlas strides above the material. Keep zero
# for static meshes.
WAKE, SPLASH, SPRAY, OIL, FUME = range(1, 6)
MATERIAL_STRIDE = 2 * 1024
BOAT, SAW, JOINT = 6, 7, 8
MAX_JOINTS = 16
RIGID_BASE = JOINT + MAX_JOINTS

# Turns in a 64-second clock cycle, rounded from the worked KF loops.
# Rotors use the bind-space Z axis of their own NIF bone.
ROTORS = {
    'windmill.nif': {b'bone_millblades': 10, b'bone_gearwheel': 5},
    'windmill_mod.nif': {b'rotator': 5},
    'watermill.nif': {b'bone_paddle': 6, b'bone_gear': 6},
    'oilwell.nif': {b'bone_oilwell pump': 24, b'bone_oilwell spinners': -24},
}


def rigid_parts(model, shape, transform, parent):
    """Return motions only for authored rigid parts, never blended skin."""
    file = model.split('/')[-1]
    if file == 'lumbermill.nif':
        chain = {n.name.lower(): n for n in parent.find_chain(shape) if isinstance(n, N.NiNode)}
        if b'saw blade' in chain:
            return SAW, {}
        if b'cam' in chain:
            m = chain[b'cam'].get_transform(parent).as_list()
            joint = (m[3][:3], m[2][:3], -60, 0)
            return 0, dict.fromkeys(range(len(shape.data.vertices)), joint)
    if model.split('/')[-2].startswith(('waterworked', 'whalingboat', 'nets')):
        # Leave net planes, buoys and foam at water level.
        if shape.name.lower().startswith((b'boat', b'tri hull', b'whalingboat', b'caravel', b'dummy_frigate', b'bone')):
            return BOAT, {}
    if file not in ROTORS or not shape.skin_instance:
        return 0, {}
    skin = shape.skin_instance
    parts, rods = {}, []
    beam = None
    for bone, group in zip(skin.bones, skin.data.bone_list):
        if not bone:
            continue
        key = bone.name.lower()
        turns = ROTORS[file].get(key)
        if not turns and key not in (b'bone_oilwell pump tube', b'bone_oil well linkage'):
            continue
        m = (group.get_transform().get_inverse() * transform).as_list()
        length = math.hypot(*m[2][:3])
        if length < .001:
            continue
        axis = tuple(c/length for c in m[2][:3])
        if not turns:
            rods.append((m[3][:3], group))
            continue
        joint = (m[3][:3], axis, turns, int(key == b'bone_oilwell pump'))
        if joint[3]:
            beam = joint
        for w in group.vertex_weights:
            if w.weight >= .999:
                parts[w.index] = joint
    # Translate both rods with their own attachment point on the beam.
    if beam:
        pivot, axis, turns, _ = beam
        for end, group in rods:
            offset = tuple(p-q for p,q in zip(end, pivot))
            for w in group.vertex_weights:
                if w.weight >= .999:
                    parts[w.index] = (offset, axis, turns, 2)
    return 0, parts


def surface_effect(model, texture):
    if '/improvements/' in model:
        if texture == 'waves.dds' and model.split('/')[-2].startswith(('nets', 'waterworked', 'whalingboat')):
            return WAKE
        if texture == 'mill_splash.dds':
            return SPLASH
    if '/resources/' in model:
        return {'fish_splash.dds': SPLASH, 'spray.dds': SPRAY, 'ripple.dds': SPRAY,
                'oileffect.dds': OIL, 'fx_fume01.dds': FUME}.get(texture, 0)
    return 0


class Atlas:
    def __init__(self, assets):
        self.assets = assets
        self.images = {}
        self.large = {}
        self.buildings = {}
        self.wonders = False
        self.wonder_slots = 0
        self.detail = {}
        self.joints = {}
        self.tree_cuts = {}
        self.wildlife = None
        self.clip_dir = ''

    def solid(self, tint):
        label = ('solid', tint)
        if label not in self.images:
            self.images[label] = len(self.images), Image.new('RGBA', (64,64), tuple(round(255*x) for x in tint))
        return self.images[label][0], 0

    def lookup(self, model, shape, properties=None, tint=None, farm=False, bounds=None, detail=False):
        props = properties.values() if properties is not None else shape.properties
        texture = next((p.base_texture.source for p in props
                        if isinstance(p, N.NiTexturingProperty) and p.has_base_texture), None)
        if not texture and (detail or (properties and '/improvements/' in model)):
            # Several aircraft fuselages and the medieval fishing boat's hull use only this slot.
            texture = next((p.detail_texture.source for p in props
                            if isinstance(p, N.NiTexturingProperty) and p.has_detail_texture), None)
        if not texture or not texture.file_name:
            return None
        name = key(texture.file_name.decode('latin1'))
        effect = surface_effect(model, name.split('/')[-1])
        # Submerged whale wake planes and shadow quads do not belong in
        # the cutout pass. Use the surface ripple and spray instead.
        if not farm and not effect and any(x in name for x in ('shadow','waves.dds','wake.dds','ripple')):
            return None
        if name == 'teamcolor.bmp':
            source = next((p for p in shape.get_global_iterator() if isinstance(p, N.NiSourceTexture)
                           and p.file_name.lower().endswith(b'.dds')), None)
            if not source:
                return None
            name = key(source.file_name.decode('latin1'))
        local = model.rsplit('/', 1)[0]+'/'+name.split('/')[-1]
        alpha = farm or any(isinstance(p, N.NiAlphaProperty) and (properties is None or p.flags & 0x201)
                    for p in props)
        mask_effect = properties is None and effect in (WAKE, SPRAY)
        candidates = [local, name, 'art/shared/'+name.split('/')[-1]]
        if self.clip_dir:
            candidates.append(self.clip_dir+'/'+name.split('/')[-1])
        for candidate in candidates:
            # Whole field sheets use a different vertex encoding from ordinary
            # improvements, even when both reference the same DDS.
            sheet = farm and bounds is None and 'shadow' not in candidate
            label = (candidate, (alpha, effect, mask_effect, tint, bounds, sheet))
            if sheet and label in self.buildings:
                return self.buildings[label][0], effect
            if detail and label in self.detail:
                return self.detail[label], effect
            if label in self.images:
                return self.images[label][0], effect
            raw = self.assets.read(candidate)
            if not raw:
                continue
            image = Image.open(io.BytesIO(raw)).convert('RGBA')
            if bounds:
                image = image.crop(tuple(round(t*n) for t,n in zip(bounds, image.size*2)))
            if tint:
                image = image.point([round(i*k) for k in (*tint, 1.) for i in range(256)])
            if mask_effect:
                # Legacy cutouts use a mask. Layered models keep the DDS
                # colour for the NIF's additive blend.
                mask = image.convert('L').point(lambda x: max(0, (x-42)*6))
                image = Image.new('RGBA', image.size, (183, 218, 227, 255))
                image.putalpha(mask)
            elif not alpha:
                image.putalpha(255)
            # A crop state can use just one quadrant of a resource sheet.
            # Share the existing 4x4 blocks with facades and full farm sheets.
            # Cropped leaves already have their own cell and remapped UVs.
            if sheet and max(image.size) > 64 and (
                    '/cities/' in model or '/resources/' in model or min(image.size) >= 256):
                if len(self.buildings) < 64:
                    n = len(self.buildings)
                    cell = 1024 + 128*(n//8) + 4*(n%8)
                    tile = image.resize((256, 256), Image.Resampling.LANCZOS)
                    self.buildings[label] = (cell, tile)
                    return cell, effect
            if detail and max(image.size) > 64:
                # The model pack stores large images into the unused bottom of the same
                # BC3 atlas. Cottage stages share identical source textures.
                wide = image.width >= 4*image.height
                w,h = (8,2) if wide else (4,4)
                tile = image.resize((64*w,64*h), Image.Resampling.LANCZOS)
                signature = tile.size, tile.tobytes()
                if signature not in self.large:
                    slot = sum(item.size == tile.size for _,item in self.large.values())
                    if self.wonders and not wide:
                        # After packing the L-system, grow downwards into the gap
                        # between small textures and the improvement detail rows.
                        y = 22-h*(1+self.wonder_slots//8)
                        if 32*y >= len(self.images):
                            x = self.wonder_slots%8*w
                            self.large[signature] = (32*y+x, tile)
                            self.wonder_slots += 1
                    elif slot < (4 if wide else 16):
                        x,y = slot*w%32, (30 if wide else 22) + (slot*w//32)*h
                        self.large[signature] = (32*y+x, tile)
                if signature in self.large:
                    self.detail[label] = self.large[signature][0]
                    return self.detail[label], effect
            cell = len(self.images)
            side = 64
            tile = image.resize((side, side), Image.Resampling.LANCZOS)
            self.images[label] = (cell, tile)
            return cell, effect
        return None

    def blocks(self):
        if len(self.images) > min((i//32*32 for i, _ in self.large.values()), default=1024):
            raise ValueError('Too many plot textures')
        # Each mip has its own block-aligned cell grid. Never average across cells.
        for side in (64, 32, 16):
            image = Image.new('RGBA', (32*side, 64*side))
            for (_, kind), (i, tile) in self.images.items():
                mip = tile.resize((side, side))
                image.paste(mip, (i%32*side, i//32*side))
            for i, tile in (*self.large.values(), *self.buildings.values()):
                mip = tile.resize((tile.width*side//64,tile.height*side//64))
                image.paste(mip, (i%32*side, i//32*side))
            stream = io.BytesIO()
            image.save(stream, 'DDS', pixel_format='DXT5')
            data = stream.getvalue()
            if data[84:88] != b'DXT5' or len(data) != 128 + image.width*image.height:
                raise ValueError('Expected a single BC3 surface')
            yield data[128:]


def visible_ranges(nodes, variants, visibility):
    # A visible child cannot unhide its parent. Resolve each node's
    # controller before testing the chain, including the shape itself.
    return [batches for batches, clip in zip(variants, visibility)
            if all(clip.get(n.name.lower(), not n.flags & 1) for n in nodes)]


def geometry(raw, name, scale, atlas, variants, clips, include_root=False, motion=None, cuts=None):
    nif = N.Data()
    nif.read(io.BytesIO(raw))
    vertices, indices = [], []
    joints = {}
    skins = []
    ranges = []
    if clips:
        visibility = [atlas.wildlife.switches(c) for c in clips]
    else:
        visibility = [{}]
    opacity = {}
    roots = nif.roots if isinstance(nif,N.Data) else [nif]
    for shape in nif.get_global_iterator():
        if not isinstance(shape, (N.NiTriShape, N.NiTriStrips)) or not shape.data:
            continue
        data = shape.data
        # This helper quad crosses the rails and the cart. BtS leaves the
        # terrain visible under the wooden mine platform.
        if name.endswith('/mine/mine.nif') and shape.name.lower()==b'ground plane':
            continue
        if (not clips and not data.uv_sets) or not data.vertices or b'shadow' in shape.name.lower():
            continue
        # A child overrides the closest property of the same type. Only
        # models with layered draw lists use the full NIF material path.
        chain = next(filter(None, (r.find_chain(shape) for r in roots if isinstance(r,N.NiAVObject))), None)
        if not chain:
            continue
        parent = chain[0]
        properties = tint = None
        nodes = [n for n in chain if isinstance(n,N.NiAVObject)]
        if any(n.name.lower().startswith((b'treecut', b'cuttree')) for n in nodes):
            continue
        shown = visible_ranges(nodes, variants, visibility)
        if not shown:
            continue
        properties = {type(p): p for node in nodes for p in node.properties}
        alpha = properties.get(N.NiAlphaProperty)
        flags = int(alpha.flags) if alpha else 0
        additive = (flags & 0x1ff) == 1
        mat = properties.get(N.NiMaterialProperty)
        vc = properties.get(N.NiVertexColorProperty)
        vertex_color = vc and vc.vertex_mode == 2 and data.has_vertex_colors
        # Uranium and geothermal vents tint their glow in the material.
        # Approximate full light here. Animated spray starts at black.
        if additive and mat and not vertex_color and not isinstance(mat.controller, N.NiMaterialColorController):
            tint = tuple(min(1., getattr(mat.emissive_color, c) + getattr(mat.diffuse_color, c))
                         for c in 'rgb')
        if data.uv_sets:
            material = atlas.lookup(name, shape, properties, tint, detail=(name.endswith('/watermill/watermill.nif') and shape.name.lower()==b'watermill' or not name.endswith('/watermill.nif')))
        elif additive and len(shown)==1 and (tint or vertex_color):
            # Some window lights use untextured additive geometry.
            if vertex_color:
                color = data.vertex_colors[0]
                tint = (color.r, color.g, color.b)
            material = atlas.solid(tint)
        else:
            continue
        if material is None:
            if motion:
                raise ValueError('Missing wonder material')
            continue
        tile, effect = material
        if clips and effect in (WAKE, SPLASH):
            # The scrolling foam and mill spray are produced by active
            # machinery. The idle pose still needs the hull's waterline.
            shown = [b for b in shown if b is variants[1]]
        transform = shape.get_transform(parent) if parent != shape else shape.get_transform()
        if include_root:
            # The modern hut's root moves the building back to the origin.
            transform = transform * parent.get_transform()
        if clips and shape.skin_instance:
            # A skinned hull can be stored in a separate modelling space.
            # Use its main bone's bind transform for sizing and for devices
            # without vertex texture fetch. The palette undoes this basis
            # before applying each bone's own skin-to-bone transform.
            skin = shape.skin_instance
            main = max(zip(skin.bones,skin.data.bone_list), key=lambda pair: len(pair[1].vertex_weights), default=None)
            if main and main[0] and main[1].vertex_weights:
                transform = main[1].get_transform() * main[0].get_transform(parent)
        m = transform.as_list()
        if clips and len(chain)==3 and chain[1].name.lower()==b'watermill_master' and not shape.skin_instance:
            effect = 25  # Solid wall, clipped to the bank in the decal pass.
            # The dam is directly under the master. It has no NonAccum child
            # to cancel the bind translation when the KFM moves it to zero.
            for track in clips[0].controlled_blocks:
                if track.get_node_name()==chain[1].name and isinstance(track.interpolator,N.NiTransformInterpolator):
                    delta = track.interpolator.translation-chain[1].translation
                    if max(map(abs,delta.as_list())) < 1e6:
                        for k, value in enumerate(delta.as_list()):
                            m[3][k] += value
                    break
        def xyz(v, w):
            return tuple(v.x*m[0][i]+v.y*m[1][i]+v.z*m[2][i]+w*m[3][i] for i in range(3))

        first = len(vertices)
        first_index = len(indices)
        zbuffer = properties.get(N.NiZBufferProperty)
        depth = int(zbuffer.flags) & 3 if zbuffer else 3
        blend = flags & 1
        test = flags & 0x200
        threshold = alpha.threshold if test else 0
        # The mountain's transparent skirt blends into the ground, but
        # its visible rock must occlude the later road and river passes.
        if motion and blend and not test and not additive:
            flags = (flags & ~0x1c00) | 0x1200  # alpha > reference
            threshold = 8
            depth |= 2
        elif additive or (blend and not test):
            depth &= 1
        stage = 1
        if blend:
            stage = 2 if depth & 2 else 3
        if additive:
            stage = 4
        state = (stage, flags, threshold, depth | (8 if motion else 0))
        base_alpha = mat.alpha if mat else 1.
        # The animated splash starts invisible. Its clip supplies the alpha.
        if effect == SPLASH and mat and isinstance(mat.controller, N.NiAlphaController):
            base_alpha = 1.
        if clips:
            skins.append((first,shape,parent,transform))
        parts = {}
        if not clips and not effect and '/improvements/' in name:
            effect, parts = rigid_parts(name, shape, transform, parent)
            for vertex, joint in parts.items():
                joints[first+vertex] = joint
        for i, v in enumerate(data.vertices):
            x, y, z = xyz(v, 1)
            light = .9
            if data.has_normals:
                a, b, c = xyz(data.normals[i], 0)
                light = .71 + .31*max(0, (.36*a-.45*b+.82*c) / max(.001, math.hypot(a,b,c)))
            uv = data.uv_sets[0][i] if data.uv_sets else None
            # Stationary vertices in a skinned machine must rest on the
            # same sample as its shaft. Keep separate ground decals draped.
            code = RIGID_BASE if parts and i not in parts else effect
            # ONE/ONE ignores alpha. Oil and ripple meshes fade their
            # edges with a greyscale vertex colour instead.
            if additive and vertex_color and data.uv_sets:
                light *= data.vertex_colors[i].r
            a = base_alpha * (data.vertex_colors[i].a if vertex_color else 1.)
            if a < 1:
                opacity[first+i] = max(0, round(31*a))
            vertices.append((x, y, z, code*MATERIAL_STRIDE+tile*2+light, uv.u if uv else .5, uv.v if uv else .5))
        for face in data.get_triangles():
            if min(face) < 0 or max(face) >= len(data.vertices):
                raise ValueError('Bad indices')
            indices.extend(first+i for i in face)
        if motion:
            motion.append(nodes, properties, tile, vertices, indices, first, first_index, opacity)
        if len(indices) > first_index:
            faces = (len(indices)-first_index)//3
            ranges.append((shown, first_index, faces, state))
    if not indices or len(vertices)>65535:
        return None
    # Restoring peripheral wakes must not change a boat's scale or origin.
    body = [v[:3] for v in vertices if int(v[3] // MATERIAL_STRIDE) not in (WAKE, SPRAY)]
    if not body:
        return None
    lo, hi = [tuple(fn(c) for c in zip(*body)) for fn in (min,max)]
    width = max(hi[0]-lo[0], hi[1]-lo[1])
    if width < .01:
        return None
    cx,cy,base_z=(hi[0]+lo[0])*.5,(hi[1]+lo[1])*.5,lo[2]
    # World coordinates are measured from the ground, including buried
    # foundations. Keep the same basis for the mesh, its KF and emitters.
    factor = scale/180
    # Buried models with no vertex above the origin need their base.
    if hi[2] >= 0 or motion:
        cx = cy = base_z = 0.
    if cuts is not None:
        for root in roots:
            if isinstance(root, N.NiAVObject):
                cuts.extend(tree_cuts(root, factor, cx, cy, include_root))
    for shown, first_index, faces, state in ranges:
        for batches in shown:
            if batches and batches[-1][2] == state and batches[-1][0]+3*batches[-1][1] == first_index:
                batches[-1][1] += faces
            else:
                batches.append([first_index, faces, state])
    if skins:
        atlas.wildlife.add(name,scale,vertices,skins,(cx,cy,base_z),factor,clips)
    # Store each distinct pivot once in model space. The common shader
    # applies placement, scale and terrain height after the movement.
    for i, (pivot, axis, turns, mode) in joints.items():
        base = (0,0,0) if mode == 2 else (cx, cy, lo[2])
        local = tuple((p-origin)*factor for p, origin in zip(pivot, base))
        record = struct.pack('<8f', *local, mode, *axis, turns)
        if record not in atlas.joints and len(atlas.joints) >= MAX_JOINTS:
            continue
        joint = atlas.joints.setdefault(record, len(atlas.joints))
        x,y,z,t,u,v = vertices[i]
        vertices[i] = (x,y,z,t+(JOINT+joint)*MATERIAL_STRIDE,u,v)
    # Layered effects use codes 0..6. Negative materials carry five
    # extra opacity bits above those codes without growing either stream.
    for i, a in opacity.items():
        x,y,z,t,u,v = vertices[i]
        vertices[i] = (x,y,z,-(a*8*MATERIAL_STRIDE+t),u,v)
    points = b''.join(struct.pack('<6f', (x-cx)*factor, (y-cy)*factor, (z-base_z)*factor, t, u, v)
                      for x,y,z,t,u,v in vertices)
    atlas.particles.append(nif,name,atlas,variants,visibility,(cx,cy,base_z),factor,vertices,indices)
    extra = vertices[len(points)//24:]
    if extra:
        if len(vertices)>65535:
            raise ValueError('Too many particle vertices')
        points += b''.join(struct.pack('<6f',*v) for v in extra)
        if (name,scale) in atlas.wildlife.rigs:
            atlas.wildlife.rigs[name,scale].extend(bytes(16*len(extra)))
    return points, struct.pack('<%dH' % len(indices), *indices)
