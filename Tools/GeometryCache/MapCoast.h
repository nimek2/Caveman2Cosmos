#pragma once
#include "coastVS.h"
#include "MapWater.h"
#include "coastPS.h"

// Uses the patch placements and height texture already bound for borders.
struct MapCoast {
    IDirect3DTexture9 *base=nullptr,*crest=nullptr;
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    float keys[16]={};
    float sea=64;
    MapWater water;
    // Ownership lasts for the scene. A lost batch cannot fall back to a
    // native node that was never created. Use the ground shader instead.
    bool active=false,groundOnly=false;
    bool batched() const { return active && !groundOnly; }
    void lost() {
        groundOnly=false;
        water.lost();
        MapModels::release(base);
        MapModels::release(crest);
        MapModels::release(vs);
        MapModels::release(ps);
    }
    ~MapCoast() { lost(); }

    bool open(IDirect3DDevice9* d) {
        if (ps) return true;
        MapModels::File file;
        DWORD magic;
        if (file.open(L"C2CMapCoast.bin") && file.read(&magic,4) && magic==0x32545343 &&
            file.read(keys,sizeof(keys)) && keys[4]>0 && keys[5]>keys[4] && keys[12]>0 && keys[13]>keys[12] &&
            file.texture(d,&base) && file.texture(d,&crest) && water.open(d,file) &&
            SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(coastVS),&vs)) &&
            SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(coastPS),&ps))) return true;
        lost();
        return false;
    }
    bool bind(IDirect3DDevice9* d) {
        for (DWORD s:{5ul,6ul}) {
            d->SetSamplerState(s,D3DSAMP_MINFILTER,D3DTEXF_LINEAR);
            d->SetSamplerState(s,D3DSAMP_MAGFILTER,D3DTEXF_LINEAR);
            d->SetSamplerState(s,D3DSAMP_MIPFILTER,D3DTEXF_NONE);
            d->SetSamplerState(s,D3DSAMP_ADDRESSU,D3DTADDRESS_WRAP);
            d->SetSamplerState(s,D3DSAMP_ADDRESSV,D3DTADDRESS_CLAMP);
            d->SetSamplerState(s,D3DSAMP_SRGBTEXTURE,FALSE);
        }
        return open(d) && water.bind(d) && SUCCEEDED(d->SetVertexShader(vs)) && SUCCEEDED(d->SetPixelShader(ps)) &&
            SUCCEEDED(d->SetPixelShaderConstantF(1,keys,4)) &&
            SUCCEEDED(d->SetTexture(5,base)) && SUCCEEDED(d->SetTexture(6,crest));
    }
};
