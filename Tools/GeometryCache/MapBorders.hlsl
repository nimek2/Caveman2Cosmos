// The same immutable patches and height samples as MapGround. Nothing
// about a cultural border, even at a river mouth, changes the grid.
#ifdef SURFACE_VERTEX
#include "MapSample.hlsl"
row_major float4x4 clipMatrix : register(c0);
float4 worldX : register(c4);
float4 worldY : register(c5);
float4 worldZ : register(c6);
float4 grid : register(c7);
float4 invHeight : register(c8);

void main(float3 xyz:POSITION, float2 origin:TEXCOORD0, out float4 pos:POSITION, out float2 tile:TEXCOORD0,out float light:TEXCOORD1) {
    float2 limit=.5*grid.xy*grid.z;
    float2 xy=clamp(origin+xyz.xy,-limit,limit);
    tile=xy/grid.z+grid.xy*.5;
    float2 p=floor((float2(tile.x,grid.y-tile.y)+.5)*8+.5);
    light=1+.35*reliefLight(p,invHeight.xy,1/grid.z);
    float z=max(64,sampleZ(p,invHeight.xy))+.025*grid.z;
    pos=mul(clipMatrix,float4(xy-float2(worldX.w,worldY.w),z-worldZ.w,1));
}
#else
#include "MapFog.hlsl"
sampler2D surface : register(s0);
sampler2D network : register(s1);
sampler2D sheets : register(s2);
sampler2D masks : register(s3);
sampler2D palette : register(s4);
float4 inv : register(c0);

float4 cell(float2 uv) {
    return floor(tex2Dlod(surface,float4(uv,0,0))*255+.5);
}

void candidate(float id,float4 owners,float4 sea,float river,float2 uv,inout float best,inout float player) {
    float4 same=1-step(.5,abs(owners-id));
    float mask=dot(same,float4(1,2,4,8));
    float sheet=river ? river : step(.5,dot(same,sea));
    float2 at=float2(frac(sheet*.5)*32+mask,floor(sheet*.5));
    float alpha=tex2Dlod(masks,float4((at+uv)/float2(32,16),0,0)).r;
    if (id>0 && alpha>best) { best=alpha; player=id; }
}

float4 main(float2 tile:TEXCOORD0,float light:TEXCOORD1) : COLOR0 {
    float2 corner=floor(tile+.5);
    float2 nw=(corner+float2(-.5,.5))*inv.xy;
    float4 a=cell(nw),b=cell(nw+float2(inv.x,0));
    float4 c=cell(nw+float2(inv.x,-inv.y)),d=cell(nw-float2(0,inv.y));
    float4 state=float4(a.b,b.b,c.b,d.b);
    float4 visible=step(128,state);
    float4 owners=state-128*visible;
    [branch] if (all(owners==owners.x)) return 0;

    // The network texture stores the model ID and clockwise rotation
    // selected for this exact river, including deltas and wrapped copies.
    float code=frac(tex2Dlod(network,float4(nw,0,0)).r/4096)*4096;
    float model=floor(code*.25);
    float turn=code-4*model;
    float river=floor(tex2Dlod(sheets,float4((model+.5)/1024,.5,0,0)).r*255+.5);
    float4 sea=step(16,float4(a.g,b.g,c.g,d.g));
    float2 q=tile-corner;
    float2 t=smoothstep(0,1,q+.5);
    float4 weights=float4(1-t.x,t.x,t.x,1-t.x)*float4(t.y,t.y,1-t.y,1-t.y);
    float known=dot(weights,step(16,float4(a.r,b.r,c.r,d.r)));
    [branch] if (fogClock.x>=0) {
        float4 shade=float4(fogShade(a/255,nw),fogShade(b/255,nw+float2(inv.x,0)),
                            fogShade(c/255,nw+float2(inv.x,-inv.y)),fogShade(d/255,nw-float2(0,inv.y)));
        // Fade each contribution before mixing. Settled neighbours must
        // give the same edge even when another plot is animating.
        known=dot(weights,saturate(shade/fogClock.w));
        visible=saturate((shade-fogClock.w)/(1-fogClock.w));
    }
    float fog=known*lerp(.55,1,dot(weights,visible));
    [branch] if (engineFog()) fog=engineShade(tile*inv.xy);
    if (turn>=2) { q=-q; owners=owners.zwxy; sea=sea.zwxy; }
    if (frac(turn*.5)>.25) { q=float2(-q.y,q.x); owners=owners.yzwx; sea=sea.yzwx; }
    float2 uv=clamp(float2(q.x,-q.y)+.5,.5/128,1-.5/128);
    float best=0,player=0;
    candidate(owners.x,owners,sea,river,uv,best,player);
    candidate(owners.y,owners,sea,river,uv,best,player);
    candidate(owners.z,owners,sea,river,uv,best,player);
    candidate(owners.w,owners,sea,river,uv,best,player);
    float3 color=tex2Dlod(palette,float4((player+.5)/128,.5,0,0)).rgb;
    float stroke=smoothstep(.6,.95,best);
    return float4(color*lerp(1,.85,stroke)*fog*light,best*lerp(1,.95,stroke)*known);
}
#endif
