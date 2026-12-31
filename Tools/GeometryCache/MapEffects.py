"""Compile XML world effects from the installed game. No unit catalogue dependency."""
import io
import math
import numpy as np
from Wildlife import FRAMES, local, sample_keys
import struct
import xml.etree.ElementTree as ET
from MapModels import Assets, N, field, key
from MapCities import Catalog, building, dds
from NaturalWonders import legacy_mesh
from PlotParticles import descriptor


def emission(ps, emitter):
    ctl = next((c for c in ps.get_controllers() if isinstance(c, N.NiPSysEmitterCtlr)), None)
    if not ctl:
        return []
    speed = ctl.interpolator
    enabled = ctl.visibility_interpolator
    # BtS chimney smoke predates the separate rate/visibility interpolators.
    legacy = getattr(ctl, 'data', None)
    if not speed and not legacy:
        return []
    freq = max(.001, abs(ctl.frequency))
    stop = ctl.stop_time
    if not 0 < stop <= 180:
        return []
    if not speed:
        rates = [(k.time, k.value) for k in legacy.float_keys.keys]
        gates = [(k.time, k.value) for k in legacy.visibility_keys]
        if not rates:
            return []
    else:
        rates = [(k.time, k.value) for k in speed.data.data.keys] if speed.data else []
        gates = [(k.time, k.value) for k in enabled.data.data.keys] if enabled and enabled.data else []
    # Follow the rate and visibility keys. Store birth times, never particles.
    times = sorted({ctl.start_time, stop} | {t for t,_ in rates+gates if ctl.start_time<t<stop})
    alive = []
    budget = max(1,min(2048,ps.data.num_vertices))
    births = []
    for a,b in zip(times,times[1:]):
        if gates and not next((v for t,v in reversed(gates) if t<=a),gates[0][1]):
            continue
        rate = next((v for t,v in reversed(rates) if t<=a),rates[0][1] if rates else speed.float_value)
        if not 0<rate<1e6:
            continue
        t = a
        while t<b and len(births)<4096:
            alive = [death for death in alive if death>t/freq]
            if len(alive)==budget:
                t=max(t+1/rate,min(alive)*freq)
                continue
            births.append(t/freq)
            alive.append(t/freq+max(.05,emitter.life_span))
            t+=1/rate
    return births


