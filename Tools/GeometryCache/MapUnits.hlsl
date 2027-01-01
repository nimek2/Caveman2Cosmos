#ifdef SURFACE_VERTEX
#include "MapHeight.hlsl"
float4 sceneTime : register(c10);
float4 flight : register(c11);
float4 mode : register(c12);
sampler2D routes : register(s2);

float2 rotateBy(float2 v,float angle) {
    float sn,cs;
    sincos(angle,sn,cs);
    return float2(v.x*cs-v.y*sn,v.y*cs+v.x*sn);
}


// The hull, its shadow and its first outgoing waypoint share the same
// heading. A surviving ship finishes its volley before turning for home.
float battleTurn(float tick,float home,float exchange,float approach,float hold,float start) {
    float angle=exchange*saturate((tick-start)*2);
    if (approach>0 && hold==0) angle=lerp(angle,3.14159265,smoothstep(home,home+1.5,tick));
    return angle;
}

float pathAngle(float heading,float segment,float progress,float4 motion,float4 transition) {
    if (transition.w<=0) return heading;
    float prev=segment==0 ? transition.z : tex2Dlod(routes,float4((segment-.5)/128,motion.z,0,0)).w;
    float diff=frac((heading-prev)/6.2831853+.5)*6.2831853-3.14159265;
    float limit=transition.w*(progress-segment);
    return prev+clamp(diff,-limit,limit);
}

// One row per bone and clip, 64 frames of three affine rows. Use point
// fetches, including at the seam between the final and initial samples.
sampler2D poses : register(s1);
float3 posed(float4 v, float frame, float row)
{
    float2 p = float2((frame*3+.5)/192,row);
    float4 a = tex2Dlod(poses,float4(p,0,0));
    float4 b = tex2Dlod(poses,float4(p+float2(1./192,0),0,0));
    float4 c = tex2Dlod(poses,float4(p+float2(2./192,0),0,0));
    return float3(dot(a,v),dot(b,v),dot(c,v));
}

float3 poseAtFrame(float3 xyz, float4 bones, float4 weights, float worked, float f)
{
    if (weights.x > 0) {
        float next = floor(f)==63 ? 0 : floor(f)+1;
        float3 sum = 0;
        [loop] for (int i=0;i<4;++i) {
            if (weights.x==0) break;
            float row = (2*bones.x+worked+.5)*sceneTime.y;
            float4 vertex = float4(xyz,1);
            sum += weights.x*lerp(posed(vertex,floor(f),row),posed(vertex,next,row),frac(f));
            weights = weights.yzwx;
            bones = bones.yzwx;
        }
        return sum;
    }
    return xyz;
}

// The HUD has a perspective camera of its own. Sample the same idle
// track as an unfortified map figure without terrain or formation offsets.
float4 portraitTint : register(c13);
float4 portraitOrigin : register(c14);
void unitPortraitVS(float4 v : POSITION, float2 uv : TEXCOORD1, float4 bones : TEXCOORD2,
                    float4 weights : TEXCOORD3, float4 rates : TEXCOORD4,
                    out float4 pos : POSITION, out float4 tex : TEXCOORD0,
                    out float4 color : TEXCOORD1, out float3 material : TEXCOORD2,
                    out float3 surfacePos : TEXCOORD3)
{
    float frame=frac(sceneTime.x*rates.x)*64;
    surfacePos=(poseAtFrame(v.xyz,bones,weights,0,frame)+portraitOrigin.xyz)*sceneTime.w;
    pos=mul(clipMatrix,float4(surfacePos,1));
    float tile=floor(abs(v.w)*.5)/sceneTime.z;
    tex=float4(uv,frac(tile),floor(tile)/sceneTime.z);
    color=portraitTint;
    material=float3(1/sceneTime.z,v.w<0,1);
}

