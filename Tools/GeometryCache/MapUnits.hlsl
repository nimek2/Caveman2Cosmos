#ifdef SURFACE_VERTEX
#include "MapHeight.hlsl"
float4 sceneTime : register(c10);
float4 flight : register(c11);
float4 mode : register(c12);
sampler2D routes : register(s2);

float2 rotateBy(float2 v,float angle) {
    float sn,cs;
    sincos(angle,sn,cs);
    return float2(v.x*cs-v.y*sn,v.y*cs+v.x*sn);
}


// One row per bone and clip, 64 frames of three affine rows. Use point
// fetches, including at the seam between the final and initial samples.
sampler2D poses : register(s1);
float3 posed(float4 v, float frame, float row)
{
    float2 p = float2((frame*3+.5)/192,row);
    float4 a = tex2Dlod(poses,float4(p,0,0));
    float4 b = tex2Dlod(poses,float4(p+float2(1./192,0),0,0));
    float4 c = tex2Dlod(poses,float4(p+float2(2./192,0),0,0));
    return float3(dot(a,v),dot(b,v),dot(c,v));
}

float3 poseAtFrame(float3 xyz, float4 bones, float4 weights, float worked, float f)
{
    if (weights.x > 0) {
        float next = floor(f)==63 ? 0 : floor(f)+1;
        float3 sum = 0;
        [loop] for (int i=0;i<4;++i) {
            if (weights.x==0) break;
            float row = (2*bones.x+worked+.5)*sceneTime.y;
            float4 vertex = float4(xyz,1);
            sum += weights.x*lerp(posed(vertex,floor(f),row),posed(vertex,next,row),frac(f));
            weights = weights.yzwx;
            bones = bones.yzwx;
        }
        return sum;
    }
    return xyz;
}

