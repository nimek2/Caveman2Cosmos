row_major float4x4 clipMatrix : register(c0);
float4 worldX : register(c4);
float4 worldY : register(c5);
float4 worldZ : register(c6);
float4 grid : register(c7);
float4 layout : register(c8);
float4 material : register(c9);
#include "MapSample.hlsl"

float siteLight(float2 tile) {
    float2 sampleTile=lerp(tile,frac(tile/grid.xy)*grid.xy,layout.zw);
    float2 p=floor((float2(sampleTile.x,grid.y-sampleTile.y)+.5)*8+.5);
    return 1+reliefLight(p,layout.xy,1/grid.z);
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
    float z = sampleZ(p,layout.xy);
    z += (sampleZ(p+float2(step.x,0),layout.xy)-z)*f.x + (sampleZ(p+float2(0,step.y),layout.xy)-z)*f.y;
    return z;
}
