#pragma once
#include "modelsVS.h"
#include "modelsPS.h"
#include "treeVS.h"
#include "animalVS.h"
#include "resourceVS.h"
#include "objectPS.h"
#include "FarmLayouts.h"
#include "PlotCatalog.h"
#include "improvementVS.h"
#include "wonderVS.h"
#include "machineVS.h"
#include "cropVS.h"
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
    static bool supported(IDirect3DDevice9* d,const D3DCAPS9& caps) {
        IDirect3D9* api=nullptr;
        D3DDISPLAYMODE mode;
        if (FAILED(d->GetDisplayMode(0,&mode)) || FAILED(d->GetDirect3D(&api))) return false;
        HRESULT hr=api->CheckDeviceFormat(caps.AdapterOrdinal,caps.DeviceType,mode.Format,
            D3DUSAGE_QUERY_VERTEXTEXTURE,D3DRTYPE_TEXTURE,D3DFMT_R32F);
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
        IDirect3DTexture9* staging=nullptr;
        if (FAILED(d->CreateTexture(tw,th,1,0,D3DFMT_R32F,D3DPOOL_SYSTEMMEM,&staging,nullptr))) return false;
        D3DLOCKED_RECT r;
        if (FAILED(staging->LockRect(0,&r,nullptr,0))) { staging->Release(); return false; }
        AcquireSRWLockShared(&LandscapeCache::lock);
        const auto& source=LandscapeCache::surfaces[LandscapeCache::Heights];
        const bool ok=source.data && LandscapeCache::width==w && LandscapeCache::height==h &&
            UINT64(stride)*(2*th-1)==source.bytes;
        if (ok) for (UINT y=0;y<th;++y) {
            const BYTE* row=source.data+2*y*stride;
            float* dst=reinterpret_cast<float*>(static_cast<BYTE*>(r.pBits)+y*r.Pitch);
            for (UINT x=0;x<cols;x+=3)
                *dst++=float(row[2*x]+(x+1<cols ? row[2*x+2]*256 : 0)+(x+2<cols ? row[2*x+4]*65536 : 0));
        }
        ReleaseSRWLockShared(&LandscapeCache::lock);
        bool uploaded=SUCCEEDED(staging->UnlockRect(0)) && ok && SUCCEEDED(d->UpdateTexture(staging,terrain));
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
    struct Instance { float x,y,c,s,flow; };
    struct Bucket { UINT first=0; std::vector<Instance> points; };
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

    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    IDirect3DVertexDeclaration9* layout=nullptr;
    IDirect3DVertexBuffer9 *vertices=nullptr,*instances=nullptr;
    IDirect3DIndexBuffer9* indices=nullptr;
    std::vector<IDirect3DTexture9*> textures;
    std::vector<Shape> shapes;
    std::vector<Range> ranges;
    std::vector<Choice> choices;
    std::vector<Bucket> buckets;
    std::vector<Block> blocks,previous;
    std::vector<DWORD> map;
    UINT capacity=0;
    int w=0,h=0,wrap=0;
    float scale=0,matrix[28]={};
    bool active=false;

    template<class T> static void release(T*& p) { if (p) p->Release(); p=nullptr; }
#include "MapObjects.h"
#include "MapImprovements.h"
    ObjectArt objects;
    Improvements improvements;
    bool networkDirty=true,wet=false;
    void lost() {
        objects.lost();
        objects.attempted=false;
        improvements.lost();
        networkDirty=true;
        release(vs); release(ps); release(layout);
        release(vertices); release(instances); release(indices);
        for (auto& t:textures) release(t);
        capacity=0;
        previous.clear();
        blocks.clear();
    }
    ~MapModels() { lost(); }

    bool load(IDirect3DDevice9* d) {
        File file;
        struct { char magic[4]; UINT models,parts,images,variants,points,indexCount; } head;
        if (!file.open(L"C2CMapModels.bin") || !file.read(&head,sizeof(head)) || memcmp(head.magic,"AMR2",4) ||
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
        buckets.resize(head.models);
        textures.resize(head.images);
        if (!file.read(ranges.data(),ranges.size()*sizeof(Range)) ||
            !file.read(choices.data(),choices.size()*sizeof(Choice)) ||
            !file.read(shapes.data(),shapes.size()*sizeof(Shape))) return false;
        for (const Range& r:ranges) if (r.first+r.count>head.variants) return false;
        for (const Choice& c:choices) if (c.model>=head.models || c.turn>=4) return false;
        for (const Shape& s:shapes) {
            if (s.kind>2 || s.base>=head.images || s.detail>=head.images || s.model>=head.models ||
                s.first>=head.points || s.vertices>head.points-s.first ||
                s.start>=head.indexCount || s.faces>(head.indexCount-s.start)/3) return false;
        }
        const D3DVERTEXELEMENT9 decl[]={
            {0,0,D3DDECLTYPE_FLOAT3,0,D3DDECLUSAGE_POSITION,0},
            {0,12,D3DDECLTYPE_FLOAT2,0,D3DDECLUSAGE_TEXCOORD,0},
            {0,20,D3DDECLTYPE_D3DCOLOR,0,D3DDECLUSAGE_COLOR,0},
            {1,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,1},
            {1,16,D3DDECLTYPE_FLOAT1,0,D3DDECLUSAGE_TEXCOORD,2}, D3DDECL_END()
        };
        if (FAILED(d->CreateVertexDeclaration(decl,&layout)) ||
            FAILED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(modelsVS),&vs)) ||
            FAILED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(modelsPS),&ps)) ||
            FAILED(d->CreateVertexBuffer(head.points*24,D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&vertices,nullptr)) ||
            FAILED(d->CreateIndexBuffer(head.indexCount*2,D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&indices,nullptr)) ||
            !file.upload(vertices,head.points*24) || !file.upload(indices,head.indexCount*2)) return false;
        for (auto& t:textures) if (!file.texture(d,&t)) return false;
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
        }
        if (!active) return;
        for (int i=0;i<w*h;++i) {
            DWORD cell=cells[i]&0xffffff00;
            if (cell!=map[i]) { map[i]=cell; previous.clear(); networkDirty=true; }
        }
    }

    DWORD cell(int x,int y,bool art=false) const {
        if (UINT(x)>=UINT(w)) {
            if (!(wrap&1)) return 0;
            x=(x%w+w)%w;
        }
        if (UINT(y)>=UINT(h)) {
            if (!(wrap&2)) return 0;
            y=(y%h+h)%h;
        }
        const UINT key=y*w+x;
        if (!art) return map[key];
        const DWORD value=objects.cells[key];
        return value | ((value&(1u<<20)) ? improvements.clearance(key)<<21 : 0);
    }
    UINT place(UINT slot,UINT seed,float x,float y,UINT flow,bool emit) {
        const Range& r=ranges[slot];
        if (!r.count) return 0;
        const Choice& c=choices[r.first+seed%r.count];
        if (!emit) return 4u*(c.model+1)+c.turn;
        static const float cosine[]={1,0,-1,0}, sine[]={0,1,0,-1};
        const float dir=flow && c.outlet && !(flow&c.outlet) ? -1.f : 1.f;
        buckets[c.model].points.push_back({x,y,cosine[c.turn],sine[c.turn],dir});
        return 0;
    }
    static bool rail(UINT type) { return type==5 || (type>=7 && type<=11); }
    // Encode both NIF indices and quarter turns in one exact 24-bit value.
    // Use the very same variant selection for the draw and tree clearance.
    UINT select(int x,int y,bool emit=true) {
        // Choose the same variant on both copies of a wrapped seam.
        UINT seed=UINT((x%w+w)%w)*73856093u ^ UINT((y%h+h)%h)*19349663u;
        DWORD data=cell(x,y);
        if (emit && objects.active && !objects.cells.empty()) {
            DWORD q[]={cell(x,y,true),cell(x+1,y,true),cell(x+1,y-1,true),cell(x,y-1,true)};
            if ((q[0]>>27) && improvements.active)
                improvements.selectWonder(buckets,q[0]>>27,x+.5f,y+.5f,(data&4096) ? objects.sea : -1.f);
            if ((q[0] & (1u<<20)) && improvements.active)
                improvements.select(buckets,((y%h+h)%h)*w+(x%w+w)%w,x+.5f,y+.5f);
            if ((q[0]&65535) || ((q[1]|q[2]|q[3])&255)) objects.select(buckets,x,y,q,seed);
        }
        UINT packed=0;
        UINT arms=(data>>16)&15, style=data>>24;
        if (!arms && !style) return 0;
        if (arms) {
            UINT sea=((data>>12)&1) | ((cell(x+1,y)>>11)&2) |
                     ((cell(x+1,y-1)>>10)&4) | ((cell(x,y-1)>>9)&8);
            packed=place(16*sea+arms,seed,x+1.f,float(y),(data>>8)&15,emit);
        }
        if (style && style<=12) {
            static const int dx[]={1,1,0,-1,-1,-1,0,1}, dy[]={0,1,1,1,0,-1,-1,-1};
            UINT mask=0;
            for (int j=0;j<8;++j) {
                UINT neighbor=cell(x+dx[j],y+dy[j])>>24;
                if (neighbor && (!rail(style) || rail(neighbor))) mask|=1<<j;
            }
            packed|=place(256*style+mask,seed,x+.5f,y+.5f,0,emit)<<12;
        }
        return packed;
    }

    bool uploadNetwork(IDirect3DDevice9* d) {
        if (!objects.network && FAILED(d->CreateTexture(w,h,1,D3DUSAGE_DYNAMIC,D3DFMT_R32F,
                D3DPOOL_DEFAULT,&objects.network,nullptr))) return false;
        D3DLOCKED_RECT out;
        if (FAILED(objects.network->LockRect(0,&out,nullptr,D3DLOCK_DISCARD))) return false;
        for (int y=0;y<h;++y) {
            float* row=reinterpret_cast<float*>(static_cast<BYTE*>(out.pBits)+out.Pitch*y);
            for (int x=0;x<w;++x) row[x]=float(select(x,y,false));
        }
        return SUCCEEDED(objects.network->UnlockRect(0));
    }

    bool prepare(IDirect3DDevice9* d) {
        if (previous==blocks) return true;
        previous.clear();
        if (objects.active && networkDirty) {
            if (!uploadNetwork(d)) objects.lost();
            networkDirty=false;
        }
        for (auto& b:buckets) b.points.clear();
        wet=false;
        for (Block p:blocks)
            for (int j=0;j<4;++j) for (int i=0;i<4;++i) {
                if (!wet && (cell(p.x+i,p.y-j)&0x1000)) wet=true;
                select(p.x+i,p.y-j);
            }
        UINT count=0;
        for (auto& b:buckets) { b.first=count; count+=b.points.size(); }
        if (count>capacity) {
            release(instances);
            capacity=0;
            const UINT n=(count+255)&~255u;
            if (FAILED(d->CreateVertexBuffer(n*sizeof(Instance),D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,
                0,D3DPOOL_DEFAULT,&instances,nullptr))) return false;
            capacity=n;
        }
        if (count) {
            void* dst;
            if (FAILED(instances->Lock(0,count*sizeof(Instance),&dst,D3DLOCK_DISCARD))) return false;
            for (const auto& b:buckets) if (!b.points.empty())
                memcpy(static_cast<Instance*>(dst)+b.first,b.points.data(),sizeof(Instance)*b.points.size());
            if (FAILED(instances->Unlock())) return false;
        }
        objects.visible.clear();
        if (objects.active) for (UINT i=0;i<objects.draws.size();++i)
            if (!buckets[objects.offset+objects.draws[i].model].points.empty()) objects.visible.push_back(i);
        if (improvements.active) improvements.prepare(buckets);
        previous=blocks;
        return true;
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

    bool render(IDirect3DDevice9* d,const MapHeights& field) {
        if (!prepare(d)) return false;
        if (!instances) return true;
        const float grid[]={float(w),float(h),scale,(GetTickCount()%60000)*0.001f};
        const float inv[]={1.f/field.tw,1.f/field.th,(wrap&1)?1.f:0.f,(wrap&2)?1.f:0.f};
        const DWORD z=D3DVERTEXTEXTURESAMPLER0;
        if (FAILED(d->SetVertexShaderConstantF(0,matrix,7)) || FAILED(d->SetVertexShaderConstantF(7,grid,1))
            || FAILED(d->SetVertexShaderConstantF(8,inv,1)) || FAILED(d->SetTexture(z,field.terrain))
            || FAILED(d->SetStreamSourceFreq(1,D3DSTREAMSOURCE_INSTANCEDATA|1))) return false;
        for (DWORD sampler:{1ul,2ul,z}) {
            DWORD addr=sampler==z ? D3DTADDRESS_CLAMP : D3DTADDRESS_WRAP;
            DWORD filter=sampler==z ? D3DTEXF_POINT : D3DTEXF_LINEAR;
            d->SetSamplerState(sampler,D3DSAMP_MINFILTER,filter);
            d->SetSamplerState(sampler,D3DSAMP_MAGFILTER,filter);
            d->SetSamplerState(sampler,D3DSAMP_MIPFILTER,sampler==z ? D3DTEXF_NONE : D3DTEXF_LINEAR);
            d->SetSamplerState(sampler,D3DSAMP_ADDRESSU,addr);
            d->SetSamplerState(sampler,D3DSAMP_ADDRESSV,addr);
            d->SetSamplerState(sampler,D3DSAMP_SRGBTEXTURE,FALSE);
        }
        // Draw fields over terrain before the translucent river and road
        // passes. Those passes test depth but do not write it.
        if (objects.active && improvements.active) {
            if (!improvements.draw(d,objects,buckets,instances)) improvements.lost();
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
        float material[4]={};
        for (const auto& s:shapes) {
            const Bucket& b=buckets[s.model];
            if (b.points.empty()) continue;
            if (base!=s.base) d->SetTexture(1,textures[base=s.base]);
            if (detail!=s.detail) d->SetTexture(2,textures[detail=s.detail]);
            if (kind!=s.kind || material[0]!=s.drift[0] || material[1]!=s.drift[1]) {
                kind=s.kind;
                material[0]=s.drift[0]; material[1]=s.drift[1]; material[2]=float(kind);
                d->SetVertexShaderConstantF(9,material,1);
                d->SetPixelShaderConstantF(1,material,1);
                const bool foam=kind==1;
                d->SetRenderState(D3DRS_SRCBLEND,foam ? D3DBLEND_ONE : D3DBLEND_SRCALPHA);
                d->SetRenderState(D3DRS_DESTBLEND,foam ? D3DBLEND_ONE : D3DBLEND_INVSRCALPHA);
            }
            if (FAILED(d->SetStreamSource(1,instances,b.first*sizeof(Instance),sizeof(Instance))) ||
                FAILED(d->SetStreamSourceFreq(0,D3DSTREAMSOURCE_INDEXEDDATA|UINT(b.points.size()))) ||
                FAILED(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,s.first,0,s.vertices,s.start,s.faces))) return false;
        }
        if (objects.active && !objects.draw(d,buckets,instances,wrap)) objects.lost();
        return true;
    }
};
