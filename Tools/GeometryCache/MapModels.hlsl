// Material constants come from NiTextureTransformController and NiTexturingProperty.
#ifdef SURFACE_VERTEX
#include "MapHeight.hlsl"
#include "MapPatch.hlsl"
sampler2D triangles : register(s1);
sampler2D networkMap : register(s2);
sampler2D meshTable : register(s3);
void main(float3 v : POSITION, float2 uv : TEXCOORD0, float4 tint : COLOR0,
          float4 placement : TEXCOORD1, float direction : TEXCOORD2, float patchId : TEXCOORD6,
          out float4 position : POSITION, out float4 tex : TEXCOORD0,
          out float2 fog : TEXCOORD1, out float4 color : TEXCOORD2, out float3 bank : TEXCOORD3) {
    [branch] if (!patchVisible(patchId)) {
        position=float4(0,0,-1,1); tex=0; fog=0; color=0; bank=0; return;
    }
    // Negative addresses designate material streams resolved from the map.
    // The same packed references are also sampled by borders and tree trunks.
    [branch] if (material.w>0 && placement.z<0) {
        float4 resolved=tex2Dlod(networkMap,float4(placement.xy/grid.xy,0,0));
#ifdef SPANS
        float model=0;
        float edge=-placement.z-3;
        float span=fmod(floor(resolved.z*exp2(-2*edge)),4);
        if (span!=abs(direction)) {
            position=float4(0,0,-1,1); tex=0; fog=0; color=0; bank=0; return;
        }
        float2 d=edge==0 ? float2(0,1) : edge==1 ? float2(1,0) :
                 edge==2 ? float2(0,-1) : float2(-1,0);
        placement.xy+=.5*d;
        direction=1+fmod(2*edge+(span==3 ? 2 : 6),8);
#else
        float road=floor(resolved.x/4096);
        float river=resolved.x-4096*road;
        float code=placement.z==-1 ? road : river;
        float model=floor(code/4);
        if (placement.z==-2) {
            placement.xy+=float2(.5,-.5);
            direction=resolved.y;
        } else direction=1+2*(code-4*model);
#endif
        placement.zw=tex2Dlod(meshTable,float4((model+.5)/1024,placement.w,0,0)).xy;
    }
    float region=floor((abs(direction)-1)*.125);
    direction-=sign(direction)*8*region;
    bank=0;
    [branch] if (material.w>0) {
        if (v.x>=placement.w) {
            position=float4(0,0,-1,1); tex=0; fog=0; color=0; return;
        }
        float index=placement.z+v.x;
        float2 at=float2(frac(index/512)+.5/1024,(floor(index/512)+.5)*material.w);
        float4 a=tex2Dlod(triangles,float4(at,0,0));
        float4 b=tex2Dlod(triangles,float4(at+float2(1./1024,0),0,0));
        v=a.xyz;
        uv=float2(a.w,b.x);
        float2 hi=floor(b.yz/256),lo=b.yz-hi*256;
        tint=float4(lo.y,hi.x,lo.x,hi.y)/255;
        float turn=abs(direction)-1;
        float2 axis=turn<4 ? float2(1,0) : float2(-1,0);
        if (fmod(turn,4)>=2) axis=float2(-axis.y,axis.x);
        if (fmod(turn,2)>0) axis=.70710678*float2(axis.x-axis.y,axis.x+axis.y);
        placement.zw=axis;
        direction=sign(direction);
    }
    // The dock NIF extends along +X, back towards the owning road.
    float2 rotated = v.xy*placement.z + float2(v.y,-v.x)*placement.w;
    float2 tile = placement.xy + rotated/180;
#ifndef SPANS
    if (material.z==0 && region>0) {
        float index=region-1;
        float2 uniformUV=float2(v.x,-v.y)/180+.5;
        bank=float3((float2(fmod(index,4),floor(index/4))+.00390625+.9921875*uniformUV)*.25,1);
    }
#endif
    fog = tile/grid.xy;
    float z;
#ifdef SPANS
        // Interpolate the span between the two banks. Sampling under each
        // vertex would bend the deck down into the riverbed.
        float2 axis = float2(placement.z,-placement.w);
        float high = ground(placement.xy+.13*axis);
        float low = ground(placement.xy-.13*axis);
        z = (material.z==5 ? high : lerp(low,high,saturate(.5+v.x/(.26*180))))+3.3;
#else
        // A crop resource's base can sit just above the old +3 road
        // offset. Clear the base while retaining depth tests against plants.
        z = ground(tile)+(material.z==2 ? 6.0 : 2+.5*material.z);
#endif
    float2 xy = (tile-0.5*grid.xy)*grid.z - float2(worldX.w,worldY.w);
    position = mul(clipMatrix,float4(xy,z+v.z*grid.z/180-worldZ.w,1));
    tex = uv.xyxy + float4(frac(material.x*grid.w*direction),0,frac(material.y*grid.w*direction),0);
    color = float4(tint.rgb*siteLight(tile),tint.a);
}
#else
#include "MapFog.hlsl"
sampler2D mapData : register(s0);
sampler2D baseMap : register(s1);
sampler2D detailMap : register(s2);
sampler2D floodBase : register(s3);
sampler2D floodMask : register(s4);
float4 material : register(c1);
float4 main(float4 tex : TEXCOORD0, float2 fog : TEXCOORD1, float4 color : TEXCOORD2, float3 bank : TEXCOORD3) : COLOR0 {
    float4 state = tex2D(mapData,fog);
    clip(state.r-15.5/255);
    float4 base = tex2D(baseMap,tex.xy)*color;
    [branch] if (bank.z>.5) {
        float4 wet=tex2Dlod(floodBase,float4(tex.xy,0,0));
        float alpha=tex2Dlod(floodMask,float4(bank.xy,0,0)).a*wet.a*(1-base.a);
        base.rgb=(base.rgb*base.a+wet.rgb*color.rgb*alpha)/max(.00001,base.a+alpha);
        base.a+=alpha;
    }
    if (material.z>=3) clip(base.a-.5);
    if (material.z==1) base.rgb = saturate(2*base.rgb*tex2D(detailMap,tex.zw).rgb);
    base.rgb *= fogShade(state,fog);
    return base;
}
#endif
