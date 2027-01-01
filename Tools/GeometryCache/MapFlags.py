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


def medallions(assets):
    """Read the same coin model and movement clips as BtS updateUnitInfo."""
    import xml.etree.ElementTree as ET
    from MapModels import field
    misc = ET.fromstring(assets.read('XML/Art/CIV4ArtDefines_Misc.xml'))
    info = misc.find(".//{*}MiscArtInfo[{*}Type='ART_UNITGROUP_COIN']")
    path = key(field(info, 'NIF'))
    kfm = key(field(info, 'KFM'))
    root = read(assets, path)
    scale = float(field(info, 'fScale'))
    clips = animations(assets.read(kfm))

    # The visibility and V offset are constant for each KFM state. The
    # movement tracks use the same four offsets on all seven medallions.
    def track(event):
        clip = read(assets, str(PurePosixPath(kfm).parent/clips[event][0]))
        for link in clip.controlled_blocks:
            if isinstance(link.interpolator, N.NiFloatInterpolator):
                name = link.string_palette.palette.palette[link.variable_1_offset:].split(b'\0')[0]
                if name.endswith(b'TT_TRANSLATE_V'):
                    values = {round(k.value, 6) for k in link.interpolator.data.data.keys}
                    if len(values) == 1:
                        return values.pop()
        raise ValueError('Missing coin UV track %d' % event)

    # State 0 = waiting/other team, 1 = full, 2 = partial, 3 = exhausted.
    rows = {tuple(track(10*i+s) for s in (3, 1, 4, 2)) for i in range(1, 8)}
    if len(rows) != 1:
        raise ValueError('Inconsistent medallion UV tracks')
    parts = {}
    for shape in root.tree():
        if not isinstance(shape, N.NiTriBasedGeom) or shape.flags & 1:
            continue
        node = root.find_chain(shape)[-2].name
        index = 8 if node == b'UpgradeMedallion' else int(node.split(b'_')[-1])
        source = next(p.base_texture.source.file_name for p in shape.properties
                      if isinstance(p, N.NiTexturingProperty) and p.has_base_texture)
        parts[index] = shape, str(PurePosixPath(path).parent/source.decode('latin1'))

    def texture(i):
        return Image.open(io.BytesIO(assets.read(parts[i][1]))).convert('RGBA')

    coins, badge = texture(1), texture(8)
    w, h = coins.width + badge.width, max(coins.height, badge.height)
    atlas = Image.new('RGBA', (w, h))
    atlas.paste(coins, (0, 0))
    atlas.paste(badge, (coins.width, 0))
    poses = np.zeros((512, 4), dtype='<f2')
    vb, ib = [], []
    for index in range(1, 9):
        shape = parts[index][0]
        transform = shape.get_transform(root)
        image, x = (badge, coins.width) if index == 8 else (coins, 0)
        start = len(vb)
        for vertex, uv in zip(shape.data.vertices, shape.data.uv_sets[0]):
            poses[len(vb), :3] = np.array((vertex * transform).as_list()) * scale
            vb.append(((len(vb)+.5)/512, (x + uv.u*image.width)/w, uv.v*image.height/h, -index))
        for tri in shape.data.get_triangles():
            ib.extend(start+i for i in tri)
    billboard = next(n for n in root.find_chain(parts[1][0]) if isinstance(n, N.NiBillboardNode))
    x, y = billboard.get_transform(root).as_list()[3][:2]
    thresholds = [next(p.threshold for p in parts[i][0].properties if isinstance(p, N.NiAlphaProperty))
                  for i in (1, 8)]
    header = struct.pack('<4sII8f', b'MED1', len(vb), len(ib), *(v*coins.height/h for v in rows.pop()),
                         x*scale, y*scale, *(t/255 for t in thresholds))
    # Preserve the original alpha and avoid a second block compression.
    return (header + poses.tobytes() + np.asarray(vb, dtype='<f4').tobytes() +
            np.asarray(ib, dtype='<u2').tobytes() + struct.pack('<4I', w, h, 1, 21) + atlas.tobytes('raw', 'BGRA'))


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
        ranges.append((index, (len(ib)-index)//3, 1/(clip.stop_time-clip.start_time)))
        print('MapFlags', tag, len(vb)-first, 'vertices', ranges[-1][1], 'triangles')
    with output.open('wb') as f:
        f.write(struct.pack('<4sIII', b'FLG2', len(decals), len(vb), len(ib)))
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