void unitVS(float4 v : POSITION, float2 uv : TEXCOORD1, float4 anchor : TEXCOORD0,
            float4 bones : TEXCOORD2, float4 weights : TEXCOORD3, float4 rates : TEXCOORD4,
            float4 local : TEXCOORD5, float4 tint : TEXCOORD6, float4 action : TEXCOORD7, float4 style : TEXCOORD8,
            float4 motion : TEXCOORD9, float4 battle : TEXCOORD10, float4 roundTime : TEXCOORD11,
            float4 transition : TEXCOORD12, float4 event : TEXCOORD13, float4 timing : TEXCOORD14,
            out float4 pos : POSITION, out float4 tex : TEXCOORD0,
            out float4 color : TEXCOORD1, out float3 material : TEXCOORD2,
            out float3 surfacePos : TEXCOORD3)
{
    // Modes 0/1 are idle/fortified. Air uses 2/3 for idle/in flight.
    bool air = anchor.w >= 2;
    // Unit action rows are contiguous. The older idle pair is interleaved.
    float row = air ? min(1,anchor.w-2) : anchor.w;
    float rate = action.x>=0 ? -action.y : lerp(rates.x,rates.y,row);
    float frame = frac(sceneTime.x*(1./6.2831853)*rate+tint.w)*64;
    float restFrame=frac(sceneTime.x*(1./6.2831853)*rates.x+tint.w)*64;
    float mixPose=1,coverage=1;
    float elevation=0, pitch=0;
    bool track=action.x>=0;
    if (track) {
        row = action.x;
        if (action.y>=0) frame = action.y;
    }
    // Shots share the parent's clock and instance buffer. Their flight
    // segment fits in the instance, so no route texture or CPU update is
    // needed for each of the seven arrows from a siege tower.
    if (battle.x == -4) {
        float age=frac((mode.y-motion.x)/65.536)*65.536-roundTime.w;
        float u=saturate(age*motion.y);
        float after=age-1/motion.y;
        float2 delta=local.xy;
        if (age<0 || after>=timing.y) local.zw=0;
        anchor.xy+=delta*u;
        anchor.z=lerp(anchor.z,battle.w,u);
        local.xy=0;
        elevation=(1-u)*(roundTime.z+4*roundTime.y*u);
        pitch=atan2(roundTime.z+4*roundTime.y*(2*u-1),length(delta));
        row=after<0 ? action.x : battle.z;
        track=row>=0;
        row=max(0,row);
        frame=after<0 ? frac(u*roundTime.x)*64 : saturate(after/max(.001,timing.y))*63;
    } else if (motion.y>0) {
        // Waypoints are unwrapped once on submission. Only the shader
        // advances the clock, chooses the segment and rotates the formation.
        float elapsed=frac((mode.y-motion.x)/65.536)*65.536;
        float t=saturate(elapsed*motion.y);
        float n=abs(motion.w);
        float progress=(motion.w<0 ? smoothstep(0,1,t) : t)*n;
        float segment=min(floor(progress),n-1);
        float phase=t;
        float exchange=0;
        if (battle.x>0) {
            float tick=t*roundTime.x;
            float end=4+6*battle.x;
            float crossing=event.x>0 ? 2 : 4;
            float during=saturate((tick-event.x)/crossing);
            float back=event.y!=0 ? 3 : 6;
            float home=end+6-back;
            float travel=during*saturate(1-(tick-home)*(1-timing.w)/back);
            progress=roundTime.y*travel;
            local.x+=timing.z*travel;
            exchange=battleTurn(tick,home,event.y,roundTime.y,timing.w,event.x);
            float k=clamp(floor((tick-4)/6),0,battle.x-1);
            float4 wave=tex2Dlod(routes,float4((k+2.5)/128,motion.z,0,0));
            float begin=4+k*6;
            float advance=begin==event.x ? 2 : 0;
            phase=(tick-begin-advance)/(6-advance);
            // Dead figures keep their original position and KF clock even
            // after the round texture has advanced to the next wave.
            if (action.z>0 && tick>=action.z) {
                float age=tick-action.z;
                bool ending=age>=timing.y;
                row=ending ? action.y : battle.w;
                phase=ending ? (age-timing.y)/max(.001,action.w) : age/max(.001,timing.y);
                frame=63*saturate(phase);
                if (ending) coverage=action.w>0 ? 1-saturate(phase) : 0;
                if (coverage<=0) local.zw=0;
                transition.xy=0;
            } else if (roundTime.y>0 && ((during>0 && during<1) || (tick>=home && timing.w==0))) {
                // Advance on foot instead of sliding forward in the idle pose.
                phase=tick>=home ? (tick-home)/back : during;
                float runTicks=tick>=home ? tick-home : tick-event.x;
                frame=frac(runTicks*event.w+tint.w)*64;
            } else {
                bool activeWave=event.y!=0 ? battle.y>=wave.x-wave.z : fmod(battle.y+k*wave.z,max(wave.x,1))<wave.z;
                bool strike=battle.y==-2 || (activeWave && (wave.w==0 || roundTime.z!=0));
                row=strike ? battle.z : (wave.x>wave.y && phase>=roundTime.w ? event.z : -1);
                if (strike) phase*=max(1,(6-advance)/max(.001,timing.x));
                else phase=(phase-roundTime.w)/(1-roundTime.w);
                frame=63*saturate(phase);
                if (phase<0 || phase>=1 || battle.y==-1) row=-1;
            }
            track=row>=0;
            if (!track) {
                row=1;
                frame=frac(sceneTime.x*(1./6.2831853)*rates.y+tint.w)*64;
            }
        } else if (battle.x<0) {
            // One-shot KF time. The parachute track already contains the
            // altitude of the soldier. A missile follows a world-space arc.
            if (battle.x == -1) {
                float descent=(t-roundTime.w)*roundTime.x;
                frame=63*saturate(descent);
                if (descent>=1) { track=false; row=0; frame=restFrame; }
            } else {
                float u=saturate((t-roundTime.w)/max(.001,1-roundTime.w));
                if (t<roundTime.w) {
                    row=battle.z;
                    frame=63*t/roundTime.w;
                } else frame=63*u;
                progress=smoothstep(0,1,u);
                float arc=min(5.,1.2+.24*roundTime.y);
                float endHeight=battle.x < -2 ? 1 : 0;
                elevation=4*arc*u*(1-u)+endHeight*u;
                pitch=atan2(6*u*(1-u)*roundTime.y,4*arc*(1-2*u)+endHeight);
            }
        } else if (track) frame=frac(-action.y*t+tint.w)*64;
        if (track && any(transition.xy>0)) mixPose=saturate(min(phase/max(.0001,transition.x),(1-phase)/max(.0001,transition.y)));
        float4 a=tex2Dlod(routes,float4((segment+.5)/128,motion.z,0,0));
        float4 b=tex2Dlod(routes,float4((segment+1.5)/128,motion.z,0,0));
        anchor.xyz=lerp(a.xyz,b.xyz,progress-segment);
        a.w=pathAngle(a.w,segment,progress,motion,transition);
        local.xy=rotateBy(local.xy,a.w);
        local.zw=rotateBy(local.zw,a.w-exchange);
        if (anchor.w==4 && battle.z>=0) {
            // Centre the attack clip on the crossing of the target tile.
            float attack=(t-roundTime.w)*roundTime.x+.5;
            if (attack>=0 && attack<1) {
                track=true;
                row=battle.z;
                frame=attack*63;
            }
        }
    }
    // Both clips use the same skin. Blend only during the short transition
    // windows, and use just one palette lookup loop in steady state.
    float3 p=0;
    [loop] for (int passIndex=0;passIndex<(mixPose<1 ? 2 : 1);++passIndex) {
        float3 samplePos=poseAtFrame(v.xyz,passIndex==0 && track ? .5*bones : bones,weights,
            passIndex==0 ? row : 0,passIndex==0 ? frame : restFrame);
        p+=samplePos*(passIndex==0 ? mixPose : 1-mixPose);
    }
    float damage=anchor.w==4 ? 0 : floor(style.w*.5);
    float height = (style.w-2*damage)*flight.x;
    float2 feet = local.xy;
    if (style.x!=0) {
        float sn,cs;
        sincos(style.x,sn,cs);
        p.xz=float2(cs*p.x-sn*p.z,sn*p.x+cs*p.z);
    }
    if (battle.x < -1) p.yz=rotateBy(p.yz,pitch);
    p.z += style.z;
    p *= sceneTime.w;
    if (air) {

        feet = 0;
        if (anchor.w == 4) height=style.w;
        else if (anchor.w == 3) {
            float2 radial;
            sincos(flight.w*6.2831853 + local.x,radial.y,radial.x);
            local.xy = radial*flight.z;
            local.zw = -radial*local.z;
            height = flight.y;
        } else {
            local.xy *= sceneTime.w;
            height = flight.x + grid.z*.012*sin(sceneTime.x*13 + tint.w*6.2831853);
        }
    }
    float2 offset = float2(dot(p.xy,float2(local.z,-local.w)),dot(p.xy,local.wz));
    float2 r=clipMatrix[0].xy, u=clipMatrix[1].xy;
    float2 center=(clipMatrix[1].w*float2(r.y,-r.x)-clipMatrix[0].w*float2(u.y,-u.x))/(r.x*u.y-r.y*u.x);
    float2 tile=anchor.xy;
    tile+=floor((center/grid.z-tile)/grid.xy+1)*grid.xy*layout.zw;
    float2 xy=(tile-.5*grid.xy+local.xy+offset)*grid.z;
    float z=anchor.z;
    if (mode.x>0) z=max(grid.w,ground(tile+feet));
    z+=height+grid.z*(.005+elevation+p.z*length(local.zw));
    pos=mul(clipMatrix,float4(xy,z,1));
    float cell = floor(abs(v.w)*.5);
    float cells = sceneTime.z;
    float damaged=floor(rates.z/8);
    float textureId = damage>0 && damage<=rates.z-8*damaged ? damaged+damage-1 : cell;
    tex = float4(uv,frac(textureId/cells),floor(textureId/cells)/cells);
    // The local origin is constant over a triangle. Drop it before
    // interpolation to retain precision even on a very large map.
    surfacePos=float3(offset,p.z*length(local.zw));
    color = float4(tint.xyz,style.y);
    material = float3(1/cells,v.w<0,coverage);
}

