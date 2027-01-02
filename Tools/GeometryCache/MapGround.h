#pragma once
#include "groundVS.h"
#include "groundPS.h"

// Terrain type IDs are local to the running mod. The DLL resolves the art
// names and the four visible neighbours. The GPU blends all six possible
// layers in the same draw, using the native clip and fog transforms.
struct MapGround {
    struct Slot { char tag[96]; DWORD location; };
    using Compose=bool (__cdecl*)(int,int,const Slot*,unsigned,DWORD*,void*,int,int);
    Compose compose=nullptr;
    std::vector<Slot> slots;
    // The provider writes by absolute corner index, including wrapped edges.
    // Keep a view only from the first edit through the next texture upload.
    // The section alone preserves the CPU copy across device loss.
    HANDLE backing=nullptr;
    DWORD* pixels=nullptr;
    bool mapPixels() {
        if (!pixels && backing) pixels=static_cast<DWORD*>(MapViewOfFile(backing,FILE_MAP_WRITE,0,0,0));
        return pixels!=nullptr;
    }
    void unmapPixels() {
        if (pixels) UnmapViewOfFile(pixels);
        pixels=nullptr;
    }
    void closePixels() {
        unmapPixels();
        if (backing) CloseHandle(backing);
        backing=nullptr;
    }
    UINT w=0,h=0;
    IDirect3DTexture9 *sheets=nullptr,*details=nullptr,*layers=nullptr;
    IDirect3DTexture9* gridSheets=nullptr;
    DWORD gridOffset=0;
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    GroundGrid patches;
    IDirect3DStateBlock9* apply=nullptr;
    bool active=false,dirty=false,plotVisibility=false;

    void lost() {
        MapModels::release(apply);
        patches.lost();
        MapModels::release(vs);
        MapModels::release(ps);
        MapModels::release(sheets);
        MapModels::release(gridSheets);
        gridOffset=0;
        MapModels::release(details);
        MapModels::release(layers);
        dirty=true;
    }
    ~MapGround() { closePixels(); lost(); }

    bool upload() {
        if (!dirty) return true;
        if (!mapPixels()) return false;
        D3DLOCKED_RECT r;
        if (FAILED(layers->LockRect(0,&r,nullptr,D3DLOCK_DISCARD))) return false;
        for (UINT y=0;y<=h;++y)
            memcpy(static_cast<BYTE*>(r.pBits)+y*r.Pitch,pixels+y*(w+1)*6,(w+1)*24);
        unmapPixels();
        if (FAILED(layers->UnlockRect(0))) return false;
        dirty=false;
        return true;
    }

