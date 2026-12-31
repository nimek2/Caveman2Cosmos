"""Bake city NIF controllers and emitter schedules once for the AMR city shader."""
from types import SimpleNamespace
import numpy as np
from MapModels import N
from Wildlife import FRAMES, local, keys, sample_keys
from PlotParticles import descriptor, schedule


def controllers(node):
    return [c for c in node.get_controllers() if 0 < c.stop_time-c.start_time < 10000]


def motion(art, root, shape, base, once=False, legacy=False):
    # Transform tracks are local to the parent. Restore the city lot origin
    # after sampling the complete chain, including the root's basis.
    chain = [n for n in root.find_chain(shape) if isinstance(n, N.NiAVObject)]
    tracks = {n: controllers(n) for n in chain}
    props = [c for p in shape.properties for c in controllers(p)]
    skin = shape.skin_instance
    bones = []
    if skin and skin.data:
        for b in skin.bones:
            path = [n for n in root.find_chain(b) if isinstance(n, N.NiAVObject)] if b else []
            for n in path:
                if n not in tracks:
                    tracks[n] = controllers(n)
            bones.append(path)
    all_tracks = props + [c for part in tracks.values() for c in part]
    if not all_tracks:
        return None
    duration = max((c.stop_time-c.start_time)/max(.001, abs(c.frequency)) for c in all_tracks)
    if once:
        # Independent tracks of one burst have different start/stop times.
        # Include frame zero and the terminal sample, including its opacity.
        duration = max(c.stop_time/max(.001, abs(c.frequency)) for c in all_tracks)
        if not 0 < duration < 10000:
            return None
        clock = np.linspace(0, duration, FRAMES)
    else:
        clock = np.arange(FRAMES) * duration / FRAMES
    extra = np.zeros((FRAMES, 4))
    extra[:, 2] = 1
    extra[:, 3] = max(1, round(4096 / duration))

    def times(c):
        if once:
            time = c.frequency*clock + c.phase
            if int(c.flags) & 6 == 4:  # NiTimeController CYCLE_CLAMP
                return np.clip(time, c.start_time, c.stop_time)
            if int(c.flags) & 6 == 2:
                span = c.stop_time-c.start_time
                return c.stop_time - abs((time-c.start_time) % (2*span)-span)
            return c.start_time + (time-c.start_time) % (c.stop_time-c.start_time)
        return c.start_time + (c.frequency*clock + c.phase) % (c.stop_time-c.start_time)

    def curve(c):
        data = getattr(getattr(c, 'interpolator', None), 'data', None) or getattr(c, 'data', None)
        group = getattr(data, 'data', data)
        return sample_keys(group, times(c), legacy) if getattr(group, 'keys', None) else None

    for c in props:
        v = curve(c)
        # In 4.2 the target colour is in bits 4-5 of NiTimeController.
        # Only the first W sample is needed for the one-shot clock rate.
        if (legacy and isinstance(c, N.NiMaterialColorController) and c.data
                and int(c.flags) & 0x30 == 0x30 and v is not None and v.ndim == 2
                and np.allclose(v, v[:, :1])):
            d = c.target.diffuse_color
            # A negative emission key attenuates a lit material. A black
            # diffuse material is lit solely by the emission track.
            diffuse = 1. if d.r or d.g or d.b else 0.
            extra[1:, 3] = np.clip(diffuse + v[1:, 0], 0, 1)
        if v is None or v.ndim != 1:
            continue
        if isinstance(c, N.NiTextureTransformController) and c.operation in (0, 1):
            extra[:, c.operation] -= v
        elif isinstance(c, N.NiAlphaController):
            extra[:, 2] *= v
    for n in chain:
        for c in tracks[n]:
            if isinstance(c, N.NiVisController):
                v = curve(c)
                if v is not None:
                    extra[:, 2] *= v > .5

    origin = np.eye(4)
    origin[:3, 3] = -np.array(root.translation.as_list())

    def pose(path, bind=False):
        m = origin
        for n in path:
            ctl = next((c for c in tracks[n] if isinstance(c, N.NiKeyframeController)), None)
            if bind or not ctl:
                m = m @ np.array(n.get_transform().as_list()).T
            else:
                channel = getattr(ctl, 'interpolator', None)
                if channel is None:
                    channel = SimpleNamespace(translation=n.translation, rotation=n.rotation.get_scale_quat()[1],
                                              scale=n.scale, data=ctl.data)
                if isinstance(channel, N.NiPathInterpolator):
                    phase = keys(channel.float_data.data.keys, times(ctl))
                    matrix = local(n, None, times(ctl))
                    matrix[:, :3, 3] = keys(channel.pos_data.data.keys, phase)
                    m = m @ matrix
                else:
                    m = m @ local(n, channel, times(ctl), quadratic=legacy)
        return m

    def record(m):
        frames = np.empty((FRAMES, 4, 4))
        frames[:, :3] = m[..., :3, :]
        frames[:, 3] = extra
        if (np.allclose(frames[:, :3], np.eye(4)[:3], atol=.0001)
                and np.allclose(extra[:, :3], [0,0,1]) and np.all(extra[1:, 3] >= 1)):
            return 0
        if not np.isfinite(frames).all() or abs(frames).max() > 65504:
            raise ValueError('Out-of-range city pose')
        return art.track(frames.astype('<f2').tobytes())+1

    transform = np.array(base).T
    transform[:3, 3] += origin[:3, 3]
    animated = pose(chain)
    rigid = animated @ np.linalg.inv(transform)
    # Early NetImmerse shockwaves use absolute vertex targets. Fold the
    # displacement into the same world-space pose rows as rigid motion.
    morph = next((c for c in tracks[shape] if isinstance(c, N.NiGeomMorpherController)), None)
    if legacy and not bones and morph and morph.data and not morph.data.relative_targets:
        targets = morph.data.morphs
        if targets and all(m.keys for m in targets):
            weights = np.stack([sample_keys(m, times(morph), quadratic=True) for m in targets], axis=1)
            vertices = np.array([[p.as_list() for p in m.vectors] for m in targets])
            delta = np.einsum('ft,tvi->fvi', weights, vertices-vertices[0])
            basis = np.broadcast_to(animated, (FRAMES, 4, 4))[:, :3, :3]
            rows = []
            for offset in np.einsum('fij,fvj->vfi', basis, delta):
                m = np.broadcast_to(rigid, (FRAMES, 4, 4)).copy()
                m[:, :3, 3] += offset
                rows.append(record(m))
            return rows
    rows = [record(rigid)] * len(shape.data.vertices)
    if bones:
        # Merge identical vertex weights into a single shader palette row.
        weights = [[] for _ in rows]
        matrices = []
        for i, path in enumerate(bones):
            if not path:
                matrices.append(rigid)
                continue
            matrices.append(pose(path) @ np.linalg.inv(pose(path, True)))
            for w in skin.data.bone_list[i].vertex_weights:
                if w.weight > 0:
                    weights[w.index].append((i, w.weight))
        cache = {}
        for i, blend in enumerate(weights):
            if not blend:
                continue
            k = tuple(blend)
            if k not in cache:
                cache[k] = record(sum(matrices[j]*w for j,w in k) / sum(w for _,w in k))
            rows[i] = cache[k]
    return rows


def particles(art, path, root, points, indices):
    start = len(indices)
    for ps in root.get_global_iterator():
        if not isinstance(ps, N.NiParticleSystem) or ps.flags & 1:
            continue
        mods = {type(m): m for m in ps.modifiers if m.active}
        e = next((mods[t] for t in (N.NiPSysBoxEmitter,N.NiPSysCylinderEmitter,N.NiPSysSphereEmitter)
                  if t in mods), None)
        timing = schedule(ps, e, None) if e else None
        tile = art.texture(path, ps)
        if not timing or tile is None:
            continue
        period, births = timing
        row = descriptor(ps, root, None, 1., (0,0,0), .001, mods, e, tile, 0)
        index = art.track(row.ljust(256*8, b'\0'))
        for slot, birth in enumerate(births):
            base = len(points)
            for u,v in ((0,0),(1,0),(1,1),(0,1)):
                points.append((index+.5, max(1,round(4096/period)), birth, slot, u, v))
            indices.extend(base+i for i in (0,1,2,0,2,3))
    return (len(indices)-start)//3
