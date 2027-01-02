// Both atlases use the same texture * vertex colour pixel shader as the
// globe overlay. Keep the tint and alpha of each corner of a range.
row_major float4x4 world : register(c0);
row_major float4x4 view : register(c4);
row_major float4x4 projection : register(c8);
float4 ambient : register(c12);
float4 sun : register(c13);
float4 sunlight : register(c14);

float4 main(float3 p : POSITION, float3 normal : NORMAL, float4 tint : COLOR0,
            float2 tex : TEXCOORD0, out float2 uv : TEXCOORD0, out float4 color : COLOR0) : POSITION {
    uv=tex;
    float3 light=ambient.rgb+sunlight.rgb*saturate(dot(normal,sun.xyz));
    color=float4(saturate(light*tint.rgb),tint.a);
    return mul(mul(mul(float4(p,1),world),view),projection);
}
