"""Bake local plot skeletons into a shared DX9 pose texture. No runtime KF reader."""
import io
import struct
import xml.etree.ElementTree as ET

try:
    import numpy as np
except ModuleNotFoundError as exc:
    if exc.name != 'numpy':
        raise
    np = None  # Resource visibility only needs PyFFI.
from pyffi.formats.nif import NifFormat as N


FRAMES = 64
# Resource art only. Other NIFs can also be skinned, including improvements.
LAND_ANIMALS = set("""CAMEL COW DONKEY HORSE LLAMA PIG SHEEP BEAVERS BISON DEER ELEPHANTS
GUINEA_PIGS KANGAROO MAMMOTH PARROTS POULTRY RABBIT SEA_LION_AND_SEAL WALRUS""".split())
ANIMALS = LAND_ANIMALS | set("""CLAM CRAB FISH LOBSTER MUREX PEARLS SHRIMP WHALE""".split())


def animations(raw):
    """Civ4 KFM 1 and 2 event directories. Skip transition data between clips."""
    stream = io.BytesIO(raw)
    version = stream.readline().strip().split()[-1]
    if version not in (b'1.2.4b', b'2.0.0.0b'):
        raise ValueError('Unsupported KFM version')
    modern = version == b'2.0.0.0b'

    def word():
        return struct.unpack('<I', stream.read(4))[0]

    def string():
        return stream.read(word()).decode('latin1')

    if modern:
        stream.read(1)
    string()
    string()
    stream.read(16)
    events = {}
    for _ in range(word()):
        code = word() & 65535
        if not modern:
            string()
        events[code] = (string(), word())
        for _ in range(word()):
            word()
            if word() in (4, 5):
                continue
            stream.read(4)
            for _ in range(word()):
                string()
                string()
            stream.read(8*word())
    return events


def vector(v):
    if isinstance(v, N.Quaternion):
        return (v.w, v.x, v.y, v.z)
    return v.as_list() if isinstance(v, N.Vector3) else v


def keys(group, times, quat=False):
    # Approximate dense animation keys linearly, following the short arc
    # for quaternions. This is sampled offline, never on the game thread.
    t = np.array([k.time for k in group])
    p = np.array([vector(k.value) for k in group], dtype=float)
    if quat:
        flips = (p[1:]*p[:-1]).sum(axis=1) < 0
        p[1:] *= np.cumprod(np.where(flips, -1, 1))[:, None]
    if p.ndim == 1:
        return np.interp(times, t, p)
    return np.column_stack([np.interp(times, t, column) for column in p.T])


def spline(values, times, channel):
    # PyFFI expands the compressed control points. Sample an open uniform
    # cubic B-spline, with repeated knots at the ends as in Gamebryo.
    p = np.asarray(values)
    if len(p) < 4:
        return np.broadcast_to(p[0], (len(times),)+p.shape[1:])
    span = max(channel.stop_time-channel.start_time, 1e-6)
    last = len(p)-3
    u = np.clip((times-channel.start_time)/span, 0, 1)*last
    start = np.minimum(u.astype(int), last-1)
    work = [p[start+i] for i in range(4)]
    for degree in range(1, 4):
        for j in range(3, degree-1, -1):
            lo = np.maximum(0, start+j-3)
            hi = np.minimum(last, start+j+1-degree)
            f = (u-lo)/(hi-lo)
            if p.ndim > 1:
                f = f[:, None]
            work[j] = (1-f)*work[j-1]+f*work[j]
    return work[3]


def rotation(q):
    q = np.asarray(q)
    w,x,y,z = (q/np.linalg.norm(q, axis=1)[:, None]).T
    return np.stack((1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w),
                     2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w),
                     2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)), axis=1).reshape(-1,3,3)


def sample_keys(group, times, quadratic=False):
    if not quadratic or group.interpolation != 2 or len(group.keys) < 2:
        return keys(group.keys, times)
    # NetImmerse quadratic keys store tangents in segment units. PyFFI
    # names the outgoing tangent 'backward' and the incoming one 'forward'.
    t = np.array([k.time for k in group.keys])
    i = np.clip(np.searchsorted(t, times, side='right')-1, 0, len(t)-2)
    u = np.clip((times-t[i])/np.maximum(t[i+1]-t[i], 1e-9), 0, 1)
    p = np.array([vector(k.value) for k in group.keys])
    a = np.array([vector(k.backward) for k in group.keys])[i]
    b = np.array([vector(k.forward) for k in group.keys])[i+1]
    if p.ndim == 2:
        u = u[:, None]
    return p[i] + u*u*(3-2*u)*(p[i+1]-p[i]) + u*(1-u)*((1-u)*a-u*b)


