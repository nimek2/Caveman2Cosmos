#pragma once
#include <map>
#include <string>
#include "citiesVS.h"
#include "citiesPS.h"

// One catalogue per device. The engine owns selection, interaction, dynamic
// props and billboards. The bridge consumes a selection synchronously.
struct MapCities {
    struct Building { const char *rule,*path; float scale; unsigned drawn; };
    struct Selection { int owner,id,houses; const char *era,*style; Building* items; unsigned count; };
    struct Model { char path[244]; UINT first,count,start,faces; };
    struct Rule {
        char name[64],eras[256],styles[384];
        UINT w,h,model,water,post,span[3];
        float scale;
    };
    struct Instance { float x,y,c,s,cx,cy,water; };
    struct Piece { UINT model; Instance at; };
    struct Layout {
        std::string key;
        std::vector<Piece> pieces;
        std::vector<BYTE> taken;
        bool active=false;
        bool inView=false;
        int offsetX=0,offsetY=0;
    };
    struct Batch { UINT model,first,count; };
    std::vector<Model> models;
    std::vector<Rule> rules;
    std::map<std::string,UINT> paths;
    std::map<std::string,std::vector<UINT>> choices;
    std::map<UINT,Layout> layouts;
    std::vector<Batch> batches;
    std::vector<MapModels::Block> patches;
    IDirect3DVertexBuffer9 *vertices=nullptr,*instances=nullptr;
    IDirect3DIndexBuffer9* indices=nullptr;
    IDirect3DVertexDeclaration9* declaration=nullptr;
    IDirect3DTexture9* atlas=nullptr;
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    bool visible=false,dirty=true,failed=false;
    UINT capacity=0;

