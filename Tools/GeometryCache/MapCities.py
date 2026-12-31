"""Bake local city NIFs and L-system lot rules for AMR. Adapted from SceneArt."""
from hashlib import sha256
import io
import struct
import xml.etree.ElementTree as ET
from PIL import Image
from MapModels import Assets, N, key
from MapObjects import dds
from CityMotion import motion, particles
from NaturalWonders import legacy_mesh
import numpy as np


def embedded_texture(data):
    # NetImmerse stores the base level and smaller mips in one byte array.
    mip = data.mipmaps[0]
    size = mip.width, mip.height
    raw = bytes(data.pixel_data[0])[mip.offset:]
    if data.pixel_format == N.PixelFormat.PXFMTPAL8 and data.palette:
        image = Image.frombytes('P', size, raw)
        image.putpalette(bytes(v for c in data.palette.palette for v in (c.r, c.g, c.b, c.a)), 'RGBA')
        return image.convert('RGBA')
    if (data.red_mask, data.green_mask, data.blue_mask) == (0xff, 0xff00, 0xff0000):
        if data.pixel_format == N.PixelFormat.PXFMTRGBA8 and data.alpha_mask == 0xff000000:
            return Image.frombytes('RGBA', size, raw)
        if data.pixel_format == N.PixelFormat.PXFMTRGB8:
            return Image.frombytes('RGB', size, raw).convert('RGBA')
    raise ValueError('Unsupported embedded NIF texture')


