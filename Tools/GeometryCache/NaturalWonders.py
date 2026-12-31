"""Compile natural wonders, volcanoes and fallout into the shared AMR plot streams."""
import math
import re
import struct
import xml.etree.ElementTree as ET

from pyffi.object_models.common import UByte

from ImprovementArt import geometry
from MapModels import N, field, key


def legacy_mesh(raw):
    # PyFFI 2.2.3 uses the newer byte-sized UV count even for the ushort
    # in NetImmerse 4.2. Meshes and particle clouds share NiGeometryData.
    if not re.match(rb'NetImmerse File Format, Version 4\.2\.[12]\.0\n', raw):
        return raw
    if not isinstance(N.NiTriShapeData()._num_uv_sets_value_, UByte):
        return raw
    blocks = rb'Ni(?:TriShape|TriStrips|RotatingParticles|AutoNormalParticles)Data'
    for hit in reversed(list(re.finditer(blocks, raw))):
        if struct.unpack_from('<I', raw, hit.start()-4)[0] != len(hit.group()):
            continue
        pos = hit.end()
        n, vertices = struct.unpack_from('<HB', raw, pos)
        pos += 3 + (12*n if vertices else 0)
        pos += 1 + 12*n*raw[pos] + 16
        pos += 1 + 16*n*raw[pos]
        if raw[pos:pos+2] not in (b'\0\0', b'\1\0'):
            raise ValueError('Unexpected legacy UV count')
        raw = raw[:pos+1] + raw[pos+2:]
    return raw


class Motion:
    """The aurora has nested Z rotations. The falls and lava scroll UVs."""
    def __init__(self, atlas, scale):
        self.atlas = atlas
        self.scale = scale / 180
        self.rig = bytearray()
        self.axes = {}

    def axis(self, node, root, controller):
        if node not in self.axes:
            curves = controller.data.xyz_rotations
            if len(curves) != 3 or any(abs(k.value) > 1e-5 for g in curves[:2] for k in g.keys):
                raise ValueError('Unsupported wonder rotation')
            keys = curves[2].keys
            turns = (keys[-1].value-keys[0].value) / (2*math.pi)
            cycles = round(turns*4096*controller.frequency / (keys[-1].time-keys[0].time))
            x, y = node.get_transform(root).as_list()[3][:2]
            rows = self.atlas.wildlife.rows
            rows.append(struct.pack('<4e', x*self.scale, y*self.scale, cycles, 0).ljust(192*8, b'\0'))
            self.axes[node] = len(rows)
        return self.axes[node]

    def billboard(self, shape, root, material):
        # Fallout uses camera-facing smoke and pulsing glow meshes. The
        # first texel holds the anchor and clock, followed by the RGB ramp.
        import numpy as np
        from Wildlife import keys
        row = np.ones((192, 4), dtype='<f2')
        row[0, :3] = np.array(shape.get_transform(root).as_list()[3][:3]) * self.scale
        row[0, 3] = 0
        for c in material.get_controllers() if material else ():
            if isinstance(c, N.NiMaterialColorController) and c.target_color == 3:
                track = c.interpolator.data.data.keys
                times = np.linspace(c.start_time, c.stop_time, 129)
                row[0, 3] = round(4096*c.frequency/(c.stop_time-c.start_time))
                row[1:130, :3] = keys(track, times).clip(0, 1)
        self.atlas.wildlife.rows.append(row.tobytes())
        return -len(self.atlas.wildlife.rows)

    def append(self, nodes, props, tile, vertices, indices, first, start, opacity):
        pivots = [self.axis(node, nodes[0], c) for node in reversed(nodes)
                  for c in node.get_controllers() if isinstance(c, N.NiKeyframeController) and c.data]
        if any(isinstance(node, N.NiBillboardNode) for node in nodes):
            pivots = [self.billboard(nodes[-1], nodes[0], props.get(N.NiMaterialProperty))]
        pivots.extend([0]*(2-len(pivots)))
        tex = props.get(N.NiTexturingProperty)
        scroll = {0: [0, 0]}
        for c in tex.get_controllers() if tex else ():
            if not isinstance(c, N.NiTextureTransformController):
                continue
            # Krakatoa's decal uses the same DDS as the base, moving in
            # the opposite direction. Append its triangles in NIF order.
            if c.texture_slot == 6 and tex.decal_0_texture.source.file_name != tex.base_texture.source.file_name:
                raise ValueError('Unsupported wonder decal')
            if c.texture_slot not in (0, 6) or c.operation not in (0, 1):
                raise ValueError('Unsupported texture animation')
            # Some resource NIFs expose slots driven only by an external
            # KFM. A feature without that KFM keeps the base coordinates.
            if not c.interpolator or not c.interpolator.data:
                continue
            keys = c.interpolator.data.data.keys
            rate = (keys[-1].value-keys[0].value)*c.frequency / (keys[-1].time-keys[0].time)
            scroll.setdefault(c.texture_slot, [0, 0])[c.operation] = round(4096*rate)
        detail = any(slot == tile for slot, image in self.atlas.large.values())
        count = len(vertices)-first
        for layer, uv in scroll.items():
            if layer:
                vertices.extend(vertices[first:first+count])
                indices.extend([i+count for i in indices[start:]])
                for i in range(first, first+count):
                    if i in opacity:
                        opacity[i+count] = opacity[i]
            self.rig.extend(struct.pack('<4h4x4B', *pivots, *uv, detail, 0, 0, 0)*count)


