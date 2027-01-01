#ifdef SURFACE_VERTEX
#include "MapHeight.hlsl"
#include "MapPatch.hlsl"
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

// A support at or below -2 encodes a plot-system piece. Keep
// catalogue offsets local until the GPU places the model and its emitters.
void placePiece(inout float4 site,inout float support) {
    if (support<=-2) {
        float code=-support-2;
        site.xy+=site.zw/16384;
        site.zw=float2(45*fmod(code,8),floor(code/8));
        support=1;
    }
}

float4 project(float2 tile,float z) {
    float2 xy=(tile-.5*grid.xy)*grid.z-float2(worldX.w,worldY.w);
    return mul(clipMatrix,float4(xy,z-worldZ.w,1));
}
float2 rotateXY(float2 p,float angle) {
    float s,c;
    sincos(angle,s,c);
    return float2(c*p.x-s*p.y,s*p.x+c*p.y);
}
Output place(float4 v,float2 uv,float4 site,float support,bool skinned) {
    bool field=support==1;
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
    } else if (support<0) {
        // Static summit instances carry the local origin in site.zw and
        // support. Keep the entire structure rigid against the same peak.
        delta=v.xy+site.zw;
        z=ground(site.xy)+(v.z+support)*grid.z;
        tile=floor(v.w*.5);
        light=v.w-2*tile;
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
        // Water improvements are anchored to the surface, not the seabed.
        // Preserve the NIF's own draft, including submerged nets and keels.
        float base=support>1 ? support : ground(site.xy+anchor);
        z=base+(v.z+(bank>0 ? 0 : .012))*grid.z;
        tile=floor(v.w*.5);
        light*=v.w-2*tile;
    }
    o.pos=project(site.xy+delta,z);
    o.fog=site.xy/grid.xy;
    o.color=float4(light.xxx*siteLight(site.xy),opacity);
    o.tex=float4(uv,frac(tile/32)*32,floor(tile/32));
    if (!field && tile>=704) o.tex.w-=32;
    return o;
}