def particle_source(ps, legacy):
    if isinstance(ps, N.NiParticleSystem):
        mods = {type(m): m for m in ps.modifiers if m.active}
        emitter = next((mods[t] for t in (N.NiPSysBoxEmitter, N.NiPSysSphereEmitter,
                                          N.NiPSysCylinderEmitter) if t in mods), None)
        return mods, emitter, emission(ps, emitter) if emitter else []

    # Some Gamebryo NIFs (including the plasma armour impact) still store
    # a constant-rate spray on NiParticles instead of a NiPSysEmitter.
    c = next((c for c in ps.get_controllers() if isinstance(c, N.NiParticleSystemController)), None)
    if not c or not c.emitter or not (c.lifetime > 0 and c.frequency > 0):
        return {}, None, []
    # With the explicit rate bit clear, replenish the pool over one lifetime.
    auto = legacy and not (c.emit_flags & 1)
    rate = ps.data.num_vertices/c.lifetime if auto else c.emit_rate
    if not 0 < rate < 1e6:
        return {}, None, []
    # Convert the linked NetImmerse modifiers to the same GPU parameters
    # as a NiParticleSystem. Never silently drop an unsupported modifier.
    mods = {}
    extra = c.particle_extra
    while extra:
        if isinstance(extra, N.NiParticleRotation) and N.NiPSysRotationModifier not in mods:
            spin = N.NiPSysRotationModifier()
            spin.initial_rotation_speed = extra.rotation_speed
            spin.random_rot_speed_sign = extra.random_initial_axis
            mods[N.NiPSysRotationModifier] = spin
        elif isinstance(extra, N.NiParticleGrowFade) and N.NiPSysGrowFadeModifier not in mods:
            fade = N.NiPSysGrowFadeModifier()
            fade.grow_time, fade.fade_time = extra.grow, extra.fade
            # Some 4.2 sprays export a fade modifier but keep their full
            # size throughout the burst. The material drives their opacity.
            if legacy and not extra.grow and ps.data.sizes and all(s == 1 for s in ps.data.sizes):
                fade.fade_time = 0
            mods[N.NiPSysGrowFadeModifier] = fade
        else:
            return {}, None, []
        extra = extra.next_modifier
    start = max(c.start_time, c.emit_start_time)
    stop = min(c.stop_time, c.emit_stop_time)
    if not 0 < stop-start <= 180:
        return {}, None, []
    count = min(4096, math.ceil((stop-start)*rate-1e-6))
    if not auto:
        count = min(ps.data.num_vertices, count)
    births = [(start+i/rate)/c.frequency for i in range(count)]
    emitter = N.NiPSysBoxEmitter()
    emitter.emitter_object = c.emitter
    # NetImmerse Start Random gives the full extent of the emission box.
    extent = 1 if legacy else 2
    emitter.width, emitter.height, emitter.depth = (extent*abs(v) for v in c.start_random.as_list())
    emitter.speed, emitter.speed_variation = c.speed, c.speed_random
    emitter.declination, emitter.declination_variation = c.vertical_direction, c.vertical_angle
    emitter.planar_angle, emitter.planar_angle_variation = c.horizontal_direction, c.horizontal_angle
    emitter.initial_radius = c.size
    emitter.life_span, emitter.life_span_variation = c.lifetime, c.lifetime_random
    color = c.unknown_color
    emitter.initial_color.r, emitter.initial_color.g = color.r, color.g
    emitter.initial_color.b, emitter.initial_color.a = color.b, color.a
    return mods, emitter, births


def particle_track(row, root, ps, emitter, period):
    # World-space particles retain their birth transform. Local particles
    # follow the animated parent for their entire lifetime.
    node = emitter.emitter_object or ps
    path = root.find_chain(node, N.NiAVObject)[1:]
    time = np.linspace(0, period, FRAMES)
    pose = np.eye(4)
    animated = False
    for obj in path:
        ctl = next((c for c in obj.get_controllers() if isinstance(c, N.NiTransformController)
                    and c.interpolator and isinstance(c.interpolator, N.NiTransformInterpolator)
                    and c.stop_time > c.start_time), None)
        if ctl:
            clock = np.clip(time*ctl.frequency+ctl.phase, ctl.start_time, ctl.stop_time)
            pose = pose @ local(obj, ctl.interpolator, clock)
            animated = True
        else:
            pose = pose @ np.array(obj.get_transform().as_list()).T
    row = bytearray(row.ljust(2048, b'\0'))
    if not isinstance(ps, N.NiParticleSystem):
        # The last 20 texels are free after the 32 emitter transforms.
        alpha = next((c for p in ps.properties for c in p.get_controllers()
                      if isinstance(c, N.NiAlphaController) and c.data and c.data.data.keys), None)
        if alpha:
            clock = np.linspace(0, period, 20)*alpha.frequency+alpha.phase
            struct.pack_into('<e', row, 139*8+4, 1)
            for i, a in enumerate(sample_keys(alpha.data.data, clock, quadratic=True)):
                struct.pack_into('<e', row, (236+i)*8, a)
    if not animated:
        return bytes(row)
    bind = np.array(node.get_transform(root).as_list()).T
    if abs(np.linalg.det(bind)) < 1e-10:
        return bytes(row)
    samples = np.rint(np.linspace(0, FRAMES-1, 32)).astype(int)
    matrix = pose[samples] @ np.linalg.inv(bind)
    matrix[:, :3, 3] *= .001
    if not np.isfinite(matrix).all() or abs(matrix).max() > 65504:
        return bytes(row)
    struct.pack_into('<2e', row, 139*8, 1, int(getattr(ps, 'world_space', False)))
    row[140*8:236*8] = matrix[:, :3].astype('<f2').tobytes()
    return bytes(row)


