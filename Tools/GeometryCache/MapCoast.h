#pragma once
#include "coastVS.h"
#include "MapWater.h"
#include "coastPS.h"
#include "wavesVS.h"
#include "wavesPS.h"

// Water and CoastWave use the same 4 x 4 patch placements as the ground.
struct MapCoast {
    IDirect3DTexture9 *base=nullptr,*crest=nullptr,*meshes=nullptr;
    IDirect3DVertexShader9 *vs=nullptr,*waveVS=nullptr;
    IDirect3DPixelShader9 *ps=nullptr,*wavePS=nullptr;
    IDirect3DVertexBuffer9* slots=nullptr;
    IDirect3DIndexBuffer9* indices=nullptr;
    float keys[16]={},families[16][4]={};
    UINT vertices=0,rows=0;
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
        MapModels::release(waveVS);
        MapModels::release(wavePS);
        MapModels::release(meshes);
        MapModels::release(slots);
        MapModels::release(indices);
    }
    ~MapCoast() { lost(); }

    bool waves(IDirect3DDevice9* d,MapModels::File& file) {
        D3DCAPS9 caps;
        UINT width;
        if (FAILED(d->GetDeviceCaps(&caps)) ||
            !MapHeights::supported(d,caps,D3DFMT_A16B16G16R16F) ||
            !MapHeights::supported(d,caps,D3DFMT_A8R8G8B8) ||
            !file.read(&width,4) || !width || width%6 || width>2048 ||
            !file.read(&rows,4) || !rows || rows>396 || !file.read(families,sizeof(families))) return false;
        for (const auto& f:families) {
            if (!(f[2]>=0 && f[3]>=0 && f[2]+f[3]<=rows)) return false;
        }
        if (!MapModels::ObjectArt::palette(d,file,rows,meshes,width)) return false;
        // Two RGBA16F texels per corner vertex. Reuse the grid declaration
        // and stream 1. Shorter NIFs end in zero-area triangles.
        vertices=16*(width/2);
        if (FAILED(d->CreateVertexBuffer(vertices*sizeof(GroundGrid::Position),D3DUSAGE_WRITEONLY,0,
                                        D3DPOOL_DEFAULT,&slots,nullptr)) ||
            FAILED(d->CreateIndexBuffer(vertices*2,D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,
                                       D3DPOOL_DEFAULT,&indices,nullptr))) return false;
        void* dst;
        if (FAILED(slots->Lock(0,0,&dst,0))) return false;
        auto point=static_cast<GroundGrid::Position*>(dst);
        for (UINT y=0;y<4;++y) for (UINT x=0;x<4;++x) for (UINT i=0;i<width;i+=2)
            *point++={x+.5f,-float(y)-.5f,(i+.5f)/width};
        if (FAILED(slots->Unlock()) || FAILED(indices->Lock(0,0,&dst,0))) return false;
        for (UINT i=0;i<vertices;++i) static_cast<WORD*>(dst)[i]=WORD(i);
        return SUCCEEDED(indices->Unlock()) &&
            SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(wavesVS),&waveVS)) &&
            SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(wavesPS),&wavePS));
    }
    bool open(IDirect3DDevice9* d) {
        if (ps) return true;
        MapModels::File file;
        DWORD magic;
        if (file.open(L"C2CMapCoast.bin") && file.read(&magic,4) && magic==0x33545343 &&
            file.read(keys,sizeof(keys)) && keys[4]>0 && keys[5]>keys[4] && keys[12]>0 && keys[13]>keys[12] &&
            waves(d,file) && file.texture(d,&base) && file.texture(d,&crest) && water.open(d,file) &&
            SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(coastVS),&vs)) &&
            SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(coastPS),&ps))) return true;
        lost();
        return false;
    }
    bool draw(IDirect3DDevice9* d,GroundGrid& patches,IDirect3DTexture9* surface,UINT wrap) {
        if (!open(d) || !water.bind(d) || FAILED(d->SetVertexShader(vs)) ||
            FAILED(d->SetPixelShader(ps)) || !patches.draw(d)) return false;

        // Keep the placement stream, instance frequencies and declaration.
        // Depth-test against the water and land without writing foam depth.
        const DWORD atlas=D3DVERTEXTEXTURESAMPLER1, mask=D3DVERTEXTEXTURESAMPLER2;
        for (DWORD s:{5ul,6ul,atlas,mask}) {
            const DWORD filter=s==mask || s==atlas ? D3DTEXF_POINT : D3DTEXF_LINEAR;
            d->SetSamplerState(s,D3DSAMP_MINFILTER,filter);
            d->SetSamplerState(s,D3DSAMP_MAGFILTER,filter);
            d->SetSamplerState(s,D3DSAMP_MIPFILTER,s<atlas ? D3DTEXF_LINEAR : D3DTEXF_NONE);
            d->SetSamplerState(s,D3DSAMP_ADDRESSU,s==atlas ? D3DTADDRESS_CLAMP :
                s==mask && !(wrap&1) ? D3DTADDRESS_BORDER : D3DTADDRESS_WRAP);
            d->SetSamplerState(s,D3DSAMP_ADDRESSV,s==atlas ? D3DTADDRESS_CLAMP :
                s==mask && !(wrap&2) ? D3DTADDRESS_BORDER : D3DTADDRESS_WRAP);
            d->SetSamplerState(s,D3DSAMP_SRGBTEXTURE,FALSE);
        }
        d->SetSamplerState(mask,D3DSAMP_BORDERCOLOR,0x1000); // water outside a non-wrapping map
        const float params[]={8.f/vertices,1.f/rows,float(wrap&1),float((wrap>>1)&1)};
        return SUCCEEDED(d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE)) &&
            SUCCEEDED(d->SetVertexShader(waveVS)) && SUCCEEDED(d->SetPixelShader(wavePS)) &&
            SUCCEEDED(d->SetVertexShaderConstantF(12,keys,4)) &&
            SUCCEEDED(d->SetVertexShaderConstantF(16,families[0],16)) &&
            SUCCEEDED(d->SetVertexShaderConstantF(32,params,1)) &&
            SUCCEEDED(d->SetTexture(atlas,meshes)) && SUCCEEDED(d->SetTexture(mask,surface)) &&
            SUCCEEDED(d->SetTexture(5,base)) && SUCCEEDED(d->SetTexture(6,crest)) &&
            SUCCEEDED(d->SetStreamSource(0,slots,0,sizeof(GroundGrid::Position))) &&
            SUCCEEDED(d->SetIndices(indices)) &&
            SUCCEEDED(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,vertices,0,vertices/3));
    }
};
