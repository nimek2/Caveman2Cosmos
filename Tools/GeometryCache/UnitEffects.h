#pragma once
#include "unitFxVS.h"
#include "unitFxPS.h"

// Effect artwork is independent of UNT2. Submit footprints once per KF key,
// then let the vertex shader advance their lifetime and each emitter's clock.
struct UnitEffects {
    struct Layer {
        char tag[64];
        UINT tile,kind;
        float w,h,life,rise,spread,rate,color[4];
    };
    struct Vertex {
        float u,v,tile,phase;
        float x,y,z,turn;
        float w,h,life,kind;
        float start,rise,spread,delay;
        float color[4],route[4];
    };
    struct Item { const void* actor; DWORD start,end; Vertex v; };
    std::vector<Layer> layers;
    std::vector<Item> items;
    IDirect3DVertexBuffer9* buffer=nullptr;
    IDirect3DVertexDeclaration9* decl=nullptr;
    IDirect3DTexture9* atlas=nullptr;
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    UINT capacity=0,marks=0,quads=0;
    DWORD expire=0;
    bool dirty=false;
    ULONGLONG retry=0;
    static constexpr UINT limit=2048;

    void reset() {
        MapModels::release(buffer); MapModels::release(decl); MapModels::release(atlas);
        MapModels::release(vs); MapModels::release(ps);
        capacity=0; dirty=true;
    }
    bool open(IDirect3DDevice9* d,const std::wstring& root) {
        if (atlas) return true;
        if (root.empty() || GetTickCount64()<retry) return false;
        retry=GetTickCount64()+2000;
        MapModels::File file;
        file.h=CreateFileW((root+L"effects.ufx").c_str(),GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_DELETE,
                           nullptr,OPEN_EXISTING,0,nullptr);
        struct { char id[4]; UINT count; } header;
        if (file.h==INVALID_HANDLE_VALUE || !file.read(&header,sizeof(header)) ||
            memcmp(header.id,"UFX1",4) || !header.count || header.count>128) return false;
        std::vector<Layer> data(header.count);
        if (!file.read(data.data(),UINT(data.size()*sizeof(Layer)))) return false;
        for (const auto& l:data)
            if (l.tag[63] || l.tile>=16 || l.kind>3 || !(l.w>0 && l.h>0 && l.w<2048 && l.h<2048 &&
                l.life>0 && l.life<30 && l.rate>=0 && l.rate<1000)) return false;
        const D3DVERTEXELEMENT9 format[]={
            {0,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_POSITION,0},
            {0,16,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,0},
            {0,32,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,1},
            {0,48,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,2},
            {0,64,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,3},
            {0,80,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,4},D3DDECL_END()};
        if (!file.texture(d,&atlas) || FAILED(d->CreateVertexDeclaration(format,&decl)) ||
            FAILED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(unitFxVS),&vs)) ||
            FAILED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(unitFxPS),&ps))) {
            reset(); return false;
        }
        layers.swap(data);
        retry=0;
        return true;
    }
    void cancel(const void* actor) {
        const DWORD now=GetTickCount();
        auto last=std::remove_if(items.begin(),items.end(),[&](const Item& i) {
            return i.actor==actor && (!i.end || LONG(i.start-now)>0);
        });
        if (last!=items.end()) { items.erase(last,items.end()); dirty=true; }
    }
    bool emit(const void* actor,const char* tag,DWORD start,float x,float y,float z,float turn,
              const float* route=nullptr,float w=0,float h=0,float delay=0,float fade=0,float travel=0) {
        bool found=false;
        for (const auto& l:layers) {
            if (strcmp(l.tag,tag)) continue;
            found=true;
            const bool glow=l.kind==1;
            const int count=glow ? (std::min)(16,int(ceilf(l.rate*l.life))) : 1;
            for (int i=0;i<count && items.size()<limit;++i) {
                const float life=fade>0 ? fade : l.life;
                const DWORD end=start+DWORD(1000*(delay+life+travel)+1);
                Item row={actor,start,glow ? 0ul : (end ? end : 1ul)};
                auto& v=row.v;
                v.tile=float(l.tile);
                v.phase=(i+.27f*l.tile)/count;
                v.x=x; v.y=y; v.z=z; v.turn=turn;
                v.w=w>0 ? w : l.w; v.h=h>0 ? h : l.h;
                v.life=life; v.kind=float(l.kind);
                v.start=float(start&65535)*.001f;
                v.rise=travel>0 ? travel : l.rise; v.spread=l.spread; v.delay=delay;
                memcpy(v.color,l.color,sizeof(v.color));
                if (route) memcpy(v.route,route,sizeof(v.route));
                items.push_back(row);
                dirty=true;
            }
        }
        return found;
    }
    void draw(IDirect3DDevice9* d,const std::wstring& root,DWORD now) {
        if (items.empty()) return;
        if (expire && LONG(now-expire)>=0) {
            items.erase(std::remove_if(items.begin(),items.end(),[&](const Item& i) {
                return i.end && LONG(now-i.end)>=0;
            }),items.end());
            dirty=true;
        }
        if (items.empty() || !open(d,root)) return;
        if (dirty) {
            // Follow the terrain at its 1/8 plot spacing along long strips.
            quads=UINT(items.size());
            for (const auto& item:items) if (item.v.kind==3) quads+=7;
            const UINT n=quads;
            if (n>capacity) {
                MapModels::release(buffer); capacity=0;
                UINT size=(n+31)&~31u;
                if (FAILED(d->CreateVertexBuffer(size*6*sizeof(Vertex),D3DUSAGE_WRITEONLY|D3DUSAGE_DYNAMIC,
                                                 0,D3DPOOL_DEFAULT,&buffer,nullptr))) return;
                capacity=size;
            }
            void* ptr=nullptr;
            if (FAILED(buffer->Lock(0,n*6*sizeof(Vertex),&ptr,D3DLOCK_DISCARD))) return;
            Vertex* dst=static_cast<Vertex*>(ptr);
            marks=expire=0;
            UINT last=n;
            for (const auto& item:items) {
                if (item.end && (!expire || LONG(item.end-expire)<0)) expire=item.end;
                const int slices=item.v.kind==3 ? 8 : 1;
                for (int j=0;j<slices;++j) {
                    Vertex* quad=dst+6*(item.end ? marks++ : --last);
                    int i=0;
                    for (int k:{0,1,2,2,1,3}) {
                        auto& v=quad[i++];
                        v=item.v; v.u=float(k&1); v.v=float(j+(k>>1))/slices;
                    }
                }
            }
            if (FAILED(buffer->Unlock())) return;
            dirty=false;
        }
        d->SetStreamSourceFreq(0,1);
        d->SetStreamSourceFreq(1,1);
        d->SetStreamSource(0,buffer,0,sizeof(Vertex));
        d->SetVertexDeclaration(decl);
        d->SetVertexShader(vs); d->SetPixelShader(ps);
        d->SetTexture(1,atlas);
        d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE);
        if (marks) d->DrawPrimitive(D3DPT_TRIANGLELIST,0,2*marks);
        if (marks<quads) {
            d->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_ONE);
            d->DrawPrimitive(D3DPT_TRIANGLELIST,6*marks,2*(quads-marks));
            d->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
        }
    }
};
