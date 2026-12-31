#pragma once
#include "effectsVS.h"
#include "effectsPS.h"

// Immutable NIF layers shared by every instance. The main thread submits
// the original XML tag once. Particle birth, movement and fading run in VS.
struct MapEffects {
    struct Entry { char tag[96]; UINT first,count; float duration,scale,rate; UINT light; };
    struct Part { UINT first,count,start,faces,state,mode; };
    struct Event { UINT id; float x,y,z,c,s; DWORD start; };
    std::map<std::string,UINT> tags;
    std::vector<Entry> entries;
    std::vector<Part> parts;
    std::vector<Event> events;
    std::map<UINT,std::vector<Event>> cities;
    IDirect3DVertexBuffer9* vertices=nullptr;
    IDirect3DIndexBuffer9* indices=nullptr;
    IDirect3DVertexDeclaration9* declaration=nullptr;
    IDirect3DTexture9 *tracks=nullptr,*atlas=nullptr;
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    bool failed=false;
    UINT rows=0;

    void clear() {
        MapModels::release(vertices); MapModels::release(indices);
        MapModels::release(tracks); MapModels::release(atlas);
        MapModels::release(declaration); MapModels::release(vs); MapModels::release(ps);
        tags.clear(); entries.clear(); parts.clear(); events.clear(); cities.clear();
        failed=false;
    }
    bool load(IDirect3DDevice9* d) {
        MapModels::File file;
        struct { UINT magic,n,p,tracks,vb,ib; } h;
        if (!file.open(L"C2CMapEffects.bin") || !file.read(&h,sizeof(h)) || (h.magic!=0x31305846 && h.magic!=0x32305846) ||
            !h.n || h.n>8192 || !h.p || h.p>65536 || !h.tracks || h.tracks>2048 ||
            !h.vb || !h.ib || h.vb%24 || h.ib%6 || h.vb>64*1024*1024 || h.ib>64*1024*1024) return false;
        entries.resize(h.n);
        parts.resize(h.p);
        rows=h.tracks;
        // FX01 ended at rate. FX02 adds a one-based light track per scene.
        if (h.magic==0x31305846) {
            for (Entry& e:entries) {
                e.light=0;
                if (!file.read(&e,sizeof(Entry)-sizeof(UINT))) return false;
            }
        } else if (!file.read(entries.data(),h.n*sizeof(Entry))) return false;
        if (!file.read(parts.data(),h.p*sizeof(Part))) return false;
        for (UINT i=0;i<h.n;++i) {
            const Entry& e=entries[i];
            if (e.tag[95] || e.light>h.tracks || (!e.count && !e.light) ||
                e.first>h.p || e.count>h.p-e.first ||
                !(e.duration>0 && e.duration<3600 && e.rate>0 && e.rate<=1000 && e.scale>0 && e.scale<10000)) return false;
            tags[e.tag]=i;
        }
        for (const Part& p:parts)
            if (p.first>=h.vb/24 || p.count>h.vb/24-p.first || p.start>=h.ib/2 ||
                p.faces>(h.ib/2-p.start)/3 || p.mode>2) return false;
        const D3DVERTEXELEMENT9 decl[]={
            {0,0,D3DDECLTYPE_FLOAT3,0,D3DDECLUSAGE_POSITION,0},
            {0,12,D3DDECLTYPE_FLOAT3,0,D3DDECLUSAGE_TEXCOORD,0},D3DDECL_END()};
        D3DCAPS9 caps;
        return SUCCEEDED(d->GetDeviceCaps(&caps)) && MapHeights::supported(d,caps,D3DFMT_A16B16G16R16F) &&
            MapModels::ObjectArt::palette(d,file,rows,tracks,256) &&
            SUCCEEDED(d->CreateVertexDeclaration(decl,&declaration)) &&
            SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(effectsVS),&vs)) &&
            SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(effectsPS),&ps)) &&
            SUCCEEDED(d->CreateVertexBuffer(h.vb,D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&vertices,nullptr)) &&
            SUCCEEDED(d->CreateIndexBuffer(h.ib,D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&indices,nullptr)) &&
            file.upload(vertices,h.vb) && file.upload(indices,h.ib) && file.texture(d,&atlas);
    }
    bool ready(IDirect3DDevice9* d) {
        if (atlas || failed) return atlas!=nullptr;
        if (load(d)) return true;
        clear();
        failed=true;
        return false;
    }
    bool submit(IDirect3DDevice9* d,const char* tag,float x,float y,float z,float angle) {
        if (!tag || events.size()>=256 || !ready(d)) return false;
        auto it=tags.find(tag);
        if (it==tags.end()) return false;
        const float yaw=angle*.01745329252f;
        events.push_back({it->second,x,y,z,cosf(yaw),sinf(yaw),GetTickCount()});
        return true;
    }
    bool city(IDirect3DDevice9* d,const MapModels& world,int x,int y,const char* const* names,UINT n,UINT& taken) {
        if (UINT(x)>=UINT(world.w) || UINT(y)>=UINT(world.h) || n>32 || (n && !names)) return false;
        const UINT plot=y*world.w+x;
        taken=0;
        if (!n) { cities.erase(plot); return true; }
        if (!ready(d)) return false;
        std::vector<Event>& previous=cities[plot];
        std::vector<Event> next;
        const DWORD start=GetTickCount();
        for (UINT j=0;j<n;++j) {
            if (!names[j]) continue;
            auto it=tags.find(names[j]);
            if (it==tags.end()) continue;
            taken|=1u<<j;
            // Preserve the clock when the engine refreshes a billboard.
            const UINT k=UINT(next.size());
            if (k<previous.size() && previous[k].id==it->second) {
                next.push_back(previous[k]);
                continue;
            }
            const float angle=j*2.39996323f;
            const float shift=j?.17f:0.f;
            const float px=(x+.5f+shift*cosf(angle)-world.w*.5f)*world.scale;
            const float py=(y+.5f+shift*sinf(angle)-world.h*.5f)*world.scale;
            next.push_back({it->second,px,py,0,1,0,start});
        }
        if (next.empty()) cities.erase(plot);
        else previous.swap(next);
        return true;
    }
    void draw(IDirect3DDevice9* d,const MapModels& world,const Entry& e,const Event& v,float age) {
        // A light without receivers has no pixels of its own. Never apply
        // the popup's ambient term to another effect or to the world.
        if (!e.count) return;
        const float step=world.scale;
        float x=v.x/step+world.w*.5f,y=v.y/step+world.h*.5f;
        if (world.wrap&1) x+=world.w*roundf((world.matrix[19]-v.x)/(world.w*step));
        if (world.wrap&2) y+=world.h*roundf((world.matrix[23]-v.y)/(world.h*step));
        const float position[]={x,y,v.z,e.scale/step,v.c,v.s,float(e.light),0};
        if (FAILED(d->SetVertexShaderConstantF(11,position,2))) return;
        for (UINT i=e.first;i<e.first+e.count;++i) {
            const Part& p=parts[i];
            const float time[]={1.f/rows,age,float(p.mode),age/4096};
            if (!MapModels::ObjectArt::setMaterial(d,p.state|0x01000000) ||
                FAILED(d->SetVertexShaderConstantF(10,time,1))) continue;
            d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,p.first,0,p.count,p.start,p.faces);
        }
    }
    void render(IDirect3DDevice9* d,const MapModels& world,const MapHeights& field,IDirect3DTexture9* mask,float sea,
                const MapCities& layouts) {
        const bool showCities=layouts.visible && !cities.empty() && !layouts.layouts.empty();
        if (events.empty() && !showCities) return;
        const DWORD now=GetTickCount();
        events.erase(std::remove_if(events.begin(),events.end(),[&](const Event& v) {
            const Entry& e=entries[v.id];
            return (now-v.start)*.001f*e.rate>=e.duration;
        }),events.end());
        if (events.empty() && !showCities) return;
        const float grid[]={float(world.w),float(world.h),world.scale,sea};
        const float inv[]={1.f/field.tw,1.f/field.th,world.wrap&1?1.f:0.f,world.wrap&2?1.f:0.f};
        const DWORD z=D3DVERTEXTEXTURESAMPLER0;
        if (FAILED(d->SetVertexDeclaration(declaration)) || FAILED(d->SetVertexShader(vs)) || FAILED(d->SetPixelShader(ps)) ||
            FAILED(d->SetVertexShaderConstantF(0,world.matrix,7)) || FAILED(d->SetVertexShaderConstantF(7,grid,1)) ||
            FAILED(d->SetVertexShaderConstantF(8,inv,1)) || FAILED(d->SetTexture(z,field.terrain)) ||
            FAILED(d->SetTexture(0,mask)) || FAILED(d->SetTexture(1,atlas)) || FAILED(d->SetTexture(z+1,tracks)) ||
            FAILED(d->SetStreamSource(0,vertices,0,24)) || FAILED(d->SetIndices(indices))) return;
        for (DWORD s:{1ul,z,z+1}) {
            DWORD filter=s>=z?D3DTEXF_POINT:D3DTEXF_LINEAR;
            d->SetSamplerState(s,D3DSAMP_MINFILTER,filter);
            d->SetSamplerState(s,D3DSAMP_MAGFILTER,filter);
            d->SetSamplerState(s,D3DSAMP_MIPFILTER,s>=z?D3DTEXF_NONE:D3DTEXF_LINEAR);
            d->SetSamplerState(s,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP);
            d->SetSamplerState(s,D3DSAMP_ADDRESSV,D3DTADDRESS_CLAMP);
            d->SetSamplerState(s,D3DSAMP_SRGBTEXTURE,FALSE);
        }
        d->SetRenderState(D3DRS_DEPTHBIAS,0);
        d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE);
        for (const Event& v:events) {
            const Entry& e=entries[v.id];
            draw(d,world,e,v,(now-v.start)*.001f*e.rate);
        }
        if (showCities) for (const auto& city:cities) {
            if (city.first>=layouts.coverage.size() || !layouts.coverage[city.first]) continue;
            for (const Event& v:city.second) {
                const Entry& e=entries[v.id];
                draw(d,world,e,v,fmodf((now-v.start)*.001f*e.rate,e.duration));
            }
        }
    }
};
