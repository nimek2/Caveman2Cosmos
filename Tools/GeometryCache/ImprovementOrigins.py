"""Recover the local origins lost when IMP centred below-ground improvements."""
import io
import json
import math
import xml.etree.ElementTree as ET


def placement(raw, scale):
    from MapModels import N
    nif = N.Data()
    nif.read(io.BytesIO(raw))
    points = []
    for shape in nif.get_global_iterator():
        if not isinstance(shape, (N.NiTriShape, N.NiTriStrips)) or not shape.data:
            continue
        if not shape.data.uv_sets or b'shadow' in shape.name.lower():
            continue
        chain = next(filter(None, (r.find_chain(shape) for r in nif.roots if isinstance(r, N.NiAVObject))), None)
        if not chain or any(n.flags & 1 or n.name.lower().startswith((b'treecut', b'cuttree'))
                            for n in chain if isinstance(n, N.NiAVObject)):
            continue
        transform = shape.get_transform(chain[0]) if chain[0] != shape else shape.get_transform()
        # Even a static draw can originate in a rigidly weighted bind pose.
        skin = shape.skin_instance
        if skin:
            main = max(zip(skin.bones, skin.data.bone_list),
                       key=lambda pair: len(pair[1].vertex_weights), default=None)
            if main and main[0] and main[1].vertex_weights:
                transform = main[1].get_transform() * main[0].get_transform(chain[0])
        for vertex in shape.data.vertices:
            p = vertex * transform
            if p.z >= 0:
                return None
            points.append((p.x, p.y, p.z))
    if not points:
        return None
    x, y, z = zip(*points)
    origin = ((min(x)+max(x))*.5, (min(y)+max(y))*.5, min(z))
    return len(points), tuple(v*scale/180 for v in origin)


def write_origins(mod, bts, output):
    from MapModels import Assets
    from MapImprovements import definitions
    assets = Assets(bts or mod.parent, mod)
    if not bts:
        assets.roots.append(mod.parent/'UnpackedArt')
    scale = float(ET.parse(mod/'XML/GlobalDefines.xml').findtext(
        ".//{*}Define[{*}DefineName='IMPROVEMENT_SCALE']/{*}fDefineFloatVal", '.9'))
    with output.open('w', encoding='ascii') as out:
        for tag, name, factor, *_ in definitions(mod, assets, [], scale):
            raw = assets.read(name)
            if not raw:
                continue
            origin = placement(raw, scale*factor)
            if not origin:
                continue
            count, coords = origin
            if -2 < coords[2] < 0 and all(map(math.isfinite, coords)):
                values = ','.join(f'{v:.9e}f' for v in coords)
                out.write(f'{{{json.dumps(tag)},{count},{values}}},\n')
