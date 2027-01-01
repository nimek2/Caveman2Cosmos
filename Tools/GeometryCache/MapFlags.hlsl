struct Output {
    float4 pos : POSITION;
    float4 tex : TEXCOORD0;
    float4 info : TEXCOORD1;
    float4 primary : COLOR0;
    float4 secondary : COLOR1;
};

#ifdef SURFACE_VERTEX
#include "MapHeight.hlsl"
sampler2D poses : register(s1);
float4 phase : register(c10);

Output main(float4 vertex:POSITION,float4 flag:TEXCOORD0,float4 a:COLOR0,float4 b:COLOR1,float height:TEXCOORD1) {
    Output o;
    float frame=frac(phase.x+dot(flag.xy,float2(.173,.321)))*64;
    float2 uv=float2(vertex.x,(floor(frame)+.5)/64);
    float3 p=tex2Dlod(poses,float4(uv,0,0)).xyz;
    uv.y=frac(uv.y+1./64);
    p=lerp(p,tex2Dlod(poses,float4(uv,0,0)).xyz,frac(frame));

#ifdef HUD_FLAG
    // The flag camera faces +Y and frames 170 units around Z=85.
    float depth=85*phase.z+p.y;
    float y=(p.z-85)*phase.z;
    o.pos=float4(p.x*phase.y,lerp(depth,y,phase.w),(depth-20)*(1000./980),depth);
    o.info=float4(0,0,flag.w,0);
#else
    // Project the map plane back to its centre for wrapped coordinates.
    float2 r=clipMatrix[0].xy, u=clipMatrix[1].xy;
    float2 center=(clipMatrix[1].w*float2(r.y,-r.x)-clipMatrix[0].w*float2(u.y,-u.x))
                  /(r.x*u.y-r.y*u.x);
    float2 tile=flag.xy;
    tile+=floor((center/grid.z-tile)/grid.xy+1)*grid.xy*layout.zw;
    float2 right=normalize(r);
    float2 back=float2(-right.y,right.x);
    float marks=frac(flag.w/64)*64;
    bool offset=marks>=32;
    marks-=offset ? 32 : 0;
    bool white=marks>=16;
    marks-=white ? 16 : 0;
    // FLAG_OFFSET_X and FLAG_OFFSET2_X are fractions of half a plot.
    tile+=offset ? -.4*right-.015*back : -.3335*right;
    float2 xy=(tile-.5*grid.xy)*grid.z;
#ifdef NATIVE_GROUND
    float z=height;
#else
    float z=max(grid.w,ground(tile));
#endif
    float depth=dot(clipMatrix[3],float4(xy,z,1));
    float scale=lerp(.6,1,saturate((depth-666)/2334));
    if (vertex.w<0 && -vertex.w>marks) scale=0;
    xy+=scale*(right*p.x+back*p.y);
    o.pos=mul(clipMatrix,float4(xy,z+scale*p.z,1));
    float state=floor(frac(floor(flag.w/64)*exp2(2*min(vertex.w,-1)))*4);
    o.info=float4(flag.xy/grid.xy,white ? 1 : 0,state);
#endif
    o.tex=float4(vertex.yz,vertex.w,flag.z);
    o.primary=a;
    o.secondary=b;
    return o;
}
#else
sampler2D visibility : register(s0);
sampler2D atlas : register(s1);
float2 cell(float index,float2 uv) {
    // Perspective interpolation can place a constant ID a fraction below
    // a row boundary, e.g. 63.99999 for the animal flag in slot 64.
    index=floor(index+.5);
    return (float2(frac(index/16)*16,floor(index/16))+(2.5+123*saturate(uv))/128)/16;
}
float4 main(Output i):COLOR {
#ifndef NATIVE_GROUND
    float4 fog=tex2D(visibility,i.info.xy);
    clip(fog.b-.5);
#endif
    float2 uv=i.tex.xy;
    float part=i.tex.z;
    if (part<0) {
        float2 d=uv-.5;
        clip(.24-dot(d,d));
        float3 color=i.info.w<.5 ? 1 : i.info.w<1.5 ? float3(.35,1,0) :
                     i.info.w<2.5 ? float3(1,.8,0) : float3(1,.15,.1);
        return float4(color*(1-.32*length(d*2)),1);
    }
    float4 base=tex2D(atlas,cell(part,uv));
#ifdef HUD_FLAG
    // Fixed-size widget. Generated atlas mips blur small single-level decals.
    float4 icon=tex2Dlod(atlas,float4(cell(i.tex.w,uv),0,0));
#else
    clip(base.a-.45);
    float4 icon=tex2D(atlas,cell(i.tex.w,uv));
#endif
    float3 team=lerp(icon.rgb*i.primary.rgb,i.secondary.rgb,icon.a);
    if (abs(frac(part/3)-1./3)<.1)
        base.rgb*=lerp(team,icon.rgb,i.info.z);
#ifdef HUD_FLAG
    // The native widget blends its fringe into a transparent target
    // before compositing it onto the HUD.
    clip(base.a-1./255);
    return float4(base.rgb,base.a*base.a);
#else
    return float4(base.rgb,1);
#endif
}
#endif
