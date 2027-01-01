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
float4 coinRows : register(c11);
float4 coinPivot : register(c12);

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
    // Project the centre ray back to the eye for upright NiBillboardNodes.
    float3 ray=cross(clipMatrix[0].xyz,clipMatrix[1].xyz);
    float2 eye=center-ray.xy*((dot(clipMatrix[3].xy,center)+clipMatrix[3].w)/dot(clipMatrix[3].xyz,ray));
    float marks=frac(flag.w/64)*64;
    bool offset=marks>=32;
    marks-=offset ? 32 : 0;
    bool white=marks>=16;
    marks-=white ? 16 : 0;
    // BtS offsets the flag on the world axes before facing the billboard.
    tile+=offset ? float2(-.4,-.015) : float2(-.3335,0);
    float2 xy=(tile-.5*grid.xy)*grid.z;
#ifdef NATIVE_GROUND
    float z=height;
#else
    float z=max(grid.w,ground(tile));
#endif
    float scale=phase.y;
    bool leader=marks>=8;
    marks-=leader ? 8 : 0;
    if (vertex.w < -7 ? !leader : -vertex.w>marks) scale=0;
    float2 pivot=vertex.w<0 ? coinPivot.xy : 0;
    xy+=scale*pivot;
    float2 dir=xy-eye;
    float2 right=normalize(float2(dir.y,-dir.x));
    float2 back=float2(-right.y,right.x);
    p.xy-=pivot;
    xy+=scale*(right*p.x+back*p.y);
    o.pos=mul(clipMatrix,float4(xy,z+scale*p.z,1));
    if (vertex.w<0 && vertex.w>=-7) {
        float state=floor(frac(floor(flag.w/64)*exp2(2*vertex.w))*4);
        vertex.z+=state<1 ? coinRows.x : state<2 ? coinRows.y : state<3 ? coinRows.z : coinRows.w;
    }
    o.info=float4(flag.xy/grid.xy,white ? 1 : 0,vertex.w < -7 ? coinPivot.w : coinPivot.z);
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
#ifndef HUD_FLAG
    if (part<0) {
        float4 coin=tex2D(atlas,uv);
        clip(coin.a-i.info.w);
        return coin;
    }
#endif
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
