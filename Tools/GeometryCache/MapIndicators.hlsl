#ifdef SURFACE_VERTEX
row_major float4x4 world : register(c0);
row_major float4x4 view : register(c4);
row_major float4x4 projection : register(c8);
float4 tint : register(c12);

float4 main(float3 position:POSITION,float2 frameUV:TEXCOORD0,float2 artUV:TEXCOORD1,
            out float2 frame:TEXCOORD0,out float2 art:TEXCOORD1,out float4 color:COLOR0) : POSITION {
    frame=frameUV;
    art=artUV;
    color=tint;
    return mul(mul(mul(float4(position,1),world),view),projection);
}
#else
sampler2D disc : register(s0);
sampler2D button : register(s1);
sampler2D mask : register(s2);

float4 main(float2 frame:TEXCOORD0,float2 art:TEXCOORD1,float4 tint:COLOR0) : COLOR0 {
    // BtS blends the button by the disc's alpha, then replaces the
    // output alpha with the circular mask. Art can be an atlas subrect.
    float4 base=tex2D(disc,frame);
    float3 icon=tex2D(button,art).rgb;
    return float4(lerp(base.rgb*tint.rgb,icon,base.a),tex2D(mask,frame).a);
}
#endif
