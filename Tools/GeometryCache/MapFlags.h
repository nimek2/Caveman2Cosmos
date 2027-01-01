#pragma once
#include <unordered_map>
#include <string>
#include "flagsVS.h"
#include "flagsHudVS.h"
#include "flagsHudPS.h"
#include "flagsPS.h"
#include "flagsNativeVS.h"
#include "flagsNativePS.h"

// The simulation never passes a plot or an entity to D3D. Keep a dense
// stream for each era, so a move changes at most two slots per endpoint.
struct MapFlags {
    // BtS evaluates CIV4DetailManager's FLAG_SCALE once per camera change.
    // Verify the named fader lookup, both call destinations, the stored
    // result and the flag entity's accessor before reading that result.
    static const float* cameraScale() {
        using namespace LandscapeCache;
        const BYTE* image=reinterpret_cast<const BYTE*>(GetModuleHandleW(nullptr));
        const char* name=reinterpret_cast<const char*>(0xc97c04);
        const float* value=reinterpret_cast<const float*>(0xbe25d8);
        if (!imageRange(image,name,sizeof("FLAG_SCALE"),dataRead) ||
            memcmp(name,"FLAG_SCALE",sizeof("FLAG_SCALE")) ||
            !imageRange(image,value,sizeof(float),dataWrite) ||
            !matchesCode(image,0x447db2,"\xbf\x04\x7c\xc9\x00\xe8\x64\xcf\xfc\xff\x8d\x4c\x24\x28\x51\x8b\xc6"
                "\xc7\x44\x24\x50\x01\x00\x00\x00\xe8\x50\x0f\x00\x00\xd9\x5c\x24\x08") ||
            !matchesCode(image,0x414d20,"\x64\xa1\x00\x00\x00\x00\x6a\xff\x68\x79\xb3\xa1\x00") ||
            !matchesCode(image,0x448d20,"\x51\x53\x56\x8b\xf0\x8b\x06\x83\xf8\x04\x74\x14") ||
            !matchesCode(image,0x447de6,"\x8b\x4c\x24\x08\x8b\x54\x24\x04\x89\x0d\xd8\x25\xbe\x00") ||
            !matchesCode(image,0x602d50,"\xd9\x05\xd8\x25\xbe\x00\xc3")) return nullptr;
        return value;
    }
    const float* scale=nullptr;
    struct Style {
        const wchar_t* decal;
        DWORD primary,secondary;
        int era,count,white;
        float height;
    };
    struct View {
        int w,h;
        float scale;
        unsigned wrap;
        bool nativeGround;
    } view={};
    struct Instance {
        float x,y,decal,marks;
        DWORD primary,secondary;
        float height;
    };
    struct Mesh { UINT start,faces; float rate; } meshes[3];
    struct Slot { UINT era,index; };
    struct Group {
        std::vector<Instance> data;
        std::vector<UINT> ids;
        IDirect3DVertexBuffer9* vb=nullptr;
        UINT capacity=0,first=~0u,end=0;
        void change(UINT i) {
            first=(std::min)(first,i);
            end=(std::max)(end,i+1);
        }
        void lost() {
            MapModels::release(vb);
            capacity=0;
        }
        bool upload(IDirect3DDevice9* d) {
            const UINT n=UINT(data.size());
            if (capacity<n) {
                lost();
                UINT count=(n+63)&~63u;
                if (FAILED(d->CreateVertexBuffer(count*sizeof(Instance),D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&vb,nullptr)))
                    return false;
                capacity=count;
                first=0; end=n;
            }
            end=(std::min)(end,n);
            if (first>=end) return true;
            void* ptr=nullptr;
            UINT bytes=(end-first)*sizeof(Instance);
            if (FAILED(vb->Lock(first*sizeof(Instance),bytes,&ptr,0))) return false;
            memcpy(ptr,&data[first],bytes);
            if (FAILED(vb->Unlock())) return false;
            first=~0u; end=0;
            return true;
        }
    } groups[3],hud;
    D3DVIEWPORT9 hudView={};
    IDirect3DVertexShader9* hudVS=nullptr;
    IDirect3DPixelShader9* hudPS=nullptr;
    DWORD hudStart=0;
    UINT hudEra=0;
    std::unordered_map<UINT,Slot> slots;
    std::unordered_map<std::string,UINT> decals;
    struct Art {
        IDirect3DVertexBuffer9* vertices=nullptr;
        IDirect3DIndexBuffer9* indices=nullptr;
        IDirect3DTexture9 *atlas=nullptr,*poses=nullptr;
        UINT count=0,faces=0;

