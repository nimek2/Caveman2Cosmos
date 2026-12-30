#pragma once

#include "MapSurface.h"
#include "MapGround.h"
using VB = IDirect3DVertexBuffer9;
struct Device;
static Device* surfaceDevice=nullptr;

// Stream zero is the only stream that can point into a shared page.
struct Device final : Object<IDirect3DDevice9,Device> {
    CRITICAL_SECTION cs;
    TerrainStore terrain;
    MapSurface surface;
    MapGround ground;
    TerrainBuffer* proxies[1024]={};
    bool recording=false,recordsStream=false;
    UINT pinned=0;
    std::atomic<bool> locatePatch{false};
    DWORD lastTrim=0;
    UINT landscapeFrame=0;
    std::vector<LandscapeCache::Footprint> visible[2];
    bool boundTerrain=false;
    bool trimmed=false;
    HRESULT STDMETHODCALLTYPE SetPixelShader(IDirect3DPixelShader9* shader) override {
        HRESULT hr=actual->SetPixelShader(shader);
        // Filter before querying the device. A state block can still have
        // changed either shader, so verify both before skipping a draw.
        if (SUCCEEDED(hr) && !recording) {
            auto& water=surface.borders.coast.water;
            water.bound=shader && shader==water.ps;
        }
        return hr;
    }
    HRESULT STDMETHODCALLTYPE CreatePixelShader(const DWORD* code,IDirect3DPixelShader9** out) override {
        HRESULT hr=actual->CreatePixelShader(code,out);
        if (SUCCEEDED(hr) && code[0]==D3DPS_VERSION(1,1))
            MapWater::identify(*out,surface.borders.coast.water.ps,524,0xfe48b0c3);
        return hr;
    }
    HRESULT STDMETHODCALLTYPE CreateVertexShader(const DWORD* code,IDirect3DVertexShader9** out) override {
        HRESULT hr=actual->CreateVertexShader(code,out);
        if (SUCCEEDED(hr) && code[0]==D3DVS_VERSION(1,1))
            MapWater::identify(*out,surface.borders.coast.water.vs,628,0x4430c160);
        return hr;
    }
    void trimLandscape();
    explicit Device(IDirect3DDevice9* p) : Object(p) {
        InitializeCriticalSection(&cs);
        if (!surfaceDevice) surfaceDevice=this;
        D3DCAPS9 caps={};
        terrain.disabled=FAILED(p->GetDeviceCaps(&caps)) || !(caps.DevCaps2&D3DDEVCAPS2_STREAMOFFSET);
    }
    ~Device() { if (surfaceDevice==this) surfaceDevice=nullptr; DeleteCriticalSection(&cs); }
    TerrainBuffer*& bucket(VB* p) { return proxies[(UINT(p)>>4)%_countof(proxies)]; }
    TerrainBuffer* find(VB* p);
    HRESULT protectStream();
    HRESULT wrapBlock(IDirect3DStateBlock9** out);

    HRESULT STDMETHODCALLTYPE DrawIndexedPrimitive(D3DPRIMITIVETYPE,INT,UINT,UINT,UINT,UINT) override;
    HRESULT STDMETHODCALLTYPE Present(const RECT*,const RECT*,HWND,const RGNDATA*) override;
    HRESULT STDMETHODCALLTYPE Reset(D3DPRESENT_PARAMETERS*) override;
    HRESULT STDMETHODCALLTYPE CreateStateBlock(D3DSTATEBLOCKTYPE,IDirect3DStateBlock9**) override;
    HRESULT STDMETHODCALLTYPE BeginStateBlock() override;
    HRESULT STDMETHODCALLTYPE EndStateBlock(IDirect3DStateBlock9**) override;
    HRESULT STDMETHODCALLTYPE CreateVertexBuffer(UINT,DWORD,DWORD,D3DPOOL,VB**,HANDLE*) override;
    HRESULT STDMETHODCALLTYPE SetStreamSource(UINT,VB*,UINT,UINT) override;
    HRESULT STDMETHODCALLTYPE GetStreamSource(UINT,VB**,UINT*,UINT*) override;
    HRESULT STDMETHODCALLTYPE ProcessVertices(UINT,UINT,UINT,VB*,IDirect3DVertexDeclaration9*,DWORD) override;
};