// Reuse the resident instance stream. No CPU geometry is generated for
// moving shadows, flight or the wake of a naval unit.
// The selection and enemy NIFs share the unit pose texture layout.
float4 ringPose(float frame,float row,float column)
{
    return tex2Dlod(poses,float4((fmod(frame,64)*3+column+.5)/192,row,0,0));
}
void unitRingVS(float4 v : POSITION, float4 layer : TEXCOORD0, float3 anchor : TEXCOORD1,
                out float4 pos : POSITION, out float2 uv : TEXCOORD0, out float4 color : COLOR0)
{
    float frame=(layer.x<.66666 ? mode.y : mode.z)*64;
    float i=floor(frame);
    float4 mx=lerp(ringPose(i,layer.x,0),ringPose(i+1,layer.x,0),frac(frame));
    float4 my=lerp(ringPose(i,layer.x,1),ringPose(i+1,layer.x,1),frac(frame));
    float4 mz=lerp(ringPose(i,layer.x,2),ringPose(i+1,layer.x,2),frac(frame));
    float3 localPos=float3(v.xy,1);
    float2 tile=anchor.xy;
    float2 r=clipMatrix[0].xy,u=clipMatrix[1].xy;
    float2 center=(clipMatrix[1].w*float2(r.y,-r.x)-clipMatrix[0].w*float2(u.y,-u.x))/(r.x*u.y-r.y*u.x);
    tile+=floor((center/grid.z-tile)/grid.xy+1)*grid.xy*layout.zw;
    tile+=float2(dot(mx.xyw,localPos),dot(my.xyw,localPos))/grid.z;
    // Keep the original pivot height on hill edges and sample uphill
    // to keep the marker above the surface on the far side of the plot.
    float z=mode.x>0 ? max(anchor.z,max(grid.w,ground(tile))) : anchor.z;
    pos=mul(clipMatrix,float4((tile-.5*grid.xy)*grid.z,z+mz.w,1));
    color=float4(layer.yzw,mz.z);
    uv=v.zw;
}

