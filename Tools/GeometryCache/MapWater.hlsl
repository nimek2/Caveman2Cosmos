// The water plane and the submerged seam must project to the same edge.
float seaPlaneZ(float level) { return level+.6; }

// BtS places the scroll terms on the Z axis of each UV transform.
// Project at sea level and mirror the second layer in X and V.
float4 seaUV(float2 xy,float height,float seconds,float4 first,float4 second) {
    return xy.xyxy*float4(first.xx,-second.x,second.x)
         + frac(seconds*height*float4(first.yz,second.y,-second.z));
}

float3 seaColor(float4 a,float4 b,float fade) {
    return saturate((a.rgb+b.rgb)*.5+a.a*b.a*fade);
}
