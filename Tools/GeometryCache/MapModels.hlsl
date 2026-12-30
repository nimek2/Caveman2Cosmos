// Material constants come from NiTextureTransformController and NiTexturingProperty.
#ifdef SURFACE_VERTEX
#include "MapHeight.hlsl"
void main(float3 v : POSITION, float2 uv : TEXCOORD0, float4 tint : COLOR0,
          float4 placement : TEXCOORD1, float direction : TEXCOORD2,
          out float4 position : POSITION, out float4 tex : TEXCOORD0,
          out float2 fog : TEXCOORD1, out float4 color : COLOR0) {
    // Each dock already has an offset in its NIF. The second instance
    // reverses the axis to reach the opposite bank.
    float2 rotated = v.xy*placement.z + float2(v.y,-v.x)*placement.w;
    float2 tile = placement.xy + rotated/180;
    fog = tile/grid.xy;
    float z;
    [branch] if (material.z>=3) {
        // Interpolate the span between the two banks. Sampling under each
        // vertex would bend the deck down into the riverbed.
        float2 axis = float2(placement.z,-placement.w);
        float high = ground(placement.xy+.13*axis);
        float low = ground(placement.xy-.13*axis);
        z = (material.z==5 ? high : lerp(low,high,saturate(.5+v.x/(.26*180))))+3.3;
    } else {
        z = ground(tile)+2+.5*material.z;
    }
    float2 xy = (tile-0.5*grid.xy)*grid.z - float2(worldX.w,worldY.w);
    position = mul(clipMatrix,float4(xy,z+v.z*grid.z/180-worldZ.w,1));
    tex = uv.xyxy + float4(frac(material.x*grid.w*direction),0,frac(material.y*grid.w*direction),0);
    color = tint;
}
#else
sampler2D mapData : register(s0);
sampler2D baseMap : register(s1);
sampler2D detailMap : register(s2);
float4 material : register(c1);
float4 main(float4 tex : TEXCOORD0, float2 fog : TEXCOORD1, float4 color : COLOR0) : COLOR0 {
    float4 state = tex2D(mapData,fog);
    clip(state.r-15.5/255);
    float4 base = tex2D(baseMap,tex.xy)*color;
    if (material.z>=3) clip(base.a-.5);
    if (material.z==1) base.rgb = saturate(2*base.rgb*tex2D(detailMap,tex.zw).rgb);
    base.rgb *= lerp(0.49,1.0,step(.5,state.b));
    return base;
}
#endif
