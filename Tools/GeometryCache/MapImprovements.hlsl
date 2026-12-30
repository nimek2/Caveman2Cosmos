#ifdef SURFACE_VERTEX
#include "MapHeight.hlsl"
float4 poseTime : register(c10);
float4 pivots[32] : register(c11);
sampler2D poses : register(s1);
sampler2D leaves : register(s2);

struct Output {
    float4 pos : POSITION;
    float4 tex : TEXCOORD0;
    float2 fog : TEXCOORD1;
    float4 color : TEXCOORD2;
};

float4 project(float2 tile,float z) {
    float2 xy=(tile-.5*grid.xy)*grid.z-float2(worldX.w,worldY.w);
    return mul(clipMatrix,float4(xy,z-worldZ.w,1));
}
float2 rotateXY(float2 p,float angle) {
    float s,c;
    sincos(angle,s,c);
    return float2(c*p.x-s*p.y,s*p.x+c*p.y);
}
Output place(float4 v,float2 uv,float4 site,bool field,bool skinned) {
    Output o;
    float angle=site.z*.01745329252;
    float2 delta=rotateXY(v.xy,angle);
    float opacity=1,light=1;
    float tile,z;
    if (field) {
        tile=floor(v.w/8);
        float kind=floor(v.w*.5)-4*tile;
        light=v.w-8*tile-2*kind;
        if (kind==0 || kind==3) delta=clamp(delta,-.5,.5);
        if (kind==0) light*=.92;
        if (kind==1) opacity=.4;
        z=ground(site.xy+delta);
        if (kind==2) {
            float anchor=ground(site.xy);
            z=v.z>0 ? anchor : min(z,anchor);
        }
        z+=(v.z+.009+.002*kind)*grid.z;
    } else {
        float flags=site.w;
        float bank=floor(flags/512);
        float phase=floor(frac(flags/64)*8)*.78539816;
        bool worked=frac(flags/2)>=.5;
        float t=poseTime.y*.09817477;
        float wave=sin(t*19+phase);
        if (v.w<0) {
            float alpha=floor(-v.w/16384);
            opacity=alpha/31;
            v.w=-v.w-alpha*16384;
        }
        float effect=floor(v.w/2048);
        v.w-=effect*2048;
        bool rigid=skinned || bank>0 || effect>=6;
        if (effect==1) {
            uv+=float2(poseTime.y*7/64,.035*wave);
            opacity*=worked ? .92+.12*wave : 0;
        } else if (effect==2) { uv.y+=.04*wave; opacity*=.81+.42*wave; }
        else if (effect==3) { uv.y+=.055*wave; opacity*=.68+.55*wave; }
        else if (effect==4) { uv+=float2(.03*wave,.035*sin(t*11+phase)); light+=.19*wave; }
        else if (effect==5) { uv.y+=poseTime.y*9/64; opacity*=1.12+.24*wave; }
        else if (!skinned && worked) {
            if (effect==6) { v.yz=rotateXY(v.yz,.044*wave); v.z+=wave*.006; }
            else if (effect==7) v.xy+=.009*sin(t*60+phase);
            else if (effect>=8 && effect<24) {
                int j=2*((int)effect-8);
                float4 p=pivots[j],axis=pivots[j+1];
                float turn=t*axis.w+phase;
                float3 r=p.w==2 ? p.xyz : v.xyz-p.xyz;
                if (p.w>0) turn=.15*sin(turn);
                v.xyz+=cross(axis.xyz,r)*sin(turn)+(axis.xyz*dot(axis.xyz,r)-r)*(1-cos(turn));
            }
        }
        float2 foot=rotateXY(float2(bank==1 || bank==2 ? .5 : 0,0),angle);
        delta=foot+rotateXY(v.xy,angle);
        float2 anchor=rigid ? foot : delta*(1-.75*saturate(v.z*5));
        z=ground(site.xy+anchor)+(v.z+(bank>0 ? 0 : .012))*grid.z;
        tile=floor(v.w*.5);
        light*=v.w-2*tile;
    }
    o.pos=project(site.xy+delta,z);
    o.fog=site.xy/grid.xy;
    o.color=float4(light.xxx,opacity);
    o.tex=float4(uv,frac(tile/32)*32,floor(tile/32));
    if (!field && tile>=704) o.tex.w-=32;
    return o;
}

