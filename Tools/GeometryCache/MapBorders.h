#pragma once
#include "bordersVS.h"
#include "MapCoast.h"
#include "bordersPS.h"

// Draw after the road and river models, before native units. Terrain pages
// own all vertices. Only the XY offsets are streamed, once per visible patch.
struct MapBorders {
    MapCoast coast;
    struct Origin { float x,y; };
    struct Group {
        IDirect3DIndexBuffer9* ib=nullptr;
        UINT page,offset,start,count;
        UINT64 generation;
        std::vector<Origin> origins;
    };
    std::vector<Group> groups;
    UINT used=0,total=0,capacity=0;
    bool active=false,failed=false,restart=false;
    bool overview=false;
    IDirect3DVertexDeclaration9* layout=nullptr;
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    IDirect3DTexture9 *sheets=nullptr,*masks=nullptr,*palette=nullptr;
    IDirect3DVertexBuffer9* offsets=nullptr;

    void discard() {
        for (UINT i=0;i<used;++i) {
            MapModels::release(groups[i].ib);
            groups[i].origins.clear();
        }
        used=total=0;
        overview=false;
    }
    void lost() {
        discard();
        MapModels::release(layout);
        MapModels::release(vs);
        MapModels::release(ps);
        MapModels::release(sheets);
        MapModels::release(masks);
        MapModels::release(palette);
        MapModels::release(offsets);
        capacity=0;
        active=false;
        failed=restart=false;
    }
    ~MapBorders() { lost(); }

    bool declaration(IDirect3DDevice9* d) {
        const D3DVERTEXELEMENT9 elements[]={
            {0,0,D3DDECLTYPE_FLOAT3,0,D3DDECLUSAGE_POSITION,0},
            {1,0,D3DDECLTYPE_FLOAT2,0,D3DDECLUSAGE_TEXCOORD,0},D3DDECL_END()};
        return layout || SUCCEEDED(d->CreateVertexDeclaration(elements,&layout));
    }
    bool open(IDirect3DDevice9* d) {
        MapModels::File file;
        DWORD magic;
        return file.open(L"C2CMapBorders.bin") && file.read(&magic,4) && magic==0x31445242 &&
            file.texture(d,&sheets) && file.texture(d,&masks) &&
            declaration(d) &&
            SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(bordersVS),&vs)) &&
            SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(bordersPS),&ps)) &&
            SUCCEEDED(d->CreateTexture(128,1,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&palette,nullptr));
    }
    bool enable(IDirect3DDevice9* d,const DWORD* colors,UINT count) {
        discard();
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

    template<class Buffer> void collect(IDirect3DDevice9* d,const Buffer& vb,UINT count,UINT start,
                                        const float* placement) {
        if (overview) return;
        if (!total) {
            D3DMATRIX projection;
            if (FAILED(d->GetTransform(D3DTS_PROJECTION,&projection)) || projection._44!=0) {
                // The globe atlas is drawn from above. Its water is shaded
                // with the ground, without a second set of patch placements.
                overview=true;
                return;
            }
        }
        UINT i=0;
        for (;i<used;++i) {
            const Group& g=groups[i];
            if (g.page==vb.index && g.offset==vb.base && g.generation==vb.generation &&
                g.start==start && g.count==count) break;
        }
        if (i==groups.size()) groups.emplace_back();
        Group& g=groups[i];
        if (i==used) {
            if (FAILED(d->GetIndices(&g.ib)) || !g.ib) { failed=true; coast.groundOnly=true; return; }
            g.page=vb.index; g.offset=vb.base; g.generation=vb.generation;
            g.start=start; g.count=count;
            ++used;
        }
        g.origins.push_back({placement[3],placement[7]});
        ++total;
    }

    bool render(IDirect3DDevice9* d,TerrainStore& store,const MapHeights& field,
                const MapModels& models,IDirect3DTexture9* surface) {
        if (capacity<total) {
            MapModels::release(offsets);
            capacity=0;
            if (FAILED(d->CreateVertexBuffer((total+64)*sizeof(Origin),D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,
                0,D3DPOOL_DEFAULT,&offsets,nullptr))) return false;
            capacity=total+64;
        }
        void* dst;
        if (FAILED(offsets->Lock(0,total*sizeof(Origin),&dst,D3DLOCK_DISCARD))) return false;
        Origin* p=static_cast<Origin*>(dst);
        for (UINT i=0;i<used;++i) {
            const auto& v=groups[i].origins;
            memcpy(p,v.data(),v.size()*sizeof(Origin));
            p+=v.size();
        }
        if (FAILED(offsets->Unlock())) return false;

        const float grid[]={float(models.w),float(models.h),models.scale,coast.sea};
        const float inv[]={1.f/field.tw,1.f/field.th,0,0};
        const float step[]={1.f/models.w,1.f/models.h,(GetTickCount()%4096000)*(.001f/4096),0};
        const DWORD z=D3DVERTEXTEXTURESAMPLER0;
        if (!declaration(d) || FAILED(d->SetVertexDeclaration(layout)) ||
            FAILED(d->SetVertexShaderConstantF(0,models.matrix,7)) ||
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
        if (coast.batched() && models.wet) {
            if (!coast.bind(d) || !drawPatches(d,store)) coast.groundOnly=true;
            d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE);
        }
        if (!active) return true;
        return SUCCEEDED(d->SetVertexShader(vs)) && SUCCEEDED(d->SetPixelShader(ps)) && drawPatches(d,store);
    }

    bool drawPatches(IDirect3DDevice9* d,TerrainStore& store) {
        for (UINT i=0,first=0;i<used;++i) {
            const Group& g=groups[i];
            auto& page=store.segments[g.page];
            if (!page.buffer || g.generation!=page.generation ||
                FAILED(d->SetStreamSource(0,page.buffer,g.offset,28)) || FAILED(d->SetIndices(g.ib)) ||
                FAILED(d->SetStreamSource(1,offsets,first*sizeof(Origin),sizeof(Origin))) ||
                FAILED(d->SetStreamSourceFreq(0,D3DSTREAMSOURCE_INDEXEDDATA|UINT(g.origins.size()))) ||
                FAILED(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,g.count,g.start,g.count/81*128))) return false;
            page.lastBind=++store.sequence;
            page.dirty=true;
            first+=g.origins.size();
        }
        return true;
    }

    void finish(IDirect3DDevice9* d,TerrainStore& store,const MapHeights& field,
                const MapModels& models,IDirect3DTexture9* surface) {
        if (!total) return;
        if ((active && !models.objects.network) || !field.terrain || !render(d,store,field,models,surface)) {
            failed=true;
            coast.groundOnly=true;
        }
    }
};
