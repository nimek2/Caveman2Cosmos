"""Build screen-space city and sign sprites from the installed mod's artwork."""
import io
import re
import struct

import numpy as np
from PIL import Image
from MapModels import Assets, N, key


def layout(assets):
    # C2C changes the proportions of the stock CityBar. Use the authored
    # transforms, including non-uniform scaling, as in OpenCiv4's cityBarLayout.
    model = N.Data()
    model.read(io.BytesIO(assets.read('art/interface/citybar/citybar.nif')))
    root = model.roots[0]
    nodes = {node.name: node for node in root.get_global_iterator() if isinstance(node, N.NiAVObject)}
    for name in (b'billboard_glow', b'BaseBarBackground', b'BaseBarOutline', b'CityPopulation', b'ProductionSymbol'):
        mesh = nodes[name]
        transform = mesh.get_transform(root)
        points = np.array([(v*transform).as_list() for v in mesh.data.vertices])
        yield (*points.min(0)[:2], *points.max(0)[:2])
    for name in (b'CityTextMarker', b'ProductionTextMarker', b'IconTextMarkerTop', b'CitySizeTextMarker'):
        yield (*nodes[name].get_transform(root).get_translation().as_list()[:2], 0, 0)


def glyphs(font):
    # The coloured separators define each character's advance.
    pixels = np.asarray(font)
    grid = np.all(pixels[:, :, :3] == (255, 0, 255), axis=2)
    rows = [i for i in range(font.height) if grid[i].sum() < font.width*0.75 and
            (i == 0 or grid[i-1].sum() > font.width*0.75)]
    # The stock Latin rows are not contiguous Unicode. The second row
    # continues with accents after the lower-case letters. The third skips
    # the multiplication sign and inserts Y with diaeresis before sharp s.
    codes = [list(range(33, 88)),
             list(range(88, 123)) + [123, 125, 126, 92, 223] + list(range(192, 206)),
             list(range(206, 215)) + list(range(216, 223)) + [376] +
             list(range(223, 256)) + [161, 171, 187, 176, 191, 352],
             [338, 381, 305, 339, 382, 8482, 169, 174, 8364, 163, 248, 8220, 8217, 8221, 8216, 124]]
    for i, y in enumerate(rows):
        start = 0
        for j, x in enumerate(np.flatnonzero(grid[y])):
            if x == start:
                break
            if i < 4:
                if j >= len(codes[i]):
                    break
                code = codes[i][j]
            else:
                code = 8475+25*(i-4)+j
            yield code, start, y, x-start, 18 if i < 4 else 21
            start = x+1


def button(assets, path):
    parts = path.split(',')
    source = parts[2] if len(parts) == 5 else path
    raw = assets.read(source)
    if not raw:
        return
    try:
        image = Image.open(io.BytesIO(raw)).convert('RGBA')
        if len(parts) == 5:
            x, y = [(int(i)-1)*64 for i in parts[-2:]]
            image = image.crop((x, y, x+64, y+64))
        return image.resize((64, 64), Image.Resampling.LANCZOS)
    except (OSError, ValueError, NotImplementedError):
        return


def yield_art(assets):
    # BtS picks Symbols_1..3 by the number of nonzero yields. The three
    # UV sets select different quads in the same vertical DXT3 strip.
    folder = 'art/interface/symbols/'
    strip = assets.read(folder + 'vertical_symbols.dds')
    if (not strip or strip[:4] != b'DDS ' or strip[84:88] != b'DXT3'
            or len(strip) != 128 + 64*1920 or struct.unpack_from('<II', strip, 12) != (1920, 64)):
        return b''
    layout = []
    for count in (1, 2, 3):
        source = assets.read(folder + 'symbols_%d.nif' % count)
        if not source:
            return b''
        model = N.Data()
        model.read(io.BytesIO(source))
        root = model.roots[0]
        node = next((n for n in root.get_global_iterator() if isinstance(n, N.NiBillboardNode)), None)
        if node is None:
            return b''
        mesh = next((n for n in node.get_global_iterator() if isinstance(n, N.NiGeometry)), None)
        if mesh is None or not mesh.data or len(mesh.data.uv_sets) < count:
            return b''
        layout.append(node.get_transform(root).get_translation().y)
        for uv in mesh.data.uv_sets[:count]:
            quad = [v for v, tex in zip(mesh.data.vertices, uv) if tex.v > .01]
            if len(quad) != 2 or quad[1].x <= quad[0].x:
                return b''
            layout.extend((quad[0].x, quad[0].y, quad[1].x - quad[0].x, max(t.v for t in uv)))
    return struct.pack('<4s27f', b'YLD1', *layout) + strip[128:]


def compile_markers(bts, mod, output):
    assets = Assets(bts, mod)

    def art(name):
        return Image.open(io.BytesIO(assets.read('art/interface/citybar/'+name))).convert('RGBA')

    font = Image.open(mod/'Res/Fonts/GameFont.tga').convert('RGBA')
    letters = list(glyphs(font))
    if font.width > 528 or font.height > 640 or not {65, 126, 8475, 8550}.issubset(c[0] for c in letters):
        raise ValueError('Unsupported GameFont.tga')
    atlas = Image.new('RGBA', (1024, 1024))
    atlas.paste(font)
    for name, x, y in [('citybar_base.dds', 0, 650), ('citybar_circle.tga', 132, 650),
                       ('citybar_star.tga', 200, 650), ('strategy_billboard_base.dds', 0, 690),
                       ('citybar_glow.dds', 0, 720), ('citybar_glow_no_star.dds', 0, 790),
                       ('productioniconbevel.tga', 270, 650)]:
        atlas.paste(art(name), (x, y))
    atlas.paste('white', (340, 650, 344, 654))
    # Keep the button catalogue on disk. Only the current production icons
    # are read into the free part of the atlas.
    paths = set()
    for folder in (mod/'XML', mod/'Modules'):
        for path in folder.rglob('*.xml'):
            if any(k in path.name.lower() for k in ('artdefines', 'projectinfo', 'processinfo')):
                for name in re.findall(rb'<Button>([^<]+)</Button>', path.read_bytes()):
                    paths.add(key(name.decode('latin1').strip()))
    mask = art('productioniconmask.tga').getchannel('A')
    bevel = art('productioniconbevel.tga')
    with output.open('wb') as f:
        f.write(struct.pack('<4sII', b'MRK1', len(letters), 0))
        for box in layout(assets):
            f.write(struct.pack('<4f', *box))
        for record in letters:
            f.write(struct.pack('<5H', *record))
        f.write(atlas.tobytes('raw', 'BGRA'))
        directory = []
        for path in sorted(paths):
            icon = button(assets, path)
            if icon is None:
                continue
            icon.putalpha(mask)
            icon.alpha_composite(bevel)
            directory.append((path.encode('latin1'), f.tell()))
            f.write(icon.resize((32, 32), Image.Resampling.LANCZOS).tobytes('raw', 'BGRA'))
        for name, offset in directory:
            f.write(struct.pack('<IH', offset, len(name)))
            f.write(name)
        f.write(yield_art(assets))
        f.seek(8)
        f.write(struct.pack('<I', len(directory)))
    print('MapMarkers', len(letters), 'glyphs,', len(directory), 'production buttons')
