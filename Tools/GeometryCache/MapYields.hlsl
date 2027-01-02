// NiBillboardNode rotates the camera axes towards the eye at each stack.
// The same buffer is valid for every visible wrap and camera zoom.
row_major float4x4 clip : register(c0);
float3 eye : register(c4);

float4 main(float3 anchor : POSITION, float4 tint : COLOR0, float2 corner : TEXCOORD0,
            float2 tex : TEXCOORD1, out float2 uv : TEXCOORD0, out float4 color : COLOR0) : POSITION {
    float3 forward=normalize(clip[3].xyz);
    float3 right=normalize(cross(forward,clip[1].xyz));
    float3 delta=right*corner.x+cross(right,forward)*corner.y;
    float3 facing=normalize(eye-anchor);
    delta-=(facing-forward)*(dot(delta,facing)/max(1-dot(facing,forward),.0001));
    uv=tex;
    color=tint;
    return mul(clip,float4(anchor+delta,1));
}
