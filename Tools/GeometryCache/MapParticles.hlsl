float4 emitterData(float row,float column)
{
    return tex2Dlod(poses,float4((column+.5)/EMITTER_WIDTH,row,0,0));
}

float4 noise4(float seed)
{
    float4 p = frac(seed*float4(.1031,.1030,.0973,.1099));
    p += dot(p,p.wzxy+33.33);
    return frac((p.xxyz+p.yzzw)*p.zywx);
}


Output particle(float4 slot,float2 uv,float4 site,float field,float2 basis) {
    float row=slot.x*poseTime.x;
    float variant=floor(frac(site.w/64)*8);
    float phase=frac(slot.x*.618034+variant*.381966);
#ifdef WORLD_EFFECT
    float age=poseTime.y-slot.z;
    float seed=slot.w+phase*79;
#else
    float clock=poseTime.w*slot.y+phase-slot.z;
    float age=frac(clock)*(4096/slot.y);
    float seed=slot.w+phase*79+frac(floor(clock)/slot.y)*503;
#endif
    Output o=(Output)0;
    float4 random = noise4(seed)-.5;
    float4 life = emitterData(row,6);
    float duration = max(.05,life.x+random.x*life.y);
    [branch] if (age < 0 || age >= duration) {
        o.pos=float4(2,2,2,1);
        return o;
    }
    float4 origin = emitterData(row,0);
    float4 x = emitterData(row,1), y = emitterData(row,2), z = emitterData(row,3);
    float4 size = emitterData(row,4);
    float3 q = noise4(seed+17.31).xyz;
    float3 local = (q-.5)*size.xyz;
    [branch] if (size.w != 0) {
        float s,c;
        sincos(q.x*6.2831853,s,c);
        float h = q.y*2-1;
        if (size.w==1)
            local = float3(float2(c,s)*size.x*sqrt(q.z),h*.5*size.y);
        else
            local = float3(float2(c,s)*sqrt(saturate(1-h*h)),h)*size.x*pow(q.z,1./3);
    }
    float4 angles = emitterData(row,5);
    float4 jitter = noise4(seed+45.67)*2-1;
    float2 dir = angles.xz + jitter.xy*angles.yw;
    float sd,cd,sp,cp;
    sincos(dir.x,sd,cd);
    sincos(dir.y,sp,cp);
    float3 velocity = float3(sd*cp,sd*sp,cd)*(x.w+y.w*random.z);
    float3 at = origin.xyz + x.xyz*local.x + y.xyz*local.y + z.xyz*local.z;
    velocity = x.xyz*velocity.x + y.xyz*velocity.y + z.xyz*velocity.z;
    float4 gravity = emitterData(row,9);
    [branch] if (gravity.w == 0) {
        at += (velocity + .5*gravity.xyz*age)*age;
    } else {
        // Point gravity changes direction. Integrate in plot space from
        // birth, so pausing, culling or dropping a frame cannot change it.
        float dt = age/32;
        [loop] for (int i=0;i<32;++i) {
            float3 delta = gravity.xyz-at;
            float3 dv = delta*(gravity.w*dt*rsqrt(max(dot(delta,delta),1e-12)));
            at += (velocity+.5*dv)*dt;
            velocity += dv;
        }
    }
    float3 fade = emitterData(row,7).xyz;
    float2 growth = saturate(float2(age,duration-age)/max(fade.xy,.00001));
    float radius = max(0,life.z+random.y*life.w)*min(growth.x,growth.y);
#ifdef WORLD_EFFECT
    float3 motion=emitterData(row,139).xyz;
    [branch] if (motion.x) {
        float f=31*saturate((motion.y ? slot.z : poseTime.y)/slot.y);
        float a=140+3*floor(f),b=min(233,a+3);
        float4 right=lerp(emitterData(row,a),emitterData(row,b),frac(f));
        float4 up=lerp(emitterData(row,a+1),emitterData(row,b+1),frac(f));
        float4 front=lerp(emitterData(row,a+2),emitterData(row,b+2),frac(f));
        float4 localPoint=float4(at,1);
        at=float3(dot(right,localPoint),dot(up,localPoint),dot(front,localPoint));
        radius*=length(right.xyz);
    }
#endif
    float4 spin = emitterData(row,8);
    float speed = spin.x+jitter.z*spin.y;
    if (z.w && random.w<0) speed = -speed;
    float s,c;
    float textureAngle=frac(fade.z*poseTime.w)*6.2831853;
    sincos(spin.z+jitter.w*spin.w+age*speed+textureAngle,s,c);
    float2 corner = (uv-.5)*float2(2,-2)*radius;
    float2 sprite = corner.x*float2(c,s)+corner.y*float2(-s,c);

    float2 rotated=basis*at.x+float2(-basis.y,basis.x)*at.y;
    // The shared instance slot holds the sea level on water wonders.
    float height=(field>1 ? field : ground(site.xy))+(at.z*length(basis)+.013)*grid.z;
    o.pos=project(site.xy+rotated,height);
    // Offset in camera space using the two projection scales.
    o.pos.xy+=sprite*length(basis)*grid.z*float2(length(clipMatrix[0].xyz),length(clipMatrix[1].xyz));
    o.tex=float4(uv,frac(origin.w/32)*32,floor(origin.w/32));
    o.fog=site.xy/grid.xy;
    float f=age/duration*127;
    o.color=lerp(emitterData(row,10+floor(f)),emitterData(row,11+floor(f)),frac(f));
#ifdef WORLD_EFFECT
    // Material opacity follows the effect clock, not the individual spark.
    [branch] if (motion.z) {
        float k=19*saturate(poseTime.y/slot.y);
        float i=236+floor(k);
        o.color.a*=lerp(emitterData(row,i).x,emitterData(row,min(i+1,255)).x,frac(k));
    }
#endif
    return o;
}