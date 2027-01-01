"""Bake local formation meshes and KF tracks. Keep the output local."""
from functools import lru_cache
import io
import math
import struct

import numpy as np
from PIL import Image
from MapModels import N, key
from Wildlife import animations, palette


def resize_decal(image, side):
    # Alpha selects a team colour. Keep the RGB of transparent pixels
    # at every mip level instead of premultiplying it by the mask.
    return Image.merge('RGBA', [c.resize((side, side), Image.Resampling.LANCZOS) for c in image.split()])

class Atlas:
    def __init__(self, assets):
        self.assets = assets
        self.images = {}
        self.aircraft = False
        self.clip_dir = ''

    def solid(self, tint):
        label = ('solid', tint)
        if label not in self.images:
            self.images[label] = len(self.images), Image.new('RGBA', (64,64), tuple(round(255*x) for x in tint))
        return self.images[label][0], 0

    def lookup(self, model, shape):
        props = shape.properties
        texture = next((p.base_texture.source for p in props
                        if isinstance(p, N.NiTexturingProperty) and p.has_base_texture), None)
        if not texture:
            texture = next((p.detail_texture.source for p in props
                            if isinstance(p, N.NiTexturingProperty) and p.has_detail_texture), None)
        if not texture or not texture.file_name:
            return None
        name = key(texture.file_name.decode('latin1'))
        if any(x in name for x in ('shadow','waves.dds','wake.dds','ripple')):
            return None
        team = name == 'teamcolor.bmp'
        if name == 'teamcolor.bmp':
            source = next((p.decal_0_texture.source for p in props if team
                           and isinstance(p, N.NiTexturingProperty) and getattr(p, 'has_decal_0_texture', False)
                           and p.decal_0_texture.source), None)
            if not source:
                source = next((p for p in shape.get_global_iterator() if isinstance(p, N.NiSourceTexture)
                               and p.file_name.lower().endswith(b'.dds')
                               and (not team or b'gloss' not in p.file_name.lower())), None)
            if not source:
                return None
            name = key(source.file_name.decode('latin1'))
        local = model.rsplit('/', 1)[0]+'/'+name.split('/')[-1]
        alpha = any(isinstance(p, N.NiAlphaProperty) for p in props)
        candidates = [local, name, 'art/shared/'+name.split('/')[-1]]
        if self.clip_dir:
            candidates.append(self.clip_dir+'/'+name.split('/')[-1])
        for candidate in candidates:
            label = (candidate, 'team' if team else alpha)
            if label in self.images:
                return self.images[label][0], 0
            raw = self.assets.read(candidate)
            if not raw:
                continue
            if candidate.endswith('.nif'):
                # Ram ropes and log ends are external NiPixelData, not DDS.
                pixels = N.Data()
                pixels.read(io.BytesIO(raw))
                data = pixels.roots[0] if pixels.roots else None
                if not isinstance(data, N.NiPixelData) or data.pixel_format != N.PixelFormat.PXFMTRGBA8 \
                        or not data.mipmaps or not data.pixel_data or [c.type for c in data.channels] != [0,1,2,3]:
                    continue
                mip = data.mipmaps[0]
                raw = bytes(data.pixel_data[0])
                if not mip.width or not mip.height or mip.offset + mip.width*mip.height*4 > len(raw):
                    continue
                image = Image.frombytes('RGBA', (mip.width,mip.height), raw[mip.offset:])
            else:
                image = Image.open(io.BytesIO(raw)).convert('RGBA')
            if not alpha and not team:
                image.putalpha(255)
            side = 128
            cell = len(self.images)
            tile = resize_decal(image, side) if team else image.resize((side, side), Image.Resampling.LANCZOS)
            self.images[label] = (cell, tile)
            return cell, 0
        return None


