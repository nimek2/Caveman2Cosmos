"""Compile installed Civ4 art for the AMR renderer. Requires PyFFI 2.2.3.
Keep the generated cache with the local game installation, out of source control.
"""
import inspect
import math
import io
from pathlib import Path
import struct
import time
import xml.etree.ElementTree as ET

import argparse
import re

# PyFFI 2.2.3 predates Python 3.11.
if not hasattr(time, 'clock'):
    time.clock = time.perf_counter
if not hasattr(inspect, 'getargspec'):
    inspect.getargspec = inspect.getfullargspec
from pyffi.formats.nif import NifFormat as N


def tree_cuts(root, factor, cx=0., cy=0., include_root=False):
    """Project NIF clearance helpers into the same plot space as the mesh."""
    def point(node, v):
        v = v * node.get_transform(root)
        if include_root:
            v = v * root.get_transform()
        return (v.x-cx)*factor, (v.y-cy)*factor

    for marker in root.get_global_iterator():
        if not isinstance(marker, N.NiAVObject):
            continue
        if not marker.name.lower().startswith((b'treecut', b'cuttree')) and not any(
                b'cuttree' in getattr(e, 'string_data', b'').lower().splitlines() for e in marker.extra_data_list):
            continue
        # TreeCut nodes can own an untextured sphere or be bare locators.
        found = False
        for shape in marker.get_global_iterator():
            if not isinstance(shape, N.NiGeometry) or not shape.data or not shape.data.vertices:
                continue
            x, y = point(shape, shape.data.center)
            radius = max(math.hypot(px-x, py-y) for px,py in
                         (point(shape, v) for v in shape.data.vertices))
            if radius:
                yield x, y, radius
                found = True
        if not found:
            yield (*point(marker, N.Vector3()), 43/180)


def write_tree_cuts(stream, models):
    # Optional trailer. Existing readers stop after the texture data.
    records = [(index, *circle) for index, circles in models.items() for circle in circles]
    stream.write(struct.pack('<4sI', b'TCUT', len(records)))
    for record in records:
        stream.write(struct.pack('<I3f', *record))


def key(path):
    return path.replace('\\', '/').strip('/').lower()


class Assets:
    def __init__(self, bts, mod):
        self.roots = [mod, bts/'Assets', bts.parent/'Warlords/Assets', bts.parent/'Assets']
        self.packed = {}
        for root in reversed(self.roots):
            for path in sorted(root.glob('*.fpk')):
                with path.open('rb') as f:
                    if f.read(9)[:8] != b'\4\0\0\0FPK_':
                        continue
                    count, = struct.unpack('<I', f.read(4))
                    for _ in range(count):
                        size, = struct.unpack('<I', f.read(4))
                        if size > 4096:
                            raise ValueError(path)
                        raw = f.read((size+3) & ~3)[:size]
                        length, offset = struct.unpack('<8xII', f.read(16))
                        name = key(bytes((b-1) & 255 for b in raw).decode('latin1'))
                        if name.endswith(('.nif', '.dds', '.tga', '.kf', '.kfm')):
                            self.packed[name] = (root, path, offset, length)

    def read(self, name):
        name = key(name)
        if ':' in name or '..' in name.split('/'):
            return None
        entry = self.packed.get(name)
        for root in self.roots:
            loose = root/name
            if loose.is_file():
                return loose.read_bytes()
            if entry and root == entry[0]:
                with entry[1].open('rb') as f:
                    f.seek(entry[2])
                    return f.read(entry[3])
        return None


# Style zero is reserved for the 16 x 16 river/coast table.
STYLES = ('TRAIL', 'PATH', 'ROAD', 'PAVED_ROAD', 'RAILROAD', 'HIGHWAY',
          'ELECTRIC_RAILROAD', 'MAGLEV', 'VACTRAIN', 'GRAVITY_TRAIN', 'JUMPLANE', 'TUNNEL')


def field(node, tag):
    return node.findtext('{*}' + tag)