class Catalog:
    def __init__(self, assets):
        self.assets = assets
        self.paths = {}
        self.models = []
        self.vertices, self.indices = bytearray(), bytearray()
        self.tiles = {}
        self.tracks = {}
        self.effects = []
        self.atlas = Image.new('RGBA', (4096, 4096))

    def texture(self, path, shape, tint=None):
        source = next((p.base_texture.source for p in shape.properties
                       if isinstance(p, N.NiTexturingProperty) and p.has_base_texture), None)
        if not source:
            return None
        alpha = any(isinstance(p, N.NiAlphaProperty) for p in shape.properties)
        if not source.use_external and source.pixel_data:
            image = embedded_texture(source.pixel_data)
            label = (image.size, sha256(image.tobytes()).digest()), alpha, tint
        elif source.file_name:
            name = key(source.file_name.decode('latin1'))
            leaf = name.split('/')[-1]
            for ref in (path.rsplit('/', 1)[0]+'/'+leaf, name, 'art/shared/'+leaf):
                raw = self.assets.read(ref)
                if raw:
                    break
            else:
                return None
            # Different building folders often contain identical DDS files.
            label = sha256(raw).digest(), alpha, tint
            image = None
        else:
            return None
        if label in self.tiles:
            return self.tiles[label]
        index = len(self.tiles)
        if index >= 1024:
            return None
        side = 128
        x = index % (4096 // side)
        y = index // (4096 // side)
        if image is None:
            image = Image.open(io.BytesIO(raw)).convert('RGBA')
        if not alpha:
            image.putalpha(255)
        if tint:
            image = image.point([round(i*c) for c in (*tint, 1.) for i in range(256)])
        self.atlas.paste(image.resize((side, side), Image.Resampling.LANCZOS), (x*side, y*side))
        self.tiles[label] = y * (4096 // side) + x
        return self.tiles[label]

    def track(self, row):
        if len(row) != 256*8 or len(self.tracks) >= 2048:
            raise ValueError('Invalid city pose palette')
        return self.tracks.setdefault(row, len(self.tracks))

    def model(self, points, faces, effects):
        if not faces or len(points) > 65535:
            return 0
        self.effects.append(effects)
        self.models.append((len(self.vertices)//24, len(points), len(self.indices)//2, len(faces)//3))
        self.vertices.extend(b''.join(struct.pack('<6f', *p) for p in points))
        self.indices.extend(struct.pack('<%dH' % len(faces), *faces))
        return len(self.models)


def wall_art(mod):
    xml = ET.parse(mod/'XML/Art/CIV4ArtDefines_Misc.xml')
    for item in xml.findall('.//{*}MiscArtInfo'):
        name = item.findtext('{*}Type')
        if name in ('ART_GREAT_WALL_POST', 'ART_GREAT_WALL_SEGMENT'):
            yield name, key(item.findtext('{*}Path')), float(item.findtext('{*}fScale', '1'))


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
    files = [mod/'XML/Art/CIV4ArtDefines_Building.xml', *sorted((mod/'Modules').rglob('*ArtDefines_Building.xml'))]
    for xml_file in files:
        for item in ET.parse(xml_file).findall('.//{*}BuildingArtInfo'):
            buildings.add(key(item.findtext('{*}NIF', '') or ''))
    for _, path, _ in wall_art(mod):
        if path not in buildings:
            yield path, set(), None
    for path in sorted(houses):
        yield path, houses[path], None
    for path in sorted(walls):
        yield path, set(), walls[path]
    for path in sorted(buildings - walls.keys()):
        if path.endswith('.nif') and not path.endswith('/empty.nif'):
            yield path, set(), None


def building(art, path, root, span, only=None, tint=None, legacy=False, point=None):
    points, indices = [], []
    for shape in root.get_global_iterator():
        if only is not None and shape is not only:
            continue
        if not isinstance(shape, (N.NiTriShape, N.NiTriStrips)) or b'shadow' in shape.name.lower():
            continue
        if shape.flags & 1 and not any(isinstance(c, N.NiVisController) for c in shape.get_controllers()):
            continue
        d = shape.data
        if not d or not d.vertices:
            continue
        if not d.uv_sets and shape.name.lower().startswith(b'bone'):
            continue  # Exported rig helpers are not part of the visible mesh.
        if len(points)+len(d.vertices) > 65535:
            return 0
        tile = art.texture(path, shape, tint) if d.uv_sets else None
        if tile is None:
            # Some workers have no local skin DDS. Keep the authored material
            # on these submeshes instead of dropping the entire building.
            material = next((p for p in shape.properties if isinstance(p, N.NiMaterialProperty)), None)
            if not material:
                return 0
            rgb = material.diffuse_color
            color = tuple(max(0, min(255, round(c*255))) for c in (rgb.r, rgb.g, rgb.b))
            if color not in art.tiles:
                i = len(art.tiles)
                if i >= 1024:
                    return 0
                art.tiles[color] = i
                x, y = (i % 32)*128, (i // 32)*128
                art.atlas.paste(color+(255,), (x, y, x+128, y+128))
            tile = art.tiles[color]
        # Layout replaces only the translation of the named root. Preserve
        # its basis and all child transforms in authored model units.
        m = (shape.get_transform(root) * root.get_transform()
             if shape != root else root.get_transform()).as_list()
        tracks = motion(art, root, shape, m, once=only is not None, legacy=legacy) if span is None else None
        first = len(points)
        for i, v in enumerate(d.vertices):
            xyz = [v.x*m[0][j]+v.y*m[1][j]+v.z*m[2][j]+m[3][j]-root.translation.as_list()[j]
                   for j in range(3)]
            uv = d.uv_sets[0][i] if d.uv_sets else None
            light = .89
            if d.has_normals:
                n = d.normals[i]
                if point is None:
                    light = .72 + .32*max(0., .36*n.x-.45*n.y+.82*n.z)
                else:
                    # The local light and receiver share the NIF basis.
                    normal = np.array(n.as_list()) @ np.asarray(m)[:3, :3]
                    ray = point - xyz
                    light = np.clip(normal @ ray / max(1e-8, np.linalg.norm(normal)*np.linalg.norm(ray)), 0, 1)
            code = tile*2+light
            if tracks and tracks[i]:
                code = -(tracks[i]*2048+code)
            points.append((*xyz, code, uv.u if uv else .5, uv.v if uv else .5))
        for face in d.get_triangles():
            indices.extend(first+i for i in face)
    if points and span is not None:
        # Wall pieces use different local origins and units. Fit each span
        # end to end in the lot grid, retaining the authored foundation.
        xs, ys = list(zip(*points))[:2]
        mx, my = (min(xs)+max(xs))*.5, (min(ys)+max(ys))*.5
        scale = 50*span/(max(xs)-min(xs)) if span and max(xs)>min(xs) else 1.
        points = [((x-mx)*scale, (y-my)*scale, z*scale, *uv) for x,y,z,*uv in points]
    fx = particles(art, path, root, points, indices) if span is None and only is None else 0
    return art.model(points, indices, fx)


def cities(art, mod):
    # Unsupported pieces remain in the engine selection.
    for path, parts, span in city_paths(mod):
        raw = art.assets.read(path)
        if not raw:
            continue
        nif = N.Data()
        try:
            nif.read(io.BytesIO(legacy_mesh(raw)))
        except (ValueError, TypeError, IndexError, struct.error):
            continue
        if parts:
            nodes = {o.name.decode('latin1').lower(): o for o in nif.get_global_iterator()
                     if isinstance(o, N.NiNode)}
            selected = ((path+'::'+part, nodes[part]) for part in sorted(parts) if part in nodes)
        else:
            # Some exports list orphan properties and shape data as extra
            # roots. They do not represent additional scene hierarchies.
            roots = [r for r in nif.roots if isinstance(r, N.NiAVObject)]
            if len(roots) != 1:
                continue
            selected = [(path, roots[0])]
        for name, root in selected:
            if len(art.vertices)+len(art.indices) > 32 * 1024 * 1024:
                return
            if len(name) >= 244 or name in art.paths:
                continue
            try:
                model = building(art, path, root, span)
            except (ValueError, IndexError, np.linalg.LinAlgError, OverflowError) as error:
                print('Native city art:', path, error)
                continue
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
                elif path and key(path) != 'art/empty.nif':
                    model = art.paths.get(key(path), 0)
                    if not model:
                        continue
                water = {'Water': 1, 'Coast': 2}.get(values.get('szSpecialLayout'), 0)
                if key(path) == 'art/empty.nif':
                    water = 3  # Explicit XML suppression, not a missing model.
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
    wall = {}
    for name, path, scale in wall_art(mod):
        if path in art.paths:
            wall[name] = (art.paths[path], scale)
    segment, length_scale = wall.get('ART_GREAT_WALL_SEGMENT', (0, 0.))
    post, post_scale = wall.get('ART_GREAT_WALL_POST', (0, 0.))
    length = 0.
    if segment:
        first, count, _, _ = art.models[segment-1]
        coords = np.frombuffer(art.vertices, dtype='<f4', count=count*6, offset=first*24).reshape(-1, 6)
        length = max(np.ptp(coords[:, 0]), np.ptp(coords[:, 1]))
        del coords
    if not lots or not art.models:
        raise ValueError('No city art')
    with output.open('wb') as f:
        f.write(struct.pack('<4s4I', b'CTY3', len(art.models), len(lots), len(art.vertices), len(art.indices)))
        for name, model in art.paths.items():
            f.write(struct.pack('<244s4I', name.encode('latin1'), *art.models[model-1]))
        f.writelines(lots)
        f.write(struct.pack('<I', len(art.tracks)))
        f.write(struct.pack('<%dI' % len(art.effects), *art.effects))
        f.write(struct.pack('<2I3f', segment, post, length_scale, post_scale, length))
        f.writelines(art.tracks)
        f.write(art.vertices)
        f.write(art.indices)
        f.write(dds(art.atlas, 5))
    print(len(art.models), 'city models,', len(lots), 'placement rules,', len(art.tracks), 'tracks,', sum(bool(n) for n in art.effects), 'particle models')
