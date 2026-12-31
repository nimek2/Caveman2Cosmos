"""Compile XML world effects from the installed game. No unit catalogue dependency."""
import io
import numpy as np
from Wildlife import FRAMES, local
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
    if not animated:
        return row.ljust(2048, b'\0')
    bind = np.array(node.get_transform(root).as_list()).T
    if abs(np.linalg.det(bind)) < 1e-10:
        return row.ljust(2048, b'\0')
    samples = np.rint(np.linspace(0, FRAMES-1, 32)).astype(int)
    matrix = pose[samples] @ np.linalg.inv(bind)
    matrix[:, :3, 3] *= .001
    if not np.isfinite(matrix).all() or abs(matrix).max() > 65504:
        return row.ljust(2048, b'\0')
    info = struct.pack('<4e', 1, int(ps.world_space), 0, 0)
    return (row[:139*8]+info+matrix[:, :3].astype('<f2').tobytes()).ljust(2048, b'\0')


def mesh(art, path):
    raw=art.assets.read(path)
    if not raw:
        return
    nif=N.Data()
    nif.read(io.BytesIO(legacy_mesh(raw)))
    start=len(art.models)
    duration=0.
    for root in nif.roots:
        if not isinstance(root,N.NiAVObject):
            continue
        for shape in root.tree(block_type=N.NiAVObject, follow_all=False, unique=True):
            if not isinstance(shape,(N.NiTriBasedGeom,N.NiParticleSystem)):
                continue
            alpha=next((a for a in shape.properties if isinstance(a,N.NiAlphaProperty)),None)
            flags=(int(alpha.flags) | (alpha.threshold << 16)) if alpha else 0x10ed
            if isinstance(shape,N.NiParticleSystem):
                mods={type(m):m for m in shape.modifiers if m.active}
                e=next((mods[t] for t in (N.NiPSysBoxEmitter,N.NiPSysSphereEmitter,N.NiPSysCylinderEmitter) if t in mods),None)
                births=emission(shape,e) if e else []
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
                if not building(art,path,root,None,only=shape):
                    continue
                chain=root.find_chain(shape)
                mode=2 if any(isinstance(n,N.NiBillboardNode) for n in chain) else 0
                for n in [*chain,*shape.properties]:
                    for ctl in n.get_controllers() if hasattr(n,'get_controllers') else ():
                        if 0 < ctl.stop_time < 180:
                            duration=max(duration,ctl.stop_time/(ctl.frequency or 1))
            art.parts.append((*art.models[-1],flags,mode))
    if len(art.models)>start:
        # Preserve authored order within a blend group. Additive lights must
        # land on the composited smoke, including later sibling emitters.
        def glow(part):
            flags = part[4]
            return (flags & 1) and ((flags >> 5) & 15) == 0
        art.parts[start:] = sorted(art.parts[start:], key=glow)
        return start,len(art.models)-start,max(.2,duration or 1.)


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
                records[tag]=(*compiled[path],float(field(row,'fScale') or 1),float(field(row,'fUpdateRate') or 1))
    with output.open('wb') as f:
        f.write(struct.pack('<4s5I',b'FX01',len(records),len(art.parts),len(art.tracks),len(art.vertices),len(art.indices)))
        for tag,item in records.items():
            f.write(struct.pack('<96s2I3f',tag.encode('ascii'),*item))
        for part in art.parts:
            f.write(struct.pack('<6I',*part))
        f.writelines(art.tracks)
        f.write(art.vertices)
        f.write(art.indices)
        f.write(dds(art.atlas,5))
    print(len(records),'effects,',len(art.parts),'layers,',len(art.tracks),'tracks')