Output improvementVS(float4 v:POSITION,float2 uv:TEXCOORD0,float4 site:TEXCOORD1,float field:TEXCOORD2) {
    return place(v,uv,site,field>0,false);
}

float2 turnWonder(float2 xy,float row) {
    if (row>0) {
        float3 axis=tex2Dlod(poses,float4(.5/192,(row-.5)*poseTime.x,0,0)).xyz;
        xy=axis.xy+rotateXY(xy-axis.xy,frac(axis.z*poseTime.w)*6.2831853);
    }
    return xy;
}

// NIF child and parent rotations are applied about their original world
// pivots. The two UV rates count signed wraps per 4096-second cycle.
Output wonderVS(float4 v:POSITION,float2 uv:TEXCOORD0,float4 site:TEXCOORD1,float sea:TEXCOORD2,
                float4 motion:TEXCOORD3,float4 options:TEXCOORD5) {
    Output o;
    float2 delta=turnWonder(turnWonder(v.xy,motion.x),motion.y);
    float base=sea>=0 ? sea : ground(site.xy);
    o.pos=project(site.xy+delta,base+(v.z+.012)*grid.z);
    o.fog=site.xy/grid.xy;
    float opacity=1;
    if (v.w<0) {
        float alpha=floor(-v.w/16384);
        opacity=alpha/31;
        v.w=-v.w-alpha*16384;
    }
    float tile=floor(v.w*.5);
    float light=v.w-2*tile;
    o.color=float4(light.xxx,opacity);
    o.tex=float4(uv+frac(motion.zw*poseTime.w),frac(tile/32)*32,floor(tile/32)-32*options.x);
    return o;
}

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
            float row = (2*bones.x+worked+.5)*poseTime.x;
            float4 vertex = float4(xyz,1);
            sum += weights.x*lerp(posed(vertex,floor(f),row),posed(vertex,next,row),frac(f));
            weights = weights.yzwx;
            bones = bones.yzwx;
        }
        return sum;
    }
    return xyz;
}


Output machineVS(float4 v:POSITION,float2 uv:TEXCOORD0,float4 site:TEXCOORD1,float field:TEXCOORD2,
                 float4 bones:TEXCOORD3,float4 weights:TEXCOORD4,float4 rates:TEXCOORD5) {
    float worked=frac(site.w/2)>=.5;
    float variant=floor(frac(site.w/64)*8);
    float phase=variant*.125;
    bool reverse=floor(site.w/512)==2;
    float2 cycles=field ? rates.xz+256*rates.yw : rates.xy;
    if (reverse) cycles.y=-cycles.y;
    float f=frac((field ? poseTime.w : poseTime.y/64)*lerp(cycles.x,cycles.y,worked)+phase)*64;
    v.xyz=poseAtFrame(v.xyz,bones,weights,worked,f);
    if (!field && rates.w>0) {
        if (reverse) v.xy=float2(-.01093,-.00016)-v.xy;
        v.w-=sign(v.w)*2048*fmod(floor(abs(v.w)/2048),8);
    }
    Output o=place(v,uv,site,field>0,true);
    if (!field && rates.w>0) {
        float row=1-(rates.w-.5)*poseTime.x;
        float next=floor(f)==63 ? 0 : floor(f)+1;
        float4 a=tex2Dlod(poses,float4((floor(f)+.5)/192,row,0,0));
        float4 b=tex2Dlod(poses,float4((next+.5)/192,row,0,0));
        float4 curve=lerp(a,b,frac(f));
        float2 tint=lerp(curve.xy,curve.zw,worked);
        o.color*=tint.xxxy;
    }
    return o;
}