def local(node, channel, times, quadratic=False):
    # Use column vectors here. PyFFI exposes the transposed NIF matrices.
    m = np.tile(np.array(node.get_transform().as_list()).T, (FRAMES,1,1))
    if channel is None:
        return m
    t,q,s = (vector(v) for v in (channel.translation, channel.rotation, channel.scale))
    r = np.array(node.rotation.as_list()).T
    if abs(s) > 1e8:
        s = node.scale
    if np.max(np.abs(t)) > 1e8:
        t = vector(node.translation)
    if np.max(np.abs(q)) < 1e8:
        r = rotation(np.tile(q,(FRAMES,1)))
    if isinstance(channel, N.NiBSplineCompTransformInterpolator):
        a,b,c = list(channel.get_translations()), list(channel.get_rotations()), list(channel.get_scales())
        if a:
            t = spline(a,times,channel)
        # A zero bias and multiplier decode every control point to the
        # zero quaternion. Keep the interpolator's static rotation instead.
        if b and (channel.rotation_multiplier or channel.rotation_bias):
            r = rotation(spline(b,times,channel))
        if c:
            s = spline(c,times,channel)
    elif channel.data:
        d = channel.data
        if d.translations.keys:
            t = sample_keys(d.translations, times, quadratic)
        if d.scales.keys:
            s = sample_keys(d.scales, times, quadratic)
        if d.rotation_type == 4:
            r = np.tile(np.eye(3),(FRAMES,1,1))
            for axis,g in enumerate(d.xyz_rotations):
                if not g.keys:
                    continue
                a = sample_keys(g, times, quadratic)*.5
                q = np.zeros((FRAMES,4))
                q[:,0],q[:,1+axis] = np.cos(a),np.sin(a)
                r = rotation(q) @ r
        elif d.quaternion_keys:
            r = rotation(keys(d.quaternion_keys,times,True))
    m[:,:3,:3] = r*np.asarray(s).reshape(-1,1,1)
    m[:,:3,3] = t
    return m


def skin_bones(skin, root, inverse):
    for bone, group in zip(skin.bones,skin.data.bone_list):
        if not group.vertex_weights:
            continue
        chain = root.find_chain(bone)
        if not chain or any(not isinstance(n,N.NiAVObject) for n in chain):
            raise ValueError('Missing skeleton path')
        yield group, (chain[1:], np.array(group.get_transform().as_list()).T @ inverse)


def palette(clip, bones, basis):
    duration = clip.stop_time-clip.start_time
    if duration <= 0:
        raise ValueError('Empty animation')
    times = clip.start_time + np.arange(FRAMES)*duration/FRAMES
    channels = {b.get_node_name().lower(): b.interpolator for b in clip.controlled_blocks
                if isinstance(b.interpolator, (N.NiTransformInterpolator, N.NiBSplineCompTransformInterpolator))}
    world = {}
    matrices = []
    for chain, inverse in bones:
        m = basis
        targets = set()
        for node in chain:
            # A skin may put a bind offset under a bone of the same name.
            # The KF targets the bone once. Keep the child's local transform.
            name = node.name.lower()
            if node not in world:
                channel = None if name in targets else channels.get(name)
                world[node] = m @ local(node, channel, times)
            targets.add(name)
            m = world[node]
        matrices.append((m @ inverse)[:,:3,:])
    return np.array(matrices), max(1, min(255, round(64/duration)))


