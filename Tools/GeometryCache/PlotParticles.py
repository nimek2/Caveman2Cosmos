"""Bake plot emitter descriptions, birth times and colour ramps for particleVS."""
import io
import math
import struct
import xml.etree.ElementTree as ET

from pyffi.formats.nif import NifFormat as N
from Wildlife import animations


def schedule(system, emitter, clip):
    # Some resource NIFs (oil) only have a placeholder controller. The
    # actual rate and emission window live on two tracks in the KF.
    c = next((c for c in system.get_controllers() if isinstance(c, N.NiPSysEmitterCtlr)), None)
    if not c:
        return
    rate, active = c.interpolator, c.visibility_interpolator
    start, end, hz = c.start_time, c.stop_time, c.frequency or 1.
    if not rate and clip:
        start, end, hz = clip.start_time, clip.stop_time, 1.
        for b in clip.controlled_blocks:
            if b.get_controller_type() == b'NiPSysEmitterCtlr' and b.get_node_name() == system.name:
                if isinstance(b.interpolator, N.NiFloatInterpolator):
                    rate = b.interpolator
                elif isinstance(b.interpolator, N.NiBoolInterpolator):
                    active = b.interpolator
    if not rate:
        return
    # Plot emitters have a constant rate, sometimes stored as a single key.
    speed = rate.data.data.keys[0].value if rate.data and rate.data.data.keys else rate.float_value
    if not 0 < speed < 1e6:
        return
    cap = min(2000, max(1, system.data.num_vertices))
    lifetime = max(.05, emitter.life_span + .5*emitter.life_span_variation)
    period = (end-start)/hz
    switches = [((k.time-start)/hz, bool(k.value)) for k in active.data.data.keys] if active and active.data else []
    if not any(0 < t < period-1e-5 for t, _ in switches):
        # Continuous emission. Recycle a slot only after the longest life
        # or when the NIF's particle budget has been reached.
        if switches and not switches[0][1]:
            return
        count = min(cap, math.ceil(lifetime*speed))
        return count/speed, [i/count for i in range(count)]
    births = []
    for (t, on), (stop, _) in zip(switches, switches[1:]+[(period, False)]):
        if not on or t >= period:
            continue
        # OpenCiv4 emits a one-second burst on an active key. A short
        # spray therefore survives even when both keys lie in one frame.
        n = min(cap-len(births), int(speed+1e-4) if t > 0 else 0)
        births.extend([t/period]*n)
        n = min(cap-len(births), int((stop-t)*speed+1e-4))
        births.extend((t+i/speed)/period for i in range(n))
    if births:
        return period, births


def color_ramp(emitter, modifier):
    def rgba(c):
        return c.r, c.g, c.b, c.a
    keys = [(k.time, rgba(k.value)) for k in modifier.data.data.keys] if modifier and modifier.data else []
    if not keys:
        keys = [(0., rgba(emitter.initial_color))]
    j = 0
    for i in range(128):
        t = i/127
        while j+1 < len(keys) and keys[j+1][0] <= t:
            j += 1
        a, c = keys[j]
        if j+1 == len(keys) or t <= a:
            yield c
        else:
            b, d = keys[j+1]
            yield tuple(x+(y-x)*(t-a)/(b-a) for x,y in zip(c,d))