float4 lookupLeaf(float address) {
    return tex2Dlod(leaves,float4(frac(address/1024)+.5/1024,(floor(address/1024)+.5)*poseTime.z,0,0));
}
// Each instance references an immutable sequence of leaf descriptors.
// Reject unused slots, river banks and short triangle lists on the GPU.
Output cropVS(float index:POSITION,float4 site:TEXCOORD1,float banks:TEXCOORD2) {
    Output hidden=(Output)0;
    hidden.pos=float4(2,2,2,1);
    float slot=floor(index/material.x+.0001);
    float vertex=index-slot*material.x;
    [branch] if (slot>=site.w) return hidden;
    float4 leaf=lookupLeaf(site.z+slot);
    float edges=floor(leaf.w/8);
    float4 bits=float4(.5,.25,.125,.0625);
    [branch] if (any((frac(edges*bits)>=.5) && (frac(banks*bits)>=.5))) return hidden;
    float4 desc=lookupLeaf(leaf.z+floor(material.y*.5));
    float2 span=material.y==1 ? desc.zw : desc.xy;
    [branch] if (vertex>=span.y) return hidden;
    float4 v=lookupLeaf(span.x+2*vertex);
    float2 uv=lookupLeaf(span.x+2*vertex+1).xy;
    float2 delta=leaf.xy+rotateXY(v.xy,(leaf.w-8*edges)*.78539816);
    float tile=floor(v.w/8);
    float kind=floor(v.w*.5)-4*tile;
    float light=(v.w-8*tile-2*kind)*(kind==0 ? .92 : 1);
    if (kind!=1) delta=clamp(delta,-.5,.5);
    float2 xy=site.xy+delta;
    Output o;
    o.pos=project(xy,ground(xy)+(v.z+.009+.002*kind)*grid.z);
    o.tex=float4(uv,frac(tile/32)*32,floor(tile/32));
    o.fog=site.xy/grid.xy;
    o.color=float4(light.xxx,kind==1 ? .4 : 1);
    return o;
}

float4 emitterData(float row,float column)
{
    return tex2Dlod(poses,float4((column+.5)/192,row,0,0));
}

float4 noise4(float seed)
{
    float4 p = frac(seed*float4(.1031,.1030,.0973,.1099));
    p += dot(p,p.wzxy+33.33);
    return frac((p.xxyz+p.yzzw)*p.zywx);
}


