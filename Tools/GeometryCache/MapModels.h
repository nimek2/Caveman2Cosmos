#pragma once
#include "modelsVS.h"
#include "spansVS.h"
#include "modelsPS.h"
#include "networkPS.h"
#include "MapPass.h"
#include "treeVS.h"
#include "groveVS.h"
#include "grovePS.h"
#include "animalVS.h"
#include "resourceVS.h"
#include "objectPS.h"
#include "FarmLayouts.h"
#include "PlotCatalog.h"
#include "improvementVS.h"
#include "wonderVS.h"
#include "machineVS.h"
#include "cropVS.h"
#include "fieldsPS.h"
#include "farmShorePS.h"
#include "emitterVS.h"
#include "improvementPS.h"

// One height texture for the ground, routes, vegetation and resources.
// The ground can be drawn before the first model mask arrives.
struct MapHeights {
    IDirect3DTexture9* terrain=nullptr;
    UINT tw=0,th=0;
    bool dirty=true;
    void lost() {
        if (terrain) terrain->Release();
        terrain=nullptr;
        dirty=true;
    }
    ~MapHeights() { lost(); }
    static bool supported(IDirect3DDevice9* d,const D3DCAPS9& caps,D3DFORMAT format=D3DFMT_R32F) {
        IDirect3D9* api=nullptr;
        D3DDISPLAYMODE mode;
        if (FAILED(d->GetDisplayMode(0,&mode)) || FAILED(d->GetDirect3D(&api))) return false;
        HRESULT hr=api->CheckDeviceFormat(caps.AdapterOrdinal,caps.DeviceType,mode.Format,
            D3DUSAGE_QUERY_VERTEXTEXTURE,D3DRTYPE_TEXTURE,format);
        api->Release();
        return SUCCEEDED(hr);
    }
    bool valid(UINT w,UINT h) const {
        return !dirty && tw==((w+1)*8+3)/3 && th==(h+1)*8+1;
    }
    bool allocate(IDirect3DDevice9* d,UINT w,UINT h) {
        const UINT x=((w+1)*8+3)/3,y=(h+1)*8+1;
        if (tw!=x || th!=y) lost();
        tw=x;
        th=y;
        return terrain || SUCCEEDED(d->CreateTexture(tw,th,1,0,D3DFMT_R32F,D3DPOOL_DEFAULT,&terrain,nullptr));
    }
    // Same NW/SE split and every second height sample as the native 9x9 splats.
    // Pack three unsigned bytes into an exactly representable R32F vertex texel.
    bool upload(IDirect3DDevice9* d,UINT w,UINT h) {
        if (valid(w,h)) return true;
        if (!allocate(d,w,h)) return false;
        const UINT cols=(w+1)*8+1, stride=(w+1)*16+1;
        // Limit the temporary x86 allocation even on very tall maps. The
        // destination is still a single texture shared by every terrain pass.
        const UINT rows=(std::min)(th,(std::max)(1u,128u*1024/(4*tw)));
        IDirect3DSurface9 *staging=nullptr,*dest=nullptr;
        if (FAILED(d->CreateOffscreenPlainSurface(tw,rows,D3DFMT_R32F,D3DPOOL_SYSTEMMEM,&staging,nullptr))) return false;
        bool uploaded=SUCCEEDED(terrain->GetSurfaceLevel(0,&dest));
        for (UINT first=0;uploaded && first<th;first+=rows) {
            const UINT n=(std::min)(rows,th-first);
            D3DLOCKED_RECT r;
            if (FAILED(staging->LockRect(&r,nullptr,0))) { uploaded=false; break; }
            AcquireSRWLockShared(&LandscapeCache::lock);
            const auto& source=LandscapeCache::surfaces[LandscapeCache::Heights];
            const bool ok=source.data && LandscapeCache::width==w && LandscapeCache::height==h &&
                UINT64(stride)*(2*th-1)==source.bytes;
            if (ok) for (UINT y=0;y<n;++y) {
                const BYTE* row=source.data+2*(first+y)*stride;
                float* dst=reinterpret_cast<float*>(static_cast<BYTE*>(r.pBits)+y*r.Pitch);
                for (UINT x=0;x<cols;x+=3)
                    *dst++=float(row[2*x]+(x+1<cols ? row[2*x+2]*256 : 0)+(x+2<cols ? row[2*x+4]*65536 : 0));
            }
            ReleaseSRWLockShared(&LandscapeCache::lock);
            RECT rect={0,0,LONG(tw),LONG(n)};
            POINT point={0,LONG(first)};
            uploaded=SUCCEEDED(staging->UnlockRect()) && ok && SUCCEEDED(d->UpdateSurface(staging,&rect,dest,&point));
        }
        if (dest) dest->Release();
        staging->Release();
        dirty=!uploaded;
        return uploaded;
    }
};