    // Replay constant bindings once per view, ahead of the surface layers.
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
        ok=ok && SUCCEEDED(d->SetTexture(7,nullptr)) && SUCCEEDED(d->SetTexture(8,nullptr))
            && SUCCEEDED(d->SetPixelShaderConstantF(0,fog,3));
        ok=ok && SUCCEEDED(d->SetRenderState(D3DRS_ZENABLE,TRUE)) &&
            SUCCEEDED(d->SetRenderState(D3DRS_ZWRITEENABLE,TRUE)) &&
            SUCCEEDED(d->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL)) &&
            SUCCEEDED(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE)) &&
            SUCCEEDED(d->SetRenderState(D3DRS_DEPTHBIAS,0)) &&
            SUCCEEDED(d->SetRenderState(D3DRS_ALPHABLENDENABLE,FALSE)) &&
            SUCCEEDED(d->SetRenderState(D3DRS_ALPHATESTENABLE,FALSE)) &&
            SUCCEEDED(d->SetRenderState(D3DRS_FOGENABLE,FALSE)) &&
            SUCCEEDED(d->SetRenderState(D3DRS_SCISSORTESTENABLE,FALSE));
        for (DWORD s:{1ul,4ul,5ul,6ul,7ul,8ul,DWORD(D3DVERTEXTEXTURESAMPLER0)}) {
            DWORD filter=(s>=6 && s!=8) ? D3DTEXF_POINT : D3DTEXF_LINEAR;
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
        if (!file.texture(d,&sheets) || !file.texture(d,&details)) return false;
        // GetGridMode reads the same scene that owns the cached terrain.
        // The optional atlas follows GND1. Defer its upload until first use.
        const BYTE* image=reinterpret_cast<const BYTE*>(GetModuleHandleW(nullptr));
        char magic[4];
        if (file.read(magic,4) && !memcmp(magic,"GRD1",4) &&
            LandscapeCache::imageRange(image,reinterpret_cast<const void*>(0xc8733c),4,LandscapeCache::dataRead) &&
            LandscapeCache::matchesCode(image,0x4d7800,
                "\xa1\x3c\x73\xc8\x00\x8b\x80\x8c\x00\x00\x00\x85\xc0\x74\x04\x8a\x40\x47\xc3\x32\xc0\xc3"))
            gridOffset=SetFilePointer(file.h,0,nullptr,FILE_CURRENT);
        return SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(groundVS),&vs)) &&
            SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(groundPS),&ps)) &&
            SUCCEEDED(d->CreateTexture((w+1)*6,h+1,1,D3DUSAGE_DYNAMIC,D3DFMT_A8R8G8B8,
                D3DPOOL_DEFAULT,&layers,nullptr)) && field.allocate(d,w,h) &&
            patches.open(d,w,h) && record(d,field,&apply);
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
        closePixels();
        backing=CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,0,s.bytes/2,nullptr);
        DWORD carrier[12]={};
        dirty=true;
        if (!mapPixels() || !compose(w,h,slots.data(),slots.size(),pixels,carrier,-1,-1) || !upload()) {
            closePixels();
            lost();
            return false;
        }
        // Preserve the lookup layout used outside rendering and by the
        // fallback path. The AMR mesh uses the texture layer table directly.
        for (UINT offset=0;offset<s.bytes;offset+=48) memcpy(s.data+offset,carrier,48);
        scene[0x46]=0;
        active=true;
        return true;
    }

    bool change(int x,int y) {
        if (!active || !compose || x<0 || y<0 || UINT(x)>=w || UINT(y)>=h) return false;
        if (!mapPixels()) return false;
        dirty=true;
        return compose(w,h,slots.data(),slots.size(),pixels,nullptr,x,y);
    }

    // BtS updates the 4x4 per-plot visibility field even with native terrain
    // disabled. Use its filtered texture for the entire map pass.
    static IDirect3DTexture9* texture(const BYTE* scene,UINT slot,float& width,float& height) {
        const UINT* table=*reinterpret_cast<UINT* const*>(scene+slot);
        if (!table || !table[1]) return nullptr;
        const UINT* source=reinterpret_cast<UINT*>(table[1]);
        if (source[0]!=0xacd0f0 || !source[9]) return nullptr;
        UINT* data=reinterpret_cast<UINT*>(source[9]);
        if (data[0]!=0xad7368 || data[1]!=table[1] || !data[20] || !data[21] || !data[22]) return nullptr;
        // The native material binder used to publish changed fog pixels.
        const UINT* pixels=reinterpret_cast<const UINT*>(source[14]);
        if (pixels && pixels[26]!=data[28])
            reinterpret_cast<void (__thiscall*)(void*)>(0x9a9410)(data);
        width=float(data[21]); height=float(data[22]);
        return reinterpret_cast<IDirect3DTexture9*>(data[20]);
    }

    bool draw(IDirect3DDevice9* d,MapSurface& surface,const float* clip,bool overview) {
        MapHeights& field=surface.field;
        if (!apply && !open(d,field)) { lost(); return false; }
        if (!field.upload(d,w,h) || !upload()) return false;
        float adjusted[16];
        if (overview && !patches.overviewViewport(d,clip,adjusted)) return false;
        const BYTE* scene=LandscapeCache::Grid::scene;
        float fw=1,fh=1;
        auto fog=texture(scene,0x1c,fw,fh);
        const bool useMask=!fog && surface.texture && plotVisibility && surface.models.active
            && !overview && !surface.borders.coast.groundOnly;
        const float step=LandscapeCache::plotSize;
        if (FAILED(apply->Apply()) || FAILED(d->SetVertexShaderConstantF(0,clip,4)) ||
            FAILED(d->SetTexture(1,fog))) return false;
        if (gridOffset && scene[0x47]) {
            if (!gridSheets) {
                MapModels::File file;
                if (!file.open(L"C2CMapGround.bin") || SetFilePointer(file.h,gridOffset,nullptr,FILE_BEGIN)!=gridOffset ||
                    !file.texture(d,&gridSheets)) {
                    MapModels::release(gridSheets);
                    gridOffset=0;
                }
            }
            if (gridSheets) d->SetTexture(4,gridSheets);
        }

        auto& models=surface.models;
        const float identity[]={1,0,0,0,0,1,0,0,0,0,1,0};
        memcpy(models.matrix,clip,16*sizeof(float));
        memcpy(models.matrix+16,identity,sizeof(identity));
        IDirect3DTexture9* mask=surface.texture;
        if (mask && models.ready(d,field)) models.blocks=patches.blocks;
        MapCoast& coast=surface.borders.coast;
        const bool waterPlane=coast.batched() && mask && models.active && !overview;
        const UINT seam=waterPlane ? surface.wrap : 0;
        const float projection[]={
            4/(step*fw),0,0,2*w/fw, 0,-4/(step*fh),0,2*h/fh,
            2,float(seam&1),float((seam>>1)&1),coast.sea};
        if (FAILED(d->SetVertexShaderConstantF(7,projection,3))) return false;
        if (coast.active && !waterPlane) {
            if (coast.open(d) && coast.water.sample(d)) {
                const float sea[]={coast.water.elapsed(),coast.sea,-1,0};
                d->SetPixelShaderConstantF(0,sea,1);
                d->SetPixelShaderConstantF(1,coast.water.layers,2);
            }
        } else if (useMask) {
            const float grid[]={1.f/w,1.f/h,1,float(h)};
            if (surface.wrap&1) d->SetSamplerState(7,D3DSAMP_ADDRESSU,D3DTADDRESS_WRAP);
            if (surface.wrap&2) d->SetSamplerState(7,D3DSAMP_ADDRESSV,D3DTADDRESS_WRAP);
            if (SUCCEEDED(d->SetTexture(7,mask))) d->SetPixelShaderConstantF(0,grid,1);
        }
        surface.bindFog(d,useMask,fog,fw,fh);
        return patches.draw(d);
    }
};
