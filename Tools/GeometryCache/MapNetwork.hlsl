// Resolve all network variants once when the route/river mask changes.
// The red component has the same packed references used by trees and borders.
sampler2D tiles : register(s0);
sampler2D variants : register(s1);
float4 dims : register(c0);  // reciprocal extent, reciprocal table height, flood enabled


float4 tile(float2 xy) { return tex2Dlod(tiles,float4((xy+.5)*dims.xy,0,0)); }
float2 entry(float i) {
    return tex2Dlod(variants,float4((float2(fmod(i,256),floor(i/256))+.5)*float2(1./256,dims.z),0,0)).xy;
}
float2 pick(float slot,float seed) {
    float2 range=entry(slot);
    float count=max(1,range.y);
    float index=seed-count*floor((seed+.25)/count);
    return range.y>0 ? entry(range.x+index) : 0;
}
float4 unpack4(float x) {
    return floor(frac(x*float4(.5,.25,.125,.0625))*2);
}
float isRail(float t) { return t==5 || (t>=7 && t<=11); }

float4 main(float2 p:VPOS) : COLOR0 {
    float4 a=tile(p);
    if (a.x+a.y==0) return 0;
    float4 e=tile(p+float2(1,0)), s=tile(p+float2(0,-1)), se=tile(p+float2(1,-1));
    float seed=floor(a.w/128);
    float packed=0, direction=1, spans=0;
    [branch] if (a.y>0) {
        float4 state=float4(a.w,e.w,se.w,s.w);
        float4 weights=float4(1,2,4,8);
        float sea=dot(floor(frac(state/32)*2),weights);
        float2 river=pick(16*sea+a.y,floor((seed+.25)/48));
        packed=river.x;
        float flow=fmod(a.w,16);
        if (flow>0 && river.y>0 && dot(unpack4(flow),unpack4(river.y))==0) direction=-1;
        float turn=fmod(river.x,4);
        float4 scale=float4(1,.5,.25,.125);
        float wet=dot(floor(frac(state/128)*2),weights);
        float rotate=dot(scale,float4(turn==0,turn==1,turn==2,turn==3));
        float idx=fmod(floor(17*wet*rotate),16);
        direction*=1+2*turn+((dims.w && wet) ? 8*(1+entry(3328+idx).x) : 0);
    }
    [branch] if (a.x>0 && a.x<=12) {
        float4 n=tile(p+float2(0,1)), w=tile(p+float2(-1,0));
        float4 ne=tile(p+float2(1,1)), nw=tile(p+float2(-1,1)), sw=tile(p+float2(-1,-1));
        // E, NE, N, NW, W, SW, S, SE. Test shared edges against the
        // owner of the crossing, even when only one bank carries rails.
        float4 side=float4(e.x,n.x,w.x,s.x),diag=float4(ne.x,nw.x,sw.x,se.x);
        float4 sideRail=(side==5 || (side>=7 && side<=11));
        float4 diagRail=(diag==5 || (diag>=7 && diag<=11));
        float4 edge=floor(frac(a.z*float4(.25,.0625,.015625,.00390625))*4);
        float4 opp=floor(frac(float4(w.z,sw.z,s.z,nw.z)*float4(.015625,.0625,.25,.00390625))*4);
        float4 straight=float4(edge.z,edge.x,opp.x,opp.z);
        float4 angle=float4(edge.y,opp.w,opp.y,edge.w);
        float rail=isRail(a.x);
        float4 links=(side>0 && (!rail || sideRail || straight>0));
        float4 diagonal=(diag>0 && (!rail || diagRail || angle>0));
        float4 same=(side>0 && sideRail==rail);
        float4 elbow=(diagonal && diagRail==rail && same && same.yzwx && float4(n.y,nw.y,w.y,a.y)==0);
        float4 isolated=(side==0 && side.yzwx==0);
        links*=1-max(elbow,elbow.wxyz);
        diagonal*=max(elbow,isolated);
        float mask=dot(links+2*diagonal,float4(1,4,16,64));
        packed+=4096*pick(256*a.x+mask,seed-48*floor((seed+.25)/48)).x;
        float4 railSpan=rail*float4(sideRail.y,diagRail.x,sideRail.x,diagRail.w);
        float4 modes=(edge==1 ? 1+railSpan : (edge>1 ? 3 : 0));
        spans=dot(modes*float4(links.y,diagonal.x,links.x,diagonal.w),float4(1,4,16,64));
    }
    return float4(packed,direction,spans,0);
}
