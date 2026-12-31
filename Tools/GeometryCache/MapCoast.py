"""Compile the two animated coast layers from the local Civ4 installation."""
import io
import struct
import math
import xml.etree.ElementTree as ET
from MapModels import Assets, N, texture


def wave_meshes(assets, root):
    # Mask bits run clockwise from the NW land plot. Families 5 and 7
    # have fewer variants. BtS stops at the first missing suffix.
    variants = []
    layout = [(0, 0, 0, 0)] * 16
    keys = None
    for mask in (1, 3, 5, 7):
        start = len(variants)
        for index in range(1, 100):
            raw = assets.read(root + 'coastwave%d_%02d.nif' % (mask, index))
            if not raw:
                break
            data = N.Data()
            data.read(io.BytesIO(raw))
            vertices = bytearray()
            for shape in data.get_global_iterator():
                if not isinstance(shape, N.NiGeometry):
                    continue
                prop = next(p for p in shape.properties if isinstance(p, N.NiTexturingProperty))
                base, crest = prop.base_texture, prop.decal_0_texture
                channels = {c.texture_slot: c.interpolator.data.data.keys for c in prop.get_global_iterator()
                            if isinstance(c, N.NiTextureTransformController) and c.operation == 0}
                animation = []
                for slot in (0, 6):
                    a, b, c = channels[slot]
                    if a.time != 0 or not 0 < b.time < c.time:
                        raise ValueError('Unexpected coast animation')
                    animation.extend((a.value, b.value, c.value, 0, b.time, c.time, 0, 0))
                if keys is None:
                    keys = animation
                if keys != animation:
                    raise ValueError('Inconsistent CoastWave animation keys')
                transform = shape.get_transform()
                mesh = shape.data
                points = []
                for v, uv, color in zip(mesh.vertices, mesh.uv_sets[0], mesh.vertex_colors):
                    p = v * transform
                    # Fold the static part of both texture matrices into the
                    # vertex. The quarter-turned decal advances along -U.
                    base_v = (uv.v - .5) * base.tiling.v + .5
                    crest_u = (uv.v - .5 + crest.translation.v) * crest.tiling.u + .5
                    points.append(struct.pack('<8e', p.x / 180, p.y / 180, p.z, color.a,
                                              uv.u, base_v, crest_u, 1 - uv.u))
                for triangle in mesh.get_triangles():
                    for i in triangle:
                        vertices += points[i]
            if not vertices:
                raise ValueError('Empty CoastWave mesh')
            variants.append(vertices)
        count = len(variants) - start
        if not count:
            raise ValueError('Missing CoastWave family')
        for x, y in ((1, 0), (0, -1), (-1, 0), (0, 1)):
            if not layout[mask][3]:
                layout[mask] = (x, y, start, count)
            mask = ((mask << 1) & 15) | (mask >> 3)
    width = max(map(len, variants)) // 8
    if width > 2048:
        raise ValueError('Wave mesh too large')
    return (struct.pack('<16fII', *keys, width, len(variants)) +
            b''.join(struct.pack('<4f', *entry) for entry in layout) +
            b''.join(row.ljust(width * 8, b'\0') for row in variants))


def compile_coast(bts, mod, output):
    assets = Assets(bts, mod)
    root = 'art/terrain/waves/'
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
        f.write(b'CST3')
        f.write(wave_meshes(assets, root))
        for layer in ('base', 'crest'):
            f.write(texture(assets.read(root+'wave_'+layer+'.dds')))
        f.write(struct.pack('<8f', *layers))
        f.write(texture(assets.read(image)))