struct TerrainBuffer final : Object<VB,TerrainBuffer> {
    Device* owner;
    TerrainBuffer* next;
    TerrainStore::Slot* slot;
    UINT bytes,index=0,base=0;
    TerrainStore::Segment& page() const { return owner->terrain.segments[index]; }
    UINT64 generation=0;
    DWORD priority=0;
    LandscapeCache::Footprint patch{};
    UINT lastFrame=~0u;
    std::unique_ptr<BYTE[]> staging;
    bool writing=false,valid=false;
    TerrainBuffer(Device* d,UINT size,TerrainStore::Slot* s)
        : Object(nullptr),owner(d),next(d->bucket(this)),slot(s),bytes(size) {
        d->AddRef();
        d->bucket(this)=this;
    }
    ~TerrainBuffer() {
        {
            Guard guard(owner->cs);
            auto** link=&owner->bucket(this);
            while (*link!=this) link=&(*link)->next;
            *link=next;
            if (actual) --owner->pinned;
            if (owner->terrain.bound==this) owner->terrain.bound=nullptr;
            if (patch.known) owner->terrain.retired=true;
            owner->terrain.release(slot,bytes);
            if (LandscapeCache::installed && !owner->terrain.live) {
                owner->trimLandscape();
                owner->trimmed=false;
            }
        }
        owner->Release();
    }
    HRESULT STDMETHODCALLTYPE GetDevice(IDirect3DDevice9** out) override {
        if (!out) return D3DERR_INVALIDCALL;
        owner->AddRef();
        *out=owner;
        return S_OK;
    }
    D3DRESOURCETYPE STDMETHODCALLTYPE GetType() override { return D3DRTYPE_VERTEXBUFFER; }
    void STDMETHODCALLTYPE PreLoad() override { /* Loading all candidates would evict visible terrain. */ }
    DWORD STDMETHODCALLTYPE SetPriority(DWORD p) override {
        Guard guard(owner->cs);
        DWORD old=priority;
        priority=p;
        if (actual) actual->SetPriority(p);
        return old;
    }
    DWORD STDMETHODCALLTYPE GetPriority() override { Guard guard(owner->cs); return priority; }
    HRESULT STDMETHODCALLTYPE SetPrivateData(REFGUID id,const void* p,DWORD n,DWORD flags) override {
        Guard guard(owner->cs);
        HRESULT hr=pin();
        return FAILED(hr) ? hr : actual->SetPrivateData(id,p,n,flags);
    }
    HRESULT STDMETHODCALLTYPE GetPrivateData(REFGUID id,void* p,DWORD* n) override {
        Guard guard(owner->cs);
        return actual ? actual->GetPrivateData(id,p,n) : D3DERR_NOTFOUND;
    }
    HRESULT STDMETHODCALLTYPE FreePrivateData(REFGUID id) override {
        Guard guard(owner->cs);
        return actual ? actual->FreePrivateData(id) : D3DERR_NOTFOUND;
    }
    HRESULT STDMETHODCALLTYPE GetDesc(D3DVERTEXBUFFER_DESC* out) override {
        if (!out) return D3DERR_INVALIDCALL;
        *out={D3DFMT_VERTEXDATA,D3DRTYPE_VERTEXBUFFER,D3DUSAGE_WRITEONLY,D3DPOOL_MANAGED,bytes,D3DFVF_XYZ|D3DFVF_TEX2};
        return S_OK;
    }
    HRESULT STDMETHODCALLTYPE Lock(UINT offset,UINT length,void** out,DWORD flags) override {
        Guard guard(owner->cs);
        if (actual) return actual->Lock(offset,length,out,flags);
        if (!out || writing || offset>=bytes || length>bytes-offset ||
            (flags&~D3DLOCK_NOSYSLOCK)) return D3DERR_INVALIDCALL;
        if (!staging) {
            staging.reset(new(std::nothrow) BYTE[bytes]);
            if (!staging) return E_OUTOFMEMORY;
            if (offset || (length && length!=bytes)) {
                if (!valid) memset(staging.get(),0,bytes);
                else if (!owner->terrain.transfer(slot,staging.get(),bytes,false)) {
                    staging.reset();
                    return D3DERR_DRIVERINTERNALERROR;
                }
            }
        }
        *out=staging.get()+offset;
        writing=true;
        return S_OK;
    }
    HRESULT upload(VB* vb,UINT start,DWORD flags,const BYTE* src) {
        void* dst=nullptr;
        HRESULT hr=vb->Lock(start,bytes,&dst,flags);
        if (FAILED(hr)) return hr;
        if (src) memcpy(dst,src,bytes);
        else memset(dst,0,bytes);
        return vb->Unlock();
    }
    HRESULT STDMETHODCALLTYPE Unlock() override {
        Guard guard(owner->cs);
        if (actual) return actual->Unlock();
        if (!writing) return D3DERR_INVALIDCALL;
        writing=false;
        valid=true;
        auto& store=owner->terrain;
        // A currently bound stream can be drawn again without SetStreamSource.
        // Synchronize that rare rewrite. Other writes can wait for the next bind.
        HRESULT hr=S_OK;
        if (store.bound==this && generation==page().generation)
            hr=upload(page().buffer,base,0,staging.get());
        else generation=0;
        if (FAILED(hr)) generation=0;
        if (LandscapeCache::installed) {
            if (patch.known) store.retired=true;
            patch.measure(staging.get(),bytes);
            if (store.bound==this) owner->locatePatch=!LandscapeCache::Grid::active && patch.pending();
        }
        // On a full disk retain just this copy and stop converting new buffers.
        if (owner->terrain.transfer(slot,staging.get(),bytes,true)) staging.reset();
        else owner->terrain.disabled=true;
        return hr;
    }
    HRESULT read(const BYTE*& data) {
        auto& store=owner->terrain;
        data=staging.get();
        if (valid && !data) {
            if (!store.transfer(slot,store.scratch,bytes,false)) return D3DERR_DRIVERINTERNALERROR;
            data=store.scratch;
        }
        return S_OK;
    }
    // Private data, device writes, other streams and state blocks need a
    // stable allocation whose contents survive segment reuse on stream zero.
    HRESULT pin() {
        if (actual) return S_OK;
        if (writing) return D3DERR_INVALIDCALL;
        auto& store=owner->terrain;
        const BYTE* data;
        HRESULT hr=read(data);
        if (FAILED(hr)) return hr;
        VB* vb=nullptr;
        hr=owner->actual->CreateVertexBuffer(bytes,D3DUSAGE_WRITEONLY,D3DFVF_XYZ|D3DFVF_TEX2,
                                             D3DPOOL_MANAGED,&vb,nullptr);
        if (FAILED(hr)) return hr;
        if (data) hr=upload(vb,0,0,data);
        if (SUCCEEDED(hr) && store.bound==this) {
            VB* current=nullptr;
            UINT offset,stride;
            hr=owner->actual->GetStreamSource(0,&current,&offset,&stride);
            if (SUCCEEDED(hr) && current && current==page().buffer)
                hr=owner->actual->SetStreamSource(0,vb,offset-base,stride);
            if (current) current->Release();
            if (SUCCEEDED(hr)) store.bound=nullptr;
        }
        if (FAILED(hr)) { vb->Release(); return hr; }
        vb->SetPriority(priority);
        actual=vb;
        ++owner->pinned;
        staging.reset();
        return S_OK;
    }
    HRESULT acquire() {
        auto& store=owner->terrain;
        if (store.lost) return D3DERR_DEVICELOST;
        if (writing) return D3DERR_INVALIDCALL;
        if (actual || generation==page().generation) return S_OK;
        const BYTE* data;
        HRESULT hr=read(data);
        if (FAILED(hr)) return hr;
        UINT start=store.cursor,next=store.active;
        DWORD flags=D3DLOCK_NOOVERWRITE;
        if (start+bytes>TerrainStore::segmentBytes) {
            UINT bound=store.bound ? store.bound->index : TerrainStore::count;
            next=store.selectSegment(owner->actual,bound,flags);
            start=0;
        }
        auto& target=store.segments[next];
        if (!target.buffer) {
            hr=owner->actual->CreateVertexBuffer(TerrainStore::segmentBytes,D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,
                D3DFVF_XYZ|D3DFVF_TEX2,D3DPOOL_DEFAULT,&target.buffer,nullptr);
            if (FAILED(hr)) {
                store.disabled=true;
                return pin();
            }
        }
        if (next!=store.active) {
            // A wide camera can exhaust the ring within one terrain pass.
            // Submit overlays before reusing any of their source vertices.
            if (owner->surface.pages & (1u<<next)) owner->surface.draw(owner->actual,store);
            // Even an unsuccessful Unlock may have changed the old bytes.
            ++target.generation;
            if (target.lastBind) store.retired=true;
        }
        hr=upload(target.buffer,start,flags,data);
        if (FAILED(hr)) return hr;
        store.active=index=next;
        base=start;
        generation=target.generation;
        store.cursor=start+bytes;
        return S_OK;
    }
};

