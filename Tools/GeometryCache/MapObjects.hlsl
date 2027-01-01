#ifdef SURFACE_VERTEX
#include "MapHeight.hlsl"
#include "MapPatch.hlsl"
float4 poseTime : register(c10);
float4 bindSpace : register(c11); // OBJ2 coordinates to authored plot space
float4 animalClip : register(c12); // first row, reciprocal height, rate, seconds
sampler2D poses : register(s1);
sampler2D footprints : register(s2);
sampler2D network : register(s3);

struct Varying {
    float4 position : POSITION;
    float4 tex : TEXCOORD0;
    float2 fog : TEXCOORD1;
    float2 shade : TEXCOORD2;
};

float4 project(float2 tile,float z) {
    float2 xy = (tile-.5*grid.xy)*grid.z-float2(worldX.w,worldY.w);
    return mul(clipMatrix,float4(xy,z-worldZ.w,1));
}

// Invert the same quarter turn used by the ground mesh. A mask is indexed
// in NIF space, at the trunk, so a collision suppresses the entire tree.
float covered(float ref,float2 local) {
    float model = floor(ref*.25);
    float turn = ref-4*model;
    if (turn==1 || turn==3) local=float2(-local.y,local.x);
    if (turn>=2) local=-local;
    float2 p = clamp(floor((local+.5)*64),0,63);
    float row = floor(model/16);
    float word = floor(p.x/16);
    float2 uv = (float2(4*(model-16*row)+word,64*row+p.y)+.5)*float2(1./64,poseTime.z);
    float bits = tex2Dlod(footprints,float4(uv,0,0)).x;
    return frac(floor(bits*exp2(16*word-p.x))*.5)*2;
}

Varying tree(float4 v,float2 uv,float4 placement,float2 root) {
    Varying o;
    [branch] if (v.w<0) {
        // IcePack is half-tiled at sea level, with submerged edges.
        float3 local=v.xyz/(128*180.);
        float2 tile=placement.xy+local.xy;
        o.position=project(tile,poseTime.w+grid.z*local.z);
        o.tex=float4(uv,0,0);
        o.fog=tile/grid.xy;
        o.shade=float2((-v.w/1024)*siteLight(tile),1);
        return o;
    }
    float2 offset=root/(128*180.);
    float2 trunk=placement.xy+offset;
    // Roads are centred on plots, rivers on their SE corners. Sample the
    // neighbouring model too when a tree extends beyond its parent group.
    float2 center=floor(trunk)+.5;
    float2 corner=floor(trunk+.5);
    float a=tex2Dlod(network,float4(center/grid.xy,0,0)).x;
    float b=tex2Dlod(network,float4((corner+float2(-.5,.5))/grid.xy,0,0)).x;
    float hide=covered(floor(a/4096),trunk-center)+covered(b-4096*floor(b/4096),trunk-corner);
    float slot=offset.y>0 ? (offset.x<0?1:2) : (offset.x<0?8:4);
    // Four 6-bit XML tree cuts, in pairs of world units. Zero inherits
    // the regular clearing and one explicitly keeps the tree.
    float code=fmod(floor(placement.z/pow(slot,6)),64);
    float radius=code>0 ? (code-1)/90 : (frac(floor(placement.w/slot)*.5)>0 ? .24 : 0);
    if (distance(trunk,center)<radius) hide=1;
    float3 local=v.xyz/(128*180.);
    // Bending is zero at the trunk and grows towards the crown.
    float wave=sin(6.2831853*(poseTime.y*13/64+dot(trunk,float2(.09,.13))));
    local.xy+=float2(.07,.035)*wave*local.z*local.z;
    float z=ground(trunk)+local.z*grid.z;
    o.position=hide>.5 ? float4(0,0,-1,1) : project(placement.xy+local.xy,z);
    o.tex=float4(uv,0,0);
    o.fog=trunk/grid.xy;
    o.shade=float2((.88+.18*saturate(local.z*4))*siteLight(trunk),1);
    return o;
}