        void lost() {
            MapModels::release(vertices); MapModels::release(indices);
            MapModels::release(atlas); MapModels::release(poses);
        }
        bool load(IDirect3DDevice9* d,MapModels::File& file,UINT v,UINT i,UINT rows) {
            count=v;
            faces=i/3;
            return SUCCEEDED(d->CreateVertexBuffer(16*v,D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&vertices,nullptr)) &&
                SUCCEEDED(d->CreateIndexBuffer(2*i,D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&indices,nullptr)) &&
                MapModels::ObjectArt::palette(d,file,rows,poses,512) &&
                file.upload(vertices,16*v) && file.upload(indices,2*i) && file.texture(d,&atlas);
        }
        bool bind(IDirect3DDevice9* d) const {
            return SUCCEEDED(d->SetTexture(D3DVERTEXTEXTURESAMPLER1,poses)) &&
                SUCCEEDED(d->SetTexture(1,atlas)) && SUCCEEDED(d->SetStreamSource(0,vertices,0,16)) &&
                SUCCEEDED(d->SetIndices(indices));
        }
    } flagArt,coins;
    float coinParams[8]={};
    ULONGLONG nextCoinCheck=0;
    void loadCoins(IDirect3DDevice9* d,const std::wstring& root) {
        if (coins.atlas || root.empty() || GetTickCount64()<nextCoinCheck) return;
        // The x64 worker can start after the device.
        nextCoinCheck=GetTickCount64()+2000;
        MapModels::File file;
        file.h=CreateFileW((root+L"medallions.rng").c_str(),GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_DELETE,
                           nullptr,OPEN_EXISTING,0,nullptr);
        struct { char magic[4]; UINT v,i; } h;
        if (file.h==INVALID_HANDLE_VALUE || !file.read(&h,sizeof(h)) || memcmp(h.magic,"MED1",4) ||
            !h.v || h.v>512 || !h.i || h.i>8192 || h.i%3 || !file.read(coinParams,sizeof(coinParams))) return;
        if (!coins.load(d,file,h.v,h.i,1)) coins.lost();
    }
    IDirect3DVertexDeclaration9* decl=nullptr;
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    bool visible=false,failed=false;

