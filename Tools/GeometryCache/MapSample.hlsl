sampler2D heights : register(s0);

float sampleZ(float2 p,float2 inv) {
    float word = floor((p.x+0.5)/3);
    float lane = p.x-3*word;
    float factor = lane==0 ? 1 : (lane==1 ? 1.0/256 : 1.0/65536);
    float2 uv = (float2(word,p.y)+0.5)*inv;
    float value = tex2Dlod(heights,float4(uv,0,0)).x;
    return frac(floor(value*factor)/256)*256;
}
