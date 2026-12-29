row_major float4x4 clipMatrix : register(c0);
float4 worldX : register(c4);
float4 worldY : register(c5);
float4 worldZ : register(c6);
float4 grid : register(c7);
float4 layout : register(c8);
float4 material : register(c9);
sampler2D heights : register(s0);

float sampleZ(float2 p) {
    float word = floor((p.x+0.5)/3);
    float lane = p.x-3*word;
    float factor = lane==0 ? 1 : (lane==1 ? 1.0/256 : 1.0/65536);
    float2 uv = (float2(word,p.y)+0.5)*layout.xy;
    float value = tex2Dlod(heights,float4(uv,0,0)).x;
    return frac(floor(value*factor)/256)*256;
}

float ground(float2 tile) {
    float2 fog=tile/grid.xy;
    float2 sampleTile = lerp(tile,frac(fog)*grid.xy,layout.zw);
    float2 g = (float2(sampleTile.x, grid.y-sampleTile.y)+0.5)*8;
    float2 cell = floor(g);
    float2 f = g-cell;
    // Height rows run north to south, splitting each quad on the NW-SE diagonal.
    float flip = f.x>f.y ? 1 : 0;
    float2 step = float2(1,-1)*(1-2*flip);
    float2 p = cell+float2(flip,1-flip);
    f = (g-p)*step;
    float z = sampleZ(p);
    z += (sampleZ(p+float2(step.x,0))-z)*f.x + (sampleZ(p+float2(0,step.y))-z)*f.y;
    return z;
}