    void lost() {
        MapModels::release(vertices); MapModels::release(instances); MapModels::release(indices);
        MapModels::release(atlas); MapModels::release(declaration);
        MapModels::release(vs); MapModels::release(ps);
        capacity=0;
        dirty=true;
        failed=false;
    }
    void clear() {
        lost();
        layouts.clear(); batches.clear(); patches.clear();
        paths.clear(); choices.clear();
        std::vector<Model>().swap(models);
        std::vector<Rule>().swap(rules);
        visible=false;
    }
    bool load(IDirect3DDevice9* d) {
        MapModels::File file;
        struct { UINT magic,n,r,vb,ib; } h;
        if (!file.open(L"C2CMapCities.bin") || !file.read(&h,sizeof(h)) || h.magic!=0x31595443 ||
            !h.n || !h.r || h.n>8192 || h.r>8192 || !h.vb || !h.ib || h.vb%24 || h.ib%6 ||
            h.vb>64*1024*1024 || h.ib>64*1024*1024) return false;
        models.resize(h.n+1);
        rules.resize(h.r);
        if (!file.read(&models[1],h.n*sizeof(Model)) || !file.read(rules.data(),h.r*sizeof(Rule))) return false;
        paths.clear(); choices.clear();
        for (UINT i=1;i<=h.n;++i) {
            const Model& m=models[i];
            if (m.path[243] || m.first>h.vb/24 || m.count>h.vb/24-m.first ||
                m.start>h.ib/2 || m.faces>(h.ib/2-m.start)/3) return false;
            paths[m.path]=i;
        }
        for (UINT i=0;i<h.r;++i) {
            const Rule& r=rules[i];
            if (r.name[63] || r.styles[383] || r.eras[255] || r.model>h.n || r.post>h.n ||
                !r.w || r.w>16 || !r.h || r.h>16) return false;
            for (UINT span:r.span) if (span>h.n) return false;
            choices[r.name].push_back(i);
        }
        const D3DVERTEXELEMENT9 decl[]={
            {0,0,D3DDECLTYPE_FLOAT3,0,D3DDECLUSAGE_POSITION,0},
            {0,12,D3DDECLTYPE_FLOAT3,0,D3DDECLUSAGE_TEXCOORD,0},
            {1,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,1},
            {1,16,D3DDECLTYPE_FLOAT3,0,D3DDECLUSAGE_TEXCOORD,2},D3DDECL_END()};
        return SUCCEEDED(d->CreateVertexDeclaration(decl,&declaration)) &&
            SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(citiesVS),&vs)) &&
            SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(citiesPS),&ps)) &&
            SUCCEEDED(d->CreateVertexBuffer(h.vb,D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&vertices,nullptr)) &&
            SUCCEEDED(d->CreateIndexBuffer(h.ib,D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&indices,nullptr)) &&
            file.upload(vertices,h.vb) && file.upload(indices,h.ib) && file.texture(d,&atlas);
    }
    bool ready(IDirect3DDevice9* d) {
        if (atlas || failed) return atlas!=nullptr;
        if (load(d)) return true;
        lost();
        failed=true;
        return false;
    }
    static bool allows(const char* list,const char* value,const char* all) {
        bool match=false,positive=false;
        while (*list) {
            list+=strspn(list,", \t\r\n");
            if (!*list) break;
            bool exclude=*list=='!';
            if (exclude) ++list;
            else positive=true;
            size_t len=strcspn(list,", \t\r\n");
            if ((strlen(value)==len && !strncmp(value,list,len)) || (strlen(all)==len && !strncmp(all,list,len))) {
                if (exclude) return false;
                match=true;
            }
            list+=len;
        }
        return match || !positive;
    }
    UINT lookup(const char* path) const {
        if (!path) return 0;
        std::string key=path;
        for (char& c:key) c=c=='\\' ? '/' : char(tolower((unsigned char)c));
        const auto it=paths.find(key);
        return it!=paths.end() ? it->second : 0;
    }
    // Adapted from CityMesh. Coordinates are in plots. Never use the
    // synchronized simulation RNG or recompute heights as the camera moves.
    struct Lots {
        Layout& out;
        const MapModels& map;
        int x,y,shore=0;
        UINT seed;
        WORD rows[16]={};
        std::pair<float,int> order[256];
        UINT random() { seed=1664525u*seed+1013904223u; return seed>>8; }
        Lots(Layout& dst,const MapModels& world,int cx,int cy) : out(dst),map(world),x(cx),y(cy),seed(1777u*x+131u*y) {
            for (int i=0;i<256;++i) {
                float a=fabsf(i%16-7.5f),b=fabsf(i/16-7.5f);
                order[i]={(std::max)(a,b)+.3f*sqrtf(a*a+b*b)+random()*(1.5f/16777216),i};
            }
            std::sort(order,order+256);
        }
        bool put(UINT model,float dx,float dy,float yaw,float scale,bool water=false) {
            if (!model) return false;
            if (!water && (map.cell(x+int(floorf(dx+.5f)),y+int(floorf(dy+.5f)))&0x101000)!=0x100000) return false;
            float cx=x+.5f,cy=y+.5f;
            out.pieces.push_back({model,{cx+dx,cy+dy,cosf(yaw)*scale,sinf(yaw)*scale,cx,cy,water?1.f:0.f}});
            return true;
        }
        bool place(const Rule& r,UINT model,float scale) {
            if (!model) return false;
            scale*=r.scale*.070710678f/50;
            if (r.water) {
                while (shore<8) {
                    float angle=(2-shore++)*.78539816f;
                    float a=cosf(angle),b=sinf(angle);
                    if (map.cell(x+int(roundf(a)),y+int(roundf(b)))&0x1000)
                        return put(model,.65f*a,.65f*b,angle,scale,true);
                }
                return false;
            }
            for (auto p:order) for (int rot=0;rot<1+(r.w!=r.h);++rot) {
                int w=rot?r.h:r.w,h=rot?r.w:r.h;
                int u=p.second%16-(w-1)/2,v=p.second/16-(h-1)/2;
                if (u<0 || v<0 || u+w>16 || v+h>16) continue;
                UINT mask=((1u<<w)-1)<<u;
                int j=v;
                while (j<v+h && !(rows[j]&mask)) ++j;
                if (j!=v+h) continue;
                float a=(u+.5f*w-8)*.070710678f,b=(v+.5f*h-8)*.070710678f;
                float angle=(rot?.78539816f:-.78539816f)+(random()&1)*3.14159265f;
                if (!put(model,a+b,b-a,angle,scale)) continue;
                for (j=v;j<v+h;++j) rows[j]|=mask;
                return true;
            }
            return false;
        }
        bool walls(const Rule& r) {
            int left=16,right=0,bottom=16,top=0;
            for (int j=0;j<16;++j) for (int i=0;i<16;++i) if (rows[j]&(1u<<i)) {
                left=(std::min)(left,i); right=(std::max)(right,i+1);
                bottom=(std::min)(bottom,j); top=(std::max)(top,j+1);
            }
            if (left>=right) return false;
            int u[]={left,right,right,left,left},v[]={bottom,bottom,top,top,bottom};
            size_t before=out.pieces.size();
            for (int k=0;k<4;++k) {
                int du=u[k+1]-u[k],dv=v[k+1]-v[k],n=abs(du)+abs(dv);
                float yaw=k*1.57079633f-.78539816f;
                for (int d=0;d<n;) {
                    int i=n-d>=4?2:n-d>=2?1:0,span=1<<i;
                    float a=(u[k]-8+du*d/n)*.070710678f,b=(v[k]-8+dv*d/n)*.070710678f;
                    put(r.post,a+b,b-a,yaw,.002f);
                    put(r.span[i],a+b+cosf(yaw)*span*.05f,b-a+sinf(yaw)*span*.05f,yaw,.002f);
                    d+=span;
                }
            }
            return out.pieces.size()>before;
        }
    };

    bool assemble(Layout& dst,const MapModels& world,int x,int y,const Selection& s) {
        Lots lots(dst,world,x,y);
        dst.taken.resize(s.count);
        std::vector<const Rule*> houses;
        for (int any=0;any<2 && houses.empty();++any)
            for (UINT j:choices[""]) {
                const Rule& r=rules[j];
                if (allows(r.eras,s.era,"ERA_ALL") && (any || allows(r.styles,s.style,"ARTSTYLE_ALL")))
                    houses.push_back(&r);
            }
        if (s.houses>0 && houses.empty()) return false;
        const Rule* wall=nullptr;
        UINT wallIndex=0;
        for (UINT i=0;i<s.count;++i) {
            const Building& b=s.items[i];
            if (!b.rule || !*b.rule) continue;
            auto it=choices.find(b.rule);
            if (it==choices.end()) continue;
            for (auto j=it->second.rbegin();j!=it->second.rend();++j) {
                const Rule& r=rules[*j];
                if (!allows(r.eras,s.era,"ERA_ALL") || !allows(r.styles,s.style,"ARTSTYLE_ALL")) continue;
                if (r.span[0]) {
                    if (!wall) { wall=&r; wallIndex=i; }
                } else dst.taken[i]=lots.place(r,r.model?r.model:lookup(b.path),b.scale);
                break;
            }
        }
        for (int i=0;i<s.houses && i<256;++i) {
            const Rule& r=*houses[lots.random()%houses.size()];
            lots.place(r,r.model,1.f);
        }
        if (wall) dst.taken[wallIndex]=lots.walls(*wall);
        return !dst.pieces.empty();
    }
    bool select(IDirect3DDevice9* d,const MapModels& world,int x,int y,const Selection* s) {
        if (x==-1) { visible=y!=0; return true; }
        if (x<0 || y<0 || x>=world.w || y>=world.h) return false;
        UINT index=y*world.w+x;
        auto it=layouts.find(index);
        if (!s || !world.active || !ready(d)) {
            if (it!=layouts.end() && it->second.active) {
                it->second.active=false;
                dirty=true;
            }
            return false;
        }
        // Keep only a bounded set of recently visited, inactive layouts.
        if (it==layouts.end() && layouts.size()>=128) {
            for (auto old=layouts.begin();old!=layouts.end();++old)
                if (!old->second.active) { layouts.erase(old); break; }
        }
        Layout& entry=layouts[index];
        std::string key;
        auto number=[&](const auto& v) { key.append(reinterpret_cast<const char*>(&v),sizeof(v)); };
        auto name=[&](const char* v) { if (v) key+=v; key+='\0'; };
        number(s->owner); number(s->id); number(s->houses); name(s->era); name(s->style);
        for (UINT i=0;i<s->count;++i) {
            name(s->items[i].rule); name(s->items[i].path); number(s->items[i].scale);
        }
        for (int j=-1;j<=1;++j) for (int i=-1;i<=1;++i) number(world.cell(x+i,y+j)&0x101000);
        if (entry.key!=key) {
            dirty=true;
            entry=Layout();
            if (!assemble(entry,world,x,y,*s)) { layouts.erase(index); return false; }
            entry.key.swap(key);
        }
        if (!entry.active) dirty=true;
        entry.active=true;
        for (UINT i=0;i<s->count;++i) s->items[i].drawn=entry.taken[i];
        return true;
    }
    // A resident city may be well outside the camera. Only reconsider
    // visibility when the terrain patch list or a city changes. Keep one
    // extra plot for walls and use the translated copy across a map seam.
    void cull(const MapModels& world) {
        if (!dirty && patches==world.blocks) return;
        patches=world.blocks;
        for (auto& it:layouts) {
            Layout& city=it.second;
            if (!city.active) continue;
            bool seen=false;
            int x=it.first%world.w,y=it.first/world.w;
            for (auto p:patches) {
                int dx=x-p.x,dy=p.y-y;
                int ax=!(world.wrap&1) ? 0 : dx>world.w/2 ? -world.w : dx<-world.w/2 ? world.w : 0;
                int ay=!(world.wrap&2) ? 0 : dy>world.h/2 ? world.h : dy<-world.h/2 ? -world.h : 0;
                if (dx+ax < -1 || dx+ax > 4 || dy-ay < -1 || dy-ay > 4) continue;
                if (ax!=city.offsetX || ay!=city.offsetY) dirty=true;
                city.offsetX=ax;
                city.offsetY=ay;
                seen=true;
                break;
            }
            if (city.inView!=seen) dirty=true;
            city.inView=seen;
        }
    }
    bool prepare(IDirect3DDevice9* d) {
        std::map<UINT,std::vector<Instance>> groups;
        UINT count=0;
        for (const auto& it:layouts) if (it.second.active && it.second.inView)
            for (const Piece& p:it.second.pieces) {
                Instance copy=p.at;
                copy.x+=it.second.offsetX;
                copy.y+=it.second.offsetY;
                groups[p.model].push_back(copy);
                ++count;
            }
        batches.clear();
        if (count>capacity) {
            MapModels::release(instances);
            capacity=0;
            if (FAILED(d->CreateVertexBuffer((count+128)*sizeof(Instance),D3DUSAGE_DYNAMIC|D3DUSAGE_WRITEONLY,
                0,D3DPOOL_DEFAULT,&instances,nullptr))) return false;
            capacity=count+128;
        }
        if (count) {
            void* dst;
            if (FAILED(instances->Lock(0,count*sizeof(Instance),&dst,D3DLOCK_DISCARD))) return false;
            UINT first=0;
            for (const auto& g:groups) {
                UINT n=g.second.size();
                memcpy(static_cast<Instance*>(dst)+first,g.second.data(),n*sizeof(Instance));
                batches.push_back({g.first,first,n});
                first+=n;
            }
            if (FAILED(instances->Unlock())) return false;
        }
        dirty=false;
        return true;
    }
    void render(IDirect3DDevice9* d,const MapModels& world,const MapHeights& field,IDirect3DTexture9* mask,float sea) {
        if (!visible || layouts.empty() || !ready(d)) return;
        cull(world);
        if ((dirty && !prepare(d)) || batches.empty()) return;
        const float grid[]={float(world.w),float(world.h),world.scale,sea};
        const float inv[]={1.f/field.tw,1.f/field.th,world.wrap&1?1.f:0.f,world.wrap&2?1.f:0.f};
        const DWORD z=D3DVERTEXTEXTURESAMPLER0;
        if (FAILED(d->SetVertexDeclaration(declaration)) || FAILED(d->SetVertexShader(vs)) || FAILED(d->SetPixelShader(ps)) ||
            FAILED(d->SetVertexShaderConstantF(0,world.matrix,7)) || FAILED(d->SetVertexShaderConstantF(7,grid,1)) ||
            FAILED(d->SetVertexShaderConstantF(8,inv,1)) || FAILED(d->SetTexture(z,field.terrain)) ||
            FAILED(d->SetTexture(0,mask)) || FAILED(d->SetTexture(1,atlas)) ||
            FAILED(d->SetStreamSource(0,vertices,0,24)) || FAILED(d->SetIndices(indices)) ||
            FAILED(d->SetStreamSourceFreq(1,D3DSTREAMSOURCE_INSTANCEDATA|1))) return;
        for (DWORD s:{1ul,z}) {
            DWORD filter=s==z?D3DTEXF_POINT:D3DTEXF_LINEAR;
            d->SetSamplerState(s,D3DSAMP_MINFILTER,filter);
            d->SetSamplerState(s,D3DSAMP_MAGFILTER,filter);
            d->SetSamplerState(s,D3DSAMP_MIPFILTER,s==z?D3DTEXF_NONE:D3DTEXF_LINEAR);
            d->SetSamplerState(s,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP);
            d->SetSamplerState(s,D3DSAMP_ADDRESSV,D3DTADDRESS_CLAMP);
            d->SetSamplerState(s,D3DSAMP_SRGBTEXTURE,FALSE);
        }
        d->SetRenderState(D3DRS_DEPTHBIAS,0);
        d->SetRenderState(D3DRS_ALPHABLENDENABLE,FALSE);
        d->SetRenderState(D3DRS_ALPHATESTENABLE,FALSE);
        d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE);
        d->SetRenderState(D3DRS_ZWRITEENABLE,TRUE);
        for (Batch b:batches) {
            const Model& m=models[b.model];
            if (FAILED(d->SetStreamSource(1,instances,b.first*sizeof(Instance),sizeof(Instance))) ||
                FAILED(d->SetStreamSourceFreq(0,D3DSTREAMSOURCE_INDEXEDDATA|b.count)) ||
                FAILED(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,m.first,0,m.count,m.start,m.faces))) break;
        }
    }
};