float4 emitters[24] : register(c16);
float4 effectSun : register(c40);
float4 effectDirect : register(c41);
float4 effectAmbient : register(c42);
float4 bursts[48] : register(c43);

// One reproducible set of particle attributes per birth, independent of
// the game RNG. Advancing the camera does not change particle positions.
float4 variation(float seed) {
    float4 r=frac(seed*float4(.1031,.1030,.0973,.1099));
    r+=dot(r,r.wzxy+33.33);
    return frac((r.xxyz+r.yzzw)*r.zywx);
}

void unitFxVS(float3 vertex:POSITION,float4 layerData:TEXCOORD5,
              float4 anchor:TEXCOORD0,float4 shape:TEXCOORD1,
              float4 timing:TEXCOORD2,float4 tint:TEXCOORD3,float4 route:TEXCOORD4,
              out float4 pos:POSITION,out float2 uv:TEXCOORD0,out float4 color:COLOR0,
              out float3 contact:TEXCOORD1) {
    contact=0;
    float4 v=float4(vertex.xy,layerData.zw);
    // Instance order is the NIF layer order. Short layers share the same
    // indexed template, with surplus quads clipped before any texture fetch.
    float slots=shape.w==3 ? 8 : layerData.y;
    if (vertex.z>=slots) {
        pos=float4(0,0,-1,1);
        color=0;
        uv=0;
        return;
    }
    if (shape.w==3) v.y=(vertex.z+vertex.y)/8;
    if (shape.w==1) v.w=(vertex.z+1-v.w)/layerData.x;
    uv=(float2(fmod(v.z,4),floor(v.z/4))+(v.xy*127+.5)/128)*.25;
    color=tint;
    float elapsed=frac((mode.y-timing.x)/65.536)*65.536;
    float2 tile=anchor.xy;
    bool glow=shape.w==1;
    float3 right=normalize(clipMatrix[0].xyz);
    float3 up=normalize(clipMatrix[1].xyz);
    float3 offset=0;
    if (glow) {
        // Promotion can last longer than the 16-bit movement clock.
        float high=mode.w-shape.y;
        elapsed=mode.y-timing.x+(high<0 ? high+65536 : high)*65.536;
        float cycle=(elapsed-v.w)/timing.w;
        float seconds=frac(cycle)*timing.w;
        float seed=floor(cycle)*7.37+v.w*23.1+anchor.w+dot(tile,float2(3.7,2.1));
        float4 a=variation(seed),b=variation(seed+47.25);
        int layer=(int)anchor.w;
        float4 params=emitters[layer],delta=emitters[layer+1];
        float life=shape.z+delta.z*(a.w-.5);
        if (cycle<0 || seconds>=life) {
            pos=float4(0,0,-1,1);
            return;
        }
        float age=seconds/life;
        // The seven NiPSysColorModifier tracks share the same linear
        // alpha envelope: peak at 1/4, two thirds at 1/2, zero at death.
        color.a*=min(age*4,(1-age)/.75);
        float light=saturate(dot(cross(right,up),effectSun.xyz));
        color.rgb=saturate(emitters[layer+2].rgb+tint.rgb*(effectAmbient.rgb+light*effectDirect.rgb));
        float size=shape.x+delta.x*(2*b.x-1);
        if (params.z>0) size*=saturate(seconds/params.z);
        float spin=(params.w+delta.w*(2*b.y-1))*(b.z<.5 ? -1 : 1);
        float2 q=rotateBy(float2(v.x-.5,.5-v.y)*size,spin*seconds);
        offset=right*q.x+up*q.y;
        offset.xy+=rotateBy(float2(timing.z*sqrt(a.x),0),6.2831853*a.y);
        offset.z+=params.x+params.y*(a.z-.5)+(timing.y+delta.y*(b.w-.5))*seconds;
        elapsed-=seconds; // world-space particles stay where they were born
    }
    if (glow && route.y>0) {
        float t=saturate(elapsed*route.y);
        float p=(route.w<0 ? smoothstep(0,1,t) : t)*abs(route.w);
        float i=min(floor(p),abs(route.w)-1);
        float3 a=tex2Dlod(routes,float4((i+.5)/128,route.z,0,0)).xyz;
        float3 b=tex2Dlod(routes,float4((i+1.5)/128,route.z,0,0)).xyz;
        anchor.xyz=lerp(a,b,p-i);
        tile=anchor.xy;
    }
    float2 r=clipMatrix[0].xy,u=clipMatrix[1].xy;
    float2 center=(clipMatrix[1].w*float2(r.y,-r.x)-clipMatrix[0].w*float2(u.y,-u.x))/(r.x*u.y-r.y*u.x);
    tile+=floor((center/grid.z-tile)/grid.xy+1)*grid.xy*layout.zw;
    float2 corner=(v.xy-.5)*shape.xy;
    float z=anchor.z;
    if (shape.w==2) {
        timing.w+=vertex.z/layerData.x;
        float seconds=elapsed-timing.w;
        if (seconds<0 || seconds>=shape.z) {
            pos=float4(0,0,-1,1);
            return;
        }
        int layer=(int)v.w;
        float4 source=bursts[layer],axis=bursts[layer+1],ranges=bursts[layer+2];
        float age=seconds/shape.z;
        float4 noise=variation(timing.x*13+timing.w*29+v.w+dot(tile,float2(1.3,3.1)));
        float diameter=shape.x+2*ranges.w*(2*noise.x-1);
        if (source.w>0) diameter*=saturate(seconds/source.w);
        color.a*=min(axis.w>0 ? age/axis.w : 1,(1-age)/(1-axis.w));
        float3 drift=source.xyz+axis.xyz*((timing.y+ranges.z*(noise.y-.5))*seconds);
        offset=float3(rotateBy(drift.xy,anchor.w),drift.z);
        offset+=(right*(v.x-.5)+up*(.5-v.y))*diameter;
    } else if (!glow) {
        // Interpolate time of contact, not endpoint opacity. Pixels behind
        // the rear axle become visible on the very first moving frame.
        contact=float3(elapsed-(shape.w==3 ? v.y*timing.y : 0),timing.w,1/shape.z);
        tile+=rotateBy(float2(corner.x,-corner.y),anchor.w)/grid.z;
    }
    if (mode.x>0) z=max(grid.w,ground(tile));
    pos=mul(clipMatrix,float4(float3((tile-.5*grid.xy)*grid.z,z+(glow ? 0 : grid.z*.009))+offset,1));
}

