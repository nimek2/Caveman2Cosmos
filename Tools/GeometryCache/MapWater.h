#pragma once

// Recognize only the legacy Water.fx pair whose registers are known. Keep
// the two shader references across Reset (D3D9 shaders survive device loss).
struct MapWater {
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    IDirect3DBaseTexture9* base=nullptr;
    float uv[16]={},opacity[4]={};
    bool bound=false,sampled=false,drawn=false;

    template<class T> static void identify(T* shader,T*& known,UINT bytes,UINT signature) {
        DWORD code[160];
        UINT len=0;
        if (FAILED(shader->GetFunction(nullptr,&len)) || len!=bytes || len>sizeof(code) ||
            FAILED(shader->GetFunction(code,&len)) || len!=bytes) return;
        UINT hash=2166136261u;
        for (UINT i=0;i<len/4;++i) hash=(hash^code[i])*16777619u;
        if (hash==signature) {
            shader->AddRef();
            MapModels::release(known);
            known=shader;
        }
    }
    void lost() {
        MapModels::release(base);
        sampled=drawn=false;
    }
    ~MapWater() { lost(); MapModels::release(vs); MapModels::release(ps); }

    // Reuse the game's water texture, phase transforms and opacity. Fetch
    // once per water pass, before replacing any of the native draws.
    bool capture(IDirect3DDevice9* d) {
        if (!bound || !ps || !vs) return false;
        IDirect3DPixelShader9* pixel=nullptr;
        IDirect3DVertexShader9* vertex=nullptr;
        bool match=SUCCEEDED(d->GetPixelShader(&pixel)) && pixel==ps &&
            SUCCEEDED(d->GetVertexShader(&vertex)) && vertex==vs;
        MapModels::release(pixel);
        MapModels::release(vertex);
        if (!match) return false;
        if (!sampled) {
            IDirect3DBaseTexture9* image=nullptr;
            if (FAILED(d->GetTexture(0,&image)) || !image ||
                FAILED(d->GetVertexShaderConstantF(7,uv,4)) ||
                FAILED(d->GetPixelShaderConstantF(0,opacity,1))) {
                MapModels::release(image);
                lost();
                return false;
            }
            MapModels::release(base);
            base=image;
            sampled=true;
        }
        return true;
    }
    bool bind(IDirect3DDevice9* d) {
        float values[]={opacity[0],base ? 1.f : 0.f,0,0};
        if (!base) return SUCCEEDED(d->SetPixelShaderConstantF(5,values,1));
        d->SetSamplerState(7,D3DSAMP_MINFILTER,D3DTEXF_LINEAR);
        d->SetSamplerState(7,D3DSAMP_MAGFILTER,D3DTEXF_LINEAR);
        d->SetSamplerState(7,D3DSAMP_MIPFILTER,D3DTEXF_LINEAR);
        d->SetSamplerState(7,D3DSAMP_ADDRESSU,D3DTADDRESS_WRAP);
        d->SetSamplerState(7,D3DSAMP_ADDRESSV,D3DTADDRESS_WRAP);
        d->SetSamplerState(7,D3DSAMP_SRGBTEXTURE,FALSE);
        return SUCCEEDED(d->SetTexture(7,base)) && SUCCEEDED(d->SetVertexShaderConstantF(9,uv,4)) &&
            SUCCEEDED(d->SetPixelShaderConstantF(5,values,1)) && SUCCEEDED(d->SetRenderState(D3DRS_ZWRITEENABLE,TRUE));
    }
};