// The catalogue is compiled once from the local NIFs, not from game entities.
// Only the small lookup tables survive the upload in application memory.
struct MapModels {
    struct Range { WORD first,count; };
    struct Choice { WORD model; BYTE turn,outlet; };
    struct Shape {
        UINT kind,base,detail,model,first,vertices,start,faces;
        float drift[2];
    };
    struct Block {
        int x,y;
        bool operator==(const Block& b) const { return x==b.x && y==b.y; }
    };
    struct Instance { float x,y,c,s,flow,patch; };
    // The CPU keeps block ranges, never a second copy of world placements.
    struct Slice { IDirect3DVertexBuffer9* vb; UINT first,count; };
    struct Bucket {
        std::vector<Slice> slices;
        bool empty() const { return slices.empty(); }
        void append(IDirect3DVertexBuffer9* vb,UINT first,UINT count,UINT gap=8) {
            // The vertex shader discards skipped patches before sampling art.
            // Bound the excess vertices for sparse or very large models.
            if (!empty() && slices.back().vb==vb && first-slices.back().first-slices.back().count<=gap)
                slices.back().count=first+count-slices.back().first;
            else slices.push_back({vb,first,count});
        }
        bool draw(IDirect3DDevice9* d,UINT base,UINT vertices,UINT start,UINT faces) const {
            for (const Slice& s:slices) {
                if (FAILED(d->SetStreamSource(1,s.vb,s.first*sizeof(Instance),sizeof(Instance))) ||
                    FAILED(d->SetStreamSourceFreq(0,D3DSTREAMSOURCE_INDEXEDDATA|s.count)) ||
                    FAILED(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,base,0,vertices,start,faces))) return false;
            }
            return true;
        }
    };
    struct Builder {
        struct Item { WORD model,block; Instance point; };
        std::vector<Item> items;
        WORD block=0;
        void add(UINT model,Instance point) { items.push_back({WORD(model),block,point}); }
    };
    // One register covers 64 patches in four exact 16-bit words. Register
    // zero is the unmasked path for the globe scratch buffer and large maps.
    static constexpr int maskPages=32;
    struct PatchMask {
        UINT64 bits[4]={};
        void set(UINT i) { bits[i/64]|=1ull<<(i%64); }
        bool test(UINT i) const { return (bits[i/64]>>(i%64))&1; }
        explicit operator bool() const { return bits[0]|bits[1]|bits[2]|bits[3]; }
    };
    int pageSide=32;
    std::vector<float> visibility;
    UINT maskRow(int left,int top) const {
        return pageSide==64 ? 1+4*((left+1)/64+(h-top)/64*(w/64+1)) : 0;
    }
    struct Page {
        // Four bytes per nonempty model/patch. The running sum of counts
        // gives the stream offset, including for skipped patches.
        struct Run { WORD model; BYTE block,count; };
        IDirect3DVertexBuffer9* vb=nullptr;
        std::vector<Run> runs;
        PatchMask wet,visible;
        UINT bytes=0,lastUse=0;
        bool dirty=true;
    };
    std::map<std::pair<int,int>,Page> pages;
    Page scratch;
    UINT use=0;
    bool pressure=false,resident=false;
    // Keep ordinary maps ready across jumps, while retaining bounded streaming
    // for address-space pressure and very large worlds. Charge compact VB
    // bytes and run tables, not the sizes of the original NIF libraries.
    static constexpr UINT residencyLimit=12*1024*1024;
    bool streamed=false;
    ULONG_PTR scan=0;
    UINT64 available=0,largest=0;
    DWORD sampled=0;

    // Spread a complete address-space sample over frames. Match the x86
    // thresholds used by the mod even when graphical paging is disabled.
    void sampleMemory(DWORD now) {
        if (!scan && sampled && now-sampled<2000) return;
        for (int i=0;i<64;++i) {
            MEMORY_BASIC_INFORMATION m;
            const SIZE_T ok=VirtualQuery(reinterpret_cast<void*>(scan),&m,sizeof(m));
            if (ok && m.State==MEM_FREE) {
                available+=m.RegionSize;
                largest=(std::max)(largest,UINT64(m.RegionSize));
            }
            const ULONG_PTR next=ok ? ULONG_PTR(m.BaseAddress)+m.RegionSize : 0;
            if (next<=scan) {
                const UINT mib=1024*1024;
                const bool tight=available<(pressure ? 768 : 512)*mib || largest<(pressure ? 512 : 384)*mib;
                if (tight && !pressure) invalidateViews();
                pressure=tight;
                sampled=now;
                scan=0;
                available=largest=0;
                break;
            }
            scan=next;
        }
    }
    struct File {
        HANDLE h=INVALID_HANDLE_VALUE;
        ~File() { if (h!=INVALID_HANDLE_VALUE) CloseHandle(h); }
        template<size_t N> bool open(const wchar_t (&name)[N]) {
            wchar_t path[MAX_PATH];
            DWORD n=GetModuleFileNameW(nullptr,path,MAX_PATH);
            if (!n || n>=MAX_PATH) return false;
            while (n && path[n-1]!='\\') --n;
            if (!n || n+_countof(name)>MAX_PATH) return false;
            memcpy(path+n,name,sizeof(name));
            h=CreateFileW(path,GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_FLAG_SEQUENTIAL_SCAN,nullptr);
            return h!=INVALID_HANDLE_VALUE;
        }
        bool read(void* dst,UINT n) {
            DWORD done;
            return ReadFile(h,dst,n,&done,nullptr) && done==n;
        }
        template<class Buffer> bool upload(Buffer* buffer,UINT bytes) {
            void* dst;
            if (FAILED(buffer->Lock(0,bytes,&dst,0))) return false;
            const bool ok=read(dst,bytes);
            return SUCCEEDED(buffer->Unlock()) && ok;
        }
        bool texture(IDirect3DDevice9* d,IDirect3DTexture9** dest) {
            struct { UINT w,h,mips; D3DFORMAT fmt; } t;
            if (!read(&t,sizeof(t)) || !t.w || t.w>4096 || !t.h || t.h>4096 || !t.mips || t.mips>13 ||
                (t.fmt!=D3DFMT_DXT1 && t.fmt!=D3DFMT_DXT3 && t.fmt!=D3DFMT_DXT5 && t.fmt!=D3DFMT_A8R8G8B8 && t.fmt!=D3DFMT_L8))
                return false;
            IDirect3DTexture9* src=nullptr;
            if (FAILED(d->CreateTexture(t.w,t.h,t.mips,0,t.fmt,D3DPOOL_SYSTEMMEM,&src,nullptr))) return false;
            bool ok=true;
            for (UINT level=0;ok && level<t.mips;++level) {
                D3DLOCKED_RECT r;
                if (FAILED(src->LockRect(level,&r,nullptr,0))) { ok=false; break; }
                const bool raw=t.fmt==D3DFMT_A8R8G8B8 || t.fmt==D3DFMT_L8;
                UINT size=raw ? t.w*(t.fmt==D3DFMT_L8 ? 1 : 4) : ((t.w+3)/4)*(t.fmt==D3DFMT_DXT1 ? 8 : 16);
                UINT rows=raw ? t.h : (t.h+3)/4;
                ok=r.Pitch>=int(size);
                if (r.Pitch==int(size)) ok=read(r.pBits,size*rows);
                else for (UINT i=0;ok && i<rows;++i) ok=read(static_cast<BYTE*>(r.pBits)+i*r.Pitch,size);
                ok=SUCCEEDED(src->UnlockRect(level)) && ok;
                t.w=(std::max)(1u,t.w/2); t.h=(std::max)(1u,t.h/2);
            }
            D3DSURFACE_DESC info;
            ok=ok && SUCCEEDED(src->GetLevelDesc(0,&info)) &&
                SUCCEEDED(d->CreateTexture(info.Width,info.Height,t.mips,0,t.fmt,D3DPOOL_DEFAULT,dest,nullptr)) &&
                SUCCEEDED(d->UpdateTexture(src,*dest));
            src->Release();
            return ok;
        }
    };

    // The existing tree instance has one 6-bit radius per plot corner.
    // Merge markers at placement time, keeping each quadrant independent.
    struct TreeCuts {
        struct Circle { UINT model; float x,y,r; };
        std::vector<std::vector<Circle>> models;
        bool read(File& file,UINT count) {
            models.assign(count+1,{});
            char magic[4];
            DWORD size;
            if (!ReadFile(file.h,magic,4,&size,nullptr)) return false;
            if (!size) return true; // Original OBJ2 / IMP2 without a trailer.
            UINT n;
            if (size!=4 || memcmp(magic,"TCUT",4) || !file.read(&n,4) || n>65536) return false;
            for (UINT i=0;i<n;++i) {
                Circle c;
                if (!file.read(&c,sizeof(c)) || !c.model || c.model>count ||
                    !std::isfinite(c.x) || !std::isfinite(c.y) || !std::isfinite(c.r) || c.r<=0) return false;
                models[c.model].push_back(c);
            }
            return true;
        }
    };
    struct TreeRadii {
        BYTE code[4]={};
        void add(const TreeCuts& cuts,UINT id,float x=0,float y=0,float degrees=0,float scale=1,float bank=0) {
            if (id>=cuts.models.size() || cuts.models[id].empty()) return;
            const float angle=degrees*.01745329252f, c=cosf(angle)*scale, s=sinf(angle)*scale;
            for (const auto& m:cuts.models[id]) {
                const float u=x+c*(m.x+bank)-s*m.y, v=y+s*(m.x+bank)+c*m.y;
                // The shader tests trunks. Include a typical ancient forest
                // crown (23 art units) and keep the outer corners wooded.
                const float r=scale*m.r+23.f/180.f;
                // NW, NE, SE, SW plots contribute their SE, SW, NW, NE quarters.
                for (int i=0;i<4;++i) {
                    const float a=(i==0 || i==3) ? u : -u, b=i<2 ? -v : v;
                    // Clip the circle to this quarter before taking its outer radius.
                    const float dx=(std::max)(a,0.f), dy=(std::max)(b,0.f);
                    const float reach=r*r-(a-dx)*(a-dx)-(b-dy)*(b-dy);
                    if (reach<=0) continue;
                    const float edge=sqrtf(dx*dx+dy*dy)+sqrtf(reach);
                    const BYTE cut=BYTE(1+ceilf((std::min)(45.f,90.f*edge)));
                    code[i]=(std::max)(code[i],cut);
                }
            }
        }
        UINT merge(UINT i,UINT xml) const {
            // 1 explicitly disables clearing. 0 inherits the .24-plot opening.
            if (xml==1 || (!xml && code[i]<=22)) return xml;
            return (std::max)(xml,UINT(code[i]));
        }
    };

    IDirect3DVertexShader9 *vs=nullptr,*spansVSObject=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    IDirect3DVertexDeclaration9* layout=nullptr;
    IDirect3DVertexBuffer9* vertices=nullptr;
    IDirect3DIndexBuffer9* indices=nullptr;
    std::vector<IDirect3DTexture9*> textures;
    std::vector<Shape> shapes;
    struct Part { UINT batch,start,count; };
    std::vector<std::vector<Part>> parts;
    IDirect3DTexture9* triangles=nullptr;
    float inverseRows=0;
    std::vector<Range> ranges;
    std::vector<Choice> choices;
    std::vector<Bucket> buckets;
    std::vector<Block> blocks,previous;
    std::vector<DWORD> map;
    UINT networkModels=0;
    bool spans=false,flood=false;
    int w=0,h=0,wrap=0;
    float scale=0,matrix[28]={};
    bool active=false;

    template<class T> static void release(T*& p) { if (p) p->Release(); p=nullptr; }
