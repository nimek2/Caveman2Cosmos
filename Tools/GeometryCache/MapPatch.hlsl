// Addressed by the original terrain patch, before NIF offsets or wrapping.
// SM3 supports relative indexing of float4 constants. No texture slot or
// GPU readback is needed, including on the four-sampler network shader.
float4 patchMask[129] : register(c48);
bool patchVisible(float id) {
    float4 words=patchMask[int(id/64)];
    float lane=floor(frac(id/64)*4);
    float word=lane<2 ? (lane==0 ? words.x : words.y) : (lane==2 ? words.z : words.w);
    return frac(word*exp2(-1-16*frac(id/16)))>=.5;
}
