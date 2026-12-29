// Material constants come from NiTextureTransformController and NiTexturingProperty.
#ifdef SURFACE_VERTEX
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

void main(float3 v : POSITION, float2 uv : TEXCOORD0, float4 tint : COLOR0,
          float4 placement : TEXCOORD1, float direction : TEXCOORD2,
          out float4 position : POSITION, out float4 tex : TEXCOORD0,
          out float2 fog : TEXCOORD1, out float4 color : COLOR0) {
    float2 rotated = v.xy*placement.z + float2(v.y,-v.x)*placement.w;
    float2 tile = placement.xy + rotated/180;
    fog = tile/grid.xy;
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
    float2 xy = (tile-0.5*grid.xy)*grid.z - float2(worldX.w,worldY.w);
    position = mul(clipMatrix,float4(xy,z+v.z*grid.z/180+2+0.5*material.z-worldZ.w,1));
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
    if (material.z==1) base.rgb = saturate(2*base.rgb*tex2D(detailMap,tex.zw).rgb);
    base.rgb *= lerp(0.49,1.0,state.b);
    return base;
}
#endif
