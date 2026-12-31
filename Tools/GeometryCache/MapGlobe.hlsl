// Inverse orthographic projection of a progressively curved map. All three
// passes use the same plot coordinates, even at the wrap and the horizon.
float4 focus : register(c3); // centre in plots, inverse horizontal/vertical radii
float4 extent : register(c4); // width, height, half span, wrap bits
float4 eye : register(c5); // sin/cos latitude, curvature, inverse plot size
float4 terrainInfo : register(c7); // height texel, sea level, seconds

#define main mapColor
#if defined(GLOBE_BORDERS)
#include "MapBorders.hlsl"
#elif defined(GLOBE_ROUTES)
#include "MapSurface.hlsl"
#else
#include "MapGround.hlsl"
#include "MapSample.hlsl"
sampler2D waves : register(s9);
#endif
#undef main

float4 main(float2 screen:TEXCOORD0) : COLOR0 {
    float2 offset=screen*extent.z;
    float2 tile=focus.xy+offset;
    float light=1, outside=0;
    // Near the tangent plane the SM3 asin approximation loses more than
    // a plot when divided by tiny curvature. Start with its flat limit.
    [branch] if (eye.z>.015) {
        float2 p=offset*focus.z;
        float r2=dot(p,p);
        float z=sqrt(saturate(1-r2));
        float y=p.y*eye.y+z*eye.x;
        float longitude=atan2(p.x,z*eye.y-p.y*eye.x);
        float latitude=atan2(y,length(float2(p.x,z*eye.y-p.y*eye.x)));
        float2 curved=float2(focus.x,extent.y*.5)+float2(longitude,latitude)/focus.zw;
        tile=lerp(tile,curved,smoothstep(.015,.06,eye.z));
        outside=r2-1;
        light=lerp(1,.62+.38*saturate(z-.22*p.x+.14*p.y),eye.z);
    }
    float2 uv=tile/extent.xy;
    if (frac(extent.w*.5)>.25) uv.x=frac(uv.x);
    if (extent.w>=2) uv.y=frac(uv.y);
    outside=max(outside,max(abs(uv.x-.5),abs(uv.y-.5))-.5);
    tile=uv*extent.xy;
#if defined(GLOBE_BORDERS)
    clip(-outside);
    return mapColor(tile,light);
#elif defined(GLOBE_ROUTES)
    clip(-outside);
    return mapColor(tile)*float4(light.xxx,1);
#else
    [branch] if (outside>0) {
        float2 pixel=floor(screen*660);
        float star=frac(52.982*frac(dot(pixel,float2(.06711056,.00583715))));
        return float4(eye.z*(float3(.012,.019,.04)+.65*smoothstep(.999,1,star)),1);
    }
    float2 top=float2(tile.x,extent.y-tile.y);
    float2 samplePos=floor((top+.5)*8+.5);
    float z=sampleZ(samplePos,terrainInfo.xy);
    float relief=reliefLight(samplePos,terrainInfo.xy,eye.w);
    float2 world=(tile-extent.xy*.5)/eye.w;
    float3 rgb=mapColor(float4(top,1/(extent.xy+1)),float3(0,0,relief),top*.5,float3(world,z)).rgb;
    [branch] if (z<terrainInfo.z && secondLayer.w>0) {
        float4 water=seaUV(world,terrainInfo.z,terrainInfo.w,firstLayer,secondLayer);
        float depth=smoothstep(0,2,terrainInfo.z-z);
        float4 a=tex2Dlod(waves,float4(water.xy,0,0));
        float4 b=tex2Dlod(waves,float4(water.zw,0,0));
        rgb=lerp(rgb,seaColor(a,b,depth)*plotFog(visibilityMask,tile,fogGrid.xy),depth*secondLayer.w);
    }
    return float4(rgb*light,1);
#endif
}
