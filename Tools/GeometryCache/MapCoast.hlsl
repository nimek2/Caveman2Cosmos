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
    pos=mul(clipMatrix,float4(xy-float2(worldX.w,worldY.w),grid.w+.6-worldZ.w,1));
}
#else
#include "MapFog.hlsl"
sampler2D surface : register(s0);
sampler2D baseMap : register(s5);
sampler2D crestMap : register(s6);
float4 inv : register(c0);
float4 baseValues : register(c1);
float4 baseTimes : register(c2);
float4 crestValues : register(c3);
float4 crestTimes : register(c4);
sampler2D waterMap : register(s7);
float4 water : register(c5);

// Use the NIF's zero-tangent U keys. The phase stays in world coordinates.
float2 wave(float s,float across,float3 values,float2 times) {
    float t=frac(inv.z*floor(4096/times.y+.5)+s*.14)*times.y;
    float shift=lerp(values.x,values.y,smoothstep(0,times.x,t))
               +(values.z-values.y)*smoothstep(times.x,times.y,t);
    return float2(s+shift,across*.35);
}

float4 main(float4 samplePos:TEXCOORD0,float4 uv:TEXCOORD1) : COLOR0 {
    float3 u=ddx(samplePos.xyz),v=ddy(samplePos.xyz);
    float2 grad=float2(u.z*v.y-v.z*u.y,v.z*u.x-u.z*v.x);
    float dist=samplePos.z*abs(u.x*v.y-v.x*u.y)/max(length(grad),1e-7);
    float s=dot(samplePos.xy,float2(2,1));
    float t=frac(inv.z*floor(4096/baseTimes.y+.5)+s*.14);
    float across=dist/.085-.21-.19*sin(6.2831853*t);
    float4 state=tex2Dlod(surface,float4(samplePos.xy*inv.xy,0,0));
    float2 dx=ddx(uv.xy),dy=ddy(uv.xy),ex=ddx(uv.zw),ey=ddy(uv.zw);
    clip(min(state.r-15.5/255,samplePos.z));
    float4 base=tex2Dlod(baseMap,float4(wave(s,across,baseValues.xyz,baseTimes.xy),0,0));
    float4 crest=tex2Dlod(crestMap,float4(wave(s,across,crestValues.xyz,crestTimes.xy),0,0));
    float4 c=lerp(base,crest,crest.a);
    c.a*=smoothstep(0,.12,across)*(1-smoothstep(.72,1,across));
    // Combine sea and foam before blending once over the seabed. The
    // submerged part of each triangle supplies its own coast fade.
    float4 a=tex2Dgrad(waterMap,uv.xy,dx,dy),b=tex2Dgrad(waterMap,uv.zw,ex,ey);
    float fade=smoothstep(0,.085,dist);
    float weight=water.w*fade*(1-c.a);
    c.rgb=(c.rgb*c.a+seaColor(a,b,fade)*weight)/max(c.a+weight,.0001);
    c.a+=weight;
    clip(c.a-.0001);
    c.rgb*=plotFog(surface,samplePos.xy,inv.xy)*(1+.3*samplePos.w);
    return c;
}
#endif