void unitMarkVS(float4 v : POSITION, float4 anchor : TEXCOORD0, float4 local : TEXCOORD5,
                float4 stamp : TEXCOORD6,
                float4 action : TEXCOORD7, float4 motion : TEXCOORD9, float4 battle : TEXCOORD10, float4 roundTime : TEXCOORD11,
                float4 transition : TEXCOORD12, float4 event : TEXCOORD13, float4 timing : TEXCOORD14,
                out float4 pos : POSITION, out float3 uv : TEXCOORD0)
{
    uv=float3(v.zw,1);
    float2 offset=local.xy;
    float2 shape=float2(dot(v.xy,float2(local.z,-local.w)),dot(v.xy,local.wz))*stamp.x*sceneTime.w;
    if (anchor.w==3) {
        offset=rotateBy(float2(flight.z,0),flight.w*6.2831853+local.x);
        shape=rotateBy(shape,flight.w*6.2831853+local.x+3.14159265);
    }
    if (stamp.y>0 && (motion.y==0 || battle.x>0 || anchor.w>=2)) uv.z=0;
    if (motion.y>0) {
        float t=saturate(frac((mode.y-motion.x)/65.536)*65.536*motion.y);
        float n=abs(motion.w);
        float progress=(motion.w<0 ? smoothstep(0,1,t) : t)*n;
        if (battle.x>0) {
            float tick=t*roundTime.x;
            float end=4+6*battle.x;
            float back=event.y!=0 ? 3 : 6;
            float home=end+6-back;
            float travel=saturate((tick-event.x)/(event.x>0 ? 2 : 4))*saturate(1-(tick-home)*(1-timing.w)/back);
            progress=roundTime.y*travel;
            offset.x+=timing.z*travel;
            shape=rotateBy(shape,-battleTurn(tick,home,event.y,roundTime.y,timing.w,event.x));
            if (action.z>0 && tick>=action.z+timing.y)
                uv.z*=saturate(1-(tick-action.z-timing.y)/max(.001,action.w));
        }
        if (stamp.y>0) {
            float tail=min(progress,min(stamp.z,stamp.w*motion.y*n));
            progress-=tail*v.w;
            shape=float2((v.z-.5)*stamp.y*length(local.zw),0);
            uv.z*=1-v.w;
        }
        float i=min(floor(progress),n-1);
        float4 a=tex2Dlod(routes,float4((i+.5)/128,motion.z,0,0));
        float4 b=tex2Dlod(routes,float4((i+1.5)/128,motion.z,0,0));
        anchor.xyz=lerp(a.xyz,b.xyz,progress-i);
        offset=rotateBy(offset+shape,pathAngle(a.w,i,progress,motion,transition));
    } else offset+=shape;
    float2 tile=anchor.xy+offset;
    float2 r=clipMatrix[0].xy,u=clipMatrix[1].xy;
    float2 center=(clipMatrix[1].w*float2(r.y,-r.x)-clipMatrix[0].w*float2(u.y,-u.x))/(r.x*u.y-r.y*u.x);
    tile+=floor((center/grid.z-tile)/grid.xy+1)*grid.xy*layout.zw;
    float z=mode.x>0 ? max(grid.w,ground(tile)) : anchor.z;
    pos=mul(clipMatrix,float4((tile-.5*grid.xy)*grid.z,z+grid.z*.007,1));
}

