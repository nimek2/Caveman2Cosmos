// Reproject the shared terrain triangles to the sea plane. Interpolating
// signed depth gives the exact zero crossing of each terrain triangle.
#include "MapWater.hlsl"
#ifdef SURFACE_VERTEX
#include "MapSample.hlsl"
row_major float4x4 clipMatrix : register(c0);
float4 worldX : register(c4);
float4 worldY : register(c5);
float4 worldZ : register(c6);
float4 grid : register(c7);
float4 invHeight : register(c8);
float4 firstLayer : register(c9);
float4 secondLayer : register(c10);
float4 time : register(c11);

void main(float3 vertex:POSITION, float2 origin:TEXCOORD0, out float4 pos:POSITION,
          out float4 samplePos:TEXCOORD0,out float4 uv:TEXCOORD1) {
    float2 limit=.5*grid.xy*grid.z;
    float2 xy=clamp(origin+vertex.xy,-limit,limit);
    float2 tile=xy/grid.z+grid.xy*.5;
    float2 p=floor((float2(tile.x,grid.y-tile.y)+.5)*8+.5);
    samplePos=float4(tile,grid.w-sampleZ(p,invHeight.xy),reliefLight(p,invHeight.xy,1/grid.z));
    uv=seaUV(xy,grid.w,time.x,firstLayer,secondLayer);
    pos=mul(clipMatrix,float4(xy-float2(worldX.w,worldY.w),seaPlaneZ(grid.w)-worldZ.w,1));
}
#else
#include "MapFog.hlsl"
sampler2D surface : register(s0);
float4 inv : register(c0);
sampler2D waterMap : register(s7);
float4 water : register(c5);

float4 main(float4 samplePos:TEXCOORD0,float4 uv:TEXCOORD1) : COLOR0 {
    float3 u=ddx(samplePos.xyz),v=ddy(samplePos.xyz);
    float2 grad=float2(u.z*v.y-v.z*u.y,v.z*u.x-u.z*v.x);
    float dist=samplePos.z*abs(u.x*v.y-v.x*u.y)/max(length(grad),1e-7);
    float4 state=tex2Dlod(surface,float4(samplePos.xy*inv.xy,0,0));
    float2 dx=ddx(uv.xy),dy=ddy(uv.xy),ex=ddx(uv.zw),ey=ddy(uv.zw);
    // The sea plane fades with the ground even after plot objects disappear.
    clip(engineFog() ? samplePos.z : min(state.r-15.5/255,samplePos.z));
    float4 a=tex2Dgrad(waterMap,uv.xy,dx,dy),b=tex2Dgrad(waterMap,uv.zw,ex,ey);
    float fade=smoothstep(0,.085,dist);
    float4 c=float4(seaColor(a,b,fade),water.w*fade);
    clip(c.a-.0001);
    c.rgb*=plotFog(surface,samplePos.xy,inv.xy)*(1+.3*samplePos.w);
    return c;
}
#endif