def fit_poses(data, vertices, records, origin, factor, first):
    # Some KF roots describe a path across the full native resource tile.
    # Fit the swept bounds once per clip. Never recenter individual frames
    # or bones, which would erase the authored movement or split a herd.
    rig = np.frombuffer(records, dtype=[('bones','4i2'), ('weights','4u1'), ('rates','4u1')])
    mask = rig['weights'][:,0] != 0
    if not mask.any():
        raise ValueError('No weighted vertices')
    xyz = (np.asarray(vertices)[mask,:3]-origin)*factor
    positions = np.column_stack((xyz,np.ones(len(xyz))))
    points = np.zeros((len(xyz),2,FRAMES,3))
    for ids, weights in zip(rig['bones'][mask].T,rig['weights'][mask].T):
        used = weights > 0
        transforms = data[ids[used]-first]
        points[used] += np.einsum('ncfij,nj->ncfi', transforms, positions[used]) * (weights[used,None,None,None]/255.)
    if np.ptp(points,axis=2).max() < .0001:
        raise ValueError('No matching motion')
    lo,hi = points.min(axis=(0,2)),points.max(axis=(0,2))
    center = (lo+hi)*.5
    center[:,2] = lo[:,2]
    data[:,:,:,:,3] -= center[:,None,:]
    span = (hi-lo).max(axis=0)
    data *= min(1., .77/max(.01,span[0],span[1]), .42/max(.01,span[2]))


