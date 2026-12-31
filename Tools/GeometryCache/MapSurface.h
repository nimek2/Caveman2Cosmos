#pragma once
#include <vector>
#include "MapModels.h"
#include "MapBorders.h"
#include "MapCities.h"
#include "MapEffects.h"
#include "surfaceVS.h"
#include "surfacePS.h"

// Reuse the native terrain stream and clip transform. Splat materials share
// 9x9 grids. Submit each occupied grid once at the end of the terrain pass.
struct MapSurface {
    MapHeights field;
    MapModels models;
    MapBorders borders;
    MapCities cities;
    MapEffects effects;
    bool pending() const { return !batches.empty() || !models.blocks.empty(); }
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    IDirect3DTexture9* texture=nullptr;
    UINT w=0,h=0,wrap=0;
    float size=0;
    std::vector<BYTE> occupied;

    // Fallback for frames without a BtS fog texture. The managed mask
    // already holds the previous goal when a patch arrives.
    // Store only the start time and the difference from the new goal. A second
    // change mid-fade starts from the brightness currently on screen.
    struct Fade { float start,delta; };
    IDirect3DTexture9* fades=nullptr;
    ULONGLONG epoch=0;
    float fadeEnd=0;
    static constexpr float lighten=.48f, darken=2.1f, explored=.49f;

    float seconds() const { return float(GetTickCount64()-epoch)*.001f; }
    static float goal(DWORD cell) {
        return !(cell&0x100000) ? 0.f : (cell&128) ? 1.f : explored;
    }
    void releaseFades() {
        if (fades) fades->Release();
        fades=nullptr;
        fadeEnd=0;
    }
    void transition(Fade& f,DWORD from,DWORD to,float now) {
        if (!(to&0x100000)) { f={}; return; } // Never expose a tile hidden from the new viewer.
        float delta=goal(from)-goal(to);
        if (f.delta && now-f.start<7*darken)
            delta+=f.delta*std::exp((f.start-now)/(f.delta<0 ? lighten : darken));
        f={now,delta};
        fadeEnd=(std::max)(fadeEnd,now+7*(delta<0 ? lighten : darken));
    }

    // Shared by the ground and its overlay passes. No texture edits per frame.
    void bindFog(IDirect3DDevice9* d,bool useMask,IDirect3DTexture9* fog=nullptr,float fw=1,float fh=1) {
        // s1 is reused by the material passes. Keep the same texture on s8
        // and account for the padding outside the map on the right/bottom.
        if (fog && SUCCEEDED(d->SetTexture(8,fog))) {
            const float clock[]={-2.f,4.f*w/fw,4.f*h/fh,explored};
            d->SetPixelShaderConstantF(6,clock,1);
            if (fades) releaseFades();
            epoch=0;
            return;
        }
        // Only the fallback needs its own history. Start from the settled
        // mask and try allocation once per fallback interval.
        if (useMask && !epoch) {
            epoch=GetTickCount64();
            D3DLOCKED_RECT r;
            if (SUCCEEDED(d->CreateTexture(w,h,1,0,D3DFMT_G32R32F,D3DPOOL_MANAGED,&fades,nullptr))) {
                if (FAILED(fades->LockRect(0,&r,nullptr,0))) releaseFades();
                else {
                    for (UINT y=0;y<h;++y) memset(static_cast<BYTE*>(r.pBits)+y*r.Pitch,0,w*sizeof(Fade));
                    if (FAILED(fades->UnlockRect(0))) releaseFades();
                }
            }
        }
        const float now=fades ? seconds() : 0;
        // The fallback stores discrete timestamps, not filtered brightness.
        const bool active=useMask && fades && now<fadeEnd && SUCCEEDED(d->SetTexture(8,fades)) &&
            SUCCEEDED(d->SetSamplerState(8,D3DSAMP_MINFILTER,D3DTEXF_POINT)) &&
            SUCCEEDED(d->SetSamplerState(8,D3DSAMP_MAGFILTER,D3DTEXF_POINT)) &&
            (!(wrap&1) || SUCCEEDED(d->SetSamplerState(8,D3DSAMP_ADDRESSU,D3DTADDRESS_WRAP))) &&
            (!(wrap&2) || SUCCEEDED(d->SetSamplerState(8,D3DSAMP_ADDRESSV,D3DTADDRESS_WRAP)));
        const float clock[]={active ? now : -1.f,1/lighten,1/darken,explored};
        d->SetPixelShaderConstantF(6,clock,1);
    }

    struct Batch {
        IDirect3DIndexBuffer9* ib;
        UINT page,offset,first;
        UINT64 generation;
        float transform[28];
        unsigned mask;
    };
    std::vector<Batch> batches;
    float lastX=0,lastY=0;
    unsigned covered=0, pages=0;