    void lost() {
        hud.lost();
        MapModels::release(hudVS); MapModels::release(hudPS);
        for (Group& g:groups) g.lost();
        flagArt.lost(); coins.lost(); nextCoinCheck=0;
        MapModels::release(decl); MapModels::release(vs); MapModels::release(ps);
        failed=false;
    }
    void clear() {
        lost();
        for (Group& g:groups) g=Group();
        slots.clear(); decals.clear();
        hudView={};
        visible=false;
    }
    bool load(IDirect3DDevice9* d) {
        MapModels::File file;
        struct { UINT magic,n,v,i; } h;
        D3DCAPS9 caps;
        if (!file.open(L"C2CMapFlags.bin") || !file.read(&h,sizeof(h)) ||
            (h.magic!=0x31474c46 && h.magic!=0x32474c46) || !h.n || h.n>240 || !h.v || h.v>512 || !h.i || h.i>8192 ||
            !file.read(meshes,sizeof(meshes)) || FAILED(d->GetDeviceCaps(&caps)) ||
            !MapHeights::supported(d,caps,D3DFMT_A16B16G16R16F)) return false;
        for (Mesh& m:meshes) {
            // Older FLG1 streams ended each era with seven generated quads.
            const UINT tail=h.magic==0x31474c46 ? 14 : 0;
            if (m.faces<=tail || m.start>=h.i || m.faces>(h.i-m.start)/3 || !(m.rate>0 && m.rate<100)) return false;
            m.faces-=tail;
        }
        decals.clear();
        for (UINT i=0;i<h.n;++i) {
            char name[160];
            if (!file.read(name,sizeof(name)) || name[159]) return false;
            decals[name]=16+i;
        }
        const D3DVERTEXELEMENT9 elements[]={
            {0,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_POSITION,0},
            {1,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,0},
            {1,16,D3DDECLTYPE_D3DCOLOR,0,D3DDECLUSAGE_COLOR,0},
            {1,20,D3DDECLTYPE_D3DCOLOR,0,D3DDECLUSAGE_COLOR,1},
            {1,24,D3DDECLTYPE_FLOAT1,0,D3DDECLUSAGE_TEXCOORD,1},D3DDECL_END()};
        return SUCCEEDED(d->CreateVertexDeclaration(elements,&decl)) &&
            SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(view.nativeGround ? flagsNativeVS : flagsVS),&vs)) &&
            SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(view.nativeGround ? flagsNativePS : flagsPS),&ps)) &&
            flagArt.load(d,file,h.v,h.i,64);
    }
    bool ready(IDirect3DDevice9* d) {
        if (failed) return false;
        if (flagArt.atlas || load(d)) return true;
        lost(); failed=true;
        return false;
    }
    void erase(UINT id) {
        auto it=slots.find(id);
        if (it==slots.end()) return;
        Group& g=groups[it->second.era];
        UINT i=it->second.index;
        if (i+1!=g.data.size()) {
            g.data[i]=g.data.back();
            g.ids[i]=g.ids.back();
            slots[g.ids[i]].index=i;
            g.change(i);
        }
        g.ids.pop_back(); g.data.pop_back();
        slots.erase(it);
    }
    bool lookup(const Style& style,UINT& cell) const {
        if (unsigned(style.era)>=3 || !style.decal) return false;
        char path[160];
        unsigned n=0;
        for (const wchar_t* p=style.decal;*p;++p) {
            if (n==159 || *p>127) return false;
            path[n++]=*p=='\\' ? '/' : char(*p>='A' && *p<='Z' ? *p+32 : *p);
        }
        path[n]=0;
        auto tex=decals.find(path);
        if (tex==decals.end()) return false;
        cell=tex->second;
        return true;
    }
    bool put(UINT id,int x,int y,const Style* style) {
        if (!style) { erase(id); return true; }
        UINT cell;
        if (!lookup(*style,cell)) return false;
        UINT era=style->era;
        const Instance value={x+.5f,y+.5f,float(cell),float(style->count+16*style->white+32*(id&1)),
                              style->primary,style->secondary,style->height};
        Group& g=groups[era];
        auto it=slots.find(id);
        if (it!=slots.end() && it->second.era==era) {
            UINT i=it->second.index;
            if (memcmp(&g.data[i],&value,sizeof(value))) {
                g.data[i]=value;
                g.change(i);
            }
        } else {
            if (it!=slots.end()) erase(id);
            UINT i=UINT(g.data.size());
            g.data.push_back(value); g.ids.push_back(id);
            slots[id]={era,i};
            g.change(i);
        }
        return true;
    }

    bool apply(IDirect3DDevice9* d,int x,int y,const Style* main,const Style* offset,View* setup) {
        if (x<0) {
            if (y<0) { clear(); return true; }
            if (!y) {
                if (!setup || setup->w<=0 || setup->h<=0 || !(setup->scale>0)) return false;
                scale=cameraScale();
                if (!scale) return false;
                if (flagArt.atlas && view.nativeGround!=setup->nativeGround) lost();
                view=*setup;
                return ready(d);
            }
            visible=y==2;
            return true;
        }
        if (x>=view.w || y<0 || y>=view.h) return false;
        const UINT id=2*(x+y*view.w);
        if (put(id,x,y,main) && put(id+1,x,y,offset)) return true;
        // A custom save may use a flag unknown to this pack. Let the
        // native renderer handle both symbols together in that case.
        erase(id); erase(id+1);
        return false;
    }

    bool hudShaders(IDirect3DDevice9* d) {
        return (hudVS || SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(flagsHudVS),&hudVS)))
            && (hudPS || SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(flagsHudPS),&hudPS)));
    }
    bool selectHud(IDirect3DDevice9* d,const Style* style,int x,int y,int width,int height) {
        hudView={};
        if (!style || x<0 || y<0 || width<=0 || height<=0 || !ready(d) || !hudShaders(d)) return false;
        UINT cell;
        if (!lookup(*style,cell)) return false;
        hudEra=style->era;
        const Instance value={0,0,float(cell),float(style->white),style->primary,style->secondary,0};
        if (hud.data.empty() || memcmp(&value,&hud.data.front(),sizeof(value))) {
            hud.data.assign(1,value);
            hud.change(0);
            hudStart=GetTickCount();
        }
        hudView={DWORD(x),DWORD(y),DWORD(width),DWORD(height),0,1};
        return true;
    }

    void drawHud(IDirect3DDevice9* d,const D3DVIEWPORT9& screen) {
        D3DVIEWPORT9 v=hudView;
        if (!v.Width || v.X+v.Width>screen.Width || v.Y>=screen.Height ||
            !ready(d) || !hudShaders(d) || !hud.upload(d)) return;
        const Mesh& m=meshes[hudEra];
        // The native widget extends past the bottom of the screen.
        // Clip its lower edge without scaling the flag to the visible area.
        const float w=float(v.Width),h=float(v.Height);
        const float focal=sqrtf(w*w+h*h)/tanf(22.5f*.017453293f);
        v.Height=(std::min)(v.Height,screen.Height-v.Y);
        const float phase[]={float(fmod((GetTickCount()-hudStart)*.001*m.rate,1.)),focal/w,focal/h,h/v.Height};
        if (!flagArt.bind(d) || FAILED(d->SetViewport(&v)) ||
            FAILED(d->Clear(0,nullptr,D3DCLEAR_ZBUFFER,0,1.f,0))) return;
        d->SetVertexDeclaration(decl);
        d->SetVertexShader(hudVS);
        d->SetPixelShader(hudPS);
        d->SetVertexShaderConstantF(10,phase,1);
        d->SetStreamSource(1,hud.vb,0,sizeof(Instance));
        d->SetStreamSourceFreq(0,D3DSTREAMSOURCE_INDEXEDDATA|1);
        d->SetStreamSourceFreq(1,D3DSTREAMSOURCE_INSTANCEDATA|1);
        d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,flagArt.count,m.start,m.faces);
        d->SetStreamSourceFreq(0,1);
        d->SetStreamSourceFreq(1,1);
    }

    bool pending() const { return visible && !slots.empty(); }
    void render(IDirect3DDevice9* d,const float* clip,const MapSurface& surface,const std::wstring& root) {
        if (!pending() || !ready(d)) return;
        const MapHeights& field=surface.field;
        if (!view.nativeGround && (!surface.texture || !field.valid(view.w,view.h))) return;
        const float grid[]={float(view.w),float(view.h),view.scale,surface.borders.coast.sea};
        const float inv[]={field.tw ? 1.f/field.tw : 0,field.th ? 1.f/field.th : 0,
                           view.wrap&1?1.f:0.f,view.wrap&2?1.f:0.f};
        const DWORD z=D3DVERTEXTEXTURESAMPLER0;
        loadCoins(d,root);
        if (FAILED(d->SetVertexDeclaration(decl)) || FAILED(d->SetVertexShader(vs)) || FAILED(d->SetPixelShader(ps)) ||
            FAILED(d->SetVertexShaderConstantF(0,clip,4)) || FAILED(d->SetVertexShaderConstantF(7,grid,1)) ||
            FAILED(d->SetVertexShaderConstantF(8,inv,1)) || FAILED(d->SetTexture(z,field.terrain)) ||
            FAILED(d->SetTexture(0,surface.texture)) || !flagArt.bind(d) ||
            FAILED(d->SetStreamSourceFreq(1,D3DSTREAMSOURCE_INSTANCEDATA|1))) return;
        for (DWORD s:{DWORD(0),DWORD(1),z,z+1}) {
            DWORD filter=s==1?D3DTEXF_LINEAR:D3DTEXF_POINT;
            d->SetSamplerState(s,D3DSAMP_MINFILTER,filter);
            d->SetSamplerState(s,D3DSAMP_MAGFILTER,filter);
            d->SetSamplerState(s,D3DSAMP_MIPFILTER,s==1?D3DTEXF_LINEAR:D3DTEXF_NONE);
            d->SetSamplerState(s,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP);
            d->SetSamplerState(s,D3DSAMP_ADDRESSV,D3DTADDRESS_CLAMP);
            d->SetSamplerState(s,D3DSAMP_SRGBTEXTURE,FALSE);
        }
        d->SetRenderState(D3DRS_ZENABLE,TRUE);
        d->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL);
        d->SetRenderState(D3DRS_DEPTHBIAS,0);
        d->SetRenderState(D3DRS_ALPHABLENDENABLE,FALSE);
        d->SetRenderState(D3DRS_ALPHATESTENABLE,FALSE);
        d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE);
        d->SetRenderState(D3DRS_ZWRITEENABLE,TRUE);
        const DWORD now=GetTickCount();
        for (UINT i=0;i<3;++i) {
            Group& g=groups[i];
            if (g.data.empty() || !g.upload(d)) continue;
            const Mesh& m=meshes[i];
            const float phase[]={float(fmod(now*.001*m.rate,1.)),*scale,0,0};
            if (FAILED(d->SetVertexShaderConstantF(10,phase,1)) ||
                FAILED(d->SetStreamSource(1,g.vb,0,sizeof(Instance))) ||
                FAILED(d->SetStreamSourceFreq(0,D3DSTREAMSOURCE_INDEXEDDATA|UINT(g.data.size()))) ||
                FAILED(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,flagArt.count,m.start,m.faces))) return;
        }
        // The coin NIF shares the flag instances and pitch. Its KF tracks
        // change the UVs, so only a single row of static positions is needed.
        if (!coins.atlas || !coins.bind(d)) return;
        d->SetVertexShaderConstantF(11,coinParams,2);
        d->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE);
        d->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA);
        d->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
        d->SetRenderState(D3DRS_BLENDOP,D3DBLENDOP_ADD);
        for (Group& g:groups) {
            if (g.data.empty() || !g.vb || g.first<g.end) continue;
            if (FAILED(d->SetStreamSource(1,g.vb,0,sizeof(Instance))) ||
                FAILED(d->SetStreamSourceFreq(0,D3DSTREAMSOURCE_INDEXEDDATA|UINT(g.data.size()))) ||
                FAILED(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,coins.count,0,coins.faces))) return;
        }
    }
};
