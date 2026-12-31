#ifdef SURFACE_VERTEX
#include "MapHeight.hlsl"
float4 poseTime : register(c10); // inverse row count, wrap translation, normalized time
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
#include "MapParticles.hlsl"

Output cityFxVS(float3 p:POSITION,float3 uv:TEXCOORD0,float4 placement:TEXCOORD1,float3 city:TEXCOORD2) {
    float4 site=float4(placement.xy+poseTime.yz,0,0);
    Output o=particle(float4(p,uv.x),uv.yz,site,city.z>0 ? grid.w : 0,placement.zw*1000);
    o.fog=city.xy/grid.xy;
    return o;
}

float4 samplePose(float row,float column) {
    return tex2Dlod(poses,float4((column+.5)/256,row,0,0));
}
float3 animate(float3 p,float row,float column) {
    float4 position4=float4(p,1);
    return float3(dot(samplePose(row,column),position4),dot(samplePose(row,column+1),position4),
                  dot(samplePose(row,column+2),position4));
}

void main(float3 p:POSITION, float3 uv:TEXCOORD0, float4 placement:TEXCOORD1, float3 city:TEXCOORD2,
          out float4 pos:POSITION, out float4 tex:TEXCOORD0, out float2 fog:TEXCOORD1,
          out float4 shade:TEXCOORD2) {
    float alpha=1;
    [branch] if (uv.x<0) {
        float id=floor(-uv.x/2048);
        uv.x=-uv.x-id*2048;
        float row=(id-.5)*poseTime.x;
        float rate=samplePose(row,3).w;
        float frame=frac(rate*poseTime.w)*64;
        float a=floor(frame)*4,b=a<252 ? a+4 : 0;
        p=lerp(animate(p,row,a),animate(p,row,b),frac(frame));
        float3 state=lerp(samplePose(row,a+3).xyz,samplePose(row,b+3).xyz,frac(frame));
        uv.yz+=state.xy;
        alpha=state.z;
    }
    placement.xy+=poseTime.yz;
    float2 xy=(placement.xy-.5*grid.xy)*grid.z-float2(worldX.w,worldY.w);
    xy+=(placement.zw*p.x+float2(-placement.w,placement.z)*p.y)*grid.z;
    float z=city.z>0 ? grid.w : ground(placement.xy);
    z+=p.z*length(placement.zw)*grid.z;
    pos=mul(clipMatrix,float4(xy,z-worldZ.w,1));
    float slot=floor(uv.x*.5), row=floor(slot/32);
    tex=float4(uv.yz,slot-row*32,row);
    fog=city.xy/grid.xy;
    float light=(uv.x-2*slot)*siteLight(placement.xy);
    shade=float4(light.xxx,alpha);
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