def mesh(nif, name, atlas, formation):
    vertices, indices, skins = [], [], []
    roots = nif.roots if isinstance(nif,N.Data) else [nif]
    # Bone LOD controllers and the scene tree can both reference a shape.
    for shape in dict.fromkeys(nif.get_global_iterator()):
        if not isinstance(shape, (N.NiTriShape, N.NiTriStrips)) or not shape.data or shape.flags & 1:
            continue
        data = shape.data
        if (not atlas.aircraft and not data.uv_sets) or not data.vertices or b'shadow' in shape.name.lower():
            continue
        chain = next(filter(None, (r.find_chain(shape) for r in roots if isinstance(r,N.NiAVObject))), None)
        if not chain:
            continue
        parent = chain[0]
        if data.uv_sets:
            material = atlas.lookup(name, shape)
        elif atlas.aircraft:
            mat = next((p for p in shape.properties if isinstance(p, N.NiMaterialProperty)), None)
            if not mat or mat.alpha <= 0:
                continue
            material = atlas.solid(tuple(getattr(mat.diffuse_color, c) for c in 'rgb'))
        else:
            continue
        if material is None:
            continue
        tile, _ = material
        transform = shape.get_transform(parent) if parent != shape else shape.get_transform()
        m = transform.as_list()
        def xyz(v, w):
            return tuple(v.x*m[0][i]+v.y*m[1][i]+v.z*m[2][i]+w*m[3][i] for i in range(3))

        first = len(vertices)
        skins.append((first,shape,parent))
        for i, v in enumerate(data.vertices):
            # Clips include the shape transform for rigid parts, and the
            # skin maps mesh to bone space for skinned parts. Keep both in
            # mesh space, even when a prop has a singular bind transform.
            x, y, z = v.x, v.y, v.z
            light = .9
            if data.has_normals:
                a, b, c = xyz(data.normals[i], 0)
                diffuse = max(0, (.545*a-.516*b+.661*c) / max(.001, math.hypot(a,b,c)))
                atlas.mech[first+i] = min(255, round(200*(.43137+.8*diffuse)))
                light = .71 + .31*max(0, (.36*a-.45*b+.82*c) / max(.001, math.hypot(a,b,c)))
            uv = data.uv_sets[0][i] if data.uv_sets else None
            vertices.append((x, y, z, tile*2+light, uv.u if uv else .5, uv.v if uv else .5))
        for face in data.get_triangles():
            if min(face) < 0 or max(face) >= len(data.vertices):
                raise ValueError('Bad indices')
            indices.extend(first+i for i in face)
    if not indices or len(vertices) > 65535 or len(indices) > (65535 if atlas.aircraft else 30000):
        return None
    return formation(vertices, indices, skins)


# Store the main actions before extra sets on rigs near the texture limit.
ACTIONS = (10, 22, 32, 24, 33, 20, 30, 31, 23, 25, 34, 1, 80, 81, 2, 11, 12, 15, 16, 17, 40, 42, 70, 71, 72, *range(50, 68))
CLIP_ERRORS = (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError,
               EOFError, struct.error, ZeroDivisionError, np.linalg.LinAlgError)


@lru_cache(maxsize=96)
def sequence(assets, path, index):
    raw = assets.read(path)
    if not raw:
        return None
    data = N.Data()
    data.read(io.BytesIO(raw))
    return data.roots[index]


@lru_cache(maxsize=64)
def clips(assets, kfm, aircraft):
    try:
        raw = assets.read(kfm) if kfm else None
        events = animations(raw) if raw else {}
    except CLIP_ERRORS:
        events = {}

    def load(code):
        if code not in events:
            return None
        file, index = events[code]
        try:
            return sequence(assets, kfm.rpartition('/')[0]+'/'+file, index)
        except CLIP_ERRORS:
            return None

    idle = load(1000)
    # The legacy second row holds one fortified loop. Keep the other
    # separately for units with both ranged and melee poses.
    fort = load(1021)
    extra = {}
    for group in range(1, 33):
        for base in ACTIONS:
            code = group*1000+base
            clip = load(code)
            if clip is not None:
                extra[code] = clip
    if fort is None:
        fort = extra.pop(1031, None)
    # Only 1021 has a resident row. The other fortify loops follow
    # the variant selected for the corresponding 2020, 3020, ... entry.
    if not aircraft:
        for group in range(2, 33):
            code = group*1000+21
            clip = load(code)
            if clip is not None:
                extra[code] = clip
    return (idle, load(1010) if aircraft else fort), extra