Output improvementVS(float4 v:POSITION,float2 uv:TEXCOORD0,float4 site:TEXCOORD1,float field:TEXCOORD2,float patchId:TEXCOORD6) {
    [branch] if (!patchVisible(patchId)) { Output skip=(Output)0; skip.pos=float4(0,0,-1,1); return skip; }
    placePiece(site,field);
    return place(v,uv,site,field,false);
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
                float4 motion:TEXCOORD3,float4 options:TEXCOORD5,float patchId:TEXCOORD6) {
    [branch] if (!patchVisible(patchId)) { Output skip=(Output)0; skip.pos=float4(0,0,-1,1); return skip; }
    Output o;
    float base=sea>=0 ? sea : ground(site.xy);
    float3 tint;
    // Negative rows are camera-facing FX. Keep the original mesh,
    // vertex opacity and scrolling UVs while the camera moves.
    [branch] if (motion.x<0) {
        float y=(-motion.x-.5)*poseTime.x;
        float4 anchor=tex2Dlod(poses,float4(.5/192,y,0,0));
        o.pos=project(site.xy+anchor.xy,base+(anchor.z+.012)*grid.z);
        o.pos.xy+=(v.xy-anchor.xy)*grid.z*float2(length(clipMatrix[0].xyz),length(clipMatrix[1].xyz));
        float frame=frac(poseTime.w*anchor.w)*128;
        tint=lerp(tex2Dlod(poses,float4((floor(frame)+1.5)/192,y,0,0)).rgb,
                  tex2Dlod(poses,float4((floor(frame)+2.5)/192,y,0,0)).rgb,frac(frame));
    } else {
        float2 delta=turnWonder(turnWonder(v.xy,motion.x),motion.y);
        o.pos=project(site.xy+delta,base+(v.z+.012)*grid.z);
        tint=siteLight(site.xy);
    }
    o.fog=site.xy/grid.xy;
    float opacity=1;
    if (v.w<0) {
        float alpha=floor(-v.w/16384);
        opacity=alpha/31;
        v.w=-v.w-alpha*16384;
    }
    float tile=floor(v.w*.5);
    float light=v.w-2*tile;
    o.color=float4(light*tint,opacity);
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
                 float4 bones:TEXCOORD3,float4 weights:TEXCOORD4,float4 rates:TEXCOORD5,float patchId:TEXCOORD6) {
    [branch] if (!patchVisible(patchId)) { Output skip=(Output)0; skip.pos=float4(0,0,-1,1); return skip; }
    placePiece(site,field);
    float worked=frac(site.w/2)>=.5;
    float variant=floor(frac(site.w/64)*8);
    float phase=variant*.125;
    bool reverse=floor(site.w/512)==2;
    bool farm=field==1;
    float2 cycles=farm ? rates.xz+256*rates.yw : rates.xy;
    if (reverse) cycles.y=-cycles.y;
    float f=frac((farm ? poseTime.w : poseTime.y/64)*lerp(cycles.x,cycles.y,worked)+phase)*64;
    v.xyz=poseAtFrame(v.xyz,bones,weights,worked,f);
    if (!farm && rates.w>0) {
        if (reverse) v.xy=float2(-.01093,-.00016)-v.xy;
        v.w-=sign(v.w)*2048*fmod(floor(abs(v.w)/2048),8);
    }
    Output o=place(v,uv,site,field,true);
    if (!farm && rates.w>0) {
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
// Positive masks are the CPU fallback. Negative values address the
// active field row for this plot, shared across every camera position.
sampler2D fields : register(s3);
Output cropVS(float index:POSITION,float4 site:TEXCOORD1,float mask:TEXCOORD2,float patchId:TEXCOORD6) {
    [branch] if (!patchVisible(patchId)) { Output skip=(Output)0; skip.pos=float4(0,0,-1,1); return skip; }
    Output hidden=(Output)0;
    hidden.pos=float4(2,2,2,1);
    float slot=floor(index/material.x+.0001);
    float vertex=index-slot*material.x;
    [branch] if (slot>=site.w) return hidden;
    [branch] if (mask<0) {
        float row=tex2Dlod(poses,float4(site.xy/grid.xy,0,0)).x;
        float2 at=float2(slot-mask-.5,row-.5)*material.zw;
        if (tex2Dlod(fields,float4(at,0,0)).z==0) return hidden;
    } else if (frac(mask*exp2(-slot-1))<.5) return hidden;
    float4 leaf=lookupLeaf(site.z+slot);
    float edges=floor(leaf.w/8);
    float4 desc=lookupLeaf(leaf.z+floor(material.y*.5));
    float2 span=material.y==1 ? desc.zw : desc.xy;
    [branch] if (vertex>=span.y) return hidden;
    float4 v=lookupLeaf(span.x+2*vertex);
    float2 uv=lookupLeaf(span.x+2*vertex+1).xy;
    float2 delta=leaf.xy+rotateXY(v.xy,(leaf.w-8*edges)*.78539816);
    float tile=floor(v.w/8);
    float kind=floor(v.w*.5)-4*tile;
    float light=(v.w-8*tile-2*kind)*(kind==0 ? .92 : 1);
    float2 xy=site.xy+delta;
    Output o;
    o.pos=project(xy,ground(xy)+(v.z+.009+.002*kind)*grid.z);
    o.tex=float4(uv,frac(tile/32)*32,floor(tile/32));
    o.fog=site.xy/grid.xy;
    o.color=float4(light.xxx*siteLight(site.xy),kind==1 ? .4 : 1);
    return o;
}

#define EMITTER_WIDTH 192
#include "MapParticles.hlsl"

Output emitterVS(float4 slot:POSITION,float2 uv:TEXCOORD0,float4 site:TEXCOORD1,float field:TEXCOORD2,float patchId:TEXCOORD6) {
    [branch] if (!patchVisible(patchId)) { Output skip=(Output)0; skip.pos=float4(0,0,-1,1); return skip; }
    placePiece(site,field);
    return particle(slot,uv,site,field,rotateXY(float2(1,0),site.z*.01745329252));
}
#else
#include "MapFog.hlsl"
sampler2D fogMap : register(s0);
sampler2D atlas : register(s1);
float2 atlasScale : register(c2);
float4 improvementPS(float4 tex:TEXCOORD0,float2 fog:TEXCOORD1,float4 color:TEXCOORD2):COLOR0 {
    float4 state=tex2D(fogMap,fog);
    clip(state.r-15.5/255);
    bool detail=tex.w<0;
    bool building=tex.w>31.5;
    float2 span=detail ? (tex.w<-2 ? float2(4,4) : float2(8,2)) : float2(1,1);
    if (building) span=float2(4,4);
    if (detail) tex.w+=32;
    float2 dx=ddx(tex.xy)*span,dy=ddy(tex.xy)*span;
    float footprint=max(dot(dx,dx),dot(dy,dy));
    float edge=footprint>1./1024 ? .5/16 : footprint>1./4096 ? .5/32 : .5/64;
    float2 uv=clamp(frac(tex.xy)*span,edge,span-edge);
    float4 base=tex2Dgrad(atlas,(tex.zw+uv)*atlasScale,dx*atlasScale,dy*atlasScale);
    color.rgb*=fogShade(state,fog);
    return base*color;
}
#endif
