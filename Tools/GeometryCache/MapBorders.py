"""Pack local Civ4 border alpha masks in MapModels network order."""
import io
import struct
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops
from MapModels import Assets, catalogue, field, key


def compile_borders(bts, mod, output):
    assets = Assets(bts, mod)
    xml = next(root/'XML/Art/CIV4RiverModelInfos.xml' for root in assets.roots
               if (root/'XML/Art/CIV4RiverModelInfos.xml').is_file())
    sheets = [key('Art/Terrain/Routes/Rivers/NoRiver' + kind + 'Border.dds') for kind in ('', 'Curved')]
    models = {}
    for node in ET.parse(xml).findall('.//{*}RiverModelInfo'):
        model, border = key(field(node, 'ModelFile')), key(field(node, 'BorderFile'))
        if models.setdefault(model, border) != border:
            raise ValueError('Ambiguous river mask for ' + model)
        if border not in sheets:
            sheets.append(border)
    paths = sorted({path for cell in catalogue(assets) for path, _ in cell})
    if len(sheets) > 32 or len(paths) >= 1024:
        raise ValueError('Border atlas capacity exceeded')
    lookup = bytearray(1024)
    for i, path in enumerate(paths, 1):
        if path in models:
            lookup[i] = sheets.index(models[path])

    # The shader indexes by NW, NE, SE, SW ownership bits. Opposite
    # quadrants have separate lobes in the original art.
    atlas = Image.new('L', (4096, 2048))
    for i, path in enumerate(sheets):
        with Image.open(io.BytesIO(assets.read(path))) as image:
            if image.size != (512, 512):
                raise ValueError(path)
            alpha = image.convert('RGBA').getchannel('A')
        pieces = {}
        for mask, cell in enumerate((None, 8, 9, 0, 3, None, 7, 5, 2, 6, None, 4, 1, 10, 11)):
            if cell is not None:
                x, y = cell % 4 * 128, cell // 4 * 128
                pieces[mask] = alpha.crop((x, y, x+128, y+128))
        for mask in (5, 10):
            pieces[mask] = ImageChops.lighter(pieces[mask & 3], pieces[mask & 12])
        for mask, piece in pieces.items():
            atlas.paste(piece, (128*(16*(i % 2)+mask), 128*(i // 2)))

    with output.open('wb') as f:
        f.write(b'BRD1')
        for w, h, data in [(1024, 1, lookup), (4096, 2048, atlas.tobytes())]:
            f.write(struct.pack('<4I', w, h, 1, 50))  # D3DFMT_L8
            f.write(data)