def emission_color(shape, legacy):
    # The light on self-lit meshes such as the interception beam comes
    # entirely from the material. Bake only constant colours into the atlas.
    m = next((p for p in shape.properties if isinstance(p, N.NiMaterialProperty)), None)
    if not m or any(isinstance(c, N.NiMaterialColorController) for c in m.get_controllers()):
        return None
    d, e = m.diffuse_color, m.emissive_color
    if legacy and (d.r or d.g or d.b):
        return tuple(min(1., max(0., v)) for v in (d.r+e.r, d.g+e.g, d.b+e.b))
    if d.r or d.g or d.b or e.r == e.g == e.b:
        return None
    return tuple(min(1., max(0., c)) for c in (e.r, e.g, e.b))


def scene_light(root):
    # Hardware lights are scoped to the NIF carrying them. An effect may
    # consist solely of a light rig, with no particle or triangle children.
    lights = [p for p in getattr(root, 'effects', ()) if isinstance(p, N.NiLight) and p.switch_state]
    points = [p for p in lights if type(p) is N.NiPointLight]
    if len(points) != 1 or any(p.num_affected_nodes for p in lights):
        return 0, None, 0.
    point = points[0]
    ctl = next((c for c in point.get_controllers() if isinstance(c, N.NiLightColorController)
                and c.target_color == 0 and c.interpolator and c.interpolator.data), None)
    if not ctl or not ctl.interpolator.data.data.keys or ctl.frequency <= 0 or not 0 < ctl.stop_time <= 180:
        return 0, None, 0.
    duration = ctl.stop_time/ctl.frequency
    position = (point.get_transform(root)*root.get_transform()).as_list()[3][:3]
    position = np.array(position)-root.translation.as_list()
    ambient = [sum(p.dimmer*getattr(p.ambient_color, k) for p in lights
                   if isinstance(p, N.NiAmbientLight)) for k in 'rgb']
    # Store the falloff and sampled RGB in the same pose texture as the
    # effect meshes. The map shader uses the diffuse channel.
    track = np.zeros((256, 4))
    track[0] = (*position, 1/duration)
    track[1] = (point.constant_attenuation, point.linear_attenuation, point.quadratic_attenuation, point.dimmer)
    track[2, :3] = ambient
    clock = np.clip(np.linspace(0, ctl.stop_time, 253)+ctl.phase, ctl.start_time, ctl.stop_time)
    track[3:, :3] = sample_keys(ctl.interpolator.data.data, clock, quadratic=True)
    if not np.isfinite(track).all() or abs(track).max() > 65504:
        raise ValueError('Invalid effect light')
    return track.astype('<f2').tobytes(), position, duration


