#pragma once
#include "globeOverlayPS.h"

// A point-sampled SM3 pass. No GPU readback or second D3D device. The
// caller owns the textures. State blocks don't restore RTs or depth surfaces.
struct MapPass {
    // Fixed-function inputs shared by the globe and plot overlays.
    static UINT fixedLayers(IDirect3DDevice9* d) {
        IDirect3DVertexShader9* vertex=nullptr;
        if (FAILED(d->GetVertexShader(&vertex))) return 0;
        if (vertex) { vertex->Release(); return 0; }
        IDirect3DPixelShader9* shader=nullptr;
        if (FAILED(d->GetPixelShader(&shader))) return 0;
        if (shader) { shader->Release(); return 0; }
        auto state=[&](UINT stage,D3DTEXTURESTAGESTATETYPE key,DWORD expected) {
            DWORD value;
            return SUCCEEDED(d->GetTextureStageState(stage,key,&value)) && value==expected;
        };
        auto modulate=[&](UINT stage,DWORD source,DWORD alpha) {
            return state(stage,D3DTSS_COLOROP,D3DTOP_MODULATE) &&
                state(stage,D3DTSS_COLORARG1,D3DTA_TEXTURE) && state(stage,D3DTSS_COLORARG2,source) &&
                state(stage,D3DTSS_ALPHAOP,alpha) && state(stage,D3DTSS_ALPHAARG1,D3DTA_TEXTURE) &&
                state(stage,D3DTSS_ALPHAARG2,source);
        };
        if (state(1,D3DTSS_COLOROP,D3DTOP_DISABLE))
            return modulate(0,D3DTA_DIFFUSE,D3DTOP_MODULATE) ? 1 : 0;
        return state(2,D3DTSS_COLOROP,D3DTOP_DISABLE) &&
            modulate(0,D3DTA_DIFFUSE,D3DTOP_SELECTARG2) && modulate(1,D3DTA_CURRENT,D3DTOP_MODULATE)
            ? 2 : 0;
    }
    static bool lighting(IDirect3DDevice9* d,const D3DMATERIAL9& m,const D3DMATRIX& world,float* out) {
        DWORD ambient=0,lit=0;
        BOOL on=FALSE;
        D3DLIGHT9 light;
        if (FAILED(d->GetRenderState(D3DRS_LIGHTING,&lit)) || !lit ||
            FAILED(d->GetRenderState(D3DRS_AMBIENT,&ambient)) ||
            FAILED(d->GetLightEnable(0,&on)) || !on || FAILED(d->GetLight(0,&light)) ||
            light.Type!=D3DLIGHT_DIRECTIONAL) return false;
        for (UINT i=1;i<8;++i)
            if (SUCCEEDED(d->GetLightEnable(i,&on)) && on) return false;
        const auto& l=light.Direction;
        const float length=sqrtf(l.x*l.x+l.y*l.y+l.z*l.z);
        if (!(length>0)) return false;
        for (UINT i=0;i<3;++i) {
            const float global=((ambient>>(16-i*8))&255)/255.f;
            out[i]=(&m.Emissive.r)[i]+(&m.Ambient.r)[i]*(global+(&light.Ambient.r)[i]);
            out[4+i]=-(l.x*world.m[i][0]+l.y*world.m[i][1]+l.z*world.m[i][2])/length;
            out[8+i]=(&m.Diffuse.r)[i]*(&light.Diffuse.r)[i];
        }
        return true;
    }