void unitVS(float4 v : POSITION, float2 uv : TEXCOORD1, float4 anchor : TEXCOORD0,
            float4 bones : TEXCOORD2, float4 weights : TEXCOORD3, float4 rates : TEXCOORD4,
            float4 local : TEXCOORD5, float4 tint : TEXCOORD6, float4 action : TEXCOORD7, float4 style : TEXCOORD8,
            float4 motion : TEXCOORD9, float4 battle : TEXCOORD10, float4 roundTime : TEXCOORD11,
            out float4 pos : POSITION, out float4 tex : TEXCOORD0,
            out float4 color : TEXCOORD1, out float2 material : TEXCOORD2)
{
    // Modes 0/1 are idle/fortified. Air uses 2/3 for idle/in flight.
    bool air = anchor.w >= 2;
    // Unit action rows are contiguous. The older idle pair is interleaved.
    float row = air ? min(1,anchor.w-2) : anchor.w;
    float rate = action.x>=0 ? -action.y : lerp(rates.x,rates.y,row);
    float frame = frac(sceneTime.x*(1./6.2831853)*rate+tint.w)*64;
    if (action.x>=0) {
        bones *= .5;
        row = action.x;
        if (action.y>=0) frame = action.y;
    }
    if (motion.y>0) {
        // Waypoints are unwrapped once on submission. Only the shader
        // advances the clock, chooses the segment and rotates the formation.
        float elapsed=frac((mode.y-motion.x)/65.536)*65.536;
        float t=saturate(elapsed*motion.y);
        float n=abs(motion.w);
        float progress=(motion.w<0 ? smoothstep(0,1,t) : t)*n;
        float segment=min(floor(progress),n-1);
        if (battle.x>0) {
            float tick=t*roundTime.x;
            float end=4+6*battle.x;
            progress=roundTime.y*saturate(tick*.25)*saturate(1-(tick-end)/6);
            float k=clamp(floor((tick-4)/6),0,battle.x-1);
            float4 wave=tex2Dlod(routes,float4((k+2.5)/128,motion.z,0,0));
            float phase=(tick-4)/6-k;
            float clipRow=action.x;
            float sampleFrame=frac(t*abs(action.y))*64;
            if (battle.y>=wave.x || (battle.y>=wave.y && phase>=1)) local.zw=0;
            if (battle.y>=wave.y && phase>=roundTime.w) {
                clipRow=battle.w;
                sampleFrame=63*saturate((phase-roundTime.w)/(1-roundTime.w));
            } else if (phase>=0 && phase<1) {
                bool strike=fmod(battle.y+k*wave.z,max(wave.x,1))<wave.z && (wave.w==0 || roundTime.z!=0);
                clipRow=strike ? battle.z : -1;
                sampleFrame=63*phase;
            }
            if (clipRow>=0) {
                if (action.x<0) bones*=.5;
                row=clipRow;
                frame=sampleFrame;
            } else {
                if (action.x>=0) bones*=2;
                row=0;
                frame=frac(sceneTime.x*(1./6.2831853)*rates.x+tint.w)*64;
            }
        }
        float4 a=tex2Dlod(routes,float4((segment+.5)/128,motion.z,0,0));
        float4 b=tex2Dlod(routes,float4((segment+1.5)/128,motion.z,0,0));
        anchor.xyz=lerp(a.xyz,b.xyz,progress-segment);
        local.xy=rotateBy(local.xy,a.w);
        local.zw=rotateBy(local.zw,a.w);
        if (battle.x==0 && action.x>=0) frame=frac(-action.y*t)*64;
    }
    float3 p = poseAtFrame(v.xyz,bones,weights,row,frame);
    float damage=anchor.w==4 ? 0 : floor(style.w*.5);
    float height = (style.w-2*damage)*flight.x;
    float2 feet = local.xy+action.zw;
    if (style.x!=0) {
        float sn,cs;
        sincos(style.x,sn,cs);
        p.xz=float2(cs*p.x-sn*p.z,sn*p.x+cs*p.z);
    }
    p.z += style.z;
    p *= sceneTime.w;
    if (air) {

        feet = 0;
        if (anchor.w == 4) height=style.w;
        else if (anchor.w == 3) {
            float2 radial;
            sincos(flight.w*6.2831853 + local.x,radial.y,radial.x);
            local.xy = radial*flight.z;
            local.zw = -radial*local.z;
            height = flight.y;
        } else {
            local.xy *= sceneTime.w;
            height = flight.x + grid.z*.012*sin(sceneTime.x*13 + tint.w*6.2831853);
        }
    }
    float2 offset = float2(dot(p.xy,float2(local.z,-local.w)),dot(p.xy,local.wz));
    float2 r=clipMatrix[0].xy, u=clipMatrix[1].xy;
    float2 center=(clipMatrix[1].w*float2(r.y,-r.x)-clipMatrix[0].w*float2(u.y,-u.x))/(r.x*u.y-r.y*u.x);
    float2 tile=anchor.xy;
    tile+=floor((center/grid.z-tile)/grid.xy+1)*grid.xy*layout.zw;
    float2 xy=(tile-.5*grid.xy+local.xy+offset)*grid.z;
    float z=anchor.z;
    if (mode.x>0) z=max(grid.w,ground(tile+feet));
    z+=height+grid.z*(.005+p.z*length(local.zw));
    pos=mul(clipMatrix,float4(xy,z,1));
    float cell = floor(abs(v.w)*.5);
    float cells = sceneTime.z;
    float damaged=floor(rates.z/8);
    float textureId = damage>0 && damage<=rates.z-8*damaged ? damaged+damage-1 : cell;
    tex = float4(uv,frac(textureId/cells),floor(textureId/cells)/cells);
    color = float4(tint.xyz,style.y==0 && rates.w>0 ? rates.w/200 : abs(v.w)-2*cell);
    material = float2(1/cells,v.w<0);
}

#else
sampler2D atlas : register(s1);
float4 unitPS(float4 tex : TEXCOORD0, float4 color : TEXCOORD1, float2 material : TEXCOORD2) : COLOR0
{
    float2 p = tex.zw + (.016+frac(tex.xy)*.968)*material.x;
    float4 c = tex2Dgrad(atlas,p,ddx(tex.xy)*material.x,ddy(tex.xy)*material.x);
    clip(max(c.a,material.y)-.39);
    return float4(lerp(c.rgb,color.rgb,material.y*(1-c.a))*color.a,1);
}


#endif