def compile_wonders(mod, atlas, entries, skinned, ib):
    features = ET.parse(mod/'XML/Terrain/CIV4FeatureInfos.xml')
    tags = {field(n, 'ArtDefineTag') for n in features.iterfind('.//{*}FeatureInfo')
            if (field(n, 'Type') or '').startswith('FEATURE_PLATY_')
            or field(n, 'Type') in ('FEATURE_VOLCANO_ACTIVE', 'FEATURE_VOLCANO_DORMANT', 'FEATURE_FALLOUT')}
    paths = [mod/'XML/Art/CIV4ArtDefines_Feature.xml', *sorted((mod/'Modules').rglob('*ArtDefines_Feature*.xml'))]
    arts = {field(a, 'Type'): a for path in paths for a in ET.parse(path).iterfind('.//{*}FeatureArtInfo')}
    atlas.wonders = True
    # Preserve the legacy wonder ordering and its atlas budget first.
    for tag,art in sorted(arts.items(),key=lambda pair: pair[0] not in tags):
        if field(art,'TileArtType') != 'TILE_ART_TYPE_NONE' or field(art,'bRiverArt') == '1':
            continue
        for variety,group in enumerate(art.findall('.//{*}FeatureVariety')):
            pieces = group.findall('.//{*}ModelFile')
            if len(pieces) == 1 and pieces[0].text and variety < 16:
                label = '@wonder:' if tag in tags else '@feature:%d:' % variety
                compile_feature(art, key(pieces[0].text), label+tag, atlas, entries, skinned, ib)


def compile_feature(art, name, label, atlas, entries, skinned, ib):
    raw = atlas.assets.read(name)
    if not raw:
        print('Missing wonder:', name)
        return
    scale = float(field(art, 'fScale'))
    motion = Motion(atlas, scale)
    batches = []
    try:
        result = geometry(legacy_mesh(raw), name, scale, atlas, [batches], None, motion=motion)
    except (AttributeError, IndexError, ValueError, TypeError, OSError, struct.error) as exc:
        print('Keeping native wonder:', name, exc)
        return
    if not result:
        return
    v, i = result
    count = len(v)//24
    rig = motion.rig
    rig.extend(bytes(16*count-len(rig)))  # Particle vertices use emitterVS.
    entry = (True, len(skinned)//40, count, len(ib)//2, len(i)//6, batches)
    entries.append((label.encode('ascii'), entry))
    for j in range(count):
        skinned.extend(v[24*j:24*j+24])
        skinned.extend(rig[16*j:16*j+16])
    ib.extend(i)
    print('Feature:', label, count, 'vertices,', len(motion.axes), 'rotation tracks')
