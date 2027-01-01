"""Bake the three native land-animal clips against an existing OBJ2 vertex stream."""
import argparse
from pathlib import Path
import struct
import xml.etree.ElementTree as ET

import numpy as np

from MapObjects import Catalogue
from Wildlife import LAND_ANIMALS, animations, palette, skin_bones


def resources(stream):
    magic, trees, count, parts, _, _, nt, nr, _, _ = struct.unpack('<4s9I', stream.read(40))
    if magic != b'OBJ2':
        raise ValueError('Expected an OBJ2 map object pack')
    directory = [stream.read(100).split(b'\0', 1)[0].decode('ascii') for _ in range(trees + count)]
    records = {}
    for _ in range(parts):
        model, slot, _, first, size, *_ = struct.unpack('<9I', stream.read(36))
        if slot:
            records[directory[trees + (model - 15*trees)//3]] = slot, first, size
    return records, stream.tell() + 16*nt, 24*nr


def compile_wildlife(bts, mod, objects, output):
    catalogue = Catalogue(bts, mod)
    wildlife = catalogue.wildlife
    defines = ET.parse(mod/'XML/GlobalDefines.xml')

    def value(name):
        return float(defines.findtext(f".//{{*}}Define[{{*}}DefineName='{name}']/{{*}}fDefineFloatVal"))

    # BtS's bonus builder multiplies the art scale by IMPROVEMENT_SCALE.
    unit = value('IMPROVEMENT_SCALE') / value('PLOT_SIZE')
    metadata, poses = [], []
    with objects.open('rb') as stream:
        records, base, static_bytes = resources(stream)
        for tag, path, scale in catalogue.bonus_art(mod):
            if tag not in records or tag.removeprefix('ART_DEF_BONUS_') not in LAND_ANIMALS:
                continue
            slot, first, count = records[tag]
            stride = 40 if slot == 2 else 24
            stream.seek(base + (static_bytes if slot == 2 else 0) + first*stride)
            raw = stream.read(count*stride)
            _, vertices, _, skins, _, origin, factor = catalogue.geometry(path, scale, [[], [], []])
            # The existing pack owns the vertices and bone indices. Recover
            # its change of basis without rebaking any meshes or textures.
            xyz = (np.asarray(vertices)[:, :3] - origin)*factor
            stored = np.frombuffer(raw, '<f4').reshape(count, -1)[:, :3]
            if len(vertices) != count or not np.allclose(stored, xyz, atol=1e-6):
                raise ValueError(f'{tag}: OBJ2 does not match installed art')
            native = abs(scale*unit)
            bind = [*(np.asarray(origin)*native), native/factor]
            row, rates = 0, [0.]*3
            if slot == 2:
                packed = np.diag([factor, factor, factor, 1.])
                packed[:3, 3] = -np.asarray(origin)*factor
                bones = []
                for _, shape, root, transform in skins:
                    inverse = np.linalg.inv(packed @ np.array(transform.as_list()).T)
                    bones.extend(bone for _, bone in skin_bones(shape.skin_instance, root, inverse))
                rig = np.frombuffer(raw, dtype=[('vertex','6f4'), ('bones','4i2'), ('weights','4u1'), ('rates','4u1')])
                ids = np.unique(rig['bones'][rig['weights'] > 0])
                if len(ids) != len(bones) or ids[-1] - ids[0] + 1 != len(bones):
                    raise ValueError(f'{tag}: incompatible OBJ2 skeleton')
                row = len(poses) - 3*int(ids[0])
                kfm = wildlife.files[path]
                events = animations(catalogue.assets.read(kfm))
                clips = []
                for event in (1, 2, 3):
                    seq = wildlife.sequence(kfm, events.get(event) or events.get(2) or events[1])
                    # Preserve the authored paths around the improvement.
                    # Only the input is centred. Output stays in plot space.
                    data, _ = palette(seq, bones, np.diag([native, native, native, 1.]))
                    clips.append(data)
                    rates[event-1] = max(1, round(4096/(seq.stop_time-seq.start_time)))/4096
                poses.extend(np.stack(clips, axis=1).reshape(-1, 64, 3, 4))
            metadata.append(struct.pack('<96s3I8f', tag.encode('ascii'), slot, first, count, *bind, row, *rates))
    data = np.asarray(poses, dtype='<f2')
    if not 0 < len(data) <= 4096 or not np.isfinite(data).all():
        raise ValueError('Invalid wildlife palette')
    with output.open('wb') as out:
        out.write(struct.pack('<4sII', b'WLD1', len(metadata), len(data)))
        out.writelines(metadata)
        out.write(data.tobytes())
    print('Wildlife:', len(metadata), 'resources,', len(data), 'pose rows')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bts', type=Path, required=True)
    parser.add_argument('--mod', type=Path)
    parser.add_argument('--objects', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    compile_wildlife(args.bts, args.mod or args.bts/'Mods/Caveman2Cosmos/Assets', args.objects, args.output)