def selection_art(assets):
    """Small independent block for the BtS selection and enemy presence rigs."""
    import xml.etree.ElementTree as ET
    from MapModels import texture
    from Wildlife import FRAMES, local, keys

    def definition(path, tag):
        tree = ET.fromstring(assets.read(path))
        return next(n for n in tree.iter() if n.findtext('{*}Type') == tag)

    info = definition('xml/art/civ4artdefines_misc.xml', 'ART_UNITGROUP_GROUNDSELECTION')
    enemy = definition('xml/misc/civ4effectinfos.xml', 'EFFECT_ENEMY_GLOW_UNIT')
    nif = key(info.findtext('{*}NIF'))
    fx = key(enemy.findtext('{*}Path'))
    folder = nif.rpartition('/')[0] + '/'
    events = animations(assets.read(info.findtext('{*}KFM')))

    def layer(code):
        name, index = events[code]
        return sequence(assets, folder + name, index)

    # KFM event 0 turns the whole marker. Events 1..4 switch the three
    # dot meshes on and off using NiVisControllers (none, green, yellow, red).
    clip = layer(0)
    layers = {}
    for code in range(1, 5):
        for b in layer(code).controlled_blocks:
            if isinstance(b.interpolator, N.NiBoolInterpolator) and b.interpolator.bool_value:
                layers[key(b.get_node_name().decode())] = code-1
    channels = {b.get_node_name().lower(): b.interpolator for b in clip.controlled_blocks
                if isinstance(b.interpolator, N.NiTransformInterpolator)}
    frames = np.arange(FRAMES)/FRAMES
    duration = clip.stop_time-clip.start_time
    meshes, images, poses = [None]*6, {}, [None]*6
    for effect, path, entry in ((False, nif, info), (True, fx, enemy)):
        model = N.Data()
        model.read(io.BytesIO(assets.read(path)))
        root = model.roots[0]
        # The ground KFM uses its animated size. Applying the XML scale
        # again makes the selection 30 percent wider than BtS on Sunlight.
        scale = float(entry.findtext('{*}fScale')) if effect else 1.0
        slot = 3
        for shape in model.get_global_iterator():
            if not isinstance(shape, N.NiTriShape):
                continue
            chain = root.find_chain(shape)[1:]
            mat = next(p for p in shape.properties if isinstance(p, N.NiMaterialProperty))
            tex = next(p.base_texture.source for p in shape.properties if isinstance(p, N.NiTexturingProperty))
            name = key(tex.file_name.decode('latin1'))
            if effect:
                slot += 1
                alpha = mat.controller
                period = alpha.stop_time-alpha.start_time
                times = alpha.start_time+frames*period
                opacity = keys(alpha.interpolator.data.data.keys, times)
            else:
                slot = layers.get(key(chain[-2].name.decode()), 0)
                times = clip.start_time+frames*duration
                opacity = mat.alpha
            image = 2 if effect else int(slot != 0)
            if image not in images:
                data = assets.read(path.rpartition('/')[0]+'/'+name) or assets.read('art/shared/'+name)
                images[image] = texture(data)
            transform = np.diag([scale, scale, scale, 1])
            for node in chain:
                track = (node.controller.interpolator if node.controller else None) if effect else channels.get(node.name.lower())
                transform = transform @ local(node, track, times)
            if not effect:
                # Rotator is a sibling of the planes in Selection_Ground.
                pivot = next(n for n in root.children[0].get_global_iterator()
                             if getattr(n, 'name', None) == b'Rotator')
                spin = local(pivot, channels[b'rotator'], times)
                transform[:,:2,:] = spin[:,:2,:2] @ transform[:,:2,:]
            # These are planar meshes. Preserve the animated opacity in the
            # unused Z basis column of the existing 3x4 GPU palette.
            transform[:, 2, 2] = opacity
            poses[slot] = transform[:, :3, :].astype('<f2').tobytes()
            tint = mat.diffuse_color
            data = shape.data
            points = np.array([(*p.as_list()[:2], *uv.as_list()) for p, uv in zip(data.vertices, data.uv_sets[0])])
            # Split the large original planes along the height field. Retain
            # the authored UVs, including the inset at the DDS edges.
            tri = points[np.asarray(data.get_triangles())]
            if data.num_vertices == 4:
                for _ in range(3):
                    a,b,c = tri.transpose(1,0,2)
                    ab,bc,ca = (a+b)/2, (b+c)/2, (c+a)/2
                    tri = np.concatenate([np.stack(t,axis=1) for t in
                                          ((a,ab,ca),(ab,b,bc),(ca,bc,c),(ab,bc,ca))])
            coords = tri.reshape(-1,4)
            extra = np.tile([(slot+.5)/6,tint.r,tint.g,tint.b],(len(coords),1))
            meshes[slot] = np.column_stack((coords,extra)).astype('<f4').tobytes()
    header = struct.pack('<4s2f6I', b'RNG1', duration, period, *(len(m)//32 for m in meshes))
    return header + b''.join(poses) + b''.join(meshes) + b''.join(images[i] for i in range(3))


def movement_clips(assets, kfm, work=False):
    categories = range(50, 68) if work else (10,)
    raw = assets.read(kfm)
    for code, (file, index) in (animations(raw) if raw else {}).items():
        if code % 1000 not in categories:
            continue
        try:
            clip = sequence(assets, kfm.rpartition('/')[0]+'/'+file, index)
        except CLIP_ERRORS:
            continue
        if not clip or not clip.text_keys or clip.stop_time <= clip.start_time:
            continue
        yield code, clip


def movement_keys(assets, kfm, work=False):
    """Extract running or work sounds without opening the mesh."""
    records = []
    for code, clip in movement_clips(assets, kfm, work):
        for keyframe in clip.text_keys.text_keys:
            if not clip.start_time <= keyframe.time <= clip.stop_time:
                continue
            seconds = keyframe.time - clip.start_time
            for line in keyframe.value.splitlines():
                kind, _, tags = line.strip().partition(b':')
                if kind.lower() != b'sound':
                    continue
                for tag in tags.split(b','):
                    tag = tag.strip().upper()
                    if len(tag) < 96 and tag.startswith(b'AS3D_'):
                        records.append(struct.pack('<If3f96s', code, seconds, 0, 0, 0, tag))
    return b''.join(records[:512])


def combat_keys(assets, name, kfm, mission=False, movement=False):
    """Sample each emitter at its KF text key, in the skin's local plot space."""
    if movement:
        selected = [(code, clip) for code, clip in movement_clips(assets, kfm)
                    if any(b'effect:' in k.value.lower() for k in clip.text_keys.text_keys)]
        if not selected:
            return b''
    else:
        selected = clips(assets, kfm, False)[1].items()
    model = N.Data()
    model.read(io.BytesIO(assets.read(name)))
    nodes = {n.name.lower(): n for n in model.get_global_iterator() if isinstance(n, N.NiAVObject)}
    basis = np.diag([1/180, 1/180, 1/180, 1])
    result = []
    wake_times = set()
    categories = (1, 2, 15, 16, 17, 40) if mission else (20, 22, 23, 24, 25, 30, 32, 33, 34, 42)
    if movement:
        categories = (10,)
    for code, clip in selected:
        if code % 1000 not in categories or not clip.text_keys:
            continue
        duration = clip.stop_time - clip.start_time
        if duration <= 0:
            continue
        tracks = {}
        for keyframe in clip.text_keys.text_keys:
            seconds = keyframe.time - clip.start_time
            if not 0 <= seconds <= duration:
                continue
            for line in keyframe.value.splitlines():
                fields = line.strip().split(b':')
                point = (0, 0, 0)
                if len(fields) == 2 and fields[0].lower() == b'sound':
                    if movement:
                        continue  # movement_keys already keeps the complete audio list
                    # One KF key can contain several distinct sounds and
                    # repeated copies of one of them (e.g. ballista PULL_BOW).
                    tags = dict.fromkeys(t.strip().upper() for t in fields[1].split(b','))
                    for tag in tags:
                        if len(tag) < 96 and tag.startswith(b'AS3D_'):
                            result.append(struct.pack('<If3f96s', code, seconds, *point, tag))
                    continue
                elif len(fields) == 3 and fields[0].lower() == b'effect':
                    node = nodes.get(fields[1].strip().lower())
                    if node is None and not mission:
                        # Some ship rigs omit the WaterTrail nodes named by their KF.
                        # Keep one wake at the root per timestamp, not four stacked bursts.
                        if not movement or fields[2].strip().upper() != b'EFFECT_PROPELLER_BUBBLES':
                            continue
                        if (code, seconds) in wake_times:
                            continue
                        wake_times.add((code, seconds))
                    if node and node not in tracks:
                        chain = next(filter(None, (r.find_chain(node) for r in model.roots
                                                  if isinstance(r, N.NiAVObject))), None)
                        if not chain:
                            continue
                        frames, _ = palette(clip, [(chain[1:], np.eye(4))], basis)
                        tracks[node] = frames[0, :, :, 3]
                    # Some cultural variants omit the KF marker. Keep the
                    # authored effect at the figure's root in that case.
                    if node:
                        track = tracks[node]
                        point = track[min(len(track)-1, round(len(track)*seconds/duration))]
                    tag = fields[2].strip().upper()
                    if movement and tag == b'FOOTPRINT':
                        tag = b'EFFECT_FOOTPRINT'
                else:
                    continue
                if len(tag) < 96 and tag.startswith((b'EFFECT_', b'AS3D_')):
                    result.append(struct.pack('<If3f96s', code, seconds, *point, tag))
    return b''.join(result[:512])


def damage_tiles(assets, name, kfm, shapes, vertices, images):
    # A texture transform selects one half of the damage decal. Other
    # controllers in the same KF (e.g. particles) aren't material layers.
    result = {}
    raw = assets.read(kfm) if kfm else None
    if not raw:
        return result
    try:
        events = animations(raw)
    except CLIP_ERRORS:
        return result
    if 1500 not in events:
        return result
    cached = {}
    for start, shape, _ in shapes:
        prop = next((p for p in shape.properties if isinstance(p, N.NiTexturingProperty)
                     and p.has_decal_0_texture and p.decal_0_texture.source), None)
        if not prop:
            continue
        source = key(prop.decal_0_texture.source.file_name.decode('latin1'))
        cell = int(vertices[start][3]//2)
        identity = (shape.name, cell, source)
        if identity not in cached:
            original = images[cell][1]
            decal = assets.read(name.rpartition('/')[0]+'/'+source) or assets.read(source)
            if not decal:
                continue
            tiles = []
            try:
                layer = Image.open(io.BytesIO(decal)).convert('RGBA')
                for group in range(1, 5):
                    event = events.get(group*1000+500)
                    if not event:
                        break
                    path, index = event
                    clip = sequence(assets, kfm.rpartition('/')[0]+'/'+path, index)
                    keys = [b.interpolator.data.data.keys[0].value for b in clip.controlled_blocks
                            if b.get_node_name().lower() == shape.name.lower()
                            and b.get_controller_type() == b'NiTextureTransformController'
                            and isinstance(b.interpolator, N.NiFloatInterpolator) and b.interpolator.data
                            and b.interpolator.data.data.num_keys]
                    if len(keys)<3:
                        break
                    tile = original.copy()
                    if keys[1] > .01:
                        w, h = layer.size
                        x = 0 if keys[2] > 0 else w//2
                        overlay = layer.crop((x, 0, x+w//2, h)).resize(tile.size)
                        tile.paste(overlay, (0,0), overlay.getchannel('A'))
                    tiles.append(tile)
            except CLIP_ERRORS:
                continue
            if not tiles or len(images)+len(tiles)>16:
                continue
            cached[identity] = len(images)*8+len(tiles)
            for tile in tiles:
                images.append((len(images), tile, images[cell][2]))
        for index in range(start, start+shape.data.num_vertices):
            result[index] = cached[identity]
    return result


def skin_offset(shape, root, basis, inverse):
    # Bone tracks are in model space. NiSkinData maps from the skeleton
    # root to mesh space, then the shape places that mesh in the model.
    skin = shape.skin_instance
    skeleton = skin.skeleton_root
    if not skeleton or not root.find_chain(skeleton):
        return None
    mesh = np.array(shape.get_transform(root).as_list()).T
    offset = mesh @ np.array(skin.data.get_transform().as_list()).T
    if skeleton is not root:
        frame = np.array(skeleton.get_transform(root).as_list()).T
        offset = offset @ np.linalg.inv(frame)
    correction = basis @ offset @ inverse
    return None if np.allclose(correction, np.eye(4), atol=1e-6) else correction


def preview_origin(assets, name, kfm, sample):
    # Unit poses have a shared translation removed for placement on the
    # map. Recover it from the first idle matrix without rebuilding art.
    first = np.frombuffer(sample, '<f4', count=3)*180
    stored = np.frombuffer(sample, '<f2', count=12, offset=12).reshape(3,4).astype(float)
    if not stored[:,:3].any():
        # A hidden bone has a zero matrix before centring.
        return -stored[:,3]
    model = N.Data()
    model.read(io.BytesIO(assets.read(name.removeprefix('@air/'))))
    raw = assets.read(kfm) if kfm else None
    event = animations(raw).get(1000) if raw else None
    clip = sequence(assets, kfm.rpartition('/')[0]+'/'+event[0], event[1]) if event else None
    if clip is None:
        clip = N.NiControllerSequence()
        clip.stop_time = 1
    basis = np.diag([1/180, 1/180, 1/180, 1])
    inverse = np.linalg.inv(basis)
    for shape in model.get_global_iterator():
        if not isinstance(shape, (N.NiTriShape, N.NiTriStrips)) or not shape.data or not shape.data.vertices:
            continue
        if not np.allclose(first, shape.data.vertices[0].as_list(), atol=1e-5):
            continue
        root = next((r for r in model.roots if isinstance(r,N.NiAVObject) and r.find_chain(shape)),None)
        if not root:
            continue
        skin = shape.skin_instance
        if skin:
            bone, group = next((b,g) for b,g in zip(skin.bones,skin.data.bone_list) if g.vertex_weights)
            chain = root.find_chain(bone)[1:] or [bone]
            transform = np.array(group.get_transform().as_list()).T @ inverse
        else:
            chain, transform = root.find_chain(shape)[1:], inverse
        orig = palette(clip, [(chain, transform)], basis)[0][0,0]
        if skin:
            correction = skin_offset(shape, root, basis, inverse)
            if correction is not None:
                orig = correction[:3,:3] @ orig
                orig[:,3] += correction[:3,3]
        if np.allclose(stored[:,:3], orig[:,:3], atol=1e-4, rtol=.001):
            return orig[:,3]-stored[:,3]
    raise ValueError('No matching idle matrix')


def cook(assets, name, kfm, attach=''):
    atlas = Atlas(assets)
    atlas.mech = {}
    atlas.aircraft = name.startswith('@air/')
    if atlas.aircraft:
        name = name[5:]
        atlas.clip_dir = kfm.rpartition('/')[0]
    tracks, actions = clips(assets, kfm, atlas.aircraft)
    raw = assets.read(name)
    if not raw and not kfm:
        # Some XML paths predate the move into cultural unit folders.
        # Accept only an unambiguous match, preferring the same parent.
        suffix = '/' + name.rsplit('/', 1)[-1]
        matches = [path for path in assets.packed if path.endswith(suffix)]
        if len(matches)>1:
            suffix = '/' + '/'.join(name.split('/')[-2:])
            matches = [path for path in matches if path.endswith(suffix)]
        if len(matches)==1:
            name = matches[0]
            raw = assets.read(name)
    model = N.Data()
    model.read(io.BytesIO(raw))

    def formation(vertices, indices, shapes):
        # Coordinates are in plot widths before applying the art's fScale.
        # Rigid weapons parented to a hand need the same track as the hand.
        basis = np.diag([1/180, 1/180, 1/180, 1])
        inverse = np.linalg.inv(basis)
        weights = [[] for _ in vertices]
        bones = []
        mesh_nodes = []
        skin_offsets = []
        for start, shape, root in shapes:
            first = len(bones)
            skin = shape.skin_instance
            if skin:
                for bone, group in zip(skin.bones, skin.data.bone_list):
                    if not group.vertex_weights:
                        continue
                    chain = root.find_chain(bone)
                    if not chain:
                        raise ValueError('missing bone')
                    index = len(bones)
                    # ArrowProjectile3D weights its vertices to the root
                    # itself, with no child transform below the skeleton.
                    bones.append((chain[1:] or [bone], np.array(group.get_transform().as_list()).T @ inverse))
                    for w in group.vertex_weights:
                        if w.weight > 0:
                            weights[start+w.index].append((w.weight, index))
                correction = skin_offset(shape, root, basis, inverse)
                if correction is not None:
                    skin_offsets.append((slice(first,len(bones)), correction))
            else:
                index = len(bones)
                bones.append((root.find_chain(shape)[1:], inverse))
                for j in range(len(shape.data.vertices)):
                    weights[start+j].append((1., index))
            # A skinned mesh can have a visibility controller on its own
            # parent (e.g. the canopy), outside the skeleton's bone chain.
            parents = frozenset(n.name.lower() for n in root.find_chain(shape)[1:] if isinstance(n, N.NiAVObject))
            mesh_nodes.extend([parents] * (len(bones) - first))
        if not bones or len(bones) > 512 or len(atlas.images) > 16:
            raise ValueError('unsupported rig')
        anchor = None
        if attach:
            target = attach.lower().encode('latin1')
            node = next((n for n in model.get_global_iterator() if isinstance(n,N.NiAVObject)
                         and n.name.lower() == target), None)
            if node:
                for root in model.roots:
                    chain = root.find_chain(node)
                    if chain:
                        anchor = (chain[1:], np.eye(4))
                        break

        def sample_clip(clip):
            if clip is None:
                return None
            try:
                track, rate = palette(clip, bones, basis)
                for indices, correction in skin_offsets:
                    track[indices] = correction[:3,:3] @ track[indices]
                    track[indices,:,:,3] += correction[:3,3]
                times = np.linspace(clip.start_time, clip.stop_time, track.shape[1], endpoint=False)
                for block in clip.controlled_blocks:
                    channel = block.interpolator
                    if not isinstance(channel, N.NiBoolInterpolator) or block.get_controller_type() != b'NiVisController':
                        continue
                    visible = np.full(len(times), bool(channel.bool_value))
                    if channel.data:
                        for keyframe in channel.data.data.keys:
                            visible[times >= keyframe.time] = bool(keyframe.value)
                    if visible.all():
                        continue
                    node = block.get_node_name().lower()
                    for index, (chain, _) in enumerate(bones):
                        if node in mesh_nodes[index] or any(part.name.lower() == node for part in chain):
                            track[index, ~visible] = 0
                if np.isfinite(track).all() and np.abs(track).max() <= 128:
                    return track, rate
            except CLIP_ERRORS:
                pass
            return None

        idle = sample_clip(tracks[0])
        if idle is None:
            # A valid NIF can stand or move in its bind pose without a KF.
            bind = N.NiControllerSequence()
            bind.stop_time = 1
            idle = sample_clip(bind)
            if idle is None:
                raise ValueError('invalid bind pose')
        fort = sample_clip(tracks[1]) or idle
        poses = np.stack((idle[0], fort[0]), axis=1)
        # Preserve team masks separately from ordinary alpha cutouts.
        images = sorted((i, image, kind == 'team') for (_, kind), (i, image) in atlas.images.items())
        damage = damage_tiles(assets, name, kfm, shapes, vertices, images)
        grid = 1 if len(images) == 1 else 2 if len(images) <= 4 else 4
        vb = bytearray()
        for (x,y,z,t,u,v), influences in zip(vertices, weights):
            top = sorted(influences, reverse=True)[:4]
            total = sum(w for w, _ in top)
            if not total:
                raise ValueError('unweighted vertex')
            amounts = [round(255*w/total) for w, _ in top]
            amounts[0] += 255-sum(amounts)
            ids = [idx for _,idx in top]
            if images[int(t//2)][2]:
                t = -t
            vb.extend(struct.pack('<6f4h4B4B', x/180,y/180,z/180,t,u,v,
                                  *(ids+[0]*(4-len(ids))), *(amounts+[0]*(4-len(amounts))),
                                  idle[1],fort[1],damage.get(len(vb)//40, 0),atlas.mech.get(len(vb)//40, 0)))
        # Validate bounds even when the model has no moving parts.
        rig = np.frombuffer(vb, dtype=[('v','6f'), ('id','4i2'), ('w','4u1'), ('rate','4u1')])
        points = np.column_stack((rig['v'][:,:3],np.ones(len(rig))))
        sample = np.zeros((len(rig),2,8,3))
        for ids, wt in zip(rig['id'].T,rig['w'].T):
            mask = wt != 0
            sample[mask] += np.einsum('ncfij,nj->ncfi', poses[ids[mask],:,::8],
                                     points[mask])*(wt[mask,None,None,None]/255.)
        low, high = sample.min(axis=(0,1,2)),sample.max(axis=(0,1,2))
        span = max(high-low)
        # XML fScale is applied at instancing (up to 60 on small animals).
        if not 0 < span <= 12:
            raise ValueError('unusable bounds')
        origin = (low+high)*.5
        origin[2] = low[2]
        poses[:,:,:,:,3] -= origin
        out = bytearray(struct.pack('<4If',len(vertices),len(indices),2*len(bones),grid,span))
        out.extend(vb)
        out.extend(struct.pack('<%dH'%len(indices), *indices))
        for side in (128,64,32):
            image = Image.new('RGBA', (grid*side, grid*side))
            for i, tile, team in images:
                mip = resize_decal(tile,side) if team else tile.resize((side,side))
                image.paste(mip,(i%grid*side,i//grid*side))
            stream = io.BytesIO()
            image.save(stream,'DDS',pixel_format='DXT5')
            raw = stream.getvalue()
            if raw[84:88] != b'DXT5' or len(raw) != 128+(grid*side)**2:
                raise ValueError('expected BC3')
            out.extend(raw[128:])
        # Keep the original two interleaved poses. Additional clips have
        # contiguous rows, one per bone, and share the exact same bind origin.
        action_rows = []
        for code, clip in actions.items():
            if len(action_rows) >= 64 or (3+len(action_rows))*len(bones) > 2048:
                break
            result = sample_clip(clip)
            if result is None:
                continue
            track, _ = result
            seconds = clip.stop_time-clip.start_time
            track[:,:,:,3] -= origin
            if 0 < seconds <= 120 and np.isfinite(track).all() and np.abs(track).max() <= 128:
                action_rows.append((code, seconds, track.astype('<f2').tobytes()))
        out.extend(struct.pack('<If', len(action_rows), float(min(0,origin[2]))))
        for code, seconds, _ in action_rows:
            out.extend(struct.pack('<If', code, seconds))
        out.extend(struct.pack('<I', int(anchor is not None)))
        if anchor is not None:
            for clip in [tracks[0],tracks[1] or tracks[0]]+[actions[row[0]] for row in action_rows]:
                xy = np.zeros((64,2))
                if clip:
                    try:
                        data, _ = palette(clip,[anchor],basis)
                        sample = data[0,:,:2,3] - origin[:2]
                        if np.isfinite(sample).all() and np.abs(sample).max() < 2:
                            xy = sample
                    except CLIP_ERRORS:
                        pass
                out.extend(xy.astype('<f4').tobytes())
        out.extend(poses.astype('<f2').tobytes())
        for _, _, track in action_rows:
            out.extend(track)
        return out
    return mesh(model,name,atlas,formation)
