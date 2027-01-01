#pragma once
#include "globePS.h"
#include "globeSinglePS.h"

// Use the same pass boundary as city bars, even without a marker atlas.
// BtS supplies the deformed streams, texture matrices, lighting and camera.
// The surface texture already contains Fast Terrain's roads, rivers and
// borders. Never reconstruct a second version of those from plot masks.
namespace GlobePass { static bool passing=false; }
struct MapGlobe {
    IDirect3DPixelShader9 *single=nullptr,*layered=nullptr;
    ~MapGlobe() {
        MapModels::release(single);
        MapModels::release(layered);
    }
    bool open(IDirect3DDevice9* d) {
        return (single || SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(globeSinglePS),&single))) &&
            (layered || SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(globePS),&layered)));
    }
    IDirect3DPixelShader9* material(IDirect3DDevice9* d) const {
        // Other globe layers can draw in this interval too. Accept only
        // the stock fixed-function materials, independent of grid size.
        DWORD fvf=0;
        constexpr DWORD mesh=D3DFVF_XYZ|D3DFVF_NORMAL;
        if (FAILED(d->GetFVF(&fvf)) || (fvf!=(mesh|D3DFVF_TEX1) &&
            fvf!=(mesh|D3DFVF_DIFFUSE|D3DFVF_TEX2))) return nullptr;
        IDirect3DVertexShader9* vertex=nullptr;
        if (FAILED(d->GetVertexShader(&vertex))) return nullptr;
        if (vertex) { vertex->Release(); return nullptr; }
        IDirect3DPixelShader9* shader=nullptr;
        if (FAILED(d->GetPixelShader(&shader))) return nullptr;
        if (shader) { shader->Release(); return nullptr; }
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
            return modulate(0,D3DTA_DIFFUSE,D3DTOP_MODULATE) ? single : nullptr;
        return state(2,D3DTSS_COLOROP,D3DTOP_DISABLE) &&
            modulate(0,D3DTA_DIFFUSE,D3DTOP_SELECTARG2) && modulate(1,D3DTA_CURRENT,D3DTOP_MODULATE)
            ? layered : nullptr;
    }
};