TerrainBuffer* Device::find(VB* p) {
    for (auto* b=bucket(p);b;b=b->next)
        if (b==p) return b;
    return nullptr;
}

HRESULT Device::DrawIndexedPrimitive(D3DPRIMITIVETYPE type,INT base,UINT first,UINT count,UINT start,UINT primitives) {
    if (locatePatch.load(std::memory_order_relaxed)) {
        Guard guard(cs);
        if (terrain.bound && terrain.bound->patch.pending()) terrain.bound->patch.locate(actual);
        locatePatch=false;
    }
    if (surface.texture || ground.active) {
        if (terrain.bound && type==D3DPT_TRIANGLELIST && !base && !first && count && !(count%81)
            && count*28==terrain.bound->bytes && primitives==count/81*128)
        {
            // A shared VB has many world transforms. Retain by placement,
            // even if the renderer draws it again without rebinding it.
            float transform[12];
            const float* placement=nullptr;
            if (LandscapeCache::Grid::active && SUCCEEDED(actual->GetVertexShaderConstantF(4,transform,3))) {
                auto patch=terrain.bound->patch;
                patch.translate(transform);
                if (patch.known) visible[landscapeFrame&1].push_back(patch);
                placement=transform;
                boundTerrain=true;
            }
            if (surface.texture) surface.collect(actual,*terrain.bound,count,start,placement);
            if (ground.active) {
                HRESULT result=ground.draw(actual,surface.field,count,start,primitives,surface.texture,surface.wrap);
                if (SUCCEEDED(result)) return result;
            }
        }
        else {
            auto& coast=surface.borders.coast;
            bool sea=coast.active && coast.water.capture(actual);
            if (surface.pending()) surface.draw(actual,terrain);
            if (sea && coast.water.drawn) return D3D_OK;
        }
    }
    return actual->DrawIndexedPrimitive(type,base,first,count,start,primitives);
}

