// The R channel stores explored + river arms. B has visibility in its
// high bit and (optionally) a remembered owner below it. Sample texel
// centres with point filtering so neither field leaks across a border.
float fogAt(sampler2D mask,float2 at) {
    float4 state=tex2Dlod(mask,float4(at,0,0));
    return step(15.5/255,state.r)*lerp(.49,1,step(.5,state.b));
}
float plotFog(sampler2D mask,float2 tile,float2 inv) {
    float2 corner=floor(tile+.5);
    float2 f=smoothstep(0,1,tile-corner+.5);
    float2 a=(corner-.5)*inv,b=a+inv;
    return lerp(lerp(fogAt(mask,a),fogAt(mask,float2(b.x,a.y)),f.x),
                lerp(fogAt(mask,float2(a.x,b.y)),fogAt(mask,b),f.x),f.y);
}