    struct Texel { float x,y,z,w; };
    static constexpr D3DFORMAT format=D3DFMT_A32B32G32R32F;
    template<class F>
    static bool fill(IDirect3DDevice9* d,IDirect3DTexture9*& t,UINT width,UINT height,F row) {
        if (!t && FAILED(d->CreateTexture(width,height,1,D3DUSAGE_DYNAMIC,format,D3DPOOL_DEFAULT,&t,nullptr))) return false;
        D3DLOCKED_RECT r;
        if (FAILED(t->LockRect(0,&r,nullptr,D3DLOCK_DISCARD))) return false;
        for (UINT i=0;i<height;++i)
            row(reinterpret_cast<Texel*>(static_cast<BYTE*>(r.pBits)+i*r.Pitch),i);
        return SUCCEEDED(t->UnlockRect(0));
    }
    static bool bind(IDirect3DDevice9* d,DWORD s,IDirect3DTexture9* t,UINT wrap=0) {
        return SUCCEEDED(d->SetTexture(s,t)) &&
            SUCCEEDED(d->SetSamplerState(s,D3DSAMP_MINFILTER,D3DTEXF_POINT)) &&
            SUCCEEDED(d->SetSamplerState(s,D3DSAMP_MAGFILTER,D3DTEXF_POINT)) &&
            SUCCEEDED(d->SetSamplerState(s,D3DSAMP_MIPFILTER,D3DTEXF_NONE)) &&
            SUCCEEDED(d->SetSamplerState(s,D3DSAMP_ADDRESSU,(wrap&1)?D3DTADDRESS_WRAP:D3DTADDRESS_BORDER)) &&
            SUCCEEDED(d->SetSamplerState(s,D3DSAMP_ADDRESSV,(wrap&2)?D3DTADDRESS_WRAP:D3DTADDRESS_BORDER)) &&
            SUCCEEDED(d->SetSamplerState(s,D3DSAMP_BORDERCOLOR,0)) &&
            SUCCEEDED(d->SetSamplerState(s,D3DSAMP_SRGBTEXTURE,FALSE));
    }
    static bool run(IDirect3DDevice9* d,IDirect3DTexture9*& out,UINT w,UINT h,IDirect3DPixelShader9* ps,
                    const float* params,UINT count,std::initializer_list<IDirect3DTexture9*> inputs,UINT wrap=0) {
        if (!out && FAILED(d->CreateTexture(w,h,1,D3DUSAGE_RENDERTARGET,format,D3DPOOL_DEFAULT,&out,nullptr))) return false;
        IDirect3DSurface9 *target=nullptr,*color=nullptr,*depth=nullptr;
        IDirect3DStateBlock9* saved=nullptr;
        D3DVIEWPORT9 viewport;
        bool ok=SUCCEEDED(out->GetSurfaceLevel(0,&target)) && SUCCEEDED(d->GetRenderTarget(0,&color)) &&
            SUCCEEDED(d->GetViewport(&viewport)) && SUCCEEDED(d->CreateStateBlock(D3DSBT_ALL,&saved));
        if (ok) {
            d->GetDepthStencilSurface(&depth);
            for (DWORD i=0;i<4;++i) d->SetTexture(D3DVERTEXTEXTURESAMPLER0+i,nullptr);
            for (DWORD i=0;i<16;++i) d->SetTexture(i,nullptr);
            ok=SUCCEEDED(d->SetDepthStencilSurface(nullptr)) && SUCCEEDED(d->SetRenderTarget(0,target)) &&
               SUCCEEDED(d->SetVertexShader(nullptr)) && SUCCEEDED(d->SetFVF(D3DFVF_XYZRHW)) &&
               SUCCEEDED(d->SetStreamSourceFreq(0,1)) && SUCCEEDED(d->SetStreamSourceFreq(1,1)) &&
               SUCCEEDED(d->SetPixelShader(ps)) && SUCCEEDED(d->SetPixelShaderConstantF(0,params,count)) &&
               SUCCEEDED(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE)) &&
               SUCCEEDED(d->SetRenderState(D3DRS_COLORWRITEENABLE,15)) &&
               SUCCEEDED(d->SetRenderState(D3DRS_FILLMODE,D3DFILL_SOLID));
            for (auto s:{D3DRS_ZENABLE,D3DRS_ZWRITEENABLE,D3DRS_ALPHABLENDENABLE,D3DRS_ALPHATESTENABLE,
                         D3DRS_SCISSORTESTENABLE,D3DRS_STENCILENABLE,D3DRS_SRGBWRITEENABLE,D3DRS_FOGENABLE})
                ok=ok && SUCCEEDED(d->SetRenderState(s,FALSE));
            DWORD i=0;
            for (auto t:inputs) {
                ok=ok && bind(d,i,t,i ? 0 : wrap);
                ++i;
            }
            const float quad[][4]={{-.5f,-.5f,0,1},{w-.5f,-.5f,0,1},{-.5f,h-.5f,0,1},{w-.5f,h-.5f,0,1}};
            ok=ok && SUCCEEDED(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,quad,16));
            if (FAILED(d->SetRenderTarget(0,color))) ok=false;
            if (FAILED(d->SetDepthStencilSurface(depth))) ok=false;
            if (FAILED(saved->Apply())) ok=false;
            if (FAILED(d->SetViewport(&viewport))) ok=false;
        }
        if (saved) saved->Release();
        if (depth) depth->Release();
        if (color) color->Release();
        if (target) target->Release();
        return ok;
    }
};