    void discard() {
        for (Batch& b:batches) b.ib->Release();
        batches.clear();
        models.blocks.clear();
        covered=pages=0;
    }
    void close() {
        discard();
        releaseFades();
        epoch=0;
        if (texture) texture->Release();
        if (vs) vs->Release();
        if (ps) ps->Release();
        texture=nullptr; vs=nullptr; ps=nullptr;
        occupied.clear();
        cities.clear();
        effects.clear();
        borders.lost();
        models.lost();
        models=MapModels();
    }
    ~MapSurface() { close(); }

    // Keep the original texture layout for terrain, borders, fog and the
    // procedural fallback. Only MapModels consumes the crossing bits.
    bool patch(UINT first,const DWORD* data,UINT count) {
        if (!texture || !data || !count || first>=w*h || count>w*h-first) return false;
        const UINT y=first/w,end=(first+count-1)/w;
        RECT rect={0,LONG(y),LONG(w),LONG(end+1)};
        if (y==end) { rect.left=first%w; rect.right=rect.left+count; }
        D3DLOCKED_RECT r;
        if (FAILED(texture->LockRect(0,&r,&rect,0))) return false;
        D3DLOCKED_RECT history;
        if (fades && FAILED(fades->LockRect(0,&history,&rect,0))) releaseFades();
        const float now=fades ? seconds() : 0;
        for (UINT row=y;row<=end;++row) {
            const UINT x=first%w,n=(std::min)(w-x,count);
            DWORD* dst=reinterpret_cast<DWORD*>(static_cast<BYTE*>(r.pBits)+(row-y)*r.Pitch)+(x-rect.left);
            Fade* line=fades ? reinterpret_cast<Fade*>(static_cast<BYTE*>(history.pBits)+(row-y)*history.Pitch)+(x-rect.left) : nullptr;
            for (UINT i=0;i<n;++i) {
                const DWORD next=data[i]&0x0f1f1fffu;
                if (line && ((dst[i]^next)&0x100080)) transition(line[i],dst[i],next,now);
                dst[i]=next;
            }
            first+=n; data+=n; count-=n;
        }
        if (fades && FAILED(fades->UnlockRect(0))) releaseFades();
        return SUCCEEDED(texture->UnlockRect(0));
    }