def mesh(art, path):
    raw=art.assets.read(path)
    if not raw:
        return
    nif=N.Data()
    nif.read(io.BytesIO(legacy_mesh(raw)))
    legacy = nif.version in (0x04020100, 0x04020200)
    start=len(art.models)
    light, point, duration = scene_light(nif.roots[0]) if len(nif.roots) == 1 else (0, None, 0.)
    for root in nif.roots:
        if not isinstance(root,N.NiAVObject):
            continue
        for shape in root.tree(block_type=N.NiAVObject, follow_all=False, unique=True):
            if not isinstance(shape,(N.NiTriBasedGeom,N.NiParticles)):
                continue
            alpha=next((a for a in shape.properties if isinstance(a,N.NiAlphaProperty)),None)
            flags=(int(alpha.flags) | (alpha.threshold << 16)) if alpha else 0x10ed
            if isinstance(shape,N.NiParticles):
                mods,e,births=particle_source(shape, legacy)
                tile=art.texture(path,shape)
                if not births or tile is None:
                    continue
                row=descriptor(shape,root,None,1.,(0,0,0),.001,mods,e,tile,0)
                period=max(births[-1]+e.life_span+.5*e.life_span_variation,.05)
                rid=art.track(particle_track(row,root,shape,e,period))
                duration=max(duration,period)
                pts=[(rid+.5,period,birth,i,u,v) for i,birth in enumerate(births)
                     for u,v in ((0,0),(1,0),(1,1),(0,1))]
                idx=[4*i+k for i in range(len(births)) for k in (0,1,2,0,2,3)]
                art.model(pts,idx,0)
                mode=1
            else:
                if not building(art, path, root, None, only=shape, tint=emission_color(shape, legacy),
                                legacy=legacy, point=point):
                    continue
                chain=root.find_chain(shape)
                if legacy:
                    # Opaque fragments inherit depth writes from the root.
                    # Additive rays override them on their own parent nodes.
                    depth = next((p for node in reversed(chain) for p in node.properties
                                  if isinstance(p, N.NiZBufferProperty)), None)
                    if depth and int(depth.flags) & 2:
                        flags |= 0x02000000
                mode=2 if any(isinstance(n,N.NiBillboardNode) for n in chain) else 0
                for n in [*chain,*shape.properties]:
                    for ctl in n.get_controllers() if hasattr(n,'get_controllers') else ():
                        if 0 < ctl.stop_time < 180:
                            duration=max(duration,ctl.stop_time/(ctl.frequency or 1))
            art.parts.append((*art.models[-1],flags,mode))
    if len(art.models)>start or light:
        # Preserve authored order within a blend group. Additive lights must
        # land on the composited smoke, including later sibling emitters.
        def glow(part):
            flags = part[4]
            return (flags & 1) and ((flags >> 5) & 15) == 0
        # NetImmerse NO_SORTER layers must keep their original order.
        # Drawing a transparent depth-writing ring first masks the pulse.
        if not (legacy and all(p[4] & 0x1000 for p in art.parts[start:])):
            art.parts[start:] = sorted(art.parts[start:], key=glow)
        return start,len(art.models)-start,max(.2,duration or 1.),light


def compile_effects(bts,mod,output):
    art=Catalog(Assets(bts,mod))
    art.parts=[]
    compiled={}
    records={}
    for name in [mod/'XML/Misc/CIV4EffectInfos.xml',*sorted((mod/'Modules').rglob('*CIV4EffectInfos.xml'))]:
        for row in ET.parse(name).iterfind('.//{*}EffectInfo'):
            tag=field(row,'Type')
            path=key(field(row,'Path') or '')
            if not path.endswith('.nif') or field(row,'bIsProjectile')=='1':
                continue
            if path not in compiled:
                checkpoint=len(art.models)
                try:
                    compiled[path]=mesh(art,path)
                except (ValueError, TypeError, AttributeError, IndexError, KeyError, ZeroDivisionError, OverflowError, OSError, struct.error) as error:
                    print('Native effect:',path,error)
                    del art.models[checkpoint:]
                    del art.parts[checkpoint:]
                    compiled[path]=None
            if compiled[path] and len(tag)<96:
                start, count, duration, light = compiled[path]
                records[tag] = (start, count, duration, float(field(row,'fScale') or 1),
                                float(field(row,'fUpdateRate') or 1), light)
    # Particle seeds depend on their row indices. Append lights only
    # after all of the existing mesh and particle tracks are in place.
    for tag, item in records.items():
        if item[-1]:
            records[tag] = (*item[:-1], art.track(item[-1])+1)
    with output.open('wb') as f:
        f.write(struct.pack('<4s5I',b'FX02',len(records),len(art.parts),len(art.tracks),len(art.vertices),len(art.indices)))
        for tag,item in records.items():
            f.write(struct.pack('<96s2I3fI',tag.encode('ascii'),*item))
        for part in art.parts:
            f.write(struct.pack('<6I',*part))
        f.writelines(art.tracks)
        f.write(art.vertices)
        f.write(art.indices)
        f.write(dds(art.atlas,5))
    print(len(records),'effects,',len(art.parts),'layers,',len(art.tracks),'tracks')
