#pragma once
#include <map>
#include <string>
#include "citiesVS.h"
#include "citiesPS.h"
#include "cityFxVS.h"

// One catalogue per device. The engine owns interaction and billboards. The bridge consumes a selection synchronously.
struct MapCities {
    struct Building { const char *rule,*path; float scale; unsigned drawn; };
    struct Selection { int owner,id,houses; const char *era,*style; Building* items; unsigned count; };
    struct WallArt { UINT segment,post; float scale,tower,length; } wallArt={};
    std::vector<UINT> wallEdges;
    struct Model { char path[244]; UINT first,count,start,faces; };
    struct Rule {
        char name[64],eras[256],styles[384];
        UINT w,h,model,water,post,span[3];
        float scale;
    };
    struct Instance { float x,y,c,s,cx,cy,water; };
    struct Piece { UINT model; Instance at; };
    struct Batch { UINT model,first,count; int offsetX,offsetY; };
    struct Layout {
        UINT plot=0,ordinal=0;
        bool listed=false;
        std::string key;
        std::vector<Piece> pieces;
        std::vector<BYTE> taken;
        std::vector<Batch> batches;
    };
    std::vector<Model> models;
    std::vector<UINT> effects;
    IDirect3DTexture9* tracks=nullptr;
    IDirect3DVertexShader9* emitter=nullptr;
    UINT rows=0;
    std::vector<Rule> rules;
    std::map<std::string,UINT> paths;
    std::map<std::string,std::vector<UINT>> choices;
    std::map<UINT,Layout> layouts;
    IDirect3DVertexBuffer9* instances=nullptr;
    UINT capacity=0,total=0;
    std::vector<Batch> draws;
    std::vector<UINT> last;
    std::vector<BYTE> coverage;
    std::vector<MapModels::Block> patches;
    IDirect3DVertexBuffer9 *vertices=nullptr;
    IDirect3DIndexBuffer9* indices=nullptr;
    IDirect3DVertexDeclaration9* declaration=nullptr;
    IDirect3DTexture9* atlas=nullptr;
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    bool visible=false,dirty=true,failed=false;
    void reset() {
        MapModels::release(instances);
        capacity=total=0;
        layouts.clear();
        spatial.clear(); local.clear(); touched.clear(); coverage.clear();
        wallEdges.clear();
        draws.clear();
        dirty=true;
    }

