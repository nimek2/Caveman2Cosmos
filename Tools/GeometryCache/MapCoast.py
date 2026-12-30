"""Compile the two animated coast layers from the local Civ4 installation."""
import io
import struct
import math
import xml.etree.ElementTree as ET
from MapModels import Assets, N, texture


def compile_coast(bts, mod, output):
    assets = Assets(bts, mod)
    root = 'art/terrain/waves/'
    data = N.Data()
    data.read(io.BytesIO(assets.read(root+'coastwave1_01.nif')))
    channels = {c.texture_slot: c.interpolator.data.data.keys for c in data.get_global_iterator()
                if isinstance(c, N.NiTextureTransformController) and c.operation == 0}
    # Like the game, prefer the mod and BtS definitions to the base game.
    xml = 'XML/Misc/CIV4WaterPlaneInfos.xml'
    path = next(p/xml for p in assets.roots if (p/xml).is_file())
    planes = ET.parse(path).findall('.//{*}WaterPlaneInfo')
    if len(planes) < 2:
        raise ValueError('The water shader needs two scrolling layers')
    layers = []
    for plane in planes[:2]:
        base = plane.find('.//{*}WaterBaseTexture')
        scale, u, v = (float(base.findtext('{*}'+name)) for name in ('TextureScaling', 'URate', 'VRate'))
        alpha = float(plane.findtext('.//{*}MaterialAlpha'))
        if not (all(map(math.isfinite, (scale, u, v))) and scale > 0 and 0 <= alpha <= 1):
            raise ValueError('Invalid water parameters')
        layers.extend((scale, u, v, alpha))
    image = planes[0].findtext('.//{*}WaterBaseTexture/{*}TextureFile')
    with output.open('wb') as f:
        f.write(b'CST2')
        for slot in (0, 6):
            a, b, c = channels[slot]
            if a.time != 0 or not 0 < b.time < c.time:
                raise ValueError('Unexpected coast animation')
            f.write(struct.pack('<8f', a.value, b.value, c.value, 0, b.time, c.time, 0, 0))
        for layer in ('base', 'crest'):
            f.write(texture(assets.read(root+'wave_'+layer+'.dds')))
        f.write(struct.pack('<8f', *layers))
        f.write(texture(assets.read(image)))