Varying treeVS(float4 v : POSITION, float2 uv : TEXCOORD0, float4 placement : TEXCOORD1,
               float2 root : TEXCOORD3,float patchId:TEXCOORD6) {
    [branch] if (!patchVisible(patchId)) { Varying skip=(Varying)0; skip.position=float4(0,0,-1,1); return skip; }
    return tree(v,uv,placement,root);
}

float4 meshLayout : register(c11);
float4 fetch(float i) {
    return tex2Dlod(poses,float4((float2(fmod(i,1024),floor(i/1024))+.5)*float2(1./1024,meshLayout.y),0,0));
}
Varying groveVS(float index:POSITION,float4 site:TEXCOORD1,float patchId:TEXCOORD6) {
    [branch] if (!patchVisible(patchId)) { Varying skip=(Varying)0; skip.position=float4(0,0,-1,1); return skip; }
    Varying hidden=(Varying)0;
    hidden.position=float4(0,0,-1,1);
    float4 q=tex2Dlod(network,float4((site.xy+float2(-.5,.5))/grid.xy,0,0));
    float pair=site.z>1 ? q.z : q.y;
    float id=site.z==0 || site.z==2 ? fmod(pair,4096) : floor(pair/4096);
    float4 shape=fetch(meshLayout.x+id-1);
    if (!id || index>=shape.y) return hidden;
    float k=shape.x+index;
    float4 tri=fetch(floor(k/4));
    k=fmod(k,4);
    float address=shape.z+2*dot(tri,float4(k==0,k==1,k==2,k==3));
    float4 v=fetch(address),extra=fetch(address+1);
    return tree(v,extra.zw,float4(site.xy,q.w,15),extra.xy);
}

float3 posed(float4 v,float frame,float row) {
    float2 p=float2((frame*3+.5)/192,row);
    float4 a=tex2Dlod(poses,float4(p,0,0));
    float4 b=tex2Dlod(poses,float4(p+float2(1./192,0),0,0));
    float4 c=tex2Dlod(poses,float4(p+float2(2./192,0),0,0));
    return float3(dot(a,v),dot(b,v),dot(c,v));
}

Varying resource(float4 v,float2 uv,float4 placement,bool rigid) {
    Varying o;
    float value=abs(v.w);
    float alpha=floor(value/16384);
    value-=alpha*16384;
    float effect=floor(value/2048);
    value-=effect*2048;
    float tile=floor(value*.5);
    float light=value-2*tile;
    float opacity=v.w<0 ? alpha/31 : 1;
    float wave=sin(6.2831853*(poseTime.y*17/64+placement.w));
    if (effect==2) {uv.y+=.04*wave;opacity*=.81+.42*wave;}
    if (effect==3) {uv.y+=.055*wave;opacity*=.68+.55*wave;}
    if (effect==4) {uv+=float2(.03*wave,.035*sin(poseTime.y+placement.w));light*=1+.19*wave;}
    if (effect==5) {uv.y+=poseTime.y*9/64;opacity*=1.12+.24*wave;}
    float2 delta=v.xy*placement.z;
    float2 anchor=placement.xy+(rigid?0:delta*(1-.75*saturate(v.z*5)));
    float z=ground(anchor)+(v.z*placement.z+.012)*grid.z;
    o.position=project(placement.xy+delta,z);
    float row=floor(tile/16);
    o.tex=float4(uv,tile-row*16,row);
    o.fog=placement.xy/grid.xy;
    o.shade=float2(light*siteLight(placement.xy),opacity);
    return o;
}

void bonusPlacement(inout float4 site,out float worked) {
    // Negative scale denotes a dynamic resource. Use the map for the
    // worked clip, phase and city offset, independently of the camera.
    float4 a=tex2Dlod(footprints,float4(site.xy/grid.xy,0,0));
    float city=fmod(floor(a.y/1024),2);
    float improved=fmod(floor(a.y/256),2);
    worked=improved*fmod(floor(a.y/512),2);
    float2 cell=floor(site.xy);
    site.xy+=city*float2(.31,-.3);
    site.z=1-.65*city;
    site.w=frac(dot(cell,float2(37,71))/128);
}