void Device::trimLandscape() {
    using namespace LandscapeCache;
    AcquireSRWLockExclusive(&lock);
    if (width && height) {
        for (Surface& s:surfaces) if (s.data) memset(s.keep,0,s.pages);
        if (Mesh::positions.data) memset(Mesh::positions.keep,0,Mesh::positions.pages);
        // The upload ring also contains grids from distant camera positions.
        // Only retain pages for this and the preceding terrain frame. Include
        // shared corners and wrapped edges, even across a segment rotation.
        for (auto* head:proxies) for (auto* b=head;b;b=b->next)
            if (landscapeFrame-b->lastFrame<=1 && (b->actual || b->generation==b->page().generation))
                b->patch.retain();
        for (const auto& frame:visible) for (const auto& patch:frame) patch.retain();
        Mesh::positions.trim();
        for (Surface& s:surfaces) s.trim();
    }
    ReleaseSRWLockExclusive(&lock);
}

HRESULT Device::Present(const RECT* src,const RECT* dst,HWND window,const RGNDATA* dirty) {
    if (LandscapeCache::installed) {
        Guard guard(cs);
        const DWORD now=GetTickCount();
        // A moving camera can stay within the same GPU segment. Advance
        // the page window independently, and ignore UI-only presentations.
        if (terrain.live && (!trimmed || now-lastTrim>=((terrain.retired || boundTerrain) ? 250u : 2000u))) {
            trimLandscape();
            trimmed=true;
            lastTrim=now;
            terrain.retired=false;
        }
        if (boundTerrain) {
            ++landscapeFrame;
            visible[landscapeFrame&1].clear();
            boundTerrain=false;
        }
    }
    if (surface.pending()) surface.discard();
    auto& water=surface.borders.coast.water;
    if (!water.sampled) water.lost();
    water.sampled=water.drawn=false;
    return actual->Present(src,dst,window,dirty);
}

