"""Pack the installed terrain blend sheets and detail maps for AMR."""
import io
import struct
import xml.etree.ElementTree as ET

from PIL import Image
from MapModels import Assets, key
from MapObjects import dds


def compile_ground(bts, mod, output):
    assets = Assets(bts, mod)
    infos = ET.parse(mod/'XML/Art/CIV4ArtDefines_Terrain.xml').getroot()[0]
    directory, sheets, details, grids = [], {}, {}, {}
    for info in infos:
        tag = info.findtext('{*}Type')
        base, detail = (key(info.findtext('{*}'+name)) for name in ('Path', 'Detail'))
        grid = key(info.findtext('{*}Grid') or '')
        # Marsh shares the tundra sheet but some sets spell Grid as Grids.
        data = assets.read(grid)
        if not data and grid.endswith('grids.dds'):
            grid = grid[:-5] + '.dds'
            data = assets.read(grid)
        pair = (base, grid)
        directory.append((tag, pair, detail))
        if pair not in sheets:
            sheets[pair] = Image.open(io.BytesIO(assets.read(base))).convert('RGBA')
            grids[pair] = Image.open(io.BytesIO(data)).convert('RGBA') if data else sheets[pair]
        if detail not in details:
            details[detail] = len(details)
    if len(details) > 32:
        raise ValueError('Too many terrain detail textures')
    # Keep the original tile resolution, including 4x4 mountain sheets.
    # Origins and tile sizes are stored in units of 32 pixels.
    atlas = Image.new('RGBA', (4096, 2048))
    grid_atlas = Image.new('RGBA', atlas.size)
    heights = [0]*128
    offsets = {}
    for path, image in sorted(sheets.items(), key=lambda kv: -kv[1].height):
        w, h = image.width//32, image.height//32
        if w not in (4, 8, 16, 32) or h not in (w, 2*w):
            raise ValueError(path)
        y, x = min((max(heights[x:x+w]), x) for x in range(0, 128, w))
        if y+h > 64:
            raise ValueError('Terrain blend atlas overflow')
        heights[x:x+w] = [y+h]*w
        atlas.paste(image, (x*32, y*32))
        lines = grids[path]
        if lines.size != image.size:
            lines = lines.resize(image.size, Image.Resampling.LANCZOS)
        grid_atlas.paste(lines, (x*32, y*32))
        offsets[path] = x | y<<8 | (w//4)<<16
    detail_atlas = Image.new('RGBA', (2048, 1024))
    for path, i in details.items():
        image = Image.open(io.BytesIO(assets.read(path))).convert('RGB')
        detail_atlas.paste(image.resize((256, 256), Image.Resampling.LANCZOS), (i%8*256, i//8*256))
    with output.open('wb') as f:
        f.write(struct.pack('<4sI', b'GND1', len(directory)))
        for tag, base, detail in directory:
            f.write(struct.pack('<96sI', tag.encode('ascii'), offsets[base] | details[detail]<<26))
        f.write(dds(atlas, 4))
        f.write(dds(detail_atlas, 5))
        f.write(b'GRD1')
        f.write(dds(grid_atlas, 4))
    print('Terrain', len(directory), 'definitions,', len(sheets), 'sheets,',
          len(details), 'details,', output.stat().st_size, 'bytes')
