// The R channel stores explored + river arms. B has visibility in its
// high bit and (optionally) a remembered owner below it. Sample texel
// centres with point filtering so neither field leaks across a border.
// s8 carries the engine field, or the plot history when the field is unavailable.
sampler2D fogTexture : register(s8);
float4 fogClock : register(c6); // -2: engine + UV scale, -1: settled, >=0: plot fade + rates

bool engineFog() { return fogClock.x < -1.5; }

float engineShade(float2 at) {
    // World rows run south to north, texture rows north to south.
    float2 uv=float2(at.x,1-at.y)*fogClock.yz;
    return tex2Dlod(fogTexture,float4(uv,0,0)).r;
}

float fogShade(float4 state,float2 at) {
    [branch] if (engineFog()) return engineShade(at);
    float known=step(15.5/255,state.r);
    float shade=lerp(fogClock.w,1,step(.5,state.b));
    [branch] if (fogClock.x>=0) {
        float2 change=tex2Dlod(fogTexture,float4(at,0,0)).rg;
        float rate=change.y<0 ? fogClock.y : fogClock.z;
        shade+=change.y*exp(min(0,change.x-fogClock.x)*rate);
    }
    return known*shade;
}

float fogAt(sampler2D mask,float2 at) {
    float4 state=tex2Dlod(mask,float4(at,0,0));
    return fogShade(state,at);
}
float plotFog(sampler2D mask,float2 tile,float2 inv) {
    [branch] if (engineFog()) return engineShade(tile*inv);
    float2 corner=floor(tile+.5);
    float2 f=smoothstep(0,1,tile-corner+.5);
    float2 a=(corner-.5)*inv,b=a+inv;
    return lerp(lerp(fogAt(mask,a),fogAt(mask,float2(b.x,a.y)),f.x),
                lerp(fogAt(mask,float2(a.x,b.y)),fogAt(mask,b),f.x),f.y);
}