class PlotParticles:
    def __init__(self, mod, key):
        self.sources = {}
        self.cache = {}
        self.rows = {}
        xml = mod/'XML/Misc/CIV4AttachableInfos.xml'
        for a in ET.parse(xml).iterfind('.//{*}AttachableInfo'):
            self.sources[a.findtext('{*}Type').encode()] = (
                key(a.findtext('{*}Path')), float(a.findtext('{*}fScale') or 1))

    def systems(self, nif, name, atlas):
        for obj in nif.get_global_iterator():
            if isinstance(obj, N.NiParticleSystem):
                chain = next(filter(None, (r.find_chain(obj) for r in nif.roots if isinstance(r,N.NiAVObject))), None)
                if not chain:
                    continue
                clip = None
                if name in atlas.wildlife.files and any(isinstance(c,N.NiPSysEmitterCtlr) and not c.interpolator
                                                      for c in obj.get_controllers()):
                    kfm = atlas.wildlife.files[name]
                    raw = atlas.assets.read(kfm)
                    if raw:
                        event = animations(raw).get(1)
                        if event:
                            clip = atlas.wildlife.sequence(kfm, event)
                yield obj, chain[0], None, 1., name, chain, clip
            elif isinstance(obj,N.NiStringExtraData):
                for line in obj.string_data.splitlines():
                    fields = line.strip().split(b':')
                    if len(fields)!=3 or fields[0]!=b'ATTACH' or fields[2] not in self.sources:
                        continue
                    marker = next((n for n in nif.get_global_iterator() if isinstance(n,N.NiNode)
                                   and n.name.lower()==fields[1].lower()), None)
                    if not marker:
                        continue
                    chain = next(filter(None, (r.find_chain(marker) for r in nif.roots if isinstance(r,N.NiAVObject))), None)
                    if not chain:
                        continue
                    path, scale = self.sources[fields[2]]
                    if path not in self.cache:
                        raw = atlas.assets.read(path)
                        if not raw:
                            continue
                        data = N.Data()
                        data.read(io.BytesIO(raw))
                        self.cache[path] = data
                    mount = marker.get_transform(chain[0])
                    for root in self.cache[path].roots:
                        for p in root.get_global_iterator():
                            if isinstance(p,N.NiParticleSystem):
                                yield p, root, mount, scale, path, chain, None

    def append(self, nif, name, atlas, variants, visibility, origin, factor, vertices, indices):
        for ps, root, mount, scale, path, chain, clip in self.systems(nif,name,atlas):
            # A hidden helper can be an attachment point. An explicit
            # visibility key on it or a hidden parent still disables emission.
            shown = [b for b, state in zip(variants, visibility) if all(
                state.get(n.name.lower(), (mount is not None and n is chain[-1]) or not n.flags & 1)
                for n in chain if isinstance(n,N.NiAVObject))]
            if not shown:
                continue
            mods = {type(m): m for m in ps.modifiers if m.active}
            e = next((mods[t] for t in (N.NiPSysBoxEmitter,N.NiPSysCylinderEmitter,N.NiPSysSphereEmitter)
                      if t in mods), None)
            timing = schedule(ps,e,clip) if e else None
            if not timing:
                continue
            props = {type(p):p for n in root.find_chain(ps) if isinstance(n,N.NiAVObject) for p in n.properties}
            tex = atlas.lookup(path,ps,props)
            if not tex:
                print('Missing particle texture:', path, ps.name)
                continue
            alpha = props.get(N.NiAlphaProperty)
            flags = int(alpha.flags) if alpha else 0x10ed
            # PLT7 depth bit 2 selects the particle shaders. Keep depth
            # testing, suppress depth writes and retain the NIF blend.
            state = (5, flags, alpha.threshold if flags & 0x200 else 0, 5)
            # The dormant volcano rotates two groups of smoke textures in
            # opposite directions. Their shared clock is independent of age.
            turns = 0
            texture = props.get(N.NiTexturingProperty)
            if atlas.wonders and texture:
                for c in texture.get_controllers():
                    if isinstance(c, N.NiTextureTransformController) and c.operation == 2 and c.texture_slot == 0:
                        keys = c.interpolator.data.data.keys
                        rate = (keys[-1].value-keys[0].value)*c.frequency / (keys[-1].time-keys[0].time)
                        turns = round(4096*rate/(2*math.pi))
            row = descriptor(ps, root, mount, scale, origin, factor, mods, e, tex[0], turns)
            if row not in self.rows:
                self.rows[row] = len(atlas.wildlife.rows)
                atlas.wildlife.rows.append(row)
            index = self.rows[row]
            period, births = timing
            first = len(indices)
            # Integer cycles over the shader clock avoid a discontinuity
            # in the age of a long-lived plume when the clock wraps.
            cycles = max(1, round(4096/period))
            for slot, birth in enumerate(births):
                base = len(vertices)
                for u,v in ((0,0),(1,0),(1,1),(0,1)):
                    vertices.append((index+.5,cycles,birth,slot,u,v))
                indices.extend(base+i for i in (0,1,2,0,2,3))
            for batches in shown:
                if batches and batches[-1][2]==state and batches[-1][0]+3*batches[-1][1]==first:
                    batches[-1][1] += 2*len(births)
                else:
                    batches.append([first,2*len(births),state])
        # Bone indices address pairs of consecutive rows.
        if len(atlas.wildlife.rows)%2:
            atlas.wildlife.rows.append(bytes(192*8))


def descriptor(ps, root, mount, scale, origin, factor, mods, e, tile, turns):
    # PyFFI uses row vectors. Factor the host's normalization into the
    # emitter frame once. A detached effect also has its own root and XML scale.
    if mount is not None:
        size = N.Matrix44()
        size.set_identity()
        size.m_11 = size.m_22 = size.m_33 = scale
        mount = root.get_transform() * size * mount

    def frame(node):
        m = node.get_transform(root) if node is not root else N.Matrix44()
        if node is root:
            m.set_identity()
        if mount is not None:
            m = m * mount
        rows = m.as_list()
        axes = [[v*factor for v in r[:3]] for r in rows[:3]]
        center = [(x-y)*factor for x,y in zip(rows[3],origin)]
        return axes, center

    axes, center = frame(e.emitter_object or ps)
    unit = math.hypot(*axes[0]) if getattr(ps, 'world_space', False) else math.hypot(*frame(ps)[0][0])
    if isinstance(e,N.NiPSysBoxEmitter):
        size = e.width,e.height,e.depth,0
    elif isinstance(e,N.NiPSysCylinderEmitter):
        size = e.radius,e.height,0,1
    else:
        size = e.radius,0,0,2
    g = mods.get(N.NiPSysGravityModifier)
    gravity = (0.,0.,0.,0.)
    if g:
        basis, point = frame(g.gravity_object or ps)
        if g.force_type == 1:
            gravity = (*point, g.strength*math.hypot(*basis[0]))
        else:
            axis = g.gravity_axis.as_list()
            gravity = (*(g.strength*sum(a*b for a,b in zip(axis,col)) for col in zip(*basis)),0.)
    r = mods.get(N.NiPSysRotationModifier)
    spin = (r.initial_rotation_speed,r.initial_rotation_speed_variation,
            r.initial_rotation_angle,r.initial_rotation_angle_variation) if r else (0.,)*4
    fade = mods.get(N.NiPSysGrowFadeModifier)
    rows = [(*center,tile), (*axes[0],e.speed), (*axes[1],e.speed_variation),
            (*axes[2],float(bool(r and r.random_rot_speed_sign))), size,
            (e.declination,e.declination_variation,e.planar_angle,e.planar_angle_variation),
            (e.life_span,e.life_span_variation,e.initial_radius*unit,e.radius_variation*unit),
            (fade.grow_time if fade else 0.,fade.fade_time if fade else 0.,turns,0.), spin, gravity]
    rows.extend(color_ramp(e,mods.get(N.NiPSysColorModifier)))
    return b''.join(struct.pack('<4e',*v) for v in rows).ljust(192*8,b'\0')
