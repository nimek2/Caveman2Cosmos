// The terrain stream contains local XYZ. Reuse the exact BtS clip transform.
#ifdef SURFACE_VERTEX
#include "MapSample.hlsl"
float4 invHeight : register(c8);
row_major float4x4 clipMatrix : register(c0);
float4 worldX : register(c4);
float4 worldY : register(c5);
float4 grid : register(c7);

void main(float3 local : POSITION, float2 origin : TEXCOORD0, out float4 position : POSITION, out float2 tile : TEXCOORD0) {
    float4 p = float4(local,1);
    tile = float2(dot(worldX,p),dot(worldY,p))*grid.x + grid.yz;
    if (grid.w>0) {
        p.xy=clamp(origin+local.xy,-grid.yz/grid.x,grid.yz/grid.x);
        tile=p.xy*grid.x+grid.yz;
        p.z=sampleZ(floor((float2(tile.x,2*grid.z-tile.y)+.5)*8+.5),invHeight.xy);
    }
    position = mul(clipMatrix,p);
}
#else
#include "MapFog.hlsl"
sampler2D mapData : register(s0);
float4 params : register(c0); // inverse dimensions, elapsed animation phase

float4 bits(float n) {
    return fmod(floor(n*float4(1,0.5,0.25,0.125)),2);
}

// Ground routes use the remembered type at each plot centre. Evaluate the
// eight connections on the GPU. Omit diagonals with an intermediate road.
float link(float2 pos) {
    return step(0.5/255,tex2D(mapData,pos*params.xy).a);
}

float4 road(float2 tile, float style, float aa, float river) {
    float2 center = floor(tile)+0.5;
    float2 p = tile-center;
    float4 adj = float4(link(center+float2(-1,0)),link(center+float2(0,1)),
                        link(center+float2(1,0)),link(center+float2(0,-1)));
    float4 diag = float4(link(center+float2(-1,1)),link(center+float2(1,1)),
                         link(center+float2(1,-1)),link(center+float2(-1,-1)));
    diag *= (1-adj)*(1-adj.yzwx);
    float4 axis = float4(-p.x,p.y,p.x,-p.y);
    float4 slant = (axis+axis.yzwx)*0.70710678;
    float4 v = p.yxyx;
    float4 side = (axis-axis.yzwx)*0.70710678;
    float railway = max(1-step(0.5,abs(style-5)),step(6.5,style));
    float highway = 1-step(0.5,abs(style-6));
    float paved = step(3.5,style);
    float4 curve = sin(saturate(axis*2)*1.5707963);
    v -= float4(0.064,-0.072,0.064,-0.072)*curve*curve*(1-0.5*paved)*(1-railway)*(1-highway);
    float4 u = min(axis,0);
    float4 d = v*v+u*u+2*(1-adj);
    u = min(slant,0);
    float4 q = side*side+u*u+2*(1-diag);
    float4 pair = min(d,q);
    float nearest = min(min(pair.x,pair.y),min(pair.z,pair.w));
    float dist = sqrt(min(nearest,dot(p,p)));
    float s = dot(step(d,nearest),axis)+dot(step(q,nearest),slant);
    float width = 0.021+0.005*min(style,4)+0.013*highway+0.008*railway+0.012*river;
    float alpha = 1-smoothstep(width-aa,width+aa,dist);
    float grain = sin(tile.x*195+tile.y*211)*sin(tile.x*131-tile.y*192);
    float3 dirt = lerp(float3(0.52,0.36,0.21),float3(0.72,0.58,0.36),saturate(style/3));
    float3 base = lerp(dirt,float3(0.41,0.385,0.34),paved);
    base = lerp(base,float3(0.30,0.305,0.30),highway);
    base += 0.043*grain;
    float marks = (1-smoothstep(0.002,0.006+aa,dist))*smoothstep(-0.4,0.15,cos(62.832*s));
    base += highway*marks*float3(0.56,0.50,0.36);
    float ties = smoothstep(-0.1,0.35,cos(100.531*s));
    float track = 1-smoothstep(0.002,0.006+aa,abs(dist-0.02));
    float3 rail = float3(0.31,0.28,0.235)-0.115*ties+track*float3(0.43,0.45,0.47);
    base = lerp(base,rail,railway);
    float3 verge = lerp(float3(0.225,0.168,0.108),float3(0.145,0.127,0.099),river);
    base = lerp(base,verge,smoothstep(width-0.014-aa,width+aa*0.3,dist));
    return float4(base,alpha*lerp(0.83,1.0,max(paved,river)));
}

float4 main(float2 tile : TEXCOORD0) : COLOR {
    float4 plot = tex2D(mapData,(floor(tile)+0.5)*params.xy);
    float2 corner = floor(tile+0.5);
    float2 p = tile-corner;
    float2 masks = floor(tex2D(mapData,(corner+float2(-0.5,0.5))*params.xy).rg*255+0.5);
    float4 arms = bits(masks.x);
    float4 flow = 2*bits(masks.y)-1;
    // Left, up, right, down. The same bend extends through both halves
    // of a crossing. Taper lateral displacement to zero at each junction.
    float4 along = float4(-p.x,p.y,p.x,-p.y);
    float4 crossStream = p.yxyx;
    float4 bend = saturate(along)*2;
    crossStream -= bend*bend*(3-2*bend)*float4(0.093,-0.083,0.093,-0.083);
    float4 d = crossStream*crossStream + min(along,0)*min(along,0) + 2*(1-arms);
    float nearest = min(min(d.x,d.y),min(d.z,d.w));
    float4 pick = step(d,nearest);
    float s = dot(pick,along*flow);
    float t = dot(pick,crossStream);
    float dist = sqrt(nearest);
    float radius = 0.079+0.007*sin(s*12.56637)+0.003*sin(s*37.69911);
    float aa = clamp(fwidth(tile.x)*0.8,0.002,0.035);
    float edge = dist-radius;
    float alpha = 1-smoothstep(0.016-aa,0.016+aa,edge);
    float ripples = sin(75.398*s+9*sin(t*60)+params.z*2) *
                    sin(31.416*s-58*t+params.z);
    float foam = pow(saturate(0.47+0.53*ripples),5);
    float3 water = lerp(float3(0.075,0.246,0.330),float3(0.183,0.436,0.455),
                        saturate(0.20+dist*8+0.24*ripples));
    water += float3(0.22,0.32,0.33)*foam;
    float3 shore = lerp(float3(0.52,0.49,0.32),float3(0.25,0.26,0.13),smoothstep(0.0,0.016,edge));
    float3 color = lerp(water,shore,smoothstep(-aa,aa,edge));
    float4 path = road(tile,floor(plot.a*255+0.5),aa,alpha);
    path.a *= step(0.5/255,plot.a);
    float opacity = alpha + path.a*(1-alpha);
    clip(min(plot.r-15.5/255,opacity-0.004));
    float3 composite = (color*alpha*(1-path.a)+path.rgb*path.a)/max(opacity,0.001);
    return float4(composite*fogShade(plot,(floor(tile)+.5)*params.xy),opacity);
}
#endif
