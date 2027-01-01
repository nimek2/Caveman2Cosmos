// Keep the vertex pipeline used by the camera. It projects the current
// curved mesh (including translated copies) and animates the two UV sets.
// COLOR0 includes the material fade evaluated for this exact zoom.
sampler2D lightMap : register(s0);
sampler2D layer : register(s1);

#ifdef SINGLE_LAYER
// Star field and the separate globe overlay.
float4 main(float2 uv : TEXCOORD0, float4 light : COLOR0) : COLOR0 {
    return light * tex2D(lightMap, uv);
}
#else
// Ground, polar caps and clouds. The first texture modulates RGB only.
// Alpha comes from the second texture and the camera-controlled fade.
float4 main(float2 uv : TEXCOORD0, float2 layerUV : TEXCOORD1, float4 light : COLOR0) : COLOR0 {
    float4 surface = tex2D(layer, layerUV);
    return float4(light.rgb * tex2D(lightMap, uv).rgb, light.a) * surface;
}
#endif
