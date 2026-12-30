"""Build the three era flags from the installed NIF skins and KFM idle clips."""
import io
import re
import struct
from pathlib import PurePosixPath
import numpy as np
from PIL import Image

from MapModels import Assets, N, key
from MapObjects import dds
from Wildlife import animations, FRAMES, palette


def read(assets, name):
    data = N.Data()
    data.read(io.BytesIO(assets.read(name)))
    return data.roots[0]


def motion(root, shape, clip):
    # Bake the weighted skin at build time. One column per mesh vertex,
    # two adjacent samples per frame on the GPU. Keep the authored pivot.
    pos = np.array([v.as_list()+[1] for v in shape.data.vertices])
    skin = shape.skin_instance
    if not skin:
        bind = pos @ np.array(shape.get_transform(root).as_list())
        return np.tile(bind[:, :3], (FRAMES, 1, 1))
    bones, groups = [], []
    for bone, group in zip(skin.bones, skin.data.bone_list):
        if group.vertex_weights:
            bones.append((root.find_chain(bone)[1:], np.array(group.get_transform().as_list()).T))
            groups.append(group)
    matrices, _ = palette(clip, bones, np.eye(4))
    output = np.zeros((FRAMES, len(pos), 3))
    for mat, group in zip(matrices, groups):
        for w in group.vertex_weights:
            output[:, w.index] += w.weight*(mat @ pos[w.index])
    return output


def resize(image, size):
    # Civ4FlagDecal uses alpha as the secondary-colour weight, not opacity.
    # Premultiplied resizing would turn full-colour white flags black.
    return Image.merge('RGBA', tuple(c.resize(size, Image.Resampling.LANCZOS) for c in image.split()))


def compile_flags(bts, mod, output):
    assets = Assets(bts, mod)
    art = mod/'XML/Art'
    misc = (art/'CIV4ArtDefines_Misc.xml').read_text(errors='replace')
    # Reserve the first row of the atlas for pole, base and trim textures.
    names = {k for k in assets.packed if 'flagdecal' in k and k.endswith('.dds')}
    for base in assets.roots:
        names.update(key(p.relative_to(base).as_posix()) for p in (base/'Art/Interface/TeamColor').glob('*.dds'))
    for path in [art/'CIV4ArtDefines_Civilization.xml', *(mod/'Modules').rglob('*ArtDefines_Civilization*.xml')]:
        names.update(key(p) for p in re.findall(r'<Path>([^<]+\.dds)</Path>', path.read_text(errors='replace'), re.I))
    atlas = Image.new('RGBA', (2048, 2048))

    def paste(name, cell):
        raw = assets.read(name)
        if not raw:
            return False
        image = resize(Image.open(io.BytesIO(raw)).convert('RGBA'), (124, 124))
        atlas.paste(image, (128*(cell%16)+2, 128*(cell//16)+2))
        return True

    decals = []
    for name in sorted(names):
        if len(name) < 160 and paste(name, 16+len(decals)):
            decals.append(name)
    if not 0 < len(decals) <= 240:
        raise ValueError('Invalid flag atlas size')
    poses = np.zeros((FRAMES, 512, 4), dtype='<f2')
    vb, ib, ranges = [], [], []
    for era, tag in enumerate(('ANCIENT', 'MEDIEVAL', 'MODERN')):
        entry = misc.split('<Type>ART_UNITGROUP_FLAG_'+tag+'</Type>', 1)[1]
        nif, kfm = (key(entry.split('<'+k+'>', 1)[1].split('<', 1)[0]) for k in ('NIF', 'KFM'))
        scale = float(entry.split('<fScale>', 1)[1].split('<', 1)[0])
        folder = PurePosixPath(nif).parent
        root = read(assets, nif)
        idle = animations(assets.read(kfm))[0][0]
        clip = read(assets, str(PurePosixPath(kfm).parent/idle))
        first, index = len(vb), len(ib)
        for shape in root.tree():
            if not isinstance(shape, N.NiTriBasedGeom):
                continue
            tex = next((p.base_texture.source.file_name.decode('latin1') for p in shape.properties
                        if isinstance(p, N.NiTexturingProperty) and p.has_base_texture), None)
            if not tex:
                continue
            kind = 1 if 'base' in tex.lower() else 2 if 'trim' in tex.lower() else 0
            cell = 3*era+kind
            if not paste(str(folder/tex), cell):
                raise ValueError(tex)
            points = motion(root, shape, clip)*scale
            if not np.isfinite(points).all() or abs(points).max() > 500:
                raise ValueError('Invalid flag animation')
            start = len(vb)
            poses[:, start:start+points.shape[1], :3] = points
            for uv in shape.data.uv_sets[0]:
                vb.append(((len(vb)+.5)/512, uv.u, uv.v, cell))
            for tri in shape.data.get_triangles():
                ib.extend(start+i for i in tri)
        top = poses[:, first:len(vb), 2].max()
        # The stack medallions share the same instance and draw as the pole.
        for dot in range(7):
            start = len(vb)
            for x, y in ((0, 0), (1, 0), (1, 1), (0, 1)):
                poses[:, len(vb), :3] = (dot*13-26+x*11, -3, top-6+(1-y)*11)
                vb.append(((len(vb)+.5)/512, x, y, -1-dot))
            ib.extend(start+i for i in (0, 1, 2, 2, 3, 0))
        ranges.append((index, (len(ib)-index)//3, 1/(clip.stop_time-clip.start_time)))
        print('MapFlags', tag, len(vb)-first, 'vertices', ranges[-1][1], 'triangles')
    with output.open('wb') as f:
        f.write(struct.pack('<4sIII', b'FLG1', len(decals), len(vb), len(ib)))
        for record in ranges:
            f.write(struct.pack('<IIf', *record))
        for name in decals:
            f.write(struct.pack('160s', name.encode('latin1')))
        f.write(poses.tobytes())
        f.write(np.asarray(vb, dtype='<f4').tobytes())
        f.write(np.asarray(ib, dtype='<u2').tobytes())
        f.write(struct.pack('<4I', *atlas.size, 4, 0x35545844))
        for level in range(4):
            if level:
                atlas = resize(atlas, (atlas.width//2, atlas.height//2))
            f.write(dds(atlas, 1)[16:])
