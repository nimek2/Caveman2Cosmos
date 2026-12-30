"""Bake local city NIFs and L-system lot rules for AMR. Adapted from SceneArt."""
import io
import struct
import xml.etree.ElementTree as ET
from PIL import Image
from MapModels import Assets, N, key
from MapObjects import dds


class Catalog:
    def __init__(self, assets):
        self.assets = assets
        self.paths = {}
        self.models = []
        self.vertices, self.indices = bytearray(), bytearray()
        self.tiles = {}
        self.atlas = Image.new('RGBA', (4096, 4096))

    def texture(self, path, shape):
        source = next((p.base_texture.source for p in shape.properties
                       if isinstance(p, N.NiTexturingProperty) and p.has_base_texture), None)
        if not source or not source.file_name:
            return None
        name = key(source.file_name.decode('latin1'))
        leaf = name.split('/')[-1]
        alpha = any(isinstance(p, N.NiAlphaProperty) for p in shape.properties)
        for ref in (path.rsplit('/', 1)[0]+'/'+leaf, name, 'art/shared/'+leaf):
            label = ref, alpha
            if label in self.tiles:
                return self.tiles[label]
            raw = self.assets.read(ref)
            if not raw:
                continue
            index = len(self.tiles)
            if index >= 1024:
                return None
            side = 128
            x = index % (4096 // side)
            y = index // (4096 // side)
            image = Image.open(io.BytesIO(raw)).convert('RGBA')
            if not alpha:
                image.putalpha(255)
            self.atlas.paste(image.resize((side, side), Image.Resampling.LANCZOS), (x*side, y*side))
            self.tiles[label] = y * (4096 // side) + x
            return self.tiles[label]
        return None

    def model(self, points, faces):
        if not faces or len(points) > 65535:
            return 0
        self.models.append((len(self.vertices)//24, len(points), len(self.indices)//2, len(faces)//3))
        self.vertices.extend(b''.join(struct.pack('<6f', *p) for p in points))
        self.indices.extend(struct.pack('<%dH' % len(faces), *faces))
        return len(self.models)


def city_paths(mod):
    # Match the same named house parts, posts and wall spans used by Layout.
    xml = ET.parse(mod/'XML/Buildings/CIV4CityLSystem.xml')
    houses, walls, buildings = {}, {}, set()
    for ref in xml.findall('.//{*}ArtRef'):
        name = ref.get('Name', '')
        if name.startswith('generic:') and '::' in name:
            path, part = name[8:].split('::', 1)
            houses.setdefault('art/structures/cities/'+key(path), set()).add(part.lower())
        elif name.startswith('building:'):
            for attr in ref.findall('{*}Attribute'):
                field, _, value = (attr.text or '').partition(':')
                if field == 'szNIF':
                    buildings.add(key(value))
                elif field in ('szPostArtFile', 'szWallArtFile'):
                    for span in ('01', '02', '04'):
                        walls[key(value.replace('%1', span))] = int(span) if field == 'szWallArtFile' else 0
    for item in ET.parse(mod/'XML/Art/CIV4ArtDefines_Building.xml').findall('.//{*}BuildingArtInfo'):
        buildings.add(key(item.findtext('{*}NIF', '')))
    for path in sorted(houses):
        yield path, houses[path], None
    for path in sorted(walls):
        yield path, set(), walls[path]
    for path in sorted(buildings - walls.keys()):
        if path.endswith('.nif') and not path.endswith('/empty.nif'):
            yield path, set(), None


def building(art, path, root, span):
    points, indices = [], []
    for shape in root.get_global_iterator():
        if isinstance(shape, (N.NiTimeController, N.NiSkinInstance, N.NiBillboardNode)):
            return 0
        if not isinstance(shape, (N.NiTriShape, N.NiTriStrips)) or b'shadow' in shape.name.lower():
            continue
        if shape.flags & 1:
            continue
        d = shape.data
        if not d or not d.uv_sets or len(points)+len(d.vertices) > 6400:
            return 0
        tile = art.texture(path, shape)
        if tile is None:
            return 0
        # Layout replaces only the translation of the named root. Preserve
        # its basis and all child transforms in authored model units.
        m = (shape.get_transform(root) * root.get_transform()
             if shape != root else root.get_transform()).as_list()
        first = len(points)
        for i, v in enumerate(d.vertices):
            xyz = [v.x*m[0][j]+v.y*m[1][j]+v.z*m[2][j]+m[3][j]-root.translation.as_list()[j]
                   for j in range(3)]
            uv = d.uv_sets[0][i]
            light = .89
            if d.has_normals:
                n = d.normals[i]
                light = .72 + .32*max(0., .36*n.x-.45*n.y+.82*n.z)
            points.append((*xyz, tile*2+light, uv.u, uv.v))
        for face in d.get_triangles():
            indices.extend(first+i for i in face)
    if points and span is not None:
        # Wall pieces use different local origins and units. Fit each span
        # end to end in the lot grid, retaining the authored foundation.
        xs, ys = list(zip(*points))[:2]
        mx, my = (min(xs)+max(xs))*.5, (min(ys)+max(ys))*.5
        scale = 50*span/(max(xs)-min(xs)) if span and max(xs)>min(xs) else 1.
        points = [((x-mx)*scale, (y-my)*scale, z*scale, *uv) for x,y,z,*uv in points]
    return art.model(points, indices)


def cities(art, mod):
    # Unsupported pieces remain in the engine selection.
    for path, parts, span in city_paths(mod):
        raw = art.assets.read(path)
        if not raw or (not parts and len(raw) > 300000):
            continue
        nif = N.Data()
        try:
            nif.read(io.BytesIO(raw))
        except (ValueError, TypeError, IndexError, struct.error):
            continue
        if parts:
            nodes = {o.name.decode('latin1').lower(): o for o in nif.get_global_iterator()
                     if isinstance(o, N.NiNode)}
            selected = ((path+'::'+part, nodes[part]) for part in sorted(parts) if part in nodes)
        elif len(nif.roots) == 1 and isinstance(nif.roots[0], N.NiAVObject):
            selected = [(path, nif.roots[0])]
        else:
            continue
        for name, root in selected:
            if len(art.vertices)+len(art.indices) > 32 * 1024 * 1024:
                return
            if len(name) >= 244 or name in art.paths:
                continue
            model = building(art, path, root, span)
            if model:
                art.paths[name] = model


def rules(art, mod):
    xml = ET.parse(mod/'XML/Buildings/CIV4CityLSystem.xml')
    for lot in xml.findall('.//{*}LNode'):
        w, h = [max(1,int(float(lot.findtext('{*}'+n, '1'))+.5)) for n in ('Width', 'Height')]
        if not (0 < w <= 16 and 0 < h <= 16):
            continue
        for ref in lot.findall('{*}ArtRef'):
            kind, _, name = ref.get('Name', '').partition(':')
            attrs = {a.get('Class'): (a.text or '').strip() for a in ref.findall('{*}Attribute')}
            values = {k: v for a in ref.findall('{*}Attribute') if a.get('Class') == 'Scalar'
                      for k, _, v in [(a.text or '').partition(':')]}
            model, post, spans, water = 0, 0, [0]*3, 0
            if kind == 'generic' and '::' in name:
                model = art.paths.get('art/structures/cities/'+key(name), 0)
                if not model:
                    continue
                name = ''
            elif kind == 'building':
                path = values.get('szNIF', '')
                wall = values.get('szWallArtFile', '')
                if wall:
                    spans = [art.paths.get(key(wall.replace('%1', n)), 0) for n in ('01', '02', '04')]
                    post = art.paths.get(key(values.get('szPostArtFile', '')), 0)
                    if not all(spans):
                        continue
                elif path:
                    model = art.paths.get(key(path), 0)
                    if not model:
                        continue
                water = int(values.get('szSpecialLayout') in ('Water', 'Coast'))
            else:
                continue
            strings = [v.encode('latin1') for v in (name, attrs.get('Era', ''), attrs.get('ArtStyle', ''))]
            if any(len(v) >= n for v, n in zip(strings, (64, 256, 384))):
                raise ValueError(name)
            yield struct.pack('<64s256s384s8If', *strings, w, h, model, water, post, *spans,
                              float(ref.findtext('{*}Scale', '1')))


def compile_cities(bts, mod, output):
    art = Catalog(Assets(bts, mod))
    cities(art, mod)
    lots = list(rules(art, mod))
    if not lots or not art.models:
        raise ValueError('No city art')
    with output.open('wb') as f:
        f.write(struct.pack('<4s4I', b'CTY1', len(art.models), len(lots), len(art.vertices), len(art.indices)))
        for name, model in art.paths.items():
            f.write(struct.pack('<244s4I', name.encode('latin1'), *art.models[model-1]))
        f.writelines(lots)
        f.write(art.vertices)
        f.write(art.indices)
        f.write(dds(art.atlas, 5))
    print(len(art.models), 'static city models,', len(lots), 'placement rules')
