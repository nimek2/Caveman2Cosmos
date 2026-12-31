#ifdef SURFACE_VERTEX
#include "MapHeight.hlsl"
float4 poseTime : register(c10); // inverse row count, seconds, layer kind, normalized time
sampler2D poses : register(s1);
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
#define EMITTER_WIDTH 256
#define WORLD_EFFECT
#include "MapParticles.hlsl"
float4 origin : register(c11); // plot coordinates, elevation, NIF scale in plots
float4 facing : register(c12); // xy rotation, z one-based local light track
float4 samplePose(float row,float column) {
    return tex2Dlod(poses,float4((column+.5)/256,row,0,0));
}
float3 animate(float3 p,float row,float column) {
    float4 position4=float4(p,1);
    return float3(dot(samplePose(row,column),position4),dot(samplePose(row,column+1),position4),
                  dot(samplePose(row,column+2),position4));
}


Output main(float3 p:POSITION, float3 uv:TEXCOORD0) {
    [branch] if (poseTime.z==1)
        return particle(float4(p,uv.x),uv.yz,float4(origin.xy,0,0),origin.z,facing.xy*origin.w*1000);
    float alpha=1, light=1;
    [branch] if (uv.x<0) {
        float id=floor(-uv.x/2048);
        uv.x=-uv.x-id*2048;
        float row=(id-.5)*poseTime.x;
        float rate=samplePose(row,3).w;
        float frame=min(63,rate*poseTime.w*63);
        float a=floor(frame)*4,b=a<252 ? a+4 : a;
        p=lerp(animate(p,row,a),animate(p,row,b),frac(frame));
        // Sample zero holds the clock rate. The other W values can carry
        // a self-lit mesh's intensity. Old tracks repeat the rate (>= 1).
        float4 left=samplePose(row,a+3),right=samplePose(row,b+3);
        if (a==0) left.w=right.w;
        float4 state=lerp(left,right,frac(frame));
        light=saturate(state.w);
        uv.yz+=state.xy;
        alpha=saturate(state.z);
    }

    Output o;
    float height=origin.z>1 ? origin.z : ground(origin.xy);
    float2 offset=(p.x*facing.xy+p.y*float2(-facing.y,facing.x))*origin.w;
    [branch] if (poseTime.z==2) {
        o.pos=project(origin.xy,height+p.z*grid.z*origin.w);
        o.pos.xy+=offset*grid.z*float2(length(clipMatrix[0].xyz),length(clipMatrix[1].xyz));
    } else {
        o.pos=project(origin.xy+offset,height+p.z*grid.z*origin.w);
    }
    float slot=floor(uv.x*.5);
    o.tex=float4(uv.yz,frac(slot/32)*32,floor(slot/32));
    o.fog=origin.xy/grid.xy;
    float3 shade=light.xxx;
    [branch] if (facing.z>0) {
        float row=(facing.z-.5)*poseTime.x;
        float4 emitter=samplePose(row,0),falloff=samplePose(row,1);
        float d=distance(p,emitter.xyz);
        float f=252*saturate(poseTime.y*emitter.w);
        float col=3+floor(f);
        float3 rgb=lerp(samplePose(row,col),samplePose(row,min(col+1,255)),frac(f)).rgb;
        float diffuse=uv.x-slot*2;
        float attenuation=max(.00001,dot(falloff.xyz,float3(1,d,d*d)));
        shade*=saturate(samplePose(row,2).rgb+rgb*(diffuse*falloff.w/attenuation));
    }
    o.color=float4(shade,alpha);
    return o;
}
#else
#include "MapFog.hlsl"
sampler2D visibility : register(s0);
sampler2D atlas : register(s1);
float4 main(float4 tex:TEXCOORD0,float2 fog:TEXCOORD1,float4 shade:TEXCOORD2) : COLOR0 {
    float4 mask=tex2D(visibility,fog);
    float2 dx=ddx(tex.xy),dy=ddy(tex.xy);
    float edge=clamp(sqrt(max(dot(dx,dx),dot(dy,dy))),.5/128,.5/8);
    float2 uv=(tex.zw+clamp(frac(tex.xy),edge,1-edge))/32;
    float4 c=tex2Dgrad(atlas,uv,dx/32,dy/32);
    clip(mask.r-15.5/255);
    c*=shade;
    c.rgb*=fogShade(mask,fog);
    return c;
}
#endif
