// One texel per shared SE corner. Model codes are stored in pairs of
// twelve-bit lanes. A zero lane denotes an empty or repeated variety.
sampler2D objects : register(s0);
sampler2D network : register(s1);
sampler2D cuts : register(s2);
float4 grid : register(c0);

float4 samplePlot(float2 p) { return tex2Dlod(objects,float4((p+.5)*grid.xy,0,0)); }
float lane(float4 v,float k) { return dot(v,float4(k==0,k==1,k==2,k==3)); }
float model(float type,float4 types,float seed) {
    float mask=dot(float4(type==types),float4(1,2,4,8));
    if (type==grid.z && type>0) {
        float count=(mask==15 ? 8 : 3);
        type+=seed-count*floor((seed+.25)/count);
    }
    return type>0 ? 15*(type-1)+mask : 0;
}
float radius(float4 a,float slot) {
    float bonus=fmod(a.y,256);
    float city=fmod(floor(a.y/1024),2);
    float4 marker=tex2Dlod(cuts,float4((2*bonus+city+.5)*grid.w,.5,0,0));
    float inherited=fmod(floor(a.z*exp2(-6*slot)),64);
    float value=lane(marker,slot);
    float r=(inherited==1 || (!inherited && value<=22)) ? inherited : max(value,inherited);
    // One explicitly keeps trees. Zero means the normal clearing.
    return r==0 && fmod(a.y,4096)==0 ? 1 : r;
}
float4 main(float2 p:VPOS) : COLOR0 {
    float4 a=samplePlot(p), b=samplePlot(p+float2(1,0)), c=samplePlot(p+float2(1,-1)), d=samplePlot(p+float2(0,-1));
    float4 types=float4(a.x,b.x,c.x,d.x);
    float packed=tex2Dlod(network,float4((p+.5)*grid.xy,0,0)).x;
    float4 ids=float4(model(a.x,types,a.w),model(b.x,types,a.w),model(c.x,types,a.w),model(d.x,types,a.w));
    float openings=dot(float4(radius(a,0),radius(b,1),radius(c,2),radius(d,3)),float4(1,64,4096,262144));
    return float4(packed,ids.x+4096*ids.y,ids.z+4096*ids.w,openings);
}
