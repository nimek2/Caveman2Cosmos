#pragma once
#include "bordersVS.h"
#include "GroundGrid.h"
#include "MapCoast.h"
#include "bordersPS.h"

// Reuse the terrain instance stream for water and borders before native units.
struct MapBorders {
    MapCoast coast;
    bool active=false,failed=false,restart=false,allViews=false;
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    IDirect3DTexture9 *sheets=nullptr,*masks=nullptr,*palette=nullptr;

    void lost() {
        MapModels::release(vs);
        MapModels::release(ps);
        MapModels::release(sheets);
        MapModels::release(masks);
        MapModels::release(palette);
        active=allViews=false;
        failed=restart=false;
    }
    ~MapBorders() { lost(); }

    bool open(IDirect3DDevice9* d) {
        MapModels::File file;
        DWORD magic;
        return file.open(L"C2CMapBorders.bin") && file.read(&magic,4) && magic==0x31445242 &&
            file.texture(d,&sheets) && file.texture(d,&masks) &&
            SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(bordersVS),&vs)) &&
            SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(bordersPS),&ps)) &&
            SUCCEEDED(d->CreateTexture(128,1,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&palette,nullptr));
    }
    bool enable(IDirect3DDevice9* d,const DWORD* colors,UINT count) {
        active=false;
        if (!colors || count>128 || failed) return false;
        D3DLOCKED_RECT out;
        if ((palette || open(d)) && SUCCEEDED(palette->LockRect(0,&out,nullptr,0))) {
            memcpy(out.pBits,colors,count*4);
            if (SUCCEEDED(palette->UnlockRect(0))) return active=true;
        }
        lost();
        failed=true;
        return false;
    }

    bool render(IDirect3DDevice9* d,GroundGrid& patches,const MapHeights& field,
                const MapModels& models,IDirect3DTexture9* surface,bool overview) {
        const float grid[]={float(models.w),float(models.h),models.scale,coast.sea};
        const float inv[]={1.f/field.tw,1.f/field.th,0,0};
        const float step[]={1.f/models.w,1.f/models.h,(GetTickCount()%4096000)*(.001f/4096),0};
        const DWORD z=D3DVERTEXTEXTURESAMPLER0;
        if (FAILED(d->SetVertexShaderConstantF(0,models.matrix,7)) ||
            FAILED(d->SetVertexShaderConstantF(7,grid,1)) || FAILED(d->SetVertexShaderConstantF(8,inv,1)) ||
            FAILED(d->SetPixelShaderConstantF(0,step,1)) || FAILED(d->SetTexture(z,field.terrain)) ||
            FAILED(d->SetTexture(0,surface)) || FAILED(d->SetTexture(1,models.objects.network)) ||
            FAILED(d->SetTexture(2,sheets)) || FAILED(d->SetTexture(3,masks)) ||
            FAILED(d->SetTexture(4,palette)) || FAILED(d->SetStreamSourceFreq(1,D3DSTREAMSOURCE_INSTANCEDATA|1)))
            return false;
        for (DWORD s:{1ul,2ul,3ul,4ul,z}) {
            DWORD filter=s==3 ? D3DTEXF_LINEAR : D3DTEXF_POINT;
            d->SetSamplerState(s,D3DSAMP_MINFILTER,filter);
            d->SetSamplerState(s,D3DSAMP_MAGFILTER,filter);
            d->SetSamplerState(s,D3DSAMP_MIPFILTER,D3DTEXF_NONE);
            d->SetSamplerState(s,D3DSAMP_ADDRESSU,s>1 ? D3DTADDRESS_CLAMP : (models.wrap&1)?D3DTADDRESS_WRAP:D3DTADDRESS_BORDER);
            d->SetSamplerState(s,D3DSAMP_ADDRESSV,s>1 ? D3DTADDRESS_CLAMP : (models.wrap&2)?D3DTADDRESS_WRAP:D3DTADDRESS_BORDER);
            d->SetSamplerState(s,D3DSAMP_BORDERCOLOR,0);
            d->SetSamplerState(s,D3DSAMP_SRGBTEXTURE,FALSE);
        }
        d->SetRenderState(D3DRS_DEPTHBIAS,0);
        d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE);
        d->SetRenderState(D3DRS_ZENABLE,TRUE);
        d->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL);
        d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE);
        d->SetRenderState(D3DRS_ALPHATESTENABLE,FALSE);
        d->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE);
        d->SetRenderState(D3DRS_BLENDOP,D3DBLENDOP_ADD);
        d->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA);
        d->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
        d->SetRenderState(D3DRS_SEPARATEALPHABLENDENABLE,FALSE);
        d->SetRenderState(D3DRS_FOGENABLE,FALSE);
        d->SetRenderState(D3DRS_SCISSORTESTENABLE,FALSE);
        // The overhead ground pass already includes water.
        if (!overview && coast.batched() && models.wet) {
            if (!coast.draw(d,patches,surface,models.wrap)) coast.groundOnly=true;
            d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE);
        }
        if (!active) return true;
        return SUCCEEDED(d->SetVertexShader(vs)) && SUCCEEDED(d->SetPixelShader(ps)) && patches.draw(d);
    }

    void finish(IDirect3DDevice9* d,GroundGrid& patches,const MapHeights& field,
                const MapModels& models,IDirect3DTexture9* surface,bool overview) {
        if ((active && !models.objects.network) || !field.terrain || !render(d,patches,field,models,surface,overview)) {
            failed=true;
            coast.groundOnly=true;
        }
    }
};
