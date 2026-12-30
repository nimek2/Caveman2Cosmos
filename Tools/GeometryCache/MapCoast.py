"""Compile the two animated coast layers from the local Civ4 installation."""
import io
import struct
from MapModels import Assets, N, texture


def compile_coast(bts, mod, output):
    assets = Assets(bts, mod)
    root = 'art/terrain/waves/'
    data = N.Data()
    data.read(io.BytesIO(assets.read(root+'coastwave1_01.nif')))
    channels = {c.texture_slot: c.interpolator.data.data.keys for c in data.get_global_iterator()
                if isinstance(c, N.NiTextureTransformController) and c.operation == 0}
    with output.open('wb') as f:
        f.write(b'CST1')
        for slot in (0, 6):
            a, b, c = channels[slot]
            if a.time != 0 or not 0 < b.time < c.time:
                raise ValueError('Unexpected coast animation')
            f.write(struct.pack('<8f', a.value, b.value, c.value, 0, b.time, c.time, 0, 0))
        for layer in ('base', 'crest'):
            f.write(texture(assets.read(root+'wave_'+layer+'.dds')))