    unsigned update(IDirect3DDevice9* d,UINT width,UINT height,float step,UINT flags,const DWORD* data) {
        discard();
        if (!data || !width || !height || step<=0 || width>16384 || height>16384) {
            close();
            return 0;
        }
        if (w!=width || h!=height) close();
        w=width; h=height; size=step; wrap=flags&3;
        if ((!vs && FAILED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(surfaceVS),&vs))) ||
            (!ps && FAILED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(surfacePS),&ps))) ||
            (!texture && FAILED(d->CreateTexture(w,h,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&texture,nullptr)))) {
            close();
            return 0;
        }
        if (flags&4) field.dirty=true;
        models.update(w,h,size,flags,data);
        if (!patch(0,data,w*h)) { close(); return 0; }
        occupied.resize(w*h);
        for (UINT y=0;y<h;y++) {
            // Each splat covers four quarter plots at a shared corner.
            const UINT below=y ? y-1 : ((wrap&2) ? h-1 : y);
            for (UINT x=0;x<w;x++) {
                const UINT right=x+1<w ? x+1 : ((wrap&1) ? 0 : x);
                const DWORD roads=data[y*w+x]|data[below*w+x]|data[y*w+right]|data[below*w+right];
                occupied[y*w+x]=((data[y*w+x]&0xf0000)|(roads>>24))!=0;
            }
        }
        // Rivers, routes, and (with AMR4) floodplains in the river pass.
        return 3u | (models.active && models.flood ? 4u : 0u);
    }

    template<class Buffer> void collect(IDirect3DDevice9* d,const Buffer& vb,UINT count,UINT start,const float* placement) {
        if (models.ready(d,field)) {
            models.collect(d,placement);
            return;
        }
        Batch b={};
        float* c=b.transform;
        if (FAILED(d->GetVertexShaderConstantF(0,c,7)) || c[16]!=1 || c[21]!=1 || c[26]!=1) return;
        if (c[19]!=lastX || c[23]!=lastY) {
            lastX=c[19]; lastY=c[23]; covered=0;
        }
        if (covered==0xffff) return;
        const int cx=int(floorf(lastX/size+w*0.5f));
        const int cy=int(floorf(lastY/size+h*0.5f));
        for (UINT j=0;j<count/81;j++) {
            const UINT bit=vb.patch.cell[j];
            if (bit>=16 || (covered&(1u<<bit))) continue;
            const int x=cx+int(bit%4),y=cy-int(bit/4);
            const UINT col=UINT((x+int(w))%int(w)),row=UINT((y+int(h))%int(h));
            if (col>=w || row>=h || !occupied[row*w+col]) continue;
            covered|=1u<<bit;
            b.mask|=1u<<j;
        }
        if (!b.mask || FAILED(d->GetIndices(&b.ib)) || !b.ib) return;
        b.page=vb.index; b.offset=vb.base; b.generation=vb.generation; b.first=start;
        batches.push_back(b);
        pages|=1u<<vb.index;
    }

    void draw(IDirect3DDevice9* d,TerrainStore& store,GroundGrid* patches=nullptr,bool overview=false) {
        IDirect3DStateBlock9* saved=nullptr;
        if (!patches && FAILED(d->CreateStateBlock(D3DSBT_ALL,&saved))) { discard(); return; }
        if (!patches) bindFog(d,false);
        const bool shared=patches && !models.active;
        const float grid[]={1/size,w*0.5f,h*0.5f,shared ? 1.f : 0.f};
        const float phase[]={1.f/w,1.f/h,-6.2831853f*(GetTickCount()%5000)*0.0002f,0};
        const float bias=-0.000003f;
        DWORD biasBits; memcpy(&biasBits,&bias,4);
        const bool ready=SUCCEEDED(d->SetFVF(D3DFVF_XYZ|D3DFVF_TEX2))
            && SUCCEEDED(d->SetVertexShader(vs)) && SUCCEEDED(d->SetPixelShader(ps))
            && SUCCEEDED(d->SetVertexShaderConstantF(7,grid,1)) && SUCCEEDED(d->SetPixelShaderConstantF(0,phase,1))
            && SUCCEEDED(d->SetTexture(0,texture))
            && SUCCEEDED(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT))
            && SUCCEEDED(d->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_POINT))
            && SUCCEEDED(d->SetSamplerState(0,D3DSAMP_MIPFILTER,D3DTEXF_NONE))
            && SUCCEEDED(d->SetSamplerState(0,D3DSAMP_ADDRESSU,(wrap&1)?D3DTADDRESS_WRAP:D3DTADDRESS_BORDER))
            && SUCCEEDED(d->SetSamplerState(0,D3DSAMP_ADDRESSV,(wrap&2)?D3DTADDRESS_WRAP:D3DTADDRESS_BORDER))
            && SUCCEEDED(d->SetSamplerState(0,D3DSAMP_BORDERCOLOR,0))
            && SUCCEEDED(d->SetSamplerState(0,D3DSAMP_SRGBTEXTURE,FALSE))
            && SUCCEEDED(d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE))
            && SUCCEEDED(d->SetRenderState(D3DRS_ZENABLE,TRUE))
            && SUCCEEDED(d->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL))
            && SUCCEEDED(d->SetRenderState(D3DRS_DEPTHBIAS,biasBits))
            && SUCCEEDED(d->SetRenderState(D3DRS_ALPHATESTENABLE,FALSE))
            && SUCCEEDED(d->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE))
            && SUCCEEDED(d->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA))
            && SUCCEEDED(d->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA))
            && SUCCEEDED(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE));
        if (ready && models.active) {
            models.objects.sea=borders.coast.sea;
            if (!models.render(d,field,overview)) models.active=false;
            if (patches && models.active && (overview ? borders.active && borders.allViews : borders.active || borders.coast.batched()))
                borders.finish(d,*patches,field,models,texture,overview);
            if (models.active) cities.render(d,models,field,texture,borders.coast.sea);
            d->SetStreamSourceFreq(0,1);
            d->SetStreamSourceFreq(1,1);
            if (models.active && !overview) effects.render(d,models,field,texture,borders.coast.sea,cities);
        }
        // Procedural road and river fallback when the model pack is missing.
        if (ready && shared) {
            const float inv[]={1.f/(field.tw ? field.tw : 1),1.f/(field.th ? field.th : 1),0,0};
            const DWORD z=D3DVERTEXTEXTURESAMPLER0;
            if (!field.valid(w,h) || FAILED(d->SetVertexShaderConstantF(8,inv,1)) ||
                FAILED(d->SetTexture(z,field.terrain)) ||
                FAILED(d->SetSamplerState(z,D3DSAMP_MINFILTER,D3DTEXF_POINT)) ||
                FAILED(d->SetSamplerState(z,D3DSAMP_MAGFILTER,D3DTEXF_POINT)) ||
                FAILED(d->SetSamplerState(z,D3DSAMP_MIPFILTER,D3DTEXF_NONE))) {
                discard();
                return;
            }
            d->SetVertexShaderConstantF(0,models.matrix,7);
            patches->draw(d);
        }
        if (ready) for (const Batch& b:batches) {
            auto& page=store.segments[b.page];
            if (!page.buffer || b.generation!=page.generation ||
                FAILED(d->SetVertexShaderConstantF(0,b.transform,7)) ||
                FAILED(d->SetStreamSource(0,page.buffer,b.offset,28)) || FAILED(d->SetIndices(b.ib))) continue;
            for (UINT i=0;i<16;) {
                if (!(b.mask&(1u<<i))) { ++i; continue; }
                const UINT first=i++;
                while (i<16 && (b.mask&(1u<<i))) ++i;
                d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,81*first,81*(i-first),b.first+384*first,128*(i-first));
            }
            page.lastBind=++store.sequence;
            page.dirty=true;
        }
        if (saved) { saved->Apply(); saved->Release(); }
        discard();
    }
};