#else
sampler2D atlas : register(s1);
float4 unitFxPS(float2 uv:TEXCOORD0,float4 color:COLOR0,float3 contact:TEXCOORD1) : COLOR0 {
    clip(contact.x);
    color.a*=saturate(1-max(0,contact.x-contact.y)*contact.z);
    return tex2D(atlas,uv)*color;
}
float4 unitRingPS(float2 uv : TEXCOORD0,float4 color : COLOR0) : COLOR0
{
    float4 c=tex2D(atlas,uv)*color;
    clip(c.a-8.0/255.0);
    return c;
}
float4 unitMarkPS(float3 uv : TEXCOORD0) : COLOR0
{
    float4 c=tex2D(atlas,uv.xy);
    return float4(c.rgb,c.a*uv.z);
}

float4 sun : register(c0);
float4 direct : register(c1);
float4 ambient : register(c2);
float4 unitPS(float4 tex : TEXCOORD0, float4 color : TEXCOORD1, float3 material : TEXCOORD2,
              float3 surfacePos : TEXCOORD3) : COLOR0
{
    float2 p = tex.zw + (.016+frac(tex.xy)*.968)*material.x;
    float4 c = tex2Dgrad(atlas,p,ddx(tex.xy)*material.x,ddy(tex.xy)*material.x);
    // These derivatives include skinning, the bank of the aircraft and
    // the final heading. Both old and new catalogues use the same layout.
    float3 normal=cross(ddy(surfacePos),ddx(surfacePos));
    float diffuse=saturate(dot(normal,sun.xyz)*rsqrt(max(1e-24,dot(normal,normal))));
    // Preserve the softer contrast of the living unit materials.
    float3 light=lerp(ambient.rgb+direct.rgb*diffuse,1,.55*color.a);
    // Team decals store the player-colour mask in alpha. Ordinary
    // textures (e.g. a moving propeller) store actual coverage instead.
    float opacity=max(c.a,material.y)*material.z;
    clip(opacity-1./255);
    return float4(lerp(c.rgb,color.rgb,material.y*(1-c.a))*light,opacity);
}


#endif