#include "MapObjects.h"
#include "MapImprovements.h"
    ObjectArt objects;
    Improvements improvements;
    static constexpr BYTE bankIndex[]={13,0,1,4,3,15,7,10,2,6,14,11,5,8,9,12};
#include "MapNetwork.h"
    bool networkDirty=true,wet=false;
    // Only resident pages have stable buffer addresses across views.
    // The alternate view owns ranges and draw indices, never the buffers.
    struct SavedDraws {
        std::vector<Block> blocks;
        std::vector<Bucket> buckets;
        std::vector<UINT> objects,grove,improvements;
        std::vector<float> visibility;
        bool wet=false;
    } other;
    void invalidateViews() {
        previous.clear();
        other.blocks.clear();
    }
    void swapView() {
        previous.swap(other.blocks);
        visibility.swap(other.visibility);
        buckets.swap(other.buckets);
        objects.visible.swap(other.objects);
        objects.grove.visible.swap(other.grove);
        improvements.visible.swap(other.improvements);
        std::swap(wet,other.wet);
    }
    void lost() {
        network.lost();
        objects.lost();
        objects.attempted=false;
        improvements.lost();
        networkDirty=true;
        release(vs); release(spansVSObject); release(ps); release(layout);
        release(vertices); release(indices); release(triangles);
        parts.clear(); inverseRows=0;
        for (auto& t:textures) release(t);
        for (auto& page:pages) release(page.second.vb);
        pages.clear();
        resident=streamed=false;
        other=SavedDraws{};
        release(scratch.vb);
        scratch=Page();
        invalidateViews();
        blocks.clear();
    }
    ~MapModels() { lost(); }

    // SM3 has no multi-draw. Group meshes with the same material and
    // animation, and fetch each instance's own triangle list in the VS.
    // Route variants share one material stream. Spans retain their size classes.
    bool batchNetwork(IDirect3DDevice9* d,File& file,UINT points,UINT count) {
        const UINT width=1024,rows=(count+width/2-1)/(width/2);
        UINT longest=0;
        for (const auto& s:shapes) longest=(std::max)(longest,3*s.faces);
        if (!longest || longest>65535 || rows>4096) return false;
        IDirect3DTexture9* stage=nullptr;
        if (FAILED(d->CreateTexture(width,rows,1,0,D3DFMT_A32B32G32R32F,D3DPOOL_DEFAULT,&triangles,nullptr)) ||
            FAILED(d->CreateTexture(width,rows,1,0,D3DFMT_A32B32G32R32F,D3DPOOL_SYSTEMMEM,&stage,nullptr))) return false;
        struct Vertex { float x,y,z,u,v; DWORD color; };
        std::vector<Vertex> src(points);
        std::vector<WORD> order(count);
        D3DLOCKED_RECT rect;
        bool ok=file.read(src.data(),points*sizeof(Vertex)) && file.read(order.data(),count*2)
            && SUCCEEDED(stage->LockRect(0,&rect,nullptr,0));
        std::vector<Shape> grouped;
        parts.resize(buckets.size());
        if (ok) {
            for (const Shape& s:shapes) {
                const UINT n=3*s.faces;
                for (UINT i=s.start;i<s.start+n;++i) {
                    if (order[i]>=s.vertices) { ok=false; break; }
                    const Vertex& v=src[s.first+order[i]];
                    float* row=reinterpret_cast<float*>(static_cast<BYTE*>(rect.pBits)+i/512*rect.Pitch)+8*(i%512);
                    row[0]=v.x; row[1]=v.y; row[2]=v.z; row[3]=v.u; row[4]=v.v;
                    row[5]=float(v.color&65535); row[6]=float(v.color>>16); row[7]=0;
                }
                if (!ok || !n) continue;
                UINT group=0;
                for (;group<grouped.size();++group) {
                    const Shape& g=grouped[group];
                    if (g.kind==s.kind && g.base==s.base && g.detail==s.detail &&
                        g.drift[0]==s.drift[0] && g.drift[1]==s.drift[1] &&
                        (s.kind<3 || sizeClass(g.vertices)==sizeClass(n))) break;
                }
                if (group==grouped.size()) {
                    Shape batch=s;
                    batch.model=group; batch.first=batch.start=0;
                    batch.vertices=n;
                    grouped.push_back(batch);
                }
                Shape& batch=grouped[group];
                batch.vertices=(std::max)(batch.vertices,n);
                batch.faces=batch.vertices/3;
                parts[s.model].push_back({group,s.start,n});
            }
            ok=SUCCEEDED(stage->UnlockRect(0)) && ok && SUCCEEDED(d->UpdateTexture(stage,triangles));
        }
        stage->Release();
        if (!ok || grouped.size()>buckets.size()) return false;
        std::vector<Vertex> ids(longest);
        for (UINT i=0;i<longest;++i) { ids[i].x=float(i); order[i]=WORD(i); }
        void* dst;
        if (FAILED(d->CreateVertexBuffer(longest*sizeof(Vertex),D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&vertices,nullptr)) ||
            FAILED(d->CreateIndexBuffer(longest*2,D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&indices,nullptr)) ||
            FAILED(vertices->Lock(0,0,&dst,0))) return false;
        memcpy(dst,ids.data(),longest*sizeof(Vertex));
        if (FAILED(vertices->Unlock()) || FAILED(indices->Lock(0,0,&dst,0))) return false;
        memcpy(dst,order.data(),longest*2);
        if (FAILED(indices->Unlock())) return false;
        shapes.swap(grouped);
        inverseRows=1.f/rows;
        return true;
    }
    static UINT sizeClass(UINT n) {
        UINT limit=192;
        while (limit<n) limit*=2;
        return limit;
    }
    bool load(IDirect3DDevice9* d) {
        File file;
        struct { char magic[4]; UINT models,parts,images,variants,points,indexCount; } head;
        if (!file.open(L"C2CMapModels.bin") || !file.read(&head,sizeof(head))) return false;
        flood=!memcmp(head.magic,"AMR4",4);
        if (flood && head.images<2) return false;
        spans=flood || !memcmp(head.magic,"AMR3",4);
        if ((!spans && memcmp(head.magic,"AMR2",4)) || (spans && head.models<=3) ||
            !head.models || head.models>4096 || !head.parts || head.parts>8192 ||
            !head.images || head.images>128 || !head.variants || head.variants>65535 ||
            !head.points || head.points>1048576 || !head.indexCount || head.indexCount>4194304) return false;
        D3DCAPS9 caps;
        if (FAILED(d->GetDeviceCaps(&caps)) || !(caps.DevCaps2&D3DDEVCAPS2_STREAMOFFSET) ||
            caps.VertexShaderVersion<D3DVS_VERSION(3,0) || caps.PixelShaderVersion<D3DPS_VERSION(3,0)) return false;
        if (!MapHeights::supported(d,caps)) return false;

        ranges.resize(13*256);
        choices.resize(head.variants);
        shapes.resize(head.parts);
        networkModels=head.models-(spans ? 3 : 0);
        buckets.resize(head.models);
        textures.resize(head.images);
        if (!file.read(ranges.data(),ranges.size()*sizeof(Range)) ||
            !file.read(choices.data(),choices.size()*sizeof(Choice)) ||
            !file.read(shapes.data(),shapes.size()*sizeof(Shape))) return false;
        for (const Range& r:ranges) if (r.first+r.count>head.variants) return false;
        for (const Choice& c:choices) if (c.model>=networkModels || c.turn>=4) return false;
        for (const Shape& s:shapes) {
            if (s.kind>(spans ? 5u : 2u) || s.base>=head.images || s.detail>=head.images || s.model>=head.models ||
                s.first>=head.points || s.vertices>head.points-s.first ||
                s.start>=head.indexCount || s.faces>(head.indexCount-s.start)/3) return false;
        }
        const D3DVERTEXELEMENT9 decl[]={
            {0,0,D3DDECLTYPE_FLOAT3,0,D3DDECLUSAGE_POSITION,0},
            {0,12,D3DDECLTYPE_FLOAT2,0,D3DDECLUSAGE_TEXCOORD,0},
            {0,20,D3DDECLTYPE_D3DCOLOR,0,D3DDECLUSAGE_COLOR,0},
            {1,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,1},
            {1,16,D3DDECLTYPE_FLOAT1,0,D3DDECLUSAGE_TEXCOORD,2},
            {1,20,D3DDECLTYPE_FLOAT1,0,D3DDECLUSAGE_TEXCOORD,6}, D3DDECL_END()
        };
        if (FAILED(d->CreateVertexDeclaration(decl,&layout)) ||
            FAILED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(modelsVS),&vs)) ||
            FAILED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(spansVS),&spansVSObject)) ||
            FAILED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(modelsPS),&ps))) return false;
        const DWORD meshStart=SetFilePointer(file.h,0,nullptr,FILE_CURRENT);
        if (!MapHeights::supported(d,caps,D3DFMT_A32B32G32R32F) || !batchNetwork(d,file,head.points,head.indexCount)) {
            // Retain the original indexed path on devices without float4 fetch.
            release(triangles); release(vertices); release(indices); parts.clear();
            if (SetFilePointer(file.h,meshStart,nullptr,FILE_BEGIN)!=meshStart ||
                FAILED(d->CreateVertexBuffer(head.points*24,D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&vertices,nullptr)) ||
                FAILED(d->CreateIndexBuffer(head.indexCount*2,D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&indices,nullptr)) ||
                !file.upload(vertices,head.points*24) || !file.upload(indices,head.indexCount*2)) return false;
        }
        for (auto& t:textures) if (!file.texture(d,&t)) return false;
        network.active=network.open(d,*this);
        if (!network.active) network.lost();
        return true;
    }

    // Do the initial GPU transfers on first terrain use. The map mask can
    // arrive while the game is still staging its own landscape uploads.
    bool ready(IDirect3DDevice9* d,MapHeights& field) {
        if (!active) return false;
        if (vs && field.valid(w,h)) return true;
        if ((!vs && !load(d)) || !field.upload(d,w,h)) {
            lost();
            active=false;
            return false;
        }
        if (!objects.active && !objects.attempted) {
            objects.offset=buckets.size();
            objects.networkModels=networkModels;
            objects.attempted=true;
            if (objects.offset<=1023 && objects.open(d)) {
                objects.active=true;
                buckets.resize(objects.offset+15*objects.groups+3*objects.bonuses);
                if (!improvements.open(d,buckets)) improvements.lost();
            } else objects.lost();
        }
        return true;
    }
    void update(int width,int height,float step,int flags,const DWORD* cells) {
        w=width; h=height; scale=step; wrap=flags&3;
        // Fog is consumed directly from the existing mask in the pixel shader.
        // A visibility-only change does not invalidate any placements.
        if (map.empty()) {
            active=true;
            map.resize(w*h);
            // Keep the smaller streaming granularity when the full map mask
            // would not fit Shader Model 3 constants.
            pageSide=(w/64+1)*(h/64+1)<=maskPages && !pressure ? 64 : 32;
        }
        if (!active) return;
        if (flags&4) improvements.fieldsGPU.dirty=true;
        for (int i=0;i<w*h;++i) {
            DWORD cell=cells[i]&0xffffff00;
            const DWORD diff=cell^map[i];
            map[i]=cell;
            // The GPU resolves flow and floodplain changes in the map pass.
            // Add or remove material streams when a crossing or style changes.
            if (diff & (network.active ? 0xffefb000u : ~0x100000u)) invalidate(i%w,i/w);
            if ((diff&0x0f0fdf00u) || crossings(diff)) networkDirty=true;
        }
    }

    void invalidate(int x,int y) {
        // Road junctions and river arms use the eight adjacent plots.
        objects.grove.dirty=true;
        const int radius=1;
        for (auto& entry:pages) {
            Page& page=entry.second;
            if (page.dirty) continue;
            int dx=x-entry.first.first,dy=entry.first.second-y;
            if (wrap&1) dx=((dx+radius)%w+w)%w-radius;
            if (wrap&2) dy=((dy+radius)%h+h)%h-radius;
            if (dx>=-radius && dx<pageSide+radius && dy>=-radius && dy<pageSide+radius) {
                // An offscreen edit is applied before the next draw of this page.
                page.dirty=true;
                invalidateViews();
            }
        }
    }
    DWORD cell(int x,int y,int corner=-1) const {
        if (UINT(x)>=UINT(w)) {
            if (!(wrap&1)) return 0;
            x=(x%w+w)%w;
        }
        if (UINT(y)>=UINT(h)) {
            if (!(wrap&2)) return 0;
            y=(y%h+h)%h;
        }
        const UINT key=y*w+x;
        if (corner<0) return map[key];
        const DWORD value=objects.cells[key];
        if (objects.grove.active) return value&0x1fffffu;
        return (value&0x1fffffu) | ((value&(1u<<20)) ? improvements.clearance(key,corner)<<21 : 0);
    }
    void emit(Builder& build,UINT id,Instance p,UINT octant,UINT bank=0) const {
        if (!triangles) { p.flow*=1+8*bank; build.add(id,p); return; }
        for (const Part& part:parts[id])
            build.add(part.batch,{p.x,p.y,float(part.start),float(part.count),p.flow*(octant+1+8*bank)});
    }
    UINT place(UINT slot,UINT seed,float x,float y,UINT flow,Builder* build,UINT wetlands=0) {
        const Range& r=ranges[slot];
        if (!r.count) return 0;
        const Choice& c=choices[r.first+seed%r.count];
        if (!build) return 4u*(c.model+1)+c.turn;
        static const float cosine[]={1,0,-1,0}, sine[]={0,1,0,-1};
        const float dir=flow && c.outlet && !(flow&c.outlet) ? -1.f : 1.f;
        UINT bank=0;
        if (wetlands && flood) {
            // Atlas quadrants run clockwise from NW in the unrotated NIF.
            bank=1+bankIndex[((wetlands*17)>>c.turn)&15];
        }
        emit(*build,c.model,{x,y,cosine[c.turn],sine[c.turn],dir},2*c.turn,bank);
        return 0;
    }
    static bool rail(UINT type) { return type==5 || (type>=7 && type<=11); }
    static UINT crossings(DWORD data) {
        return (data>>28)|((data>>17)&112)|((data>>6)&128);
    }
    // Rotate the route towards a crossing exactly as BtS does before
    // looking up ModelConnections. Direction bits run N NE E SE S SW W NW.
    static UINT routeExits(UINT style,UINT key,UINT rivers) {
        static constexpr BYTE exits[][256]={
#include "RouteExits.h"
        };
        if (!style || style>_countof(exits) || key>255) return 0;
        for (UINT i=0;i<8;++i) {
            if (!(rivers&(1u<<i))) continue;
            const UINT corners=(1u<<((i+1)&7))|(1u<<((i+7)&7));
            if (i&1) {
                if (!(rivers&corners)) key|=1u<<i;
                continue;
            }
            // A through road pushes the parallel arms towards the inland
            // corners unless those arms also cross the river.
            key=(key&~corners)|(1u<<i);
            if (!(key&(1u<<(i^4)))) continue;
            for (int turn:{-1,1}) {
                const UINT arm=1u<<((i+2*turn)&7);
                if ((key&arm) && !(rivers&arm)) key=(key&~arm)|(1u<<((i+3*turn)&7));
            }
        }
        return exits[style-1][key];
    }
    // Each cardinal bank has its own two-bit code, N E S W. Older
    // Surface3 clients supplied shared crossing permissions instead.
    UINT banks(int x,int y,DWORD data) const {
        if (!(data&0x0f000000)) return 0;
        const UINT flags=crossings(data);
        if (data&0x8000) return flags;
        const DWORD south=cell(x,y-1),west=cell(x-1,y);
        const UINT legacy[]={flags,flags>>4,crossings(south),crossings(west)>>4};
        UINT result=0;
        for (UINT i=0;i<4;++i) {
            const UINT mode=legacy[i]&3;
            if (mode) result|=(mode==1 ? 3u : 2u)<<(2*i);
        }
        return result;
    }
    // Each shared corner is independent. Four roads (or four rails) can
    // meet diagonally unless a river runs through that corner. Its NW
    // plot stores all four river arms, so both banks make the same choice.
    UINT junction(int x,int y,UINT routes,UINT compatible,UINT mask) const {
        UINT exits=mask&0x55;
        for (int i=1;i<8;i+=2) {
            const UINT diagonal=1u<<i, sides=(1u<<(i-1))|(1u<<((i+1)&7));
            if (!(mask&diagonal)) continue;
            // Keep an isolated diagonal road.
            if (!(routes&sides)) exits|=diagonal;
            else if ((compatible&(sides|diagonal))==(sides|diagonal)) {
                const DWORD nw=cell(x-(i==3 || i==5),y+(i<4));
                if (!((nw>>16)&15)) exits=(exits&~sides)|diagonal;
            }
        }
        return exits;
    }
    // Encode both NIF indices and quarter turns in one exact 24-bit value.
    // Use the very same variant selection for the draw and tree clearance.
    UINT select(int x,int y,Builder* build) {
        // Choose the same variant on both copies of a wrapped seam.
        UINT seed=UINT((x%w+w)%w)*73856093u ^ UINT((y%h+h)%h)*19349663u;
        DWORD data=cell(x,y);
        if (build && objects.active && !objects.cells.empty()) {
            DWORD q[]={cell(x,y,0),cell(x+1,y,1),cell(x+1,y-1,2),cell(x,y-1,3)};
            // Keep the full model id separate from transient tree clearance.
            const UINT key=((y%h+h)%h)*w+(x%w+w)%w;
            const DWORD art=objects.cells[key];
            const float support=(data&4096) ? objects.sea : -1.f;
            if ((art&(1u<<21)) && improvements.active) {
                const UINT id=art>>22;
                if (id && id<=improvements.features.size())
                    build->add(improvements.offset+improvements.features[id-1],{x+.5f,y+.5f,0,0,support});
            } else if ((art>>27) && improvements.active)
                improvements.selectWonder(*build,art>>27,x+.5f,y+.5f,support);
            if ((q[0] & (1u<<20)) && improvements.active)
                improvements.select(*this,*build,key,x+.5f,y+.5f,(data&4096) ? objects.sea : 0.f);
            if ((q[0]&65535) || ((q[1]|q[2]|q[3])&255)) objects.select(*build,x,y,q,seed);
        }
        if (build && network.active) {
            network.schedule(*build,x,y,data,spans ? banks(x,y,data) : 0);
            return 0;
        }
        UINT packed=0;
        UINT arms=(data>>16)&15, style=(data>>24)&15;
        if (!arms && !style) return 0;
        if (arms) {
            UINT sea=((data>>12)&1) | ((cell(x+1,y)>>11)&2) |
                     ((cell(x+1,y-1)>>10)&4) | ((cell(x,y-1)>>9)&8);
            // Straight channels have eight shapes with two rotations each.
            // Raw coordinate bits pair the same shape and alternate its turn.
            const UINT riverSeed=(seed^(seed>>16))*0x7feb352du;
            const UINT banks=((data>>14)&1) | ((cell(x+1,y)>>13)&2) |
                ((cell(x+1,y-1)>>12)&4) | ((cell(x,y-1)>>11)&8);
            packed=place(16*sea+arms,riverSeed^(riverSeed>>15),x+1.f,float(y),(data>>8)&15,build,banks);
        }
        if (style && style<=12) {
            static const int dx[]={1,1,0,-1,-1,-1,0,1}, dy[]={0,1,1,1,0,-1,-1,-1};
            const bool isRail=rail(style);
            UINT routes=0, compatible=0, mask=0;
            for (int j=0;j<8;++j) {
                const DWORD tile=cell(x+dx[j],y+dy[j]);
                const UINT neighbor=(tile>>24)&15;
                if (!neighbor) continue;
                routes|=1u<<j;
                if (isRail==rail(neighbor)) compatible|=1u<<j;
                if (!isRail || rail(neighbor))
                    mask|=1u<<j;
            }
            mask=junction(x,y,routes,compatible,mask);
            const UINT local=banks(x,y,data);
            for (int i=0;i<8;i+=2) {
                const UINT code=(local>>i)&3;
                if (!code) continue;
                const int j=(2-i)&7;
                mask&=~(1u<<j);
                if (code<2) continue;
                mask|=1u<<j;
                if (!build || !spans) continue;
                const int u=x+dx[j],v=y+dy[j];
                const DWORD other=cell(u,v);
                const bool bridge=code==3 && ((banks(u,v,other)>>(i^4))&3)==3;
                if (bridge && i>=4) continue;
                const float sign=bridge ? 1.f : -1.f;
                Instance point={x+.5f+dx[j]*.5f,y+.5f+dy[j]*.5f,dx[j]*sign,-dy[j]*sign,1.f};
                const UINT model=bridge ? UINT(isRail && (compatible&(1u<<j))) : 2;
                emit(*build,networkModels+model,point,(i+(bridge ? 6 : 2))&7);
            }
            packed|=place(256*style+mask,seed^(seed>>16),x+.5f,y+.5f,0,build)<<12;
        }
        return packed;
    }

    // Refresh the plot input only on edits, never on a camera move.
    bool resolveObjects(IDirect3DDevice9* d) {
        auto& a=objects;
        auto& g=a.grove;
        if (!g.active || !g.dirty || a.cells.empty()) return true;
        const UINT n=a.bonusCuts.size();
        if (!g.markers && !MapPass::fill(d,g.markers,n,1,[&](MapPass::Texel* row,UINT) {
            for (UINT i=0;i<n;++i) {
                auto m=a.bonusCuts[i].code;
                row[i]={float(m[0]),float(m[1]),float(m[2]),float(m[3])};
            }
        })) return false;
        if (!MapPass::fill(d,g.input,w,h,[&](MapPass::Texel* row,UINT y) {
            for (UINT x=0;x<UINT(w);++x) {
                const UINT key=y*w+x,data=a.cells[key];
                UINT radii=0;
                if (data&(1u<<20)) for (UINT i=0;i<4;++i) radii|=improvements.clearance(key,i)<<(6*i);
                const UINT seed=x*73856093u ^ y*19349663u;
                row[x]={float(data&255),float((data>>8)&4095),float(radii),float((seed^(seed>>16))%24)};
            }
        })) return false;
        const float args[]={1.f/w,1.f/h,float(a.ice),1.f/n};
        if (!MapPass::run(d,g.resolved,w,h,g.ps,args,1,{g.input,a.network,g.markers},wrap)) return false;
        g.dirty=false;
        return true;
    }
    bool uploadNetwork(IDirect3DDevice9* d) {
        if (!objects.network && FAILED(d->CreateTexture(w,h,1,D3DUSAGE_DYNAMIC,D3DFMT_R32F,
                D3DPOOL_DEFAULT,&objects.network,nullptr))) return false;
        D3DLOCKED_RECT out;
        if (FAILED(objects.network->LockRect(0,&out,nullptr,D3DLOCK_DISCARD))) return false;
        for (int y=0;y<h;++y) {
            float* row=reinterpret_cast<float*>(static_cast<BYTE*>(out.pBits)+out.Pitch*y);
            for (int x=0;x<w;++x) row[x]=float(select(x,y,nullptr));
        }
        return SUCCEEDED(objects.network->UnlockRect(0));
    }

    bool buildPage(IDirect3DDevice9* d,Page& page,int left,int top,Builder& build,
                   const Block* batch=nullptr,UINT count=0) {
        const int patchesPerSide=pageSide/4;
        if (!batch) count=patchesPerSide*patchesPerSide;
        const UINT row=batch ? 0 : maskRow(left,top);
        build.items.clear();
        page.wet={};
        for (WORD patch=0;patch<count;++patch) {
            const int bx=batch ? batch[patch].x : left+4*(patch%patchesPerSide);
            const int by=batch ? batch[patch].y : top-4*(patch/patchesPerSide);
            if (bx>w-1 || by<0) continue;
            build.block=batch ? 0 : patch;
            for (int j=0;j<4;++j) for (int i=0;i<4;++i) {
                if (cell(bx+i,by-j)&0x1000) page.wet.set(patch);
                select(bx+i,by-j,&build);
            }
        }
        page.runs.clear();
        auto& items=build.items;
        if (!items.empty()) {
            std::stable_sort(items.begin(),items.end(),[](const Builder::Item& a,const Builder::Item& b) {
                return a.model<b.model;
            });
            const UINT needed=UINT(items.size()*sizeof(Instance));
            if (!page.vb || page.bytes<needed) {
                release(page.vb);
                const UINT quantum=batch ? 65536 : 4096;
                page.bytes=pressure ? needed : (needed+quantum-1)&~(quantum-1);
                const DWORD usage=D3DUSAGE_WRITEONLY | (batch ? D3DUSAGE_DYNAMIC : 0);
                if (FAILED(d->CreateVertexBuffer(page.bytes,usage,0,D3DPOOL_DEFAULT,&page.vb,nullptr))) {
                    if (page.bytes==needed || FAILED(d->CreateVertexBuffer(needed,usage,0,D3DPOOL_DEFAULT,&page.vb,nullptr))) return false;
                    page.bytes=needed;
                }
            }
            void* dst;
            if (FAILED(page.vb->Lock(0,needed,&dst,batch ? D3DLOCK_DISCARD : 0))) return false;
            for (UINT i=0;i<items.size();++i) {
                const auto& item=items[i];
                Instance& out=static_cast<Instance*>(dst)[i];
                out=item.point;
                out.patch=row ? float(64*row+item.block) : 0.f;
                if (!i || items[i-1].model!=item.model || items[i-1].block!=item.block || page.runs.back().count==255)
                    page.runs.push_back({item.model,BYTE(item.block),0});
                ++page.runs.back().count;
            }
            if (FAILED(page.vb->Unlock())) return false;
        }
        page.dirty=false;
        return true;
    }

    bool warm(IDirect3DDevice9* d) {
        if (pressure || streamed || resident || (objects.active && objects.cells.empty())) return true;
        if (UINT64(w+4)*(h+4)*sizeof(Instance)>residencyLimit) { streamed=true; return true; }
        // The same 4x4 patch origins are used by GroundGrid for the local
        // camera and the globe. Include the translated seam at (-1,h).
        Builder build;
        size_t bytes=0;
        for (int y=h;y>=0;y-=pageSide) for (int x=-1;x<w;x+=pageSide) {
            auto& p=pages[{x,y}];
            if (p.dirty && !buildPage(d,p,x,y,build)) {
                streamed=true;
                return false;
            }
            bytes+=p.bytes+p.runs.capacity()*sizeof(Page::Run);
            if (bytes>residencyLimit) { streamed=true; return false; }
        }
        resident=true;
        invalidateViews();
        return true;
    }

    bool prepare(IDirect3DDevice9* d) {
        // Projected 4x4 patches already include the camera guard band.
        // Only refresh the draw ranges when this set or a placement changed.
        if (pressure && resident) { resident=false; streamed=true; invalidateViews(); }
        if (previous==blocks) return true;
        if (resident && !previous.empty()) {
            if (other.buckets.size()!=buckets.size()) other.buckets.resize(buckets.size());
            swapView();
            if (previous==blocks) return true;
        }
        previous.clear();
        for (auto& b:buckets) b.slices.clear();
        visibility.assign(4,65535.f);
        for (auto& e:pages) e.second.visible={};
        for (Block p:blocks) {
            const int dx=(p.x+1)&(pageSide-4),dy=(h-p.y)&(pageSide-4);
            pages[{p.x-dx,p.y+dy}].visible.set(dy/4*(pageSide/4)+dx/4);
        }
        if (!resident) recyclePages();
        wet=false;
        Builder build;
        for (auto& e:pages) {
            Page& page=e.second;
            if (!page.visible) continue;
            if (page.dirty && !buildPage(d,page,e.first.first,e.first.second,build)) return false;
            const UINT row=maskRow(e.first.first,e.first.second);
            for (int i=0;i<4;++i) wet|=(page.wet.bits[i]&page.visible.bits[i])!=0;
            if (row) {
                if (visibility.size()<4*(row+4)) visibility.resize(4*(row+4));
                for (UINT i=0;i<16;++i)
                    visibility[4*row+i]=float(WORD(page.visible.bits[i/4]>>(16*(i%4))));
            }
            UINT first=0;
            for (const Page::Run& r:page.runs) {
                if (page.visible.test(r.block)) buckets[r.model].append(page.vb,first,r.count,row ? 96 : 8);
                first+=r.count;
            }
        }
        selectDraws();
        previous=blocks;
        return true;
    }

    void recyclePages() {
        // Keep a short reversal and translated wrap views warm. Repurpose
        // the oldest offscreen buffers before allocating for a camera jump.
        ++use;
        std::vector<decltype(pages.begin())> idle;
        for (auto it=pages.begin();it!=pages.end();++it) {
            if (it->second.visible) it->second.lastUse=use;
            else idle.push_back(it);
        }
        std::sort(idle.begin(),idle.end(),[this](const auto& a,const auto& b) {
            return use-a->second.lastUse < use-b->second.lastUse;
        });
        const size_t keep=pressure ? 0 : 6;
        for (auto& e:pages) {
            Page& page=e.second;
            if (idle.size()<=keep) break;
            if (!page.visible || page.vb || !page.dirty) continue;
            Page& old=idle.back()->second;
            std::swap(page.vb,old.vb);
            std::swap(page.bytes,old.bytes);
            page.runs.swap(old.runs);
            pages.erase(idle.back());
            idle.pop_back();
        }
        while (idle.size()>keep) {
            release(idle.back()->second.vb);
            pages.erase(idle.back());
            idle.pop_back();
        }
    }

    void selectDraws() {
        objects.visible.clear();
        auto& g=objects.grove;
        g.visible.clear();
        if (g.active) for (UINT i=0;i<g.passes.size();++i)
            if (!buckets[objects.offset+g.passes[i].model].empty()) g.visible.push_back(i);
        if (objects.active) for (UINT i=0;i<objects.draws.size();++i) {
            const auto& part=objects.draws[i];
            if ((part.stream || !g.active) && !buckets[objects.offset+part.model].empty()) objects.visible.push_back(i);
        }
        if (improvements.active) improvements.prepare(buckets);
    }

    // The terrain renderer draws a 4x4 patch once for each splat material.
    // These placements need neither a reference to a patch VB nor an engine model.
    void collect(IDirect3DDevice9* d,const float* transform) {
        float local[12];
        if (!transform) {
            if (FAILED(d->GetVertexShaderConstantF(4,local,3))) return;
            transform=local;
        }
        if (transform[0]!=1 || transform[5]!=1 || transform[10]!=1) return;
        Block p={int(floorf(transform[3]/scale+w*.5f)),int(floorf(transform[7]/scale+h*.5f))};
        if (!blocks.empty() && (blocks.back()==p || std::find(blocks.begin(),blocks.end(),p)!=blocks.end())) return;
        if (blocks.empty()) {
            if (FAILED(d->GetVertexShaderConstantF(0,matrix,4))) return;
            memcpy(matrix+16,transform,sizeof(local));
        }
        blocks.push_back(p);
    }

    bool render(IDirect3DDevice9* d,const MapHeights& field,bool overview) {
        if (networkDirty && (objects.active || network.active)) {
            if (network.active && !network.update(d,*this)) {
                network.lost();
                release(objects.network);
                for (auto& p:pages) p.second.dirty=true;
                invalidateViews();
            }
            if (!network.active && objects.active && !uploadNetwork(d)) objects.lost();
            networkDirty=false;
            objects.grove.dirty=true;
        }
        if (!resolveObjects(d)) {
            objects.grove.lost();
            for (auto& p:pages) p.second.dirty=true;
            invalidateViews();
        }
        if (improvements.active && !improvements.fieldsGPU.update(d,*this,field,improvements)) {
            improvements.fieldsGPU.lost();
            improvements.fieldsGPU.disabled=true;
            for (auto& p:pages) p.second.dirty=true;
            invalidateViews();
        }
        if (blocks.empty()) return true;
        if (!warm(d)) {
            // Drop the speculative buffers and retry only the visible area.
            for (auto& p:pages) release(p.second.vb);
            pages.clear();
            invalidateViews();
        }
        if (!overview || (resident && !pressure)) return prepare(d) && drawBatch(d,field);

        // BtS renders the entire globe texture even before the first turn.
        // Stream at most 64 patches (1024 plots) at once without replacing
        // the local camera's pages or changing the native map dimensions.
        visibility.assign(4,65535.f);
        const UINT limit=64;
        invalidateViews();
        Builder build;
        for (UINT i=0;i<blocks.size();i+=limit) {
            const UINT count=(std::min)(limit,UINT(blocks.size())-i);
            if (!buildPage(d,scratch,0,0,build,blocks.data()+i,count)) {
                release(scratch.vb);
                return false;
            }
            for (auto& b:buckets) b.slices.clear();
            UINT first=0;
            for (const Page::Run& r:scratch.runs) {
                buckets[r.model].append(scratch.vb,first,r.count);
                first+=r.count;
            }
            selectDraws();
            const bool ok=drawBatch(d,field);
            if (!ok) return false;
        }
        if (pressure) release(scratch.vb);
        return true;
    }

    bool drawBatch(IDirect3DDevice9* d,const MapHeights& field) {
        if (visibility.empty() || FAILED(d->SetVertexShaderConstantF(48,visibility.data(),UINT(visibility.size()/4)))) return false;
        const float grid[]={float(w),float(h),scale,(GetTickCount()%60000)*0.001f};
        const float inv[]={1.f/field.tw,1.f/field.th,(wrap&1)?1.f:0.f,(wrap&2)?1.f:0.f};
        const DWORD z=D3DVERTEXTEXTURESAMPLER0;
        if (FAILED(d->SetVertexShaderConstantF(0,matrix,7)) || FAILED(d->SetVertexShaderConstantF(7,grid,1))
            || FAILED(d->SetVertexShaderConstantF(8,inv,1)) || FAILED(d->SetTexture(z,field.terrain))
            || FAILED(d->SetStreamSourceFreq(1,D3DSTREAMSOURCE_INSTANCEDATA|1))) return false;
        if (flood && (FAILED(d->SetTexture(3,textures[textures.size()-2])) ||
                      FAILED(d->SetTexture(4,textures.back())))) return false;
        for (DWORD sampler:{1ul,2ul,3ul,4ul,z}) {
            DWORD addr=sampler==z ? D3DTADDRESS_CLAMP : D3DTADDRESS_WRAP;
            DWORD filter=sampler==z ? D3DTEXF_POINT : D3DTEXF_LINEAR;
            d->SetSamplerState(sampler,D3DSAMP_MINFILTER,filter);
            d->SetSamplerState(sampler,D3DSAMP_MAGFILTER,filter);
            d->SetSamplerState(sampler,D3DSAMP_MIPFILTER,sampler==z ? D3DTEXF_NONE : D3DTEXF_LINEAR);
            d->SetSamplerState(sampler,D3DSAMP_ADDRESSU,addr);
            d->SetSamplerState(sampler,D3DSAMP_ADDRESSV,addr);
            d->SetSamplerState(sampler,D3DSAMP_SRGBTEXTURE,FALSE);
        }
        // Both farms and resource models can include ground decals. Draw
        // those first so they cannot paint over the approaches to a bridge.
        if (objects.active) {
            if (improvements.active && !improvements.draw(d,objects,buckets)) improvements.lost();
            if (!objects.draw(d,buckets,wrap)) { objects.lost(); networkDirty=true; }
            d->SetRenderState(D3DRS_ALPHATESTENABLE,FALSE);
            d->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE);
            d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE);
            d->SetRenderState(D3DRS_ZENABLE,TRUE);
            const float bias=-.000003f;
            DWORD bits; memcpy(&bits,&bias,sizeof(bits));
            d->SetRenderState(D3DRS_DEPTHBIAS,bits);
        }
        if (FAILED(d->SetVertexDeclaration(layout)) || FAILED(d->SetVertexShader(vs))
            || FAILED(d->SetPixelShader(ps)) || FAILED(d->SetStreamSource(0,vertices,0,24))
            || FAILED(d->SetIndices(indices))) return false;
        UINT base=~0u,detail=~0u,kind=~0u;
        float material[4]={0,0,0,inverseRows};
        if (network.active && (!MapPass::bind(d,D3DVERTEXTEXTURESAMPLER2,objects.network,wrap) ||
                               !MapPass::bind(d,D3DVERTEXTEXTURESAMPLER3,network.meshes))) return false;
        const DWORD meshSampler=D3DVERTEXTEXTURESAMPLER1;
        if (triangles) {
            if (FAILED(d->SetTexture(meshSampler,triangles))) return false;
            d->SetSamplerState(meshSampler,D3DSAMP_MINFILTER,D3DTEXF_POINT);
            d->SetSamplerState(meshSampler,D3DSAMP_MAGFILTER,D3DTEXF_POINT);
            d->SetSamplerState(meshSampler,D3DSAMP_MIPFILTER,D3DTEXF_NONE);
        }
        for (const auto& s:shapes) {
            const Bucket& b=buckets[s.model];
            if (b.empty()) continue;
            if (base!=s.base) d->SetTexture(1,textures[base=s.base]);
            if (detail!=s.detail) d->SetTexture(2,textures[detail=s.detail]);
            if (kind!=s.kind || material[0]!=s.drift[0] || material[1]!=s.drift[1]) {
                if ((s.kind>=3)!=(kind!=~0u && kind>=3) &&
                    FAILED(d->SetVertexShader(s.kind>=3 ? spansVSObject : vs))) return false;
                kind=s.kind;
                material[0]=s.drift[0]; material[1]=s.drift[1]; material[2]=float(kind);
                d->SetVertexShaderConstantF(9,material,1);
                d->SetPixelShaderConstantF(1,material,1);
                const bool foam=kind==1;
                d->SetRenderState(D3DRS_ZWRITEENABLE,kind>=3);
                d->SetRenderState(D3DRS_SRCBLEND,foam ? D3DBLEND_ONE : D3DBLEND_SRCALPHA);
                d->SetRenderState(D3DRS_DESTBLEND,foam ? D3DBLEND_ONE : D3DBLEND_INVSRCALPHA);
            }
            if (!b.draw(d,s.first,s.vertices,s.start,s.faces)) return false;
        }
        return true;
    }
};
