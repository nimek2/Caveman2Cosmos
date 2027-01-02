#pragma once
#include "highlightsVS.h"

// Both overlay formats use positions from the terrain cache, a vertex
// tint and the original atlas. Keep the scene's pass order and visibility.
struct MapHighlights {
    // The visibility mask can arrive several frames after the ground.
    // Resolve wrapping once per scene, before the first area is joined.
    UINT wrap=~0u;
    void mapReady(UINT w,UINT h) {
        wrap=~0u;
        HMODULE core=GetModuleHandleW(L"CvGameCoreDLL.dll");
        if (!vs || !ps || !core) return;
        using Globals=void* (__cdecl*)();
        using Map=void* (__thiscall*)(void*);
        using Size=int (__thiscall*)(void*);
        using Wrap=bool (__thiscall*)(void*);
        auto globals=reinterpret_cast<Globals>(GetProcAddress(core,"?getInstance@CvGlobals@@SAAAV1@XZ"));
        auto current=reinterpret_cast<Map>(GetProcAddress(core,"?getMap@CvGlobals@@QAEAAVCvMap@@XZ"));
        auto width=reinterpret_cast<Size>(GetProcAddress(core,"?getGridWidth@CvMap@@QBEHXZ"));
        auto height=reinterpret_cast<Size>(GetProcAddress(core,"?getGridHeight@CvMap@@QBEHXZ"));
        auto x=reinterpret_cast<Wrap>(GetProcAddress(core,"?isWrapX@CvMap@@QAE_NXZ"));
        auto y=reinterpret_cast<Wrap>(GetProcAddress(core,"?isWrapY@CvMap@@QAE_NXZ"));
        if (!globals || !current || !width || !height || !x || !y) return;
        void* map=current(globals());
        if (map && UINT(width(map))==w && UINT(height(map))==h)
            wrap=UINT(x(map)) | (UINT(y(map))<<1);
    }
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    ~MapHighlights() {
        MapModels::release(vs);
        MapModels::release(ps);
    }
    void open(IDirect3DDevice9* d) {
        if (!vs) d->CreateVertexShader(reinterpret_cast<const DWORD*>(highlightsVS),&vs);
        if (!ps) d->CreatePixelShader(reinterpret_cast<const DWORD*>(globeOverlayPS),&ps);
    }
    bool draw(IDirect3DDevice9* d,UINT count,UINT triangles) const {
        if (!vs || !ps || (count&3) || count/2!=triangles) return false;
        const bool symbols=count==LandscapeCache::Mesh::vertices;
        // The area renderer starts with room for 100 quads.
        if (!symbols && count<4*100) return false;
        DWORD fvf;
        if (FAILED(d->GetFVF(&fvf)) || fvf!=(D3DFVF_XYZ|D3DFVF_NORMAL|D3DFVF_DIFFUSE|D3DFVF_TEX1)) return false;
        auto state=[&](D3DRENDERSTATETYPE key,DWORD expected) {
            DWORD value;
            return SUCCEEDED(d->GetRenderState(key,&value)) && value==expected;
        };
        DWORD uv,mode;
        if (!state(D3DRS_ZENABLE,D3DZB_FALSE) || !state(D3DRS_ZWRITEENABLE,symbols) ||
            !state(D3DRS_ALPHATESTENABLE,symbols) || !state(D3DRS_ALPHABLENDENABLE,TRUE) ||
            !state(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA) || !state(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA) ||
            !state(D3DRS_FOGENABLE,FALSE) || !state(D3DRS_SPECULARENABLE,FALSE) ||
            !state(D3DRS_COLORVERTEX,TRUE) || !state(D3DRS_DIFFUSEMATERIALSOURCE,D3DMCS_COLOR1) ||
            !state(D3DRS_AMBIENTMATERIALSOURCE,D3DMCS_COLOR1) || !state(D3DRS_EMISSIVEMATERIALSOURCE,D3DMCS_MATERIAL) ||
            FAILED(d->GetTextureStageState(0,D3DTSS_TEXCOORDINDEX,&uv)) || uv ||
            FAILED(d->GetTextureStageState(0,D3DTSS_TEXTURETRANSFORMFLAGS,&mode)) || mode ||
            MapPass::fixedLayers(d)!=1) return false;
        IDirect3DBaseTexture9* atlas=nullptr;
        if (FAILED(d->GetTexture(0,&atlas)) || !atlas) return false;
        const bool texture2D=atlas->GetType()==D3DRTYPE_TEXTURE;
        atlas->Release();
        if (!texture2D) return false;
        D3DMATRIX matrices[3];
        D3DMATERIAL9 mat;
        float light[12]={};
        if (FAILED(d->GetMaterial(&mat)) || mat.Emissive.r || mat.Emissive.g || mat.Emissive.b ||
            FAILED(d->GetTransform(D3DTS_WORLD,matrices)) || FAILED(d->GetTransform(D3DTS_VIEW,matrices+1)) ||
            FAILED(d->GetTransform(D3DTS_PROJECTION,matrices+2))) return false;
        // DIFFUSE and AMBIENT both come from COLOR0. Apply the tint in the VS.
        mat.Ambient=mat.Diffuse={1,1,1,1};
        if (!MapPass::lighting(d,mat,matrices[0],light)) return false;

        // Only shaders and c0..c14 change. Preserve the atlas, depth and
        // blending order of the original pass, including translated views.
        float previous[15*4];
        if (FAILED(d->GetVertexShaderConstantF(0,previous,15))) return false;
        const bool drawn=SUCCEEDED(d->SetVertexShader(vs)) && SUCCEEDED(d->SetPixelShader(ps)) &&
            SUCCEEDED(d->SetVertexShaderConstantF(0,&matrices[0]._11,12)) &&
            SUCCEEDED(d->SetVertexShaderConstantF(12,light,3)) &&
            SUCCEEDED(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,count,0,triangles));
        d->SetVertexShaderConstantF(0,previous,15);
        d->SetPixelShader(nullptr);
        d->SetVertexShader(nullptr);
        return drawn;
    }
};