HRESULT Device::Reset(D3DPRESENT_PARAMETERS* pp) {
    Guard lock(cs);
    for (auto* head : proxies)
        for (auto* b=head;b;b=b->next)
            if (b->writing) return D3DERR_INVALIDCALL;
    surface.discard();
    surface.borders.coast.water.bound=false;
    surface.borders.coast.lost();
    surface.borders.lost();
    surface.borders.restart=true;
    surface.cities.lost();
    surface.models.lost();
    surface.field.lost();
    ground.lost();
    terrain.resetBuffer();
    boundTerrain=false;
    landscapeFrame+=2;
    for (auto& frame:visible) frame.clear();
    locatePatch=false;
    trimmed=false;
    if (LandscapeCache::installed) trimLandscape();
    HRESULT hr=actual->Reset(pp);
    terrain.lost=FAILED(hr);
    return hr;
}

HRESULT Device::CreateVertexBuffer(UINT n,DWORD usage,DWORD fvf,D3DPOOL pool,VB** out,HANDLE* share) {
    // Only full-map BtS terrain grids. GetDesc still reports the requested pool.
    if (enabled && pool==D3DPOOL_MANAGED && usage==D3DUSAGE_WRITEONLY &&
        fvf==(D3DFVF_XYZ|D3DFVF_TEX2) && !share && out && n && !(n%gridBytes) && n<=16*gridBytes) {
        Guard lock(cs);
        if (auto* slot=terrain.reserve(n)) {
            if (auto* vb=new(std::nothrow) TerrainBuffer(this,n,slot)) {
                *out=vb;
                return S_OK;
            }
            terrain.release(slot,n);
        }
    }
    return actual->CreateVertexBuffer(n,usage,fvf,pool,out,share);
}

HRESULT Device::SetStreamSource(UINT stream,VB* p,UINT offset,UINT stride) {
    Guard lock(cs);
    auto* b=find(p);
    if (b) {
        if (offset>=b->bytes) return D3DERR_INVALIDCALL;
        HRESULT hr=(stream || recording) ? b->pin() : b->acquire();
        if (FAILED(hr)) return hr;
        p=b->actual;
        if (!p) {
            p=b->page().buffer;
            offset+=b->base;
        }
    }
    HRESULT hr=actual->SetStreamSource(stream,p,offset,stride);
    if (SUCCEEDED(hr) && !stream) {
        if (recording) recordsStream=true;
        else {
            terrain.bound=(b && !b->actual) ? b : nullptr;
            if (LandscapeCache::installed) {
                locatePatch.store(!LandscapeCache::Grid::active && terrain.bound && b->patch.pending(),std::memory_order_relaxed);
                if (b) {
                    b->lastFrame=landscapeFrame;
                    boundTerrain=true;
                }
            }
            if (terrain.bound) {
                auto& segment=b->page();
                segment.lastBind=++terrain.sequence;
                segment.dirty=true;
            }
        }
    }
    return hr;
}

