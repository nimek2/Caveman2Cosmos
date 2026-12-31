// CoastWave geometry is anchored at terrain corners, not plot centres.
#ifdef SURFACE_VERTEX
row_major float4x4 clipMatrix : register(c0);
float4 worldX : register(c4);
float4 worldY : register(c5);
float4 worldZ : register(c6);
float4 grid : register(c7);
float4 time : register(c11);
float4 baseKeys : register(c12);
float4 baseTimes : register(c13);
float4 crestKeys : register(c14);
float4 crestTimes : register(c15);
float4 families[16] : register(c16);
float4 params : register(c32); // inverse mesh dimensions, map wrapping
sampler2D meshes : register(s1);
sampler2D plots : register(s2);

// BtS seeds the visual variant and then the controller offset with
// 7297*x + 2909*y. Use base 2048 limbs to preserve the low 31 bits of
// 214013*state + 2531011 exactly on shader model 3. No game RNG calls.
float random15(inout float3 state) {
    float3 n=1021*state+104*float3(0,state.xy)+float3(1731,1235,0);
    n.y+=floor(n.x/2048);
    n.z+=floor(n.y/2048);
    state=frac(n/2048)*2048;
    return floor(state.y/32)+frac(state.z/512)*32768;
}

float land(float2 center) {
    return 1-step(15.5/255,tex2Dlod(plots,float4(center/grid.xy,0,0)).g);
}

float shift(float seconds,float3 values,float2 times) {
    float t=frac(seconds/times.y)*times.y;
    return lerp(values.x,values.y,smoothstep(0,times.x,t))
          +(values.z-values.y)*smoothstep(times.x,times.y,t);
}

void main(float3 slot:POSITION,float2 origin:TEXCOORD0,out float4 pos:POSITION,
          out float3 samplePos:TEXCOORD0,out float4 uv:TEXCOORD1) {
    float2 corner=floor(origin/grid.z+.5*grid.xy+slot.xy+.5);
    pos=float4(0,0,-1,1);
    samplePos=0;
    uv=0;
    if (any(corner<0) || any(corner>grid.xy)) return;
    float mask=land(corner+float2(-.5,.5))+2*land(corner+.5)
              +4*land(corner+float2(.5,-.5))+8*land(corner-.5);
    if (mask==0 || mask==15) return;
    float4 family=families[(int)mask];
    float2 index=float2(corner.x,grid.y-corner.y);
    index-=step(grid.xy,index)*params.zw*grid.xy;
    float lo=dot(index,float2(1153,861));
    float hi=dot(index,float2(3,1))+floor(lo/2048);
    float3 seed=float3(frac(lo/2048)*2048,frac(hi/2048)*2048,floor(hi/2048));
    float variant=random15(seed);
    float row=family.z+variant-floor((variant+.25)/family.w)*family.w;
    float seconds=time.x+random15(seed)*(11.0/32767);
    float2 address=float2(slot.z,(row+.5)*params.y);
    float4 shape=tex2Dlod(meshes,float4(address,0,0));
    float4 st=tex2Dlod(meshes,float4(address+float2(params.x,0),0,0));
    float2 tile=corner+shape.x*family.xy+shape.y*float2(-family.y,family.x);
    float2 xy=(tile-.5*grid.xy)*grid.z;
    pos=mul(clipMatrix,float4(xy-float2(worldX.w,worldY.w),grid.w+shape.z-worldZ.w,1));
    samplePos=float3(tile,shape.w);
    float base=shift(seconds,baseKeys.xyz,baseTimes.xy);
    float crest=shift(seconds,crestKeys.xyz,crestTimes.xy);
    uv=st+float4(-base,0,0,crest);
}
#else
#include "MapFog.hlsl"
sampler2D surface : register(s0);
sampler2D baseMap : register(s5);
sampler2D crestMap : register(s6);
float4 inv : register(c0);

float4 main(float3 samplePos:TEXCOORD0,float4 uv:TEXCOORD1) : COLOR0 {
    float2 tile=samplePos.xy;
    float2 at=tile*inv.xy;
    float4 base=tex2D(baseMap,uv.xy);
    float4 crest=tex2D(crestMap,uv.zw);
    float4 foam=lerp(base,crest,crest.a);
    foam.a*=samplePos.z;
    clip(foam.a-10.5/255);
    clip(float4(at,1-at));
    clip(tex2Dlod(surface,float4(at,0,0)).r-15.5/255);
    foam.rgb*=plotFog(surface,tile,inv.xy);
    return foam;
}
#endif
