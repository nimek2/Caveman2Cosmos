#pragma once
#include "groundVS.h"
#include "groundPS.h"

// Terrain type IDs are local to the running mod. The DLL resolves the art
// names and the four visible neighbours. The GPU blends all six possible
// layers in the same draw, using the native clip, light and fog transforms.
struct MapGround {
    struct Slot { char tag[96]; DWORD location; };
    using Compose=bool (__cdecl*)(int,int,const Slot*,unsigned,DWORD*,void*,int,int);
    Compose compose=nullptr;
    std::vector<Slot> slots;
    std::vector<DWORD> pixels;
    UINT w=0,h=0;
    IDirect3DTexture9 *sheets=nullptr,*details=nullptr,*layers=nullptr;
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    IDirect3DStateBlock9 *apply=nullptr,*restore=nullptr;
    bool active=false,dirty=false,plotVisibility=false;

    void lost() {
        MapModels::release(apply);
        MapModels::release(restore);
        MapModels::release(vs);
        MapModels::release(ps);
        MapModels::release(sheets);
        MapModels::release(details);
        MapModels::release(layers);
        dirty=true;
    }
    ~MapGround() { lost(); }

    bool upload() {
        if (!dirty) return true;
        D3DLOCKED_RECT r;
        if (FAILED(layers->LockRect(0,&r,nullptr,D3DLOCK_DISCARD))) return false;
        for (UINT y=0;y<=h;++y)
            memcpy(static_cast<BYTE*>(r.pBits)+y*r.Pitch,pixels.data()+y*(w+1)*6,(w+1)*24);
        if (FAILED(layers->UnlockRect(0))) return false;
        dirty=false;
        return true;
    }

    // Record just the bindings changed by this pass. Capture the corresponding
    // native state before each draw without copying the rest of the device.
    bool record(IDirect3DDevice9* d,const MapHeights& field,IDirect3DStateBlock9** block) {
        const float sizes[]={1/LandscapeCache::plotSize,.5f*w,.5f*h,0};
        const float inv[]={1.f/field.tw,1.f/field.th,0,0};
        if (FAILED(d->BeginStateBlock())) return false;
        bool ok=SUCCEEDED(d->SetVertexShader(vs)) && SUCCEEDED(d->SetPixelShader(ps)) &&
            SUCCEEDED(d->SetVertexShaderConstantF(13,sizes,1)) &&
            SUCCEEDED(d->SetVertexShaderConstantF(14,inv,1)) &&
            SUCCEEDED(d->SetTexture(D3DVERTEXTEXTURESAMPLER0,field.terrain)) &&
            SUCCEEDED(d->SetTexture(4,sheets)) && SUCCEEDED(d->SetTexture(5,details)) &&
            SUCCEEDED(d->SetTexture(6,layers));
        const float fog[12]={1.f/w,1.f/h,0,float(h)};
        ok=ok && SUCCEEDED(d->SetTexture(7,nullptr)) && SUCCEEDED(d->SetPixelShaderConstantF(0,fog,3));
        for (DWORD s:{4ul,5ul,6ul,7ul,DWORD(D3DVERTEXTEXTURESAMPLER0)}) {
            DWORD filter=s>=6 ? D3DTEXF_POINT : D3DTEXF_LINEAR;
            ok=ok && SUCCEEDED(d->SetSamplerState(s,D3DSAMP_MAGFILTER,filter)) &&
                SUCCEEDED(d->SetSamplerState(s,D3DSAMP_MINFILTER,filter)) &&
                SUCCEEDED(d->SetSamplerState(s,D3DSAMP_MIPFILTER,s>=6 ? D3DTEXF_NONE : D3DTEXF_LINEAR)) &&
                SUCCEEDED(d->SetSamplerState(s,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP)) &&
                SUCCEEDED(d->SetSamplerState(s,D3DSAMP_ADDRESSV,D3DTADDRESS_CLAMP)) &&
                SUCCEEDED(d->SetSamplerState(s,D3DSAMP_SRGBTEXTURE,FALSE));
        }
        return SUCCEEDED(d->EndStateBlock(block)) && ok;
    }

