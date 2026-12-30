// Reuse the local grid across terrain patches. Keep the clip transform and
// original per-frame light and visibility maps. No terrain-specific UVs.
#ifdef SURFACE_VERTEX
#include "MapSample.hlsl"
float4 invHeight : register(c14);
row_major float4x4 clipMatrix : register(c0);
row_major float2x4 fogTransform : register(c7);
row_major float2x4 lightTransform : register(c9);
float4 repeatDetail : register(c11);
float4 mapSize : register(c13); // inverse plot size, half width, half height

void main(float3 xyz:POSITION, float2 origin:TEXCOORD0,
          out float4 pos:POSITION, out float4 tile:TEXCOORD0,
          out float4 illumination:TEXCOORD1, out float2 detail:TEXCOORD2,
          out float3 surface:TEXCOORD3) {
    float2 limit=mapSize.yz/mapSize.x;
    float2 xy=clamp(origin+xyz.xy,-limit,limit);
    float2 extent=min(4,round((limit-origin*float2(1,-1))*mapSize.x+.5));
    float2 detailUV=xyz.xy*float2(1,-1)*mapSize.x/extent;
    tile.xy=mapSize.yz+xy*float2(mapSize.x,-mapSize.x);
    float2 samplePos=floor((tile.xy+.5)*8+.5);
    float z=sampleZ(samplePos,invHeight.xy);
    surface=float3(xy,z);
    float4 p=float4(surface,1);
    pos=mul(clipMatrix,p);
    tile.zw=1/(mapSize.yz*2+1);
    illumination=float4(mul(fogTransform,p),mul(lightTransform,p));
    detail=detailUV*repeatDetail.x;
}
#else
#include "MapFog.hlsl"
#include "MapWater.hlsl"
sampler2D fogMap : register(s1);
sampler2D visibilityMask : register(s7);
float4 fogGrid : register(c0);
float4 firstLayer : register(c1);
float4 secondLayer : register(c2);
sampler2D lightMap : register(s2);
sampler2D sheets : register(s4);
sampler2D detailMap : register(s5);
sampler2D layers : register(s6);

float2 orient(float2 v,float rotation) {
    if (rotation==1 || rotation==3) v=float2(v.y,-v.x);
    return rotation>=2 ? -v : v;
}

float4 main(float4 tile:TEXCOORD0,float4 illumination:TEXCOORD1,float2 detail:TEXCOORD2,float3 surface:TEXCOORD3) : COLOR0 {
    float2 corner=floor(tile.xy+.5);
    float2 offset=tile.xy-corner;
    float2 dx=ddx(tile.xy),dy=ddy(tile.xy),du=ddx(detail),dv=ddy(detail);
    float3 light=tex2D(lightMap,illumination.zw).rgb-1;
    float3 visibility;
    [branch] if (fogGrid.z>0)
        visibility=plotFog(visibilityMask,float2(tile.x,fogGrid.w-tile.y),fogGrid.xy);
    else visibility=tex2Dlod(fogMap,float4(illumination.xy,0,0)).rgb;
    float3 color=0;
    // Each corner has up to four terrain layers, followed by hills and peaks.
    // Gradients are evaluated before wrapping atlas coordinates.
    [loop] for (int k=0;k<6;++k) {
        float2 at=(corner+float2((k+.5)/6,.5))*tile.zw;
        float4 entry=floor(tex2Dlod(layers,float4(at,0,0)).bgra*255+.5);
        if (entry.z==0) break;
        float detailId=floor(entry.w*.25);
        float rotation=entry.w-4*detailId;
        float2 scale=entry.z/float2(128,64);
        float2 uv=orient(offset,rotation)+.5;
        float edge=.5/(32*entry.z);
        uv=entry.xy/float2(128,64)+scale*clamp(uv,edge,1-edge);
        float4 base=tex2Dgrad(sheets,uv,scale*orient(dx,rotation),scale*orient(dy,rotation));
        float row=floor(detailId/8);
        float2 tex=(float2(detailId-8*row,row)+clamp(frac(detail),.002,.998))/float2(8,4);
        float3 grain=tex2Dgrad(detailMap,tex,du/float2(8,4),dv/float2(8,4)).rgb;
        float3 layer=saturate((base.rgb+grain+light)*visibility);
        color=lerp(color,layer,k==0 ? 1 : base.a);
    }
    float2 sx=ddx(surface.xy),sy=ddy(surface.xy);
    [branch] if (fogGrid.z<0) {
        float4 uv=seaUV(surface.xy,fogGrid.y,fogGrid.x,firstLayer,secondLayer);
        float2 scale=float2(-secondLayer.x,secondLayer.x);
        float4 a=tex2Dgrad(visibilityMask,uv.xy,sx*firstLayer.x,sy*firstLayer.x);
        float4 b=tex2Dgrad(visibilityMask,uv.zw,sx*scale,sy*scale);
        float fade=smoothstep(0,2,fogGrid.y-surface.z);
        color=lerp(color,seaColor(a,b,fade)*visibility,fade*secondLayer.w);
    }
    return float4(color,1);
}
#endif