def turns(node):
    return [int(a) // 90 for a in field(node, 'Rotations').split()]


def rotate(bits, n):
    return ((bits << n) | (bits >> (4-n))) & 15


def catalogue(assets):
    paths = set(assets.packed)
    for root in assets.roots:
        paths.update(key(str(f.relative_to(root))) for f in (root/'Art/Terrain/Routes').rglob('*.nif'))
    variants = {}
    for path in sorted(paths):
        if '/routes/' in path and path.endswith('.nif'):
            variants.setdefault(re.sub(r'-\d+\.nif$', '.nif', path), []).append(path)

    def entries(kind):
        name = 'XML/Art/CIV4' + kind + 'ModelInfos.xml'
        xml = next(root/name for root in assets.roots if (root/name).is_file())
        return ET.parse(xml).findall('.//{*}' + kind + 'ModelInfo')

    # River bits on the wire are W N E S. Coastal quadrants are NW NE SE SW.
    rivers = []
    for node in entries('River'):
        bits = sum(1 << 'NESW'.index(s) for s in field(node, 'Connections').split())
        delta = field(node, 'DeltaType')
        fan = 0
        if delta != 'DELTA_NONE':
            fan = ({'DELTA_CLOCKWISE': 8, 'DELTA_COUNTER_CLOCKWISE': 4, 'DELTA_STRAIGHT': 12}[delta]
                   if bits == 1 else 15 ^ (bits | rotate(bits, 1)))
        for n in turns(node):
            rivers.append((rotate(bits, (n+1)%4), rotate(fan, n), (key(field(node, 'ModelFile')), n)))
    table = [[] for _ in range(256*(1+len(STYLES)))]
    for sea in range(16):
        for arms in range(1, 16):
            fits = [(fan, model) for links, fan, model in rivers if links == arms]
            best = max((fan.bit_count() for fan, _ in fits if fan & sea == fan), default=0)
            if not best and sea and arms.bit_count() == 1:
                best = 2
            table[sea*16+arms] = [m for f, m in fits if f.bit_count() == best and (best == 2 or f & sea == f)]

    directions = 'E NE N NW W SW S SE'.split()
    for node in entries('Route'):
        style = STYLES.index(field(node, 'RouteType').removeprefix('ROUTE_')) + 1
        mask = sum(1 << directions.index(s) for s in field(node, 'Connections').split() if s != '-')
        for turn in turns(node):
            shift = 2*turn
            cell = table[style*256 + (((mask >> shift) | (mask << (8-shift))) & 255)]
            if not cell:
                cell.extend((path, turn) for path in variants[key(field(node, 'ModelFile'))])
    for i, cell in enumerate(table):
        if not cell and (i >= 256 or i % 16):
            raise ValueError(('uncovered connections', i))
    # The XML maps dense junctions (including N E S W) to D02, whose
    # actual exits are all diagonal. A span at a cardinal edge then has no
    # approach. Use the installed T and + junctions for each road family.
    for style in range(1, len(STYLES)+1):
        first = style*256
        stem = re.sub(r'd02(?:-\d+)?\.nif$', '', table[first+85][0][0])
        tee = variants.get(stem+'c05.nif')
        cross = variants.get(stem+'d01.nif')
        if not tee or not cross:
            continue
        table[first+85] = [(path, 0) for path in cross]
        for turn in range(4):
            # C05 is authored W N E. Rotate clockwise in route space.
            shift = 2*turn
            mask = ((21 >> shift) | (21 << (8-shift))) & 255
            table[first+mask] = [(path, turn) for path in tee]
        for mask in range(256):
            # A diagonal with either orthogonal link already has a route
            # via the neighbouring bank. Match the span ownership rule.
            sides = mask & 0x55
            redundant = (sides << 1) | (sides >> 1) | ((sides & 1) << 7)
            table[first+mask] = table[first+(mask & ~redundant)]
    return table


def scroll(prop):
    rates = [0., 0.]
    c = prop.controller
    while c:
        if isinstance(c, N.NiTextureTransformController):
            keys = c.interpolator.data.data.keys
            if c.operation != 0 or c.texture_slot not in (0, 2) or len(keys) != 2:
                raise ValueError('Unexpected texture controller')
            rates[c.texture_slot // 2] = -c.frequency * (keys[1].value-keys[0].value)/(keys[1].time-keys[0].time)
        c = c.next_controller
    return rates


def texture(raw):
    # Retain the original compressed DDS blocks and authored mip levels.
    height, width = struct.unpack_from('<II', raw, 12)
    levels = max(1, struct.unpack_from('<I', raw, 28)[0])
    fmt = struct.unpack_from('<I', raw, 84)[0]
    if fmt == 0 and struct.unpack_from('<5I', raw, 88) == (32, 0xff0000, 0xff00, 255, 0xff000000):
        fmt = 21  # A8R8G8B8
    if raw[:4] != b'DDS ' or (fmt != 21 and raw[84:88] not in (b'DXT1', b'DXT3', b'DXT5')):
        raise ValueError('Unsupported DDS layout')
    # Some DDS writers append padding or an extra unadvertised 1x1 mip.
    # Keep only the bytes described by the header before the next texture.
    size = 0
    for level in range(levels):
        w, h = max(1, width >> level), max(1, height >> level)
        if fmt == 21:
            size += w*h*4
        else:
            block = 8 if raw[84:88] == b'DXT1' else 16
            size += ((w+3)//4)*((h+3)//4)*block
    if len(raw) < 128+size:
        raise ValueError('Truncated mip chain')
    return struct.pack('<4I', width, height, levels, fmt) + raw[128:128+size]


def compile_models(bts, mod, output):
    assets = Assets(bts, mod)
    table = catalogue(assets)
    paths = sorted({path for cell in table for path, _ in cell})
    textures, shapes, vertices, indices = [], [], bytearray(), bytearray()
    outlets = {}
    network = len(paths)
    misc = 'XML/Art/CIV4ArtDefines_Misc.xml'
    xml = next(root/misc for root in assets.roots if (root/misc).is_file())
    art = {field(node, 'Type'): node for node in ET.parse(xml).findall('.//{*}MiscArtInfo')}
    scales = []
    for name in ('ROUTE_BRIDGE', 'RAILROAD_BRIDGE', 'ROUTE_DOCK'):
        paths.append(key(field(art[name], 'Path')))
        scales.append(float(field(art[name], 'fScale')))

    for model, path in enumerate(paths):
        crossing = model >= network
        river = '/rivers/' in path
        data = N.Data()
        data.read(io.BytesIO(assets.read(path)))
        start = len(shapes)
        for obj in data.blocks:
            if not isinstance(obj, N.NiGeometry) or not obj.data or not obj.data.uv_sets:
                continue
            p = next((p for p in obj.properties if isinstance(p, N.NiTexturingProperty)), None)
            if not p or not p.base_texture.source:
                continue

            def index(slot):
                name = key(slot.source.file_name.decode('latin1')).split('/')[-1]
                file = path.rsplit('/', 1)[0] + '/' + name
                if file not in textures:
                    textures.append(file)
                return textures.index(file)

            base = index(p.base_texture)
            detail = index(p.detail_texture) if p.detail_texture.source else base
            kind = (1 if detail != base else 0) if river else 2
            first = len(vertices)//24
            if crossing:
                kind = 3 + model - network
            matrix = obj.get_transform(data.roots[0]) if crossing else obj.get_transform()
            colours = obj.data.vertex_colors
            edge = []
            for j, (point, uv) in enumerate(zip(obj.data.vertices, obj.data.uv_sets[0])):
                v = point * matrix
                if crossing:
                    v *= scales[model-network]
                # The road T mesh ends at +85 on its east arm, five units
                # short of the tile edge. Extend only that terminal pair.
                if path.endswith('/roadc05.nif') and abs(v.x-85) < .01:
                    v.x = 90
                rgba = 0xffffffff
                if colours:
                    c = colours[j]
                    rgba = sum(round(255*min(1, max(0, f))) << (8*i) for i, f in enumerate((c.b,c.g,c.r,c.a)))
                vertices.extend(struct.pack('<5fI', v.x, v.y, v.z, uv.u, uv.v, rgba))
                if kind == 1:
                    for i, extent in enumerate((-v.x, v.y, v.x, -v.y)):
                        if extent > 84:
                            edge.append((uv.u, 1 << i))
            # Positive UV scroll travels towards decreasing U.
            if edge:
                outlets[path] = min(edge)[1]
            offset = len(indices)//2
            for tri in obj.data.get_triangles():
                indices.extend(struct.pack('<3H', *tri))
            shapes.append((kind, base, detail, model, first, len(vertices)//24-first,
                           offset, (len(indices)//2-offset)//3, *scroll(p)))
        if len(shapes) == start:
            raise ValueError(path)

    choices = bytearray()
    ranges = bytearray()
    for cell in table:
        ranges.extend(struct.pack('<HH', len(choices)//4, len(cell)))
        for path, turn in cell:
            choices.extend(struct.pack('<HBB', paths.index(path), turn, rotate(outlets.get(path, 0), turn)))
    textures.extend(key(field(art[tag], 'Path')) for tag in
                    ('RIVER_FLOOD_PLAIN_TEXTURE','RIVER_FLOOD_PLAIN_MASK_TEXTURE'))
    with output.open('wb') as f:
        f.write(struct.pack('<4s6I', b'AMR4', len(paths), len(shapes), len(textures),
                            len(choices)//4, len(vertices)//24, len(indices)//2))
        f.write(ranges + choices)
        # The animated riverbed covers road decals up to the actual banks.
        # The three span models sit on top of both passes.
        for shape in sorted(shapes, key=lambda s: (-1 if s[0] == 2 else s[0], s)):
            f.write(struct.pack('<8I2f', *shape))
        f.write(vertices)
        f.write(indices)
        for name in textures:
            f.write(texture(assets.read(name)))
    print(len(paths), 'models,', len(shapes), 'meshes,', len(textures), 'textures,',
          sum(bool(s[8] or s[9]) for s in shapes), 'animated meshes,', output.stat().st_size, 'bytes')
    # Preserve existing network IDs and the tree-cut and border atlas layout.
    return network, [s for s in shapes if s[0] < 3], vertices, indices, textures


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--bts', type=Path, required=True)
    cli.add_argument('--mod', type=Path, help='Caveman2Cosmos Assets directory')
    cli.add_argument('--output', type=Path, required=True)
    args = cli.parse_args()
    compile_models(args.bts, args.mod or args.bts/'Mods/Caveman2Cosmos/Assets', args.output)
