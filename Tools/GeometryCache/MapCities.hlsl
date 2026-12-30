#ifdef SURFACE_VERTEX
#include "MapHeight.hlsl"
void main(float3 p:POSITION, float3 uv:TEXCOORD0, float4 placement:TEXCOORD1, float3 city:TEXCOORD2,
          out float4 pos:POSITION, out float4 tex:TEXCOORD0, out float3 shade:TEXCOORD1) {
    float2 xy=(placement.xy-.5*grid.xy)*grid.z-float2(worldX.w,worldY.w);
    xy+=(placement.zw*p.x+float2(-placement.w,placement.z)*p.y)*grid.z;
    float z=city.z>0 ? grid.w : ground(placement.xy);
    z+=p.z*length(placement.zw)*grid.z;
    pos=mul(clipMatrix,float4(xy,z-worldZ.w,1));
    float slot=floor(uv.x*.5), row=floor(slot/32);
    tex=float4(uv.yz,slot-row*32,row);
    shade=float3(city.xy/grid.xy,uv.x-2*slot);
}
#else
sampler2D visibility : register(s0);
sampler2D atlas : register(s1);
float4 main(float4 tex:TEXCOORD0,float3 shade:TEXCOORD1) : COLOR0 {
    float4 mask=tex2D(visibility,shade.xy);
    float2 dx=ddx(tex.xy),dy=ddy(tex.xy);
    float edge=clamp(sqrt(max(dot(dx,dx),dot(dy,dy))),.5/128,.5/8);
    float2 uv=(tex.zw+clamp(frac(tex.xy),edge,1-edge))/32;
    float4 c=tex2Dgrad(atlas,uv,dx/32,dy/32);
    clip(min(mask.r-15.5/255,c.a-.5));
    return float4(c.rgb*shade.z*lerp(.49,1,step(.5,mask.b)),1);
}
#endif