Output emitterVS(float4 slot:POSITION,float2 uv:TEXCOORD0,float4 site:TEXCOORD1,float field:TEXCOORD2) {
    float row=slot.x*poseTime.x;
    float variant=floor(frac(site.w/64)*8);
    float phase=frac(slot.x*.618034+variant*.381966);
    float clock=poseTime.w*slot.y+phase-slot.z;
    float age=frac(clock)*(4096/slot.y);
    float seed=slot.w+phase*79+frac(floor(clock)/slot.y)*503;
    Output o=(Output)0;
    float4 random = noise4(seed)-.5;
    float4 life = emitterData(row,6);
    float duration = max(.05,life.x+random.x*life.y);
    [branch] if (age < 0 || age >= duration) {
        o.pos=float4(2,2,2,1);
        return o;
    }
    float4 origin = emitterData(row,0);
    float4 x = emitterData(row,1), y = emitterData(row,2), z = emitterData(row,3);
    float4 size = emitterData(row,4);
    float3 q = noise4(seed+17.31).xyz;
    float3 local = (q-.5)*size.xyz;
    [branch] if (size.w != 0) {
        float s,c;
        sincos(q.x*6.2831853,s,c);
        float h = q.y*2-1;
        if (size.w==1)
            local = float3(float2(c,s)*size.x*sqrt(q.z),h*.5*size.y);
        else
            local = float3(float2(c,s)*sqrt(saturate(1-h*h)),h)*size.x*pow(q.z,1./3);
    }
    float4 angles = emitterData(row,5);
    float4 jitter = noise4(seed+45.67)*2-1;
    float2 dir = angles.xz + jitter.xy*angles.yw;
    float sd,cd,sp,cp;
    sincos(dir.x,sd,cd);
    sincos(dir.y,sp,cp);
    float3 velocity = float3(sd*cp,sd*sp,cd)*(x.w+y.w*random.z);
    float3 at = origin.xyz + x.xyz*local.x + y.xyz*local.y + z.xyz*local.z;
    velocity = x.xyz*velocity.x + y.xyz*velocity.y + z.xyz*velocity.z;
    float4 gravity = emitterData(row,9);
    [branch] if (gravity.w == 0) {
        at += (velocity + .5*gravity.xyz*age)*age;
    } else {
        // Point gravity changes direction. Integrate in plot space from
        // birth, so pausing, culling or dropping a frame cannot change it.
        float dt = age/32;
        [loop] for (int i=0;i<32;++i) {
            float3 delta = gravity.xyz-at;
            float3 dv = delta*(gravity.w*dt*rsqrt(max(dot(delta,delta),1e-12)));
            at += (velocity+.5*dv)*dt;
            velocity += dv;
        }
    }
    float3 fade = emitterData(row,7).xyz;
    float2 growth = saturate(float2(age,duration-age)/max(fade.xy,.00001));
    float radius = max(0,life.z+random.y*life.w)*min(growth.x,growth.y);
    float4 spin = emitterData(row,8);
    float speed = spin.x+jitter.z*spin.y;
    if (z.w && random.w<0) speed = -speed;
    float s,c;
    float textureAngle=frac(fade.z*poseTime.w)*6.2831853;
    sincos(spin.z+jitter.w*spin.w+age*speed+textureAngle,s,c);
    float2 corner = (uv-.5)*float2(2,-2)*radius;
    float2 sprite = corner.x*float2(c,s)+corner.y*float2(-s,c);

    float2 rotated=rotateXY(at.xy,site.z*.01745329252);
    // The shared instance slot holds the sea level on water wonders.
    float height=(field>1 ? field : ground(site.xy))+(at.z+.013)*grid.z;
    o.pos=project(site.xy+rotated,height);
    // Offset in camera space using the two projection scales.
    o.pos.xy+=sprite*grid.z*float2(length(clipMatrix[0].xyz),length(clipMatrix[1].xyz));
    o.tex=float4(uv,frac(origin.w/32)*32,floor(origin.w/32));
    o.fog=site.xy/grid.xy;
    float f=age/duration*127;
    o.color=lerp(emitterData(row,10+floor(f)),emitterData(row,11+floor(f)),frac(f));
    return o;
}
#else
sampler2D fogMap : register(s0);
sampler2D atlas : register(s1);
float4 improvementPS(float4 tex:TEXCOORD0,float2 fog:TEXCOORD1,float4 color:TEXCOORD2):COLOR0 {
    float4 state=tex2D(fogMap,fog);
    clip(state.r-15.5/255);
    bool detail=tex.w<0;
    float2 span=detail ? (tex.w<-2 ? float2(4,4) : float2(8,2)) : float2(1,1);
    if (detail) tex.w+=32;
    float2 dx=ddx(tex.xy)*span,dy=ddy(tex.xy)*span;
    float footprint=max(dot(dx,dx),dot(dy,dy));
    float edge=footprint>1./1024 ? .5/16 : footprint>1./4096 ? .5/32 : .5/64;
    float2 uv=clamp(frac(tex.xy)*span,edge,span-edge);
    float4 base=tex2Dgrad(atlas,(tex.zw+uv)/32,dx/32,dy/32);
    color.rgb*=lerp(.49,1,step(.5,state.b));
    return base*color;
}
#endif
