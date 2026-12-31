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

// The coastal NIF extends 60-75 world units offshore on a 180-unit tile.
// A triangle's local slope alone cannot locate the coast on a flat shelf.
// Measure the first sea-level crossing on the existing 1/8-plot grid.
float shoreDistance(float2 p,float depth) {
    float dist=5;
    [loop] for (int i=0;i<8;++i) {
        float2 dir=float2(i<3 ? -1 : (i<5 ? 0 : 1),i<3 ? i-1 : (i<5 ? 2*i-7 : i-6));
        float stride=length(dir);
        float previous=depth;
        [loop] for (int j=1;j<=4;++j) {
            if ((j-1)*stride>=dist) break;
            float next=grid.w-sampleZ(p+j*dir,invHeight.xy);
            if (next<0) {
                dist=min(dist,(j-1+saturate(previous/max(previous-next,1)))*stride);
                break;
            }
            previous=next;
        }
    }
    return dist*.125;
}

void main(float3 vertex:POSITION, float2 origin:TEXCOORD0, out float4 pos:POSITION,
          out float4 samplePos:TEXCOORD0,out float4 uv:TEXCOORD1,out float coast:TEXCOORD2) {
    float2 limit=.5*grid.xy*grid.z;
    float2 xy=clamp(origin+vertex.xy,-limit,limit);
    float2 tile=xy/grid.z+grid.xy*.5;
    float2 p=floor((float2(tile.x,grid.y-tile.y)+.5)*8+.5);
    samplePos=float4(tile,grid.w-sampleZ(p,invHeight.xy),reliefLight(p,invHeight.xy,1/grid.z));
    coast=samplePos.z<0 ? 0 : shoreDistance(p,samplePos.z);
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
float2 wave(float s,float across,float phase,float3 values,float2 times) {
    float t=phase*times.y;
    float shift=lerp(values.x,values.y,smoothstep(0,times.x,t))
               +(values.z-values.y)*smoothstep(times.x,times.y,t);
    return float2(s+shift,across);
}

float4 main(float4 samplePos:TEXCOORD0,float4 uv:TEXCOORD1,float coast:TEXCOORD2) : COLOR0 {
    float3 u=ddx(samplePos.xyz),v=ddy(samplePos.xyz);
    float2 grad=float2(u.z*v.y-v.z*u.y,v.z*u.x-u.z*v.x);
    float dist=samplePos.z*abs(u.x*v.y-v.x*u.y)/max(length(grad),1e-7);
    float s=dot(samplePos.xy,float2(.54,.43));
    float segment=sin(dot(samplePos.xy,float2(2.3,-1.8)))+.5*cos(s*4);
    float t=frac(inv.z*floor(4096/crestTimes.y+.5)+.05*segment);
    float run=smoothstep(0,crestTimes.x/crestTimes.y,t);
    float across=(coast-.32*(1-run))/.46+.06;
    float4 state=tex2Dlod(surface,float4(samplePos.xy*inv.xy,0,0));
    float2 dx=ddx(uv.xy),dy=ddy(uv.xy),ex=ddx(uv.zw),ey=ddy(uv.zw);
    clip(min(state.r-15.5/255,samplePos.z));
    float4 base=tex2Dlod(baseMap,float4(wave(s,across,t,baseValues.xyz,baseTimes.xy),0,0));
    float4 crest=tex2Dlod(crestMap,float4(wave(s,across,t,crestValues.xyz,crestTimes.xy),0,0));
    float4 c=lerp(base,crest,crest.a);
    c.a*=smoothstep(0,.1,across)*(1-smoothstep(.32,.67,across))
        *smoothstep(0,.19,t)*(1-smoothstep(.5,.74,t))*(.5+.28*segment);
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