    void lost() {
        reset();
        MapModels::release(vertices); MapModels::release(indices);
        MapModels::release(points); MapModels::release(order);
        MapModels::release(atlas); MapModels::release(declaration);
        MapModels::release(vs); MapModels::release(ps);
        MapModels::release(tracks); MapModels::release(emitter);
        dirty=true;
        failed=false;
    }
    void clear() {
        lost();
        patches.clear();
        paths.clear(); choices.clear();
        std::vector<Model>().swap(models);
        std::vector<Rule>().swap(rules);
        visible=false;
    }
    // The on-disk CTY streams stay unchanged. Keep the same float precision
    // and pack two 24-byte vertices in three RGBA32F texels. Indices remain
    // relative to their model. Decode one row at a time during initial load.
    IDirect3DTexture9 *points=nullptr,*order=nullptr;
    float invRows[2]={};
    static constexpr UINT slotCount=3072;
    struct Record { Instance at; float base,start,count; };
    bool dictionary(IDirect3DDevice9* d,MapModels::File& file,UINT vb,UINT ib) {
        if (ib/2>16777216) return false;
        for (UINT i=0;i<2;++i) {
            const UINT width=1024, bytes=i ? ib : vb;
            const UINT stride=i ? 2*width : 16*width;
            const UINT height=(bytes+stride-1)/stride;
            const auto fmt=i ? D3DFMT_R32F : D3DFMT_A32B32G32R32F;
            IDirect3DTexture9* src=nullptr;
            IDirect3DTexture9*& dst=i ? order : points;
            if (height>4096 || FAILED(d->CreateTexture(width,height,1,0,fmt,D3DPOOL_SYSTEMMEM,&src,nullptr))) return false;
            D3DLOCKED_RECT rect;
            bool ok=SUCCEEDED(src->LockRect(0,&rect,nullptr,0));
            if (ok) {
                for (UINT y=0;y<height && ok;++y) {
                    BYTE* row=static_cast<BYTE*>(rect.pBits)+y*rect.Pitch;
                    const UINT n=(std::min)(stride,bytes-y*stride);
                    if (i) {
                        WORD local[width];
                        ok=file.read(local,n);
                        if (ok) for (UINT j=0;j<n/2;++j) reinterpret_cast<float*>(row)[j]=float(local[j]);
                    } else ok=file.read(row,n);
                }
                ok=SUCCEEDED(src->UnlockRect(0)) && ok;
            }
            ok=ok && SUCCEEDED(d->CreateTexture(width,height,1,0,fmt,D3DPOOL_DEFAULT,&dst,nullptr))
                  && SUCCEEDED(d->UpdateTexture(src,dst));
            src->Release();
            if (!ok) return false;
            invRows[i]=1.f/height;
        }
        void* dst;
        if (FAILED(d->CreateVertexBuffer(slotCount*24,D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&vertices,nullptr))
            || FAILED(d->CreateIndexBuffer(slotCount*2,D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&indices,nullptr))
            || FAILED(vertices->Lock(0,0,&dst,0))) return false;
        memset(dst,0,slotCount*24);
        for (UINT i=0;i<slotCount;++i) static_cast<float*>(dst)[6*i]=float(i);
        if (FAILED(vertices->Unlock()) || FAILED(indices->Lock(0,0,&dst,0))) return false;
        for (UINT i=0;i<slotCount;++i) static_cast<WORD*>(dst)[i]=WORD(i);
        return SUCCEEDED(indices->Unlock());
    }
    bool load(IDirect3DDevice9* d) {
        MapModels::File file;
        struct { UINT magic,n,r,vb,ib; } h;
        if (!file.open(L"C2CMapCities.bin") || !file.read(&h,sizeof(h)) || (h.magic!=0x31595443 && h.magic!=0x32595443 && h.magic!=0x33595443) ||
            !h.n || !h.r || h.n>8192 || h.r>8192 || !h.vb || !h.ib || h.vb%24 || h.ib%6 ||
            h.vb>64*1024*1024 || h.ib>64*1024*1024) return false;
        models.resize(h.n+1);
        rules.resize(h.r);
        if (!file.read(&models[1],h.n*sizeof(Model)) || !file.read(rules.data(),h.r*sizeof(Rule))) return false;
        effects.assign(h.n+1,0);
        rows=0;
        wallArt={};
        if (h.magic!=0x31595443) {
            D3DCAPS9 caps;
            if (!file.read(&rows,4) || rows>2048 || !file.read(&effects[1],h.n*4) ||
                (h.magic==0x33595443 && (!file.read(&wallArt,sizeof(wallArt)) ||
                  wallArt.segment>h.n || wallArt.post>h.n)) ||
                (rows && (FAILED(d->GetDeviceCaps(&caps)) || !MapHeights::supported(d,caps,D3DFMT_A16B16G16R16F))) ||
                (rows && !MapModels::ObjectArt::palette(d,file,rows,tracks,256)) ||
                FAILED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(cityFxVS),&emitter))) return false;
        }
        paths.clear(); choices.clear();
        for (UINT i=1;i<=h.n;++i) {
            const Model& m=models[i];
            if (m.path[243] || m.first>h.vb/24 || m.count>h.vb/24-m.first ||
                m.start>h.ib/2 || m.faces>(h.ib/2-m.start)/3 || effects[i]>m.faces || (effects[i] && !rows)) return false;
            paths[m.path]=i;
        }
        for (UINT i=0;i<h.r;++i) {
            const Rule& r=rules[i];
            if (r.name[63] || r.styles[383] || r.eras[255] || r.model>h.n || r.post>h.n || r.water>3 ||
                !r.w || r.w>16 || !r.h || r.h>16) return false;
            for (UINT span:r.span) if (span>h.n) return false;
            choices[r.name].push_back(i);
        }
        const D3DVERTEXELEMENT9 decl[]={
            {0,0,D3DDECLTYPE_FLOAT3,0,D3DDECLUSAGE_POSITION,0},
            {0,12,D3DDECLTYPE_FLOAT3,0,D3DDECLUSAGE_TEXCOORD,0},
            {1,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,1},
            {1,16,D3DDECLTYPE_FLOAT3,0,D3DDECLUSAGE_TEXCOORD,2},
            {1,28,D3DDECLTYPE_FLOAT3,0,D3DDECLUSAGE_TEXCOORD,3},D3DDECL_END()};
        if (FAILED(d->CreateVertexDeclaration(decl,&declaration)) ||
            FAILED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(citiesVS),&vs)) ||
            FAILED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(citiesPS),&ps))) return false;
        const DWORD at=SetFilePointer(file.h,0,nullptr,FILE_CURRENT);
        if (at==INVALID_SET_FILE_POINTER) return false;
        if (dictionary(d,file,h.vb,h.ib)) return file.texture(d,&atlas);
        MapModels::release(points); MapModels::release(order);
        MapModels::release(vertices); MapModels::release(indices);
        return SetFilePointer(file.h,at,nullptr,FILE_BEGIN)==at &&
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
        int x,y,side,shore=0;
        float unit;
        UINT seed;
        DWORD rows[32]={};
        std::pair<float,int> order[1024];
        UINT random() { seed=1664525u*seed+1013904223u; return seed>>8; }
        Lots(Layout& dst,const MapModels& world,int cx,int cy,int width) : out(dst),map(world),x(cx),y(cy),side(width),
            unit(.070710678f*16/width),seed(1777u*x+131u*y) {
            for (int i=0;i<side*side;++i) {
                float a=fabsf(i%side-(side-1)*.5f),b=fabsf(i/side-(side-1)*.5f);
                order[i]={(std::max)(a,b)+.3f*sqrtf(a*a+b*b)+random()*(1.5f/16777216),i};
            }
            std::sort(order,order+side*side);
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
            scale*=r.scale*unit/50;
            if (r.water) {
                // Reuse a limited waterfront in staggered berths rather
                // than sending the next dock back to a native builder.
                while (shore<40) {
                    int slot=shore++;
                    float angle=(2-slot%8)*.78539816f;
                    float a=cosf(angle),b=sinf(angle);
                    int u=int(roundf(a)),v=int(roundf(b));
                    if (!(map.cell(x+u,y+v)&0x1000)) continue;
                    float shift=slot<8 ? 0 : (slot/8+1)/2*(slot/8%2 ? .19f : -.19f);
                    float distance=(r.water==2 ? .55f : .69f);
                    return put(model,distance*u-shift*b,distance*v+shift*a,angle,scale,true);
                }
                if (r.water!=2) return false;
            }
            for (int k=0;k<side*side;++k) for (int rot=0;rot<1+(r.w!=r.h);++rot) {
                auto p=order[k];
                int w=rot?r.h:r.w,h=rot?r.w:r.h;
                int u=p.second%side-(w-1)/2,v=p.second/side-(h-1)/2;
                if (u<0 || v<0 || u+w>side || v+h>side) continue;
                UINT mask=((1u<<w)-1)<<u;
                int j=v;
                while (j<v+h && !(rows[j]&mask)) ++j;
                if (j!=v+h) continue;
                float a=(u+.5f*w-side*.5f)*unit,b=(v+.5f*h-side*.5f)*unit;
                float angle=(rot?.78539816f:-.78539816f)+(random()&1)*3.14159265f;
                if (!put(model,a+b,b-a,angle,scale)) continue;
                for (j=v;j<v+h;++j) rows[j]|=mask;
                return true;
            }
            return false;
        }
        bool walls(const Rule& r) {
            int left=side,right=0,bottom=side,top=0;
            for (int j=0;j<side;++j) for (int i=0;i<side;++i) if (rows[j]&(1u<<i)) {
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
                    float a=(u[k]-side/2+du*d/n)*unit,b=(v[k]-side/2+dv*d/n)*unit;
                    put(r.post,a+b,b-a,yaw,.002f*16/side);
                    put(r.span[i],a+b+cosf(yaw)*span*.05f*16/side,b-a+sinf(yaw)*span*.05f*16/side,yaw,.002f*16/side);
                    d+=span;
                }
            }
            return out.pieces.size()>before;
        }
    };

    bool assemble(Layout& dst,const MapModels& world,int x,int y,const Selection& s) {
        // Keep the normal lot size for small towns. Large cities can have
        // more than 256 cells of named lots even before generic houses.
        int side=16;
        while (side<32 && side*side < int(s.count)*8) side+=2;
        Lots lots(dst,world,x,y,side);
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
        std::vector<UINT> walls;
        for (UINT i=0;i<s.count;++i) {
            const Building& b=s.items[i];
            const bool empty=!b.path || !*b.path || !_stricmp(b.path,"art/empty.nif") || !_stricmp(b.path,"art\\empty.nif");
            const auto it=choices.find(b.rule && *b.rule ? b.rule : "-");
            if (it==choices.end()) {
                // Some modular art has a NIF but no custom L-system rule.
                Rule lot={};
                lot.w=lot.h=2;
                lot.scale=1;
                dst.taken[i]=empty || lots.place(lot,lookup(b.path),b.scale);
                continue;
            }
            for (auto j=it->second.rbegin();j!=it->second.rend();++j) {
                const Rule& r=rules[*j];
                if (!allows(r.eras,s.era,"ERA_ALL") || !allows(r.styles,s.style,"ARTSTYLE_ALL")) continue;
                if (r.span[0]) {
                    // High walls replace the ordinary ring on the same lots.
                    if (!wall || !strcmp(b.rule,"LSYSTEM_HIGH_WALLS")) wall=&r;
                    walls.push_back(i);
                } else if (r.water==3) dst.taken[i]=1;
                else if (!r.model && empty) dst.taken[i]=1;
                else {
                    const UINT model=r.model?r.model:lookup(b.path);
                    dst.taken[i]=lots.place(r,model,b.scale);
                    // Large cities and narrow coasts can leave fragmented
                    // lots. Fit only on unused land and scale to that lot.
                    if (model && !dst.taken[i] && !r.water) {
                        Rule smaller=r;
                        while (!dst.taken[i] && (smaller.w>1 || smaller.h>1)) {
                            if (smaller.w>1) --smaller.w;
                            if (smaller.h>1) --smaller.h;
                            const float fit=(std::min)(float(smaller.w)/r.w,float(smaller.h)/r.h);
                            dst.taken[i]=lots.place(smaller,model,b.scale*fit);
                        }
                    }
                }
                break;
            }
        }
        for (int i=0;i<s.houses && i<256;++i) {
            const Rule& r=*houses[lots.random()%houses.size()];
            lots.place(r,r.model,1.f);
        }
        if (wall && lots.walls(*wall)) for (UINT i:walls) dst.taken[i]=1;
        return !dst.pieces.empty();
    }
    static UINT layoutKey(const MapModels& world,int x,int y) {
        UINT region=(y/16)*((world.w+15)/16)+x/16;
        return region*256+(y%16)*16+x%16;
    }
    bool hasLayout(const MapModels& world,int x,int y) const {
        return UINT(x)<UINT(world.w) && UINT(y)<UINT(world.h) && layouts.count(layoutKey(world,x,y))!=0;
    }
    // The wall shares the city's instancing, height sampling and wrap culling.
    // Keep each strip on its own land plot, even across the map seam.
    bool wall(IDirect3DDevice9* d,const MapModels& world,const UINT* edges,UINT count) {
        if (count>world.map.size() || (count && !edges)) return false;
        if (count==wallEdges.size() && (!count || !memcmp(edges,wallEdges.data(),count*sizeof(UINT)))) return true;
        if (!ready(d) || !wallArt.segment || !wallArt.post || !(wallArt.scale>0 && wallArt.tower>0 &&
            wallArt.length>0 && world.scale>0)) return true;
        const int n=int(roundf(world.scale/(wallArt.length*wallArt.scale)));
        if (n>64) return true;
        const int steps=(std::max)(1,n);
        const UINT base=0x80000000u;
        UINT required=total;
        for (auto it=layouts.lower_bound(base);it!=layouts.end();++it) required-=UINT(it->second.pieces.size());
        for (UINT i=0;i<count;++i) {
            if ((edges[i]>>4)>=world.map.size()) return false;
            for (int j=0;j<4;++j) if (edges[i]&(1u<<j)) required+=steps+2;
        }
        if (!reserve(d,required)) return false;
        auto at=layouts.lower_bound(base);
        for (auto it=at;it!=layouts.end();++it) total-=UINT(it->second.pieces.size());
        layouts.erase(at,layouts.end());
        wallEdges.clear();
        if (count) wallEdges.assign(edges,edges+count);
        dirty=true;
        std::map<UINT,bool> corners;
        for (UINT edge:wallEdges) {
            const UINT plot=edge>>4;
            Layout& l=layouts[base|plot];
            l.plot=plot;
            const int x=plot%world.w,y=plot/world.w;
            for (int j=0;j<4;++j) if (edge&(1u<<j)) {
                const int a=x+(j==1),b=y+(j==0),dx=1-(j&1),dy=j&1;
                const float step=1.f/steps,scale=step/wallArt.length;
                for (int k=0;k<steps;++k) {
                    const float t=(k+.5f)*step;
                    l.pieces.push_back({wallArt.segment,{a+t*dx,b+t*dy,dx*scale,dy*scale,x+.5f,y+.5f,0}});
                }
                for (int k=0;k<2;++k) {
                    const int u=a+dx*k,v=b+dy*k;
                    const int cx=(world.wrap&1) ? u%world.w : u,cy=(world.wrap&2) ? v%world.h : v;
                    if (!corners.emplace(cy*(world.w+1)+cx,true).second) continue;
                    l.pieces.push_back({wallArt.post,{float(u),float(v),wallArt.tower/world.scale,0,x+.5f,y+.5f,0}});
                }
            }
            total+=UINT(l.pieces.size());
        }
        return true;
    }
    bool select(IDirect3DDevice9* d,const MapModels& world,int x,int y,const Selection* s) {
        if (x==-2) { reset(); return true; }
        if (x==-1) { visible=y!=0; return true; }
        if (x<0 || y<0 || x>=world.w || y>=world.h) return false;
        // Keep neighbouring cities adjacent within a model even when a
        // row of the map is much wider than the visible area.
        const UINT index=layoutKey(world,x,y);
        auto it=layouts.find(index);
        if (!s || !world.active || !ready(d)) {
            if (it!=layouts.end()) {
                total-=UINT(it->second.pieces.size());
                layouts.erase(it);
                dirty=true;
            }
            return false;
        }
        Layout& entry=layouts[index];
        std::string key;
        auto number=[&](const auto& v) { key.append(reinterpret_cast<const char*>(&v),sizeof(v)); };
        auto name=[&](const char* v) { if (v) key+=v; key+='\0'; };
        number(s->owner); number(s->id); number(s->houses); name(s->era); name(s->style);
        for (UINT i=0;i<s->count;++i) {
            const Building& b=s->items[i];
            auto it=choices.find(b.rule ? b.rule : "");
            number(it==choices.end() ? ~0u : it->second.front());
            number(lookup(b.path)); number(b.scale);
        }
        for (int j=-1;j<=1;++j) for (int i=-1;i<=1;++i) number(world.cell(x+i,y+j)&0x101000);
        if (entry.key!=key) {
            dirty=true;
            total-=UINT(entry.pieces.size());
            entry=Layout();
            if (!assemble(entry,world,x,y,*s) || !reserve(d,total+UINT(entry.pieces.size()))) {
                layouts.erase(index);
                return false;
            }
            entry.plot=y*world.w+x;
            entry.key.swap(key);
            total+=UINT(entry.pieces.size());
            std::sort(entry.pieces.begin(),entry.pieces.end(),[](const Piece& a,const Piece& b){ return a.model<b.model; });
        }
        for (UINT i=0;i<s->count;++i) s->items[i].drawn=entry.taken[i];
        return true;
    }
    bool reserve(IDirect3DDevice9* d,UINT count) {
        if (count<=capacity) return true;
        const UINT n=(std::max)(count,(std::max)(4096u,capacity*2));
        IDirect3DVertexBuffer9* next=nullptr;
        if (n>UINT_MAX/sizeof(Record) || FAILED(d->CreateVertexBuffer(n*sizeof(Record),
            D3DUSAGE_WRITEONLY|D3DUSAGE_DYNAMIC,0,D3DPOOL_DEFAULT,&next,nullptr))) return false;
        MapModels::release(instances);
        instances=next;
        capacity=n;
        return true;
    }

    // Pack once after a group of city edits. Within each model all placements
    // are in map order, so adjacent cities can share a single indexed draw.
    bool upload() {
        std::vector<UINT> cursor(models.size()+1,0);
        for (const auto& it:layouts) for (const auto& p:it.second.pieces) ++cursor[p.model+1];
        for (size_t i=1;i<cursor.size();++i) cursor[i]+=cursor[i-1];
        void* dst;
        // An edit replaces all ranges. Do not wait on GPU reads of the
        // previous layout. The buffer remains untouched on camera changes.
        if (!instances || FAILED(instances->Lock(0,total*sizeof(Record),&dst,D3DLOCK_DISCARD))) return false;
        for (auto& it:layouts) {
            Layout& city=it.second;
            city.batches.clear();
            for (const Piece& p:city.pieces) {
                UINT at=cursor[p.model]++;
                if (city.batches.empty() || city.batches.back().model!=p.model)
                    city.batches.push_back({p.model,at,0,0,0});
                ++city.batches.back().count;
                static_cast<Record*>(dst)[at]={p.at,0,0,0};
            }
        }
        return SUCCEEDED(instances->Unlock());
    }

    // Batches for opaque lots and smoke use the same location stream. A
    // building can occupy several slots, without duplicating its geometry.
    static constexpr UINT classes=8;
    struct Candidate { Layout* city; BYTE shift; };
    std::vector<std::vector<Candidate>> spatial;
    std::vector<Layout*> local;
    std::vector<UINT> touched;
    void indexCity(Layout& city,const MapModels& world) {
        const int x=city.plot%world.w,y=city.plot/world.w;
        const int cols=world.w/4+1;
        for (int ay=-int((world.wrap>>1)&1);ay<=int((world.wrap>>1)&1);++ay)
        for (int ax=-int(world.wrap&1);ax<=int(world.wrap&1);++ax) {
            const int u=x+ax*world.w+1,v=world.h-y-ay*world.h;
            // All 4x4 patches touching the city and its one-tile apron.
            if (u<-1 || v<-1) continue;
            for (int j=(std::max)(0,v-1)/4;j<=(v+1)/4 && j<=world.h/4;++j)
            for (int i=(std::max)(0,u-1)/4;i<=(u+1)/4 && i<=world.w/4;++i)
                spatial[j*cols+i].push_back({&city,BYTE(5+ax+3*ay)});
        }
    }
    bool pack(IDirect3DDevice9* d,const MapModels& world) {
        spatial.clear();
        spatial.resize((world.w/4+1)*(world.h/4+1));
        coverage.assign(world.map.size(),0);
        touched.clear();
        UINT ordinal=0;
        for (auto& e:layouts) {
            e.second.ordinal=ordinal++;
            indexCity(e.second,world);
        }
        if (!points) return upload();
        // Preserve emitter order. Bucket opaque geometry by powers of two
        // to avoid expanding small houses to the size of a wonder.
        auto visit=[&](Layout& city,auto emit) {
            for (UINT pass=0;pass<2;++pass) for (const auto& p:city.pieces) {
                const Model& m=models[p.model];
                const UINT base=m.faces-effects[p.model];
                UINT first=m.start+(pass ? base*3 : 0);
                UINT remaining=3*(pass ? effects[p.model] : base);
                while (remaining) {
                    UINT n=(std::min)(remaining,pass ? 96u : slotCount);
                    UINT group=classes-1;
                    if (!pass) while (group && n<=24u<<(group-1)) --group;
                    emit(group+pass*classes,p,first,n);
                    first+=n; remaining-=n;
                }
            }
        };
        UINT cursor[2*classes+1]={};
        for (auto& e:layouts) visit(e.second,[&](UINT i,const Piece&,UINT,UINT){ ++cursor[i+1]; });
        for (UINT i=0;i<2*classes;++i) cursor[i+1]+=cursor[i];
        const UINT count=cursor[2*classes];
        if (!count) {
            for (auto& e:layouts) e.second.batches.clear();
            return true;
        }
        void* dst;
        if (!reserve(d,count) || FAILED(instances->Lock(0,count*sizeof(Record),&dst,D3DLOCK_DISCARD))) return false;
        for (auto& e:layouts) {
            auto& b=e.second.batches;
            b.clear();
            UINT heads[2*classes]={};
            visit(e.second,[&](UINT i,const Piece& p,UINT first,UINT n) {
                const UINT index=cursor[i]++;
                if (!heads[i]) {
                    b.push_back({i,index,0,0,0});
                    heads[i]=UINT(b.size());
                }
                ++b[heads[i]-1].count;
                static_cast<Record*>(dst)[index]={p.at,float(models[p.model].first),float(first),float(n)};
            });
        }
        return SUCCEEDED(instances->Unlock());
    }
    bool cull(IDirect3DDevice9* d,const MapModels& world) {
        if (!dirty && patches==world.blocks) return true;
        if (dirty && !pack(d,world)) return false;
        patches=world.blocks;
        draws.clear();
        last.assign(points ? 2*classes : models.size(),~0u);
        for (UINT id:touched) coverage[id]=0;
        touched.clear();
        local.clear();
        const int cols=world.w/4+1;
        for (const auto& p:patches) {
            int x=(p.x+1)/4,y=(world.h-p.y)/4;
            if (x<0 || x>=cols || y<0 || y>world.h/4) continue;
            for (const Candidate& c:spatial[y*cols+x]) {
                const UINT plot=c.city->plot;
                if (!coverage[plot]) {
                    coverage[plot]=c.shift;
                    touched.push_back(plot);
                }
                if (c.city->listed) continue;
                c.city->listed=true;
                local.push_back(c.city);
            }
        }
        std::sort(local.begin(),local.end(),[](Layout* a,Layout* b) {return a->ordinal<b->ordinal;});
        for (Layout* city:local) {
            city->listed=false;
            int mask=coverage[city->plot]-1;
            int ax=(mask%3-1)*world.w,ay=(mask/3-1)*world.h;
            for (auto b:city->batches) {
                UINT& i=last[b.model];
                if (i!=~0u) {
                    Batch& prev=draws[i];
                    // Gaps are safe only on the masked path. At the map
                    // seam each image uses the translation of its own batch.
                    const UINT gap=points && world.pageSide==64 && world.resident ? 32u : 0u;
                    if (prev.offsetX==ax && prev.offsetY==ay && b.first-prev.first-prev.count<=gap) {
                        prev.count=b.first+b.count-prev.first;
                        continue;
                    }
                }
                i=UINT(draws.size());
                draws.push_back({b.model,b.first,b.count,ax,ay});
            }
        }
        dirty=false;
        return true;
    }
    void render(IDirect3DDevice9* d,const MapModels& world,const MapHeights& field,IDirect3DTexture9* mask,float sea) {
        if (!visible || layouts.empty() || !ready(d)) return;
        if (!cull(d,world) || draws.empty()) return;
        const float info[]={points ? invRows[0] : 0.f,invRows[1],
            world.pageSide==64 && world.resident ? float(world.w/64+1) : 0.f,float(world.visibility.size()/4)};
        if (FAILED(d->SetVertexShaderConstantF(11,info,1))) return;
        if (points && (!MapPass::bind(d,D3DVERTEXTEXTURESAMPLER2,points) ||
                       !MapPass::bind(d,D3DVERTEXTEXTURESAMPLER3,order))) return;
        const float grid[]={float(world.w),float(world.h),world.scale,sea};
        const float inv[]={1.f/field.tw,1.f/field.th,world.wrap&1?1.f:0.f,world.wrap&2?1.f:0.f};
        const DWORD z=D3DVERTEXTEXTURESAMPLER0;
        if (FAILED(d->SetVertexDeclaration(declaration)) || FAILED(d->SetVertexShader(vs)) || FAILED(d->SetPixelShader(ps)) ||
            FAILED(d->SetVertexShaderConstantF(0,world.matrix,7)) || FAILED(d->SetVertexShaderConstantF(7,grid,1)) ||
            FAILED(d->SetVertexShaderConstantF(8,inv,1)) || FAILED(d->SetTexture(z,field.terrain)) ||
            FAILED(d->SetTexture(0,mask)) || FAILED(d->SetTexture(1,atlas)) ||
            FAILED(d->SetStreamSource(0,vertices,0,24)) || FAILED(d->SetIndices(indices)) ||
            FAILED(d->SetStreamSourceFreq(1,D3DSTREAMSOURCE_INSTANCEDATA|1))) return;
        if (tracks && FAILED(d->SetTexture(z+1,tracks))) return;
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
        d->SetRenderState(D3DRS_ALPHABLENDENABLE,FALSE);
        d->SetRenderState(D3DRS_ALPHATESTENABLE,TRUE);
        d->SetRenderState(D3DRS_ALPHAFUNC,D3DCMP_GREATEREQUAL);
        d->SetRenderState(D3DRS_ALPHAREF,128);
        d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE);
        d->SetRenderState(D3DRS_ZWRITEENABLE,TRUE);
        const float time=(GetTickCount()%4096000)/4096000.f;
        bool smoke=false;
        for (UINT pass=0;pass<2;++pass) {
            if (pass) {
                if (!smoke || !emitter) break;
                d->SetRenderState(D3DRS_ALPHATESTENABLE,FALSE);
                d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE);
                d->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE);
                d->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA);
                d->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
                if (FAILED(d->SetVertexShader(emitter))) return;
            }
            int x=INT_MIN,y=INT_MIN;
            for (const Batch& b:draws) {
                if (points && b.model/classes!=pass) { smoke=true; continue; }
                if (b.offsetX!=x || b.offsetY!=y) {
                    x=b.offsetX; y=b.offsetY;
                    const float params[]={rows ? 1.f/rows : 0.f,float(x),float(y),time};
                    if (FAILED(d->SetVertexShaderConstantF(10,params,1))) return;
                }
                UINT first=0,start=0,count=pass ? 96u : 24u<<(b.model%classes),faces=count/3;
                if (!points) {
                    const Model& m=models[b.model];
                    const UINT fx=effects[b.model];
                    smoke|=fx!=0;
                    faces=pass ? fx : m.faces-fx;
                    if (!faces) continue;
                    first=m.first; count=m.count;
                    start=m.start+(pass ? 3*(m.faces-fx) : 0);
                }
                if (FAILED(d->SetStreamSource(1,instances,b.first*sizeof(Record),sizeof(Record))) ||
                    FAILED(d->SetStreamSourceFreq(0,D3DSTREAMSOURCE_INDEXEDDATA|b.count)) ||
                    FAILED(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,first,0,count,start,faces))) return;
            }
        }
    }
};