HRESULT Device::GetStreamSource(UINT stream,VB** out,UINT* offset,UINT* stride) {
    Guard lock(cs);
    HRESULT hr=actual->GetStreamSource(stream,out,offset,stride);
    if (FAILED(hr) || !out || !*out) return hr;
    if (terrain.owns(*out)) {
        auto* b=terrain.bound;
        const bool matches=b && *out==b->page().buffer && b->generation==b->page().generation;
        (*out)->Release();
        *out=nullptr;
        if (!matches || !offset || *offset<b->base)
            return D3DERR_INVALIDCALL;
        *offset-=b->base;
        b->AddRef();
        *out=b;
    } else if (pinned) {
        for (auto* head : proxies) for (auto* b=head;b;b=b->next) if (b->actual==*out) {
            b->AddRef();
            (*out)->Release();
            *out=b;
            return hr;
        }
    }
    return hr;
}

HRESULT Device::ProcessVertices(UINT start,UINT dst,UINT n,VB* p,
                                IDirect3DVertexDeclaration9* decl,DWORD flags) {
    Guard lock(cs);
    if (auto* b=find(p)) {
        HRESULT hr=b->pin();
        if (FAILED(hr)) return hr;
        p=b->actual;
    }
    return actual->ProcessVertices(start,dst,n,p,decl,flags);
}

// A native state block may restore a stream long after the buffer wraps.
// Protect the source both on initial recording and on subsequent captures.
struct StreamBlock final : Object<IDirect3DStateBlock9,StreamBlock> {
    Device* owner;
    StreamBlock(IDirect3DStateBlock9* p,Device* d) : Object(p),owner(d) { owner->AddRef(); }
    ~StreamBlock() { owner->Release(); }
    HRESULT STDMETHODCALLTYPE GetDevice(IDirect3DDevice9** out) override {
        if (!out) return D3DERR_INVALIDCALL;
        owner->AddRef();
        *out=owner;
        return S_OK;
    }
    HRESULT STDMETHODCALLTYPE Capture() override {
        Guard lock(owner->cs);
        HRESULT hr=owner->protectStream();
        return FAILED(hr) ? hr : actual->Capture();
    }
};

HRESULT Device::protectStream() {
    if (!terrain.bound) return S_OK;
    // Apply and Draw*UP can change the native stream without going through us.
    VB* current=nullptr;
    UINT offset,stride;
    HRESULT hr=actual->GetStreamSource(0,&current,&offset,&stride);
    if (FAILED(hr)) return hr;
    if (current!=terrain.bound->page().buffer) terrain.bound=nullptr;
    if (current) current->Release();
    return terrain.bound ? terrain.bound->pin() : S_OK;
}

HRESULT Device::wrapBlock(IDirect3DStateBlock9** out) {
    auto* block=new(std::nothrow) StreamBlock(*out,this);
    if (!block) {
        (*out)->Release();
        *out=nullptr;
        return E_OUTOFMEMORY;
    }
    *out=block;
    return S_OK;
}

HRESULT Device::CreateStateBlock(D3DSTATEBLOCKTYPE type,IDirect3DStateBlock9** out) {
    Guard lock(cs);
    if (type==D3DSBT_PIXELSTATE) return actual->CreateStateBlock(type,out);
    HRESULT hr=protectStream();
    if (SUCCEEDED(hr)) hr=actual->CreateStateBlock(type,out);
    return FAILED(hr) ? hr : wrapBlock(out);
}

HRESULT Device::BeginStateBlock() {
    Guard lock(cs);
    HRESULT hr=protectStream();
    if (SUCCEEDED(hr)) hr=actual->BeginStateBlock();
    if (SUCCEEDED(hr)) {
        recording=true;
        recordsStream=false;
    }
    return hr;
}

HRESULT Device::EndStateBlock(IDirect3DStateBlock9** out) {
    Guard lock(cs);
    HRESULT hr=actual->EndStateBlock(out);
    if (FAILED(hr)) return hr;
    recording=false;
    return recordsStream ? wrapBlock(out) : hr;
}
