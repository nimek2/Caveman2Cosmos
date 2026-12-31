// For each active farm, rasterise one sample per catalogue leaf.
// Pass 1 validates the entire footprint on the height grid. Pass 2 resolves
// overlaps against those dry candidates, without ordering dependencies.
float4 atlas : register(c0); // inverse columns, inverse rows, map width, height
float4 terrain : register(c1); // inverse height texture, wrap
float4 plane : register(c2);

sampler2D shapes : register(s1);
sampler2D valid : register(s2);

float4 footprint(float i,float j) { return tex2Dlod(shapes,float4((float2(i,j)+.5)*atlas.xy,0,0)); }
float4 plot(float i,float j) { return tex2Dlod(valid,float4((float2(i,j)+.5)*atlas.xy,0,0)); }

#ifdef CHECK_SHORE
#include "MapSample.hlsl"
bool dry(float2 at) {
    at=lerp(at,frac(at/atlas.zw)*atlas.zw,terrain.zw);
    if (any(at<0) || any(at>=atlas.zw)) return false;
    float2 g=(float2(at.x,atlas.w-at.y)+.5)*8;
    float2 p=floor(g),f=g-p;
    float z=sampleZ(p,terrain.xy)*(1-max(f.x,f.y))+sampleZ(p+1,terrain.xy)*min(f.x,f.y);
    z+=sampleZ(p+(f.x>f.y?float2(1,0):float2(0,1)),terrain.xy)*abs(f.x-f.y);
    return z>=plane.x;
}
float4 main(float2 pos:VPOS):COLOR0 {
    if (pos.x>=footprint(0,pos.y).z) return 0;
    float4 a=footprint(pos.x+1,pos.y);
    if (!a.z) return 0;
    float4 origin=footprint(0,pos.y);
    float address=floor(origin.w/16)+pos.x;
    float banks=fmod(origin.w,16);
    float4 leaf=tex2Dlod(valid,float4((float2(fmod(address,1024),floor(address/1024))+.5)*float2(1./1024,plane.z),0,0));
    float4 bits=float4(.5,.25,.125,.0625);
    if (any((frac(floor(leaf.w/8)*bits)>=.5) && (frac(banks*bits)>=.5))) return 0;
    float2 tile=origin.xy+.5;
    [loop] for (int i=0;i<4;++i) {
        float2 uv=abs(a.zw)*float2(fmod(i,2) ? .8 : -.8,i>=2 ? .8 : -.8);
        if (a.z<0) uv=.70710678*float2(uv.x-uv.y,uv.x+uv.y);
        if (!dry(tile+a.xy+uv)) return 0;
    }
    return a;
}
#else
sampler2D sites : register(s0);
float4 info(float2 tile) { return tex2Dlod(sites,float4((tile+.5)/atlas.zw,0,0)); }
bool overlaps(float4 a,float4 b,float2 offset) {
    float2 d=a.xy-b.xy-offset;
    bool rot=a.z<0,other=b.z<0;
    float2 u=abs(a.zw),v=abs(b.zw);
    float r=.70710678*(u.x+u.y),s=.70710678*(v.x+v.y);
    if ((!rot || !other) && any(abs(d)>=(rot?r.xx:u)+(other?s.xx:v))) return false;
    return (!rot && !other) || all(abs(float2(d.x+d.y,d.y-d.x))*.70710678<(rot?u:r.xx)+(other?v:s.xx));
}
float4 main(float2 pos:VPOS):COLOR0 {
    float4 a=plot(pos.x,pos.y);
    if (!a.z) return 0;
    float2 tile=footprint(0,pos.y).xy;
    float r=dot(a.xy,a.xy);
    [loop] for (int i=0;i<9;++i) {
        float y=floor((i+.25)/3);
        float2 offset=float2(i-3*y,y)-1;
        float4 b=info(tile+offset);
        if (b.x && i!=4) {
            float row=b.x-1;
            if (b.w && overlaps(a,float4(0,0,.5,.5),offset)) return 0;
            [loop] for (int k=0;k<b.z;++k)
                if (overlaps(a,footprint(plane.y+k,row),offset)) return 0;
            float2 target=footprint(0,row).xy;
            bool later=tile.y>target.y || (tile.y==target.y && tile.x>target.x);
            [loop] for (int j=0;j<b.y;++j) {
                float4 q=plot(j,row);
                float d=dot(q.xy,q.xy);
                if (q.z && (r>d || (r==d && later)) && overlaps(a,q,offset)) return 0;
            }
        }
    }
    return a;
}
#endif
