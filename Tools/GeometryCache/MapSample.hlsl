sampler2D heights : register(s0);

float sampleZ(float2 p,float2 inv) {
    float word = floor((p.x+0.5)/3);
    float lane = p.x-3*word;
    float factor = lane==0 ? 1 : (lane==1 ? 1.0/256 : 1.0/65536);
    float2 uv = (float2(word,p.y)+0.5)*inv;
    float value = tex2Dlod(heights,float4(uv,0,0)).x;
    return frac(floor(value*factor)/256)*256;
}

// The height grid runs southwards. The central difference spans 1/4 plot.
// Subtract the flat-ground response so level tiles keep their authored tint.
float reliefLight(float2 p,float2 inv,float inversePlot) {
    float west=sampleZ(p-float2(1,0),inv), east=sampleZ(p+float2(1,0),inv);
    float north=sampleZ(p-float2(0,1),inv), south=sampleZ(p+float2(0,1),inv);
    float3 normal=normalize(float3(float2(west-east,south-north)*4*inversePlot,1));
    const float3 sun=float3(.36,-.45,.817);
    return .48*(saturate(dot(normal,sun))-sun.z);
}
