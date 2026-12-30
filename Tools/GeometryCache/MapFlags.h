#pragma once
#include <unordered_map>
#include <string>
#include "flagsVS.h"
#include "flagsPS.h"
#include "flagsNativeVS.h"
#include "flagsNativePS.h"

// The simulation never passes a plot or an entity to D3D. Keep a dense
// stream for each era, so a move changes at most two slots per endpoint.
struct MapFlags {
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
    } groups[3];
    std::unordered_map<UINT,Slot> slots;
    std::unordered_map<std::string,UINT> decals;
    IDirect3DVertexBuffer9* vertices=nullptr;
    IDirect3DIndexBuffer9* indices=nullptr;
    IDirect3DVertexDeclaration9* decl=nullptr;
    IDirect3DTexture9 *atlas=nullptr,*poses=nullptr;
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    UINT count=0;
    bool visible=false,failed=false;

    void lost() {
        for (Group& g:groups) g.lost();
        MapModels::release(vertices); MapModels::release(indices);
        MapModels::release(atlas); MapModels::release(poses);
        MapModels::release(decl); MapModels::release(vs); MapModels::release(ps);
        failed=false;
    }
    void clear() {
        lost();
        for (Group& g:groups) g=Group();
        slots.clear(); decals.clear();
        visible=false;
    }
    bool load(IDirect3DDevice9* d) {
        MapModels::File file;
        struct { UINT magic,n,v,i; } h;
        D3DCAPS9 caps;
        if (!file.open(L"C2CMapFlags.bin") || !file.read(&h,sizeof(h)) ||
            h.magic!=0x31474c46 || !h.n || h.n>240 || !h.v || h.v>512 || !h.i || h.i>8192 ||
            !file.read(meshes,sizeof(meshes)) || FAILED(d->GetDeviceCaps(&caps)) ||
            !MapHeights::supported(d,caps,D3DFMT_A16B16G16R16F)) return false;
        for (const Mesh& m:meshes)
            if (!m.faces || m.start>=h.i || m.faces>(h.i-m.start)/3 || !(m.rate>0 && m.rate<100)) return false;
        decals.clear();
        for (UINT i=0;i<h.n;++i) {
            char name[160];
            if (!file.read(name,sizeof(name)) || name[159]) return false;
            decals[name]=16+i;
        }
        count=h.v;
        const D3DVERTEXELEMENT9 elements[]={
            {0,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_POSITION,0},
            {1,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,0},
            {1,16,D3DDECLTYPE_D3DCOLOR,0,D3DDECLUSAGE_COLOR,0},
            {1,20,D3DDECLTYPE_D3DCOLOR,0,D3DDECLUSAGE_COLOR,1},
            {1,24,D3DDECLTYPE_FLOAT1,0,D3DDECLUSAGE_TEXCOORD,1},D3DDECL_END()};
        return SUCCEEDED(d->CreateVertexDeclaration(elements,&decl)) &&
            SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(view.nativeGround ? flagsNativeVS : flagsVS),&vs)) &&
            SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(view.nativeGround ? flagsNativePS : flagsPS),&ps)) &&
            SUCCEEDED(d->CreateVertexBuffer(16*h.v,D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&vertices,nullptr)) &&
            SUCCEEDED(d->CreateIndexBuffer(2*h.i,D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&indices,nullptr)) &&
            MapModels::ObjectArt::palette(d,file,64,poses,512) &&
            file.upload(vertices,16*h.v) && file.upload(indices,2*h.i) && file.texture(d,&atlas);
    }
    bool ready(IDirect3DDevice9* d) {
        if (failed) return false;
        if (atlas || load(d)) return true;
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
    bool put(UINT id,int x,int y,const Style* style) {
        if (!style) { erase(id); return true; }
        if (unsigned(style->era)>=3 || !style->decal) return false;
        char path[160];
        unsigned n=0;
        for (const wchar_t* p=style->decal;*p;++p) {
            if (n==159 || *p>127) return false;
            path[n++]=*p=='\\' ? '/' : char(*p>='A' && *p<='Z' ? *p+32 : *p);
        }
        path[n]=0;
        auto tex=decals.find(path);
        if (tex==decals.end()) return false;
        UINT era=style->era;
        const Instance value={x+.5f,y+.5f,float(tex->second),float(style->count+16*style->white+32*(id&1)),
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

    bool pending() const { return visible && !slots.empty(); }
    void render(IDirect3DDevice9* d,const float* clip,const MapSurface& surface) {
        if (!pending() || !ready(d)) return;
        const MapHeights& field=surface.field;
        if (!view.nativeGround && (!surface.texture || !field.valid(view.w,view.h))) return;
        const float grid[]={float(view.w),float(view.h),view.scale,surface.borders.coast.sea};
        const float inv[]={field.tw ? 1.f/field.tw : 0,field.th ? 1.f/field.th : 0,
                           view.wrap&1?1.f:0.f,view.wrap&2?1.f:0.f};
        const DWORD z=D3DVERTEXTEXTURESAMPLER0;
        if (FAILED(d->SetVertexDeclaration(decl)) || FAILED(d->SetVertexShader(vs)) || FAILED(d->SetPixelShader(ps)) ||
            FAILED(d->SetVertexShaderConstantF(0,clip,4)) || FAILED(d->SetVertexShaderConstantF(7,grid,1)) ||
            FAILED(d->SetVertexShaderConstantF(8,inv,1)) || FAILED(d->SetTexture(z,field.terrain)) ||
            FAILED(d->SetTexture(z+1,poses)) || FAILED(d->SetTexture(0,surface.texture)) || FAILED(d->SetTexture(1,atlas)) ||
            FAILED(d->SetStreamSource(0,vertices,0,16)) || FAILED(d->SetIndices(indices)) ||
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
            const float phase[]={float(fmod(now*.001*m.rate,1.)),0,0,0};
            if (FAILED(d->SetVertexShaderConstantF(10,phase,1)) ||
                FAILED(d->SetStreamSource(1,g.vb,0,sizeof(Instance))) ||
                FAILED(d->SetStreamSourceFreq(0,D3DSTREAMSOURCE_INDEXEDDATA|UINT(g.data.size()))) ||
                FAILED(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,count,m.start,m.faces))) return;
        }
    }
};