class Wildlife:
    def __init__(self, assets, mod, key):
        self.assets = assets
        self.files = {}
        self.animals = set()
        self.rows = []
        self.splashes = {}
        self.rigs = {}
        if np is None:
            print('NumPy unavailable, baking static resource poses')
        for item in ET.parse(mod/'XML/Art/CIV4ArtDefines_Bonus.xml').getroot()[0]:
            name = item.findtext('{*}Type','')
            path = key(item.findtext('{*}NIF',''))
            kfm = key(item.findtext('{*}KFM',''))
            self.files[path] = kfm if kfm.endswith('.kfm') else path[:-4]+'.kfm'
            if np is not None and name.removeprefix('ART_DEF_BONUS_') in ANIMALS:
                self.animals.add(path)
            shader = key(item.findtext('{*}SHADERNIF') or '')
            if shader.endswith('.nif'):
                self.files[shader] = self.files[path]
                if path in self.animals:
                    self.animals.add(shader)

    def sequence(self, kfm, event):
        filename, index = event
        data = N.Data()
        data.read(io.BytesIO(self.assets.read(kfm.rsplit('/',1)[0]+'/'+filename)))
        return data.roots[index]

    @staticmethod
    def switches(clip):
        return {b.get_node_name().lower(): b.interpolator.bool_value for b in clip.controlled_blocks
                if isinstance(b.interpolator, N.NiBoolInterpolator) and b.get_controller_type() == b'NiVisController'}

    def visibility(self, name):
        # Civ4 bonus events 1/2/3: normal, improved idle, improved worked.
        # Only explicit node visibility overrides the NIF's hidden flags.
        states = [{}, {}, {}]
        kfm = self.files[name]
        raw = self.assets.read(kfm)
        if not raw:
            return states
        try:
            events = animations(raw)
            for code, state in enumerate(states, 1):
                if code not in events:
                    continue
                state.update(self.switches(self.sequence(kfm, events[code])))
        except (AttributeError, IndexError, OSError, ValueError, TypeError, struct.error) as error:
            print('Keeping bind visibility:', name, error)
        return states

    def load(self, kfm, improvement=False, event=None):
        raw = self.assets.read(kfm)
        if not raw:
            return None
        events = animations(raw)
        if event is not None:
            # Keep both pose slots in sync. Identical draw ranges collapse
            # into one entry when there is no separate worked variant.
            return [self.sequence(kfm,events[event])]*2 if event in events else None
        idle = events.get(2) or events.get(1)
        if not idle or (improvement and 3 not in events):
            return None
        return [self.sequence(kfm, event) for event in (idle, events.get(3, idle))]

    def splash(self, shape, clips):
        # One pair of brightness/opacity curves shares the frame and
        # phase of its skeleton. The colour keys on spray are greyscale.
        samples = np.ones((FRAMES,2,2))
        for state, clip in enumerate(clips):
            times = clip.start_time + np.arange(FRAMES)*(clip.stop_time-clip.start_time)/FRAMES
            for block in clip.controlled_blocks:
                if block.get_node_name() != shape.name:
                    continue
                channel = block.interpolator
                if isinstance(channel,N.NiFloatInterpolator) and block.get_controller_type()==b'NiAlphaController':
                    samples[:,state,1] = (keys(channel.data.data.keys,times)
                                          if channel.data and channel.data.data.keys else channel.float_value)
                if isinstance(channel,N.NiPoint3Interpolator) and block.get_controller_type()==b'NiMaterialColorController':
                    if channel.data and channel.data.data.keys:
                        samples[:,state,0] = keys(channel.data.data.keys,times)[:,0]
        row = samples.clip(0,1).astype('<f2').tobytes().ljust(FRAMES*3*8,b'\0')
        return self.splashes.setdefault(row,len(self.splashes)+1)

    def add(self, name, scale, vertices, shapes, origin, factor, clips=None, farm=False):
        # A failed clip leaves the unmodified PLT4 vertex layout available.
        improvement = clips is not None
        if np is None:
            return
        try:
            if not improvement:
                clips = self.load(self.files[name])
            if not clips:
                print('No local clip, keeping bind pose:', name)
                return
            basis = np.diag([factor,factor,factor,1.])
            basis[:3,3] = -np.array(origin)*factor
            bones = []
            weights = [[] for _ in vertices]
            curves = bytearray(len(vertices))
            channels = {b.get_node_name().lower() for clip in clips for b in clip.controlled_blocks
                        if isinstance(b.interpolator, (N.NiTransformInterpolator, N.NiBSplineCompTransformInterpolator))}
            for first, shape, root, transform in shapes:
                if not farm and int(vertices[first][3]//2048) in (2,3):  # splash or spray
                    size = len(shape.data.vertices)
                    curves[first:first+size] = bytes([self.splash(shape,clips)])*size
                skin = shape.skin_instance
                inverse = np.linalg.inv(basis @ np.array(transform.as_list()).T)
                if not skin:
                    # A rigid child (e.g. a saw blade or suspended rock)
                    # follows its animated parents with one unit weight.
                    chain = root.find_chain(shape)[1:]
                    if any(node.name.lower() in channels for node in chain):
                        index = len(self.rows)//2 + len(bones)
                        bones.append((chain, inverse))
                        for i in range(len(shape.data.vertices)):
                            weights[first+i].append((1.,index))
                    continue
                for group, bone in skin_bones(skin, root, inverse):
                    index = len(self.rows)//2 + len(bones)
                    bones.append(bone)
                    for w in group.vertex_weights:
                        if w.weight > 0:
                            weights[first+w.index].append((w.weight,index))
            if not bones or len(self.rows)+2*len(bones)>2048:
                return
            idle, worked = (palette(c,bones,basis) for c in clips)
            data = np.stack((idle[0],worked[0]),axis=1)
            if not np.isfinite(data).all() or np.abs(data).max()>32:
                raise ValueError('Invalid pose')
            if improvement and np.ptp(data, axis=(1,2)).max() < .0001:
                return
            # Packed SHORT4 indices, UBYTE4N weights, UBYTE4 loop rates.
            # Keep at most four influences and make their bytes sum to 255.
            if farm:
                # A 25 s well cycle rounds to 21.3 s on the 64 s plot clock.
                # Farm vertices need neither a resource flag nor a splash
                # index, so use two 16-bit cycle counts on the particle clock.
                rates = struct.pack('<2H', *(max(1, min(65535, round(4096/(c.stop_time-c.start_time))))
                                             for c in clips))
            records = bytearray()
            for influences, curve in zip(weights,curves):
                top = sorted(influences,reverse=True)[:4]
                total = sum(w for w,_ in top)
                amounts = [round(255*w/total) for w,_ in top]
                if amounts:
                    amounts[0] += 255-sum(amounts)
                ids = [idx for _,idx in top]
                records.extend(struct.pack('<4h4B',*(ids+[0]*(4-len(ids))), *(amounts+[0]*(4-len(amounts)))))
                records.extend(rates if farm else bytes((idle[1],worked[1],improvement,curve)))
            # Machines must keep their bind-space origin relative to their
            # foundations. Only free-moving animals need fitting per clip.
            if not improvement:
                fit_poses(data,vertices,records,origin,factor,len(self.rows)//2)
            block = data.astype('<f2').reshape(-1,FRAMES,3,4)
            self.rows.extend(row.tobytes() for row in block)
            self.rigs[name,scale] = records
            print('Skeleton',name,len(bones),'bones',sum(bool(w) for w in weights),'vertices')
        except (AttributeError, IndexError, OSError, ValueError, TypeError, struct.error, ZeroDivisionError) as error:
            print('Keeping bind pose:', name, error)