    bool open(IDirect3DDevice9* d,MapHeights& field) {
        MapModels::File file;
        struct { char magic[4]; UINT count; } header;
        D3DCAPS9 caps;
        if (FAILED(d->GetDeviceCaps(&caps)) || caps.VertexShaderVersion<D3DVS_VERSION(3,0) ||
            caps.PixelShaderVersion<D3DPS_VERSION(3,0) || caps.MaxTextureWidth<4096 ||
            caps.MaxTextureHeight<2048 || !MapHeights::supported(d,caps) ||
            w+1>caps.MaxTextureWidth/6 || h+1>caps.MaxTextureHeight ||
            !file.open(L"C2CMapGround.bin") || !file.read(&header,sizeof(header)) ||
            memcmp(header.magic,"GND1",4) || !header.count || header.count>255) return false;
        slots.resize(header.count);
        if (!file.read(slots.data(),slots.size()*sizeof(Slot))) return false;
        for (const Slot& s:slots) if (s.tag[95] || !(s.location&0xff0000)) return false;
        return SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(groundVS),&vs)) &&
            SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(groundPS),&ps)) &&
            file.texture(d,&sheets) && file.texture(d,&details) &&
            SUCCEEDED(d->CreateTexture((w+1)*6,h+1,1,D3DUSAGE_DYNAMIC,D3DFMT_A8R8G8B8,
                D3DPOOL_DEFAULT,&layers,nullptr)) && field.allocate(d,w,h) &&
            record(d,field,&apply) && record(d,field,&restore);
    }

    bool build(IDirect3DDevice9* d,MapHeights& field,BYTE* scene) {
        using namespace LandscapeCache;
        active=false;
        const Surface& s=surfaces[Corners];
        DWORD dims[2]={};
        if (!compose || !s.data || *reinterpret_cast<BYTE**>(scene+0x40)!=s.data ||
            !compose(0,0,nullptr,0,dims,nullptr,-1,-1)) return false;
        const UINT cols=dims[0]+1,rows=dims[1]+1;
        if (cols<2 || rows<2 || cols>16384 || rows>16384 || UINT64(cols)*rows*48!=s.bytes) return false;
        if (w!=cols-1 || h!=rows-1) { lost(); w=cols-1; h=rows-1; }
        if (!apply && !open(d,field)) { lost(); return false; }
        pixels.resize(cols*rows*6);
        DWORD carrier[12]={};
        dirty=true;
        if (!compose(w,h,slots.data(),slots.size(),pixels.data(),carrier,-1,-1) || !upload()) {
            lost();
            return false;
        }
        // Preserve the lookup layout used outside rendering and by the
        // fallback path. The shared grid only needs the first carrier.
        for (UINT offset=0;offset<s.bytes;offset+=48) memcpy(s.data+offset,carrier,48);
        scene[0x46]=0;
        active=true;
        return true;
    }

    bool change(int x,int y) {
        if (!active || !compose || x<0 || y<0 || UINT(x)>=w || UINT(y)>=h) return false;
        dirty=true;
        return compose(w,h,slots.data(),slots.size(),pixels.data(),nullptr,x,y);
    }

    HRESULT draw(IDirect3DDevice9* d,MapSurface& surface,UINT count,UINT start,UINT primitives) {
        MapHeights& field=surface.field;
        IDirect3DTexture9* mask=surface.texture;
        const UINT wrap=surface.wrap;
        if (!apply && !open(d,field)) { lost(); return D3DERR_NOTAVAILABLE; }
        if (!field.upload(d,w,h) || !upload() || FAILED(restore->Capture())) return D3DERR_INVALIDCALL;
        HRESULT hr=apply->Apply();
        MapCoast& coast=surface.borders.coast;
        if (SUCCEEDED(hr) && coast.active && (coast.groundOnly || !mask || !surface.models.active || surface.borders.overview)) {
            // Scene initialization precedes the team mask. Reuse the native
            // fog sampler and the free visibility slot in these terrain passes.
            if (coast.open(d) && coast.water.sample(d)) {
                const float sea[]={coast.water.elapsed(),coast.sea,-1,0};
                d->SetPixelShaderConstantF(0,sea,1);
                d->SetPixelShaderConstantF(1,coast.water.layers,2);
            }
        }
        else if (SUCCEEDED(hr) && mask && plotVisibility) {
            const float grid[]={1.f/w,1.f/h,1,float(h)};
            if (wrap&1) d->SetSamplerState(7,D3DSAMP_ADDRESSU,D3DTADDRESS_WRAP);
            if (wrap&2) d->SetSamplerState(7,D3DSAMP_ADDRESSV,D3DTADDRESS_WRAP);
            if (SUCCEEDED(d->SetTexture(7,mask))) d->SetPixelShaderConstantF(0,grid,1);
        }
        if (SUCCEEDED(hr)) hr=d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,count,start,primitives);
        restore->Apply();
        return hr;
    }
};
