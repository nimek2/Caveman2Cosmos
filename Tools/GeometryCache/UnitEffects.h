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
    struct Corner { float x,y,index; };
    struct Instance {
        float rate,count,tile,phase;
        float x,y,z,turn;
        float w,h,life,kind;
        float start,rise,spread,delay;
        float color[4],route[4];
    };
    struct Item { const void* actor; DWORD start,end; Instance v; };
    // Three float4 registers per promotion emitter, in NIF draw order.
    struct Emitter {
        float z,height,grow,spin;
        float widthRange,speedRange,lifeRange,spinRange;
        float emissive[3],period;
    } emitters[8];
    struct Burst {
        float origin[3],grow;
        float axis[3],peak;
        float start,count,speedRange,radiusRange;
    } bursts[16];
    UINT emitterCount=0,burstCount=0;
    std::vector<Layer> layers;
    std::vector<Item> items;
    IDirect3DVertexBuffer9 *buffer=nullptr,*corners=nullptr;
    IDirect3DIndexBuffer9* indices=nullptr;
    IDirect3DVertexDeclaration9* decl=nullptr;
    IDirect3DTexture9* atlas=nullptr;
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    UINT capacity=0,quads=0,slots=0;
    DWORD expire=0;
    bool dirty=false,hasGlow=false,hasBursts=false;
    ULONGLONG retry=0;
    static constexpr UINT limit=2048;

    void reset() {
        MapModels::release(corners); MapModels::release(indices);
        MapModels::release(buffer); MapModels::release(decl); MapModels::release(atlas);
        MapModels::release(vs); MapModels::release(ps);
        capacity=0; dirty=true;
    }
    // The indexed template is shared by every layer. Only the instance
    // stream changes as effects start or expire. D3D9 has no SV_VertexID.
    bool templateMesh(IDirect3DDevice9* d,UINT size) {
        if (FAILED(d->CreateVertexBuffer(4*size*sizeof(Corner),D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&corners,nullptr)) ||
            FAILED(d->CreateIndexBuffer(6*size*sizeof(WORD),D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&indices,nullptr)))
            return false;
        void* ptr=nullptr;
        if (FAILED(corners->Lock(0,0,&ptr,0))) return false;
        Corner* v=static_cast<Corner*>(ptr);
        for (UINT i=0;i<size;++i)
            for (int k=0;k<4;++k)
                *v++={float(k&1),float(k>>1),float(i)};
        if (FAILED(corners->Unlock()) || FAILED(indices->Lock(0,0,&ptr,0))) return false;
        WORD* dest=static_cast<WORD*>(ptr);
        for (UINT i=0;i<size;++i)
            for (int k:{0,1,2,2,1,3}) *dest++=WORD(i*4+k);
        return SUCCEEDED(indices->Unlock());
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
            (memcmp(header.id,"UFX3",4) && memcmp(header.id,"UFX2",4)) || !header.count || header.count>128) return false;
        std::vector<Layer> data(header.count);
        if (!file.read(data.data(),UINT(data.size()*sizeof(Layer)))) return false;
        for (const auto& l:data)
            if (l.tag[63] || l.tile>=16 || l.kind>3 || !(l.w>0 && l.h>0 && l.w<2048 && l.h<2048 &&
                l.life>0 && l.life<30 && l.rate>=0 && l.rate<1000)) return false;
        UINT size=8; // Long tread strips follow the terrain at 1/8 plot spacing.
        emitterCount=0;
        for (const auto& l:data) if (l.kind==1) {
            if (l.rate<=0 || emitterCount==_countof(emitters)) return false;
            auto& e=emitters[emitterCount++];
            if (!file.read(&e,sizeof(e)) || !(e.lifeRange>=0 && e.lifeRange<60 &&
                  e.period>=.001f && e.period<3600)) return false;
            size=(std::max)(size,UINT(ceilf(l.rate*(l.life+.5f*e.lifeRange))));
        }
        burstCount=0;
        for (const auto& l:data) if (l.kind==2) {
            if (l.rate<=0 || burstCount==_countof(bursts)) return false;
            auto& b=bursts[burstCount++];
            // Legacy caches have no finite-emitter records. Keep one upward particle.
            if (header.id[3]=='2') b=Burst{{0,0,4},0,{0,0,1},0,0,1,0,0};
            else if (!file.read(&b,sizeof(b)) || !(b.start>=0 && b.count>=1 && b.count<=64 &&
                b.start+b.count/l.rate<30 && b.peak>=0 && b.peak<1)) return false;
            size=(std::max)(size,UINT(b.count));
        }
        const D3DVERTEXELEMENT9 format[]={
            {0,0,D3DDECLTYPE_FLOAT3,0,D3DDECLUSAGE_POSITION,0},
            {1,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,5},
            {1,16,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,0},
            {1,32,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,1},
            {1,48,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,2},
            {1,64,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,3},
            {1,80,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,4},D3DDECL_END()};
        if (!file.texture(d,&atlas) || !templateMesh(d,(std::min)(size,limit)) ||
            FAILED(d->CreateVertexDeclaration(format,&decl)) ||
            FAILED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(unitFxVS),&vs)) ||
            FAILED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(unitFxPS),&ps))) {
            reset(); return false;
        }
        layers.swap(data);
        retry=0;
        return true;
    }
    void clear() {
        items.clear();
        expire=slots=0;
    }
    void cancel(const void* actor) {
        const DWORD now=GetTickCount();
        auto last=std::remove_if(items.begin(),items.end(),[&](const Item& i) {
            if (i.actor!=actor || (i.end && LONG(i.start-now)<=0)) return false;
            slots-=UINT(i.v.count);
            return true;
        });
        if (last!=items.end()) { items.erase(last,items.end()); dirty=true; }
    }
    bool emit(const void* actor,const char* tag,DWORD start,float x,float y,float z,float turn,
              const float* route=nullptr,float w=0,float h=0,float delay=0,float fade=0,float travel=0) {
        bool found=false;
        UINT nextEmitter=0,nextBurst=0;
        for (const auto& l:layers) {
            const bool glow=l.kind==1;
            const UINT emitter=glow ? nextEmitter++ : 0;
            const Burst* burst=l.kind==2 ? &bursts[nextBurst++] : nullptr;
            if (strcmp(l.tag,tag)) continue;
            found=true;
            // Recycle a slot only after the longest possible lifetime.
            int count=1;
            float phase=0;
            if (glow) {
                const auto& e=emitters[emitter];
                count=int(ceilf(l.rate*(l.life+.5f*e.lifeRange)));
                // Births align to the NIF controller clock. Skip particles
                // born before readiness, but keep the current interval.
                const float tick=(start%DWORD(e.period*1000+.5f))*.001f*l.rate;
                phase=tick-floorf(tick);
            }
            if (burst) count=int(burst->count);
            // Charge the old particle budget, including partially admitted layers.
            const UINT take=(std::min)(UINT(count),limit-slots);
            if (!take) break;
            const float life=fade>0 ? fade : l.life;
            const float birth=burst ? burst->start+(take-1)/l.rate : 0.f;
            const DWORD end=start+DWORD(1000*(birth+delay+life+travel)+1);
            Item row={actor,start,glow ? 0ul : (end ? end : 1ul)};
            auto& v=row.v;
            v.rate=l.rate;
            v.count=float(take);
            slots+=take;
            v.tile=float(l.tile);
            v.phase=glow ? phase : .27f*l.tile;
            v.x=x; v.y=y; v.z=z; v.turn=turn;
            v.w=w>0 ? w : l.w; v.h=h>0 ? h : l.h;
            v.life=life; v.kind=float(l.kind);
            v.start=float(start&65535)*.001f;
            v.rise=travel>0 ? travel : l.rise; v.spread=l.spread; v.delay=delay;
            if (glow) {
                // Static emitter slots. The shader schedules successive births.
                v.turn=float(3*emitter);
                v.delay=count/l.rate;
                v.h=float(start>>16);
            }
            if (burst) {
                v.phase=float(3*(nextBurst-1));
                v.delay+=burst->start;
            }
            memcpy(v.color,l.color,sizeof(v.color));
            if (route) memcpy(v.route,route,sizeof(v.route));
            items.push_back(row);
            dirty=true;
        }
        return found;
    }
    void draw(IDirect3DDevice9* d,const std::wstring& root,DWORD now,const float* sun) {
        if (items.empty()) return;
        if (expire && LONG(now-expire)>=0) {
            items.erase(std::remove_if(items.begin(),items.end(),[&](const Item& i) {
                if (!i.end || LONG(now-i.end)<0) return false;
                slots-=UINT(i.v.count);
                return true;
            }),items.end());
            dirty=true;
        }
        if (items.empty() || !open(d,root)) return;
        if (dirty) {
            const UINT n=UINT(items.size());
            quads=0;
            if (n>capacity) {
                MapModels::release(buffer); capacity=0;
                UINT size=(n+31)&~31u;
                if (FAILED(d->CreateVertexBuffer(size*sizeof(Instance),D3DUSAGE_WRITEONLY|D3DUSAGE_DYNAMIC,
                                                 0,D3DPOOL_DEFAULT,&buffer,nullptr))) return;
                capacity=size;
            }
            void* ptr=nullptr;
            if (FAILED(buffer->Lock(0,n*sizeof(Instance),&ptr,D3DLOCK_DISCARD))) return;
            Instance* dst=static_cast<Instance*>(ptr);
            expire=0;
            hasGlow=hasBursts=false;
            for (const auto& item:items) {
                if (!item.end) hasGlow=true;
                if (item.v.kind==2) hasBursts=true;
                if (item.end && (!expire || LONG(item.end-expire)<0)) expire=item.end;
                quads=(std::max)(quads,item.v.kind==3 ? 8u : UINT(item.v.count));
                *dst++=item.v;
            }
            if (FAILED(buffer->Unlock())) return;
            dirty=false;
        }
        if (FAILED(d->SetStreamSource(0,corners,0,sizeof(Corner))) || FAILED(d->SetIndices(indices)) ||
            FAILED(d->SetStreamSource(1,buffer,0,sizeof(Instance))) ||
            FAILED(d->SetStreamSourceFreq(0,D3DSTREAMSOURCE_INDEXEDDATA|UINT(items.size()))) ||
            FAILED(d->SetStreamSourceFreq(1,D3DSTREAMSOURCE_INSTANCEDATA|1))) return;
        d->SetVertexDeclaration(decl);
        d->SetVertexShader(vs); d->SetPixelShader(ps);
        d->SetTexture(1,atlas);
        d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE);
        if (hasGlow && emitterCount) {
            d->SetVertexShaderConstantF(16,&emitters[0].z,3*emitterCount);
            d->SetVertexShaderConstantF(40,sun,3);
        }
        if (hasBursts && burstCount) d->SetVertexShaderConstantF(43,bursts[0].origin,3*burstCount);
        // All seven promotion systems use SRCALPHA / INVSRCALPHA, like marks.
        d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,4*quads,0,2*quads);
    }
};
