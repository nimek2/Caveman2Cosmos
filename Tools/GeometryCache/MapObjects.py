"""Compile the local feature and bonus art used by the AMR instance pass."""
import io
import math
import re
import struct
import xml.etree.ElementTree as ET

from PIL import Image
from MapModels import Assets, N, key, texture, tree_cuts, write_tree_cuts
from Wildlife import Wildlife


def dds(image, count):
    out = bytearray(struct.pack('<4I', *image.size, count, 0x35545844))
    for level in range(count):
        stream = io.BytesIO()
        image.save(stream, 'DDS', pixel_format='DXT5')
        raw = stream.getvalue()
        if raw[84:88] != b'DXT5':
            raise ValueError('Pillow with DXT5 encoding is required')
        out.extend(raw[128:])
        image = image.resize(tuple(n//2 for n in image.size), Image.Resampling.LANCZOS)
    return out


class Catalogue:
    def __init__(self, bts, mod):
        self.assets = Assets(bts, mod)
        self.wildlife = Wildlife(self.assets, mod, key)
        self.tiles = {}
        self.textures = [None]
        self.tree_files = {}
        self.tree_cuts = {}
        self.directory = []
        self.draws = []
        self.buffers = [bytearray() for _ in range(3)]
        self.indices = bytearray()

    def tree_texture(self, name):
        raw = self.assets.read(name)
        if not raw:
            raw = self.assets.read('art/shared/'+name.split('/')[-1])
        if not raw:
            raise ValueError(name)
        try:
            image = texture(raw)
        except ValueError:
            image = dds(Image.open(io.BytesIO(raw)).convert('RGBA'), 4)
        if image not in self.textures:
            self.textures.append(image)
        return self.textures.index(image)

    def trees(self, path, model, scale):
        nif = N.Data()
        nif.read(io.BytesIO(self.assets.read(path)))
        starts = {}
        # Tree groups index their individual trunk offsets through vertex red.
        for item in nif.blocks:
            if isinstance(item, N.NiStringExtraData):
                for k, x, y in re.findall(rb'OFFSET(\d+)\s*=\s*([-\d.e+]+),\s*([-\d.e+]+)', item.string_data, re.I):
                    starts[int(k)] = float(x), float(y)
        found = False
        for shape in nif.blocks:
            if not isinstance(shape, N.NiGeometry) or not shape.data or not shape.data.uv_sets:
                continue
            if b'shadow' in shape.name.lower():
                continue
            prop = next((p for p in shape.properties if isinstance(p, N.NiTexturingProperty)), None)
            if not prop or not prop.base_texture.source:
                continue
            file = key(prop.base_texture.source.file_name.decode('latin1')).split('/')[-1]
            source = path.rsplit('/',1)[0]+'/'+file
            if source not in self.tree_files:
                self.tree_files[source] = self.tree_texture(source)
            tex = self.tree_files[source]
            first = len(self.buffers[0])//16
            index = len(self.indices)//2
            data = shape.data
            m = shape.get_transform()
            points = [p*m for p in data.vertices]
            ids = [round(c.r*255) for c in data.vertex_colors] if data.vertex_colors else [0]*len(points)
            # Some custom bamboo NIFs only provide the group indices.
            for k in set(ids)-starts.keys():
                group = [p for p,i in zip(points,ids) if i == k]
                starts[k] = tuple(sum(getattr(v,a) for v in group)/len(group) for a in ('x','y'))
            for p, k, uv in zip(points, ids, data.uv_sets[0]):
                x,y = starts[k]
                values = (p.x, p.y, p.z, 0, x, y)
                self.buffers[0].extend(struct.pack('<6h2e', *(round(f*scale*128) for f in values), uv.u, uv.v))
            for tri in data.get_triangles():
                self.indices.extend(struct.pack('<3H', *tri))
            faces = (len(self.indices)//2-index)//3
            self.draws.append((model, 0, tex, first, len(points), index, faces, 1, (3<<24) | (105<<16) | (4<<10) | 512))
            found = True
        if not found:
            raise ValueError(path)

    def ice(self, info):
        # Like forests these NIFs are anchored at a shared plot corner.
        # Their Z is relative to the sea plane. Neither tree offsets nor
        # a projection onto the seabed apply, even along coastlines.
        start = len(self.directory)
        first_draw = len(self.draws)
        masks = set()
        try:
            for part in info.findall('.//{*}FeatureArtPiece'):
                mask = sum(1 << ('NW','NE','SE','SW').index(s) for s in part.findtext('{*}Connections').split())
                paths = part.findall('{*}ModelFile')
                if mask in masks or len(paths)!=(8 if mask==15 else 3):
                    raise ValueError('Unexpected ice connections')
                masks.add(mask)
                for variant, file in enumerate(paths):
                    path = key(file.text)
                    nif = N.Data()
                    nif.read(io.BytesIO(self.assets.read(path)))
                    shape = next(n for n in nif.blocks if isinstance(n,N.NiGeometry) and n.data)
                    prop = next(p for p in shape.properties if isinstance(p,N.NiTexturingProperty))
                    alpha = next(p for p in shape.properties if isinstance(p,N.NiAlphaProperty))
                    name = key(prop.base_texture.source.file_name.decode('latin1')).split('/')[-1]
                    source = path.rsplit('/',1)[0]+'/'+name
                    if source not in self.tree_files:
                        self.tree_files[source] = self.tree_texture(source)
                    tex = self.tree_files[source]
                    first, index = len(self.buffers[0])//16, len(self.indices)//2
                    m = shape.get_transform()
                    scale = 128*float(info.findtext('{*}fScale','1'))
                    data = shape.data
                    for i,(v,uv) in enumerate(zip(data.vertices,data.uv_sets[0])):
                        pos = v*m
                        light = 1.
                        if data.has_normals:
                            n = data.normals[i]*m.get_matrix_33()
                            light = .65+.38*max(0,.36*n.x-.45*n.y+.82*n.z)
                        self.buffers[0].extend(struct.pack('<6h2e',round(pos.x*scale),round(pos.y*scale),
                            round(pos.z*scale),-round(light*1024),0,0,uv.u,uv.v))
                    for tri in data.get_triangles():
                        self.indices.extend(struct.pack('<3H', *tri))
                    faces = (len(self.indices)//2-index)//3
                    state = (3<<24) | (alpha.threshold<<16) | int(alpha.flags)
                    self.draws.append(((start+variant)*15+mask-1,0,tex,first,len(data.vertices),index,faces,1,state))
            if len(masks)!=15:
                raise ValueError('Incomplete ice set')
            self.directory.extend((info.findtext('{*}Type'),-2-i) for i in range(8))
        except (StopIteration,ValueError,OSError,TypeError,AttributeError,struct.error) as exc:
            print('Keeping native ice:',exc)
            del self.draws[first_draw:]

    def forests(self, mod):
        for info in ET.parse(mod/'XML/Art/CIV4ArtDefines_Feature.xml').getroot()[0]:
            if info.findtext('{*}Type')=='ART_DEF_FEATURE_ICE' and info.findtext('{*}TileArtType')=='TILE_ART_TYPE_HALF_TILING':
                self.ice(info)
                continue
            if info.findtext('{*}TileArtType') != 'TILE_ART_TYPE_TREES':
                continue
            tag = info.findtext('{*}Type')
            for j, variety in enumerate(info.findall('{*}FeatureVariety')):
                first = len(self.draws)
                masks = set()
                try:
                    for part in variety.findall('.//{*}FeatureArtPiece'):
                        mask = sum(1 << ('NW','NE','SE','SW').index(s) for s in part.findtext('{*}Connections').split())
                        if mask in masks:
                            continue
                        model = len(self.directory)*15+mask-1
                        self.trees(key(part.findtext('{*}ModelFile')), model, float(info.findtext('{*}fScale','1')))
                        masks.add(mask)
                    if len(masks)!=15:
                        raise ValueError('Incomplete corner set')
                    self.directory.append((tag, j))
                except (ValueError, OSError, TypeError, struct.error) as e:
                    print('Keeping native tree group', tag, j, e)
                    del self.draws[first:]
        self.groups = len(self.directory)

    def material(self, path, properties, tint):
        prop = properties.get(N.NiTexturingProperty)
        if not prop or not prop.base_texture.source:
            return None
        source = prop.base_texture.source
        if source.file_name.lower() == b'teamcolor.bmp':
            source = next((t for t in prop.get_global_iterator()
                           if isinstance(t, N.NiSourceTexture) and t.file_name.lower().endswith(b'.dds')), None)
            if not source:
                return None
        name = key(source.file_name.decode('latin1'))
        file = name.split('/')[-1]
        effect = {'fish_splash.dds': 2, 'spray.dds': 3, 'ripple.dds': 3,
                  'oileffect.dds': 4, 'fx_fume01.dds': 5}.get(file, 0)
        if not effect and any(x in file for x in ('shadow', 'waves.dds', 'wake.dds', 'ripple')):
            return None
        alpha = properties.get(N.NiAlphaProperty)
        cutout = bool(alpha and int(alpha.flags)&0x201)
        for src in (path.rsplit('/',1)[0]+'/'+file, name, 'art/shared/'+file):
            label = src,cutout,tint
            if label in self.tiles:
                return self.tiles[label][0], effect
            raw = self.assets.read(src)
            if not raw:
                continue
            tile = Image.open(io.BytesIO(raw)).convert('RGBA')
            if tint:
                tile = tile.point([round(i*k) for k in (*tint, 1.) for i in range(256)])
            if not cutout:
                tile.putalpha(255)
            i = len(self.tiles)
            self.tiles[label] = i, tile.resize((64,64), Image.Resampling.LANCZOS)
            return i, effect
        return None

    def geometry(self, name, scale, variants):
        nif = N.Data()
        nif.read(io.BytesIO(self.assets.read(name)))
        vertices, indices, skins, ranges = [], [], [], []
        visibility = self.wildlife.visibility(name)
        for shape in nif.get_global_iterator():
            if not isinstance(shape, N.NiGeometry) or not shape.data or not shape.data.uv_sets:
                continue
            if b'shadow' in shape.name.lower():
                continue
            data = shape.data
            chain = next(filter(None, (r.find_chain(shape) for r in nif.roots if isinstance(r,N.NiAVObject))), None)
            if not chain:
                continue
            nodes = [n for n in chain if isinstance(n,N.NiAVObject)]
            if any(n.name.lower().startswith((b'treecut', b'cuttree')) for n in nodes):
                continue
            shown = [batches for batches, clip in zip(variants, visibility)
                     if all(clip.get(n.name.lower(), not n.flags & 1) for n in nodes)]
            if not shown:
                continue
            properties = {type(p): p for node in nodes for p in node.properties}
            alpha = properties.get(N.NiAlphaProperty)
            flags = int(alpha.flags) if alpha else 0
            additive = (flags & 0x1ff) == 1
            mat = properties.get(N.NiMaterialProperty)
            vc = properties.get(N.NiVertexColorProperty)
            vertex_color = vc and vc.vertex_mode == 2 and data.has_vertex_colors
            tint = None
            if additive and mat and not vertex_color and not isinstance(mat.controller, N.NiMaterialColorController):
                tint = tuple(min(1., getattr(mat.emissive_color, c) + getattr(mat.diffuse_color, c)) for c in 'rgb')
            material = self.material(name, properties, tint)
            if material is None:
                continue
            tile, effect = material
            transform = shape.get_transform(chain[0]) if chain[0]!=shape else shape.get_transform()
            first = len(vertices)
            start = len(indices)
            if name in self.wildlife.animals and (shape.skin_instance or effect in (2,3)):
                skins.append((first,shape,chain[0],transform))
            for i, point in enumerate(data.vertices):
                v = point*transform
                light = .9
                if data.has_normals:
                    a,b,c = (data.normals[i]*transform.get_matrix_33()).as_list()
                    light = .71+.31*max(0, (.36*a-.45*b+.82*c)/max(.001,math.hypot(a,b,c)))
                if additive and vertex_color:
                    light *= data.vertex_colors[i].r
                opacity = (mat.alpha if mat else 1.)*(data.vertex_colors[i].a if vertex_color else 1.)
                if effect==2 and mat and isinstance(mat.controller, N.NiAlphaController):
                    opacity = 1.
                code = effect*2048+tile*2+light
                uv = data.uv_sets[0][i]
                vertices.append((v.x,v.y,v.z,code,uv.u,uv.v,opacity))
            for tri in data.get_triangles():
                indices.extend(first+i for i in tri)
            if len(indices)==start:
                continue
            # As in ModelAssets, alpha testing and blending are independent.
            # Glow and soft edges must leave the surface depth intact.
            depth_prop = properties.get(N.NiZBufferProperty)
            depth = int(depth_prop.flags) & 3 if depth_prop else 3
            blend, test = flags & 1, flags & 512
            if additive or (blend and not test):
                depth &= 1
            stage = 1
            if blend:
                stage = 2 if depth & 2 else 3
            if additive:
                stage = 4
            ref = flags | ((alpha.threshold if test else 0) << 16) | (depth << 24)
            ranges.append((shown,start,(len(indices)-start)//3,stage,ref,min(v[2] for v in vertices[first:])))
        if not indices or len(vertices)>65535:
            raise ValueError('No mesh')
        body = [v[:3] for v in vertices if int(v[3]//2048)!=3]
        lo,hi = (tuple(fn(c) for c in zip(*body)) for fn in (min,max))
        width = max(.01,hi[0]-lo[0],hi[1]-lo[1])
        factor = min(.77/width, max(.18/width,scale/131),.42/max(.01,hi[2]-lo[2]))
        cx, cy, base = (hi[0]+lo[0])*.5, (hi[1]+lo[1])*.5, lo[2]
        if name not in self.wildlife.animals and base<0<hi[2]:
            normal = min((z for shown,_,_,_,_,z in ranges if any(b is variants[0] for b in shown)), default=base)
            if normal>base:
                base = 0.
        return nif, vertices, indices, skins, ranges, (cx, cy, base), factor

    def mesh(self, name, scale, variants):
        nif, vertices, indices, skins, ranges, origin, factor = self.geometry(name, scale, variants)
        cx, cy, base = origin
        if skins:
            self.wildlife.add(name,scale,vertices,skins,(cx,cy,base),factor)
        for shown,start,faces,stage,ref,_ in ranges:
            for state in shown:
                if state and state[-1][2:]==[stage,ref] and state[-1][0]+3*state[-1][1]==start:
                    state[-1][1] += faces
                else:
                    state.append([start,faces,stage,ref])
        rig = self.wildlife.rigs.pop((name,scale),None)
        slot = 2 if rig else 1
        vb = self.buffers[slot]
        first, offset = len(vb)//(40 if rig else 24), len(self.indices)//2
        for i,(x,y,z,t,u,v,a) in enumerate(vertices):
            code = -(max(0,round(a*31))*16384+t) if a<1 else t
            vb.extend(struct.pack('<6f',(x-cx)*factor,(y-cy)*factor,(z-base)*factor,code,u,v))
            if rig:
                vb.extend(rig[i*16:i*16+16])
        self.indices.extend(struct.pack('<%dH'%len(indices),*indices))
        cuts = [c for r in nif.roots if isinstance(r,N.NiAVObject) for c in tree_cuts(r,factor,cx,cy)]
        return slot, first, len(vertices), offset, cuts

    def bonus_art(self, mod):
        for item in ET.parse(mod/'XML/Art/CIV4ArtDefines_Bonus.xml').getroot()[0]:
            tag = item.findtext('{*}Type')
            path = key(item.findtext('{*}SHADERNIF') or '')
            if not path.endswith('.nif') or not self.assets.read(path):
                path = key(item.findtext('{*}NIF') or '')
            if not path.endswith('.nif'):
                continue
            yield tag, path, float(item.findtext('{*}fScale') or 1)

    def bonuses(self, mod):
        for tag, path, scale in self.bonus_art(mod):
            variants = [[],[],[]]
            try:
                slot, first, count, offset, cuts = self.mesh(path,scale,variants)
            except (ValueError, OSError, TypeError, struct.error) as e:
                print('Keeping native bonus',tag,e)
                continue
            if not any(variants):
                continue
            model = self.groups*15+(len(self.directory)-self.groups)*3
            self.directory.append((tag,-1))
            self.tree_cuts[len(self.directory)-self.groups] = cuts
            for i,state in enumerate(variants):
                for start,faces,stage,ref in state:
                    self.draws.append((model+i,slot,0,first,count,offset+start,faces,stage,ref))

    def write(self, output, network):
        if len(self.tiles)>256:
            raise ValueError('Resource atlas overflow')
        # Downsample each cell separately to prevent glow leaking into neighbours.
        atlas = bytearray(struct.pack('<4I', 1024, 1024, 3, 0x35545844))
        for side in (64, 32, 16):
            image = Image.new('RGBA', (side*16, side*16))
            for i, tile in self.tiles.values():
                image.paste(tile.resize((side, side)), (i%16*side,i//16*side))
            atlas.extend(dds(image,1)[16:])
        self.textures[0] = atlas
        rows = self.wildlife.rows+list(reversed(self.wildlife.splashes))
        with output.open('wb') as f:
            f.write(struct.pack('<4s9I',b'OBJ2',self.groups,len(self.directory)-self.groups,
                                len(self.draws),len(self.textures),len(rows),
                                *(len(b)//s for b,s in zip(self.buffers,(16,24,40))),len(self.indices)//2))
            for tag,j in self.directory:
                f.write(struct.pack('<96si',tag.encode('ascii'),j))
            for draw in sorted(self.draws,key=lambda d:(d[7],d[1],d[2],d[0])):
                f.write(struct.pack('<9I',*draw))
            for buf in self.buffers:
                f.write(buf)
            f.write(self.indices)
            for image in self.textures:
                f.write(image)
            for row in rows:
                f.write(row)
            f.write(footprints(self.assets, network))
            write_tree_cuts(f, self.tree_cuts)
        print('Tree groups',self.groups,'bonuses',len(self.directory)-self.groups,
              'vertices (bytes)',[len(b) for b in self.buffers],'pose rows',len(rows),
              'materials',len(self.tiles),'size',output.stat().st_size)




def footprints(assets, network):
    """Sample the opaque ground triangles of each NIF once in its local XY.
    Keep one bit per cell, including transparent gaps inside a bend.
    """
    import numpy as np
    from PIL import ImageFilter
    models, shapes, vertices, indices, names = network
    masks = np.zeros((models,64,64), dtype=np.uint8)
    points = np.frombuffer(vertices,dtype='<f4').reshape(-1,6)
    ids = np.frombuffer(indices,dtype='<u2')
    alpha = [np.array(Image.open(io.BytesIO(assets.read(name))).convert('RGBA'))[:,:,3] for name in names]
    for kind,base,_,model,first,_,start,faces,du,_ in shapes:
        if kind == 1:   # foam rides on the river base
            continue
        image = alpha[base]
        height, width = image.shape
        for tri in ids[start:start+faces*3].reshape(-1,3):
            vs = points[first+tri.astype('int32')]
            xy = (vs[:,:2]/180+.5)*64-.5
            a,b,c = xy
            ab,ac = b-a,c-a
            det = ab[0]*ac[1]-ab[1]*ac[0]
            if abs(det)<1e-6:
                continue
            x0,y0 = np.maximum(0,np.ceil(xy.min(0))).astype(int)
            x1,y1 = np.minimum(63,np.floor(xy.max(0))).astype(int)
            if x0>x1 or y0>y1:
                continue
            y,x = np.ogrid[y0:y1+1,x0:x1+1]
            u = ((x-a[0])*ac[1]-(y-a[1])*ac[0])/det
            v = (ab[0]*(y-a[1])-ab[1]*(x-a[0]))/det
            inside = (u>=-1e-5)&(v>=-1e-5)&(u+v<=1.00001)
            if not du:
                s,t = [i+u*(j-i)+v*(k-i) for i,j,k in vs[:,3:5].T]
                inside &= image[np.floor(t*height).astype(int)%height, np.floor(s*width).astype(int)%width]>=68
            masks[model,y0:y1+1,x0:x1+1] |= inside
    for i,mask in enumerate(masks):
        # One cell of clearance for the trunk and two for the lower branches.
        masks[i] = np.array(Image.fromarray(mask).filter(ImageFilter.MaxFilter(5)))
    print('Network footprints', models, 'nonempty', np.any(masks,axis=(1,2)).sum())
    # Sixteen bits per exact R32F sample. Model zero is the empty tile.
    blocks = np.zeros(((models+16)//16,64,16,4), dtype='<f4')
    for i,mask in enumerate(masks,1):
        blocks[i//16,:,i%16,:] = np.packbits(mask,axis=1,bitorder='little').view('<u2')
    return blocks.tobytes()


def compile_objects(bts, mod, output, network):
    pack = Catalogue(bts,mod)
    pack.forests(mod)
    pack.bonuses(mod)
    pack.write(output, network)