Varying resourceVS(float4 v : POSITION,float2 uv : TEXCOORD0,float4 placement : TEXCOORD1,float patchId:TEXCOORD6) {
    [branch] if (!patchVisible(patchId)) { Varying skip=(Varying)0; skip.position=float4(0,0,-1,1); return skip; }
    float worked;
    if (placement.z<0) bonusPlacement(placement,worked);
    v.xyz=v.xyz*bindSpace.w+bindSpace.xyz;
    return resource(v,uv,placement,false);
}

// KFM clips share a 64-frame palette. Interpolate two adjacent poses with
// up to four bone influences. Idle and worked clips occupy consecutive rows.
Varying animalVS(float4 v : POSITION,float2 uv : TEXCOORD0,float4 placement : TEXCOORD1,
                 float worked : TEXCOORD2,float4 bones : TEXCOORD3,
                 float4 weights : TEXCOORD4,float4 rates : TEXCOORD5,float patchId:TEXCOORD6) {
    [branch] if (!patchVisible(patchId)) { Varying skip=(Varying)0; skip.position=float4(0,0,-1,1); return skip; }
    if (placement.z<0) bonusPlacement(placement,worked);
    float cycle=animalClip.y>0 ? animalClip.z*animalClip.w : poseTime.y*lerp(rates.x,rates.y,worked)/64;
    float frame=frac(cycle+placement.w)*64;
    float next=floor(frame)==63 ? 0 : floor(frame)+1;
    if (weights.x>0) {
        float3 sum=0;
        [loop] for (int i=0;i<4;++i) {
            if (weights.x==0) break;
            float row=animalClip.y>0 ? (3*bones.x+animalClip.x)*animalClip.y
                                     : (2*bones.x+worked+.5)*poseTime.x;
            float4 point4=float4(v.xyz,1);
            sum+=weights.x*lerp(posed(point4,floor(frame),row),posed(point4,next,row),frac(frame));
            weights=weights.yzwx;
            bones=bones.yzwx;
        }
        v.xyz=sum;
    } else v.xyz=v.xyz*bindSpace.w+bindSpace.xyz;
    if (rates.w>0) v.w-=sign(v.w)*2048*fmod(floor(abs(v.w)/2048),8);
    Varying o=resource(v,uv,placement,true);
    if (rates.w>0) {
        float row=1-(rates.w-.5)*poseTime.x;
        float4 a=tex2Dlod(poses,float4((floor(frame)+.5)/192,row,0,0));
        float4 b=tex2Dlod(poses,float4((next+.5)/192,row,0,0));
        float4 curve=lerp(a,b,frac(frame));
        o.shade*=lerp(curve.xy,curve.zw,worked);
    }
    return o;
}
#else
#include "MapFog.hlsl"
sampler2D fogMap : register(s0);
sampler2D image : register(s1);
float4 style : register(c0);
float4 objectPS(float4 tex:TEXCOORD0,float2 fog:TEXCOORD1,float2 shade:TEXCOORD2) : COLOR0 {
    float4 state=tex2D(fogMap,fog);
    clip(state.r-15.5/255);
    // Derivatives before wrapping, as in FarmMesh::plotColor. Inset only
    // half a texel of the coarser mip participating in trilinear filtering.
    float2 dx=ddx(tex.xy),dy=ddy(tex.xy);
    float footprint=max(dot(dx,dx),dot(dy,dy));
    float edge=footprint>1./1024 ? .5/16 : footprint>1./4096 ? .5/32 : .5/64;
    float2 uv=style.x ? (tex.zw+clamp(frac(tex.xy),edge,1-edge))/16 : tex.xy;
    float scale=style.x ? 1./16 : 1.;
    float4 base=tex2Dgrad(image,uv,dx*scale,dy*scale);
    base.rgb*=shade.x*fogShade(state,fog);
    base.a*=shade.y;
    return base;
}
#endif
