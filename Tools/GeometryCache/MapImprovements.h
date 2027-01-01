#pragma once
// Included in MapModels. Placement keys are absolute map indices. Camera
// changes select ranges from the same buffers as the other AMR art.
struct Improvements {
    struct Entry { char tag[96]; UINT first,count,moving; };
    struct Origin { const char* tag; UINT count; float x,y,z; };
    struct Draw { UINT model,start,faces,state; };
    struct Site {
        PlotCatalog::Output layout;
        FarmLayouts::Selection farm={};
        UINT flags=0,bank=0;
        float originZ=0;
        TreeRadii trees;
    };
    std::vector<BYTE> data;
    FarmLayouts farms;
    TreeCuts treeCuts;
    PlotCatalog catalog;
    std::vector<Entry> models;
    std::vector<Draw> draws;
    std::vector<UINT> visible, wonders, features;
    std::map<UINT,Site> sites;
    float atlasScale[4]={1.f/32,1.f/32,0,0};
    IDirect3DTexture9 *poses=nullptr,*leaves=nullptr,*atlas=nullptr;
    IDirect3DVertexShader9 *vertex[5]={};
    IDirect3DPixelShader9* pixel=nullptr;
    IDirect3DVertexBuffer9 *vb[2]={},*slots=nullptr;
    IDirect3DIndexBuffer9 *ib=nullptr,*order=nullptr;
    IDirect3DVertexDeclaration9* cropDecl=nullptr;
    float pivots[16*8]={};
    UINT maxSlots=0,rows=0,height=0,width[3]={},offset=0,crops=0;
    bool active=false;

#include "MapFields.h"
    void lost() {
        fieldsGPU.lost();
        active=false;
        for (auto& shader:vertex) release(shader);
        for (auto& buffer:vb) release(buffer);
        release(pixel); release(ib); release(poses); release(leaves); release(atlas);
        release(slots); release(order); release(cropDecl);
        visible.clear();
        wonders.clear(); features.clear();
    }
    bool open(IDirect3DDevice9* d, std::vector<Bucket>& buckets) {
        File file;
        struct {
            char magic[4];
            UINT models,layout,skin,fixed,indices,poses,draws,joints,height,slots,width[3];
        } h;
        if (!file.open(L"C2CMapImprovements.bin") || !file.read(&h,sizeof(h))
            || (memcmp(h.magic,"IMP1",4) && memcmp(h.magic,"IMP2",4))
            || !h.models || h.models>4096 || !h.layout || h.layout>32*1024*1024 || h.joints>16
            || !h.draws || h.draws>16384 || !h.poses || h.poses>4096 || !h.height || h.height>4096
            || !h.slots || h.slots>255 || h.indices>16777216 || h.indices%2 || h.skin%40 || h.fixed%24
            || h.skin>64*1024*1024 || h.fixed>64*1024*1024) return false;
        models.resize(h.models);
        draws.resize(h.draws);
        data.resize(h.layout);
        const BYTE* cursor=data.data();
        if (!file.read(data.data(),h.layout) || !farms.read(cursor,h.layout,h.models)
            || !catalog.read(cursor,data.data()+h.layout-cursor,h.models,farms.header->firstModel)
            || !file.read(models.data(),h.models*sizeof(Entry)) || !file.read(draws.data(),h.draws*sizeof(Draw))
            || !file.read(pivots,h.joints*32)) return false;
        for (auto& model:models) {
            const UINT count=model.moving ? h.skin/40 : h.fixed/24;
            if (model.tag[95] || model.moving>1 || model.first>=count || model.count>count-model.first) return false;
        }
        for (const auto& part:draws)
            if (!part.model || part.model>h.models || part.start>=h.indices/2 ||
                part.faces>(h.indices/2-part.start)/3) return false;
        atlasScale[1]=h.magic[3]=='2' ? 1.f/64 : 1.f/32;
        rows=h.poses;
        height=h.height;
        for (UINT i=0;i<farms.header->patterns;++i)
            if (farms.patterns[i].count>h.slots) return false;
        maxSlots=(std::min)(24u,h.slots); // One exact bit per slot in the float instance attribute.
        if (!ObjectArt::palette(d,file,rows,poses) || !ObjectArt::palette(d,file,height,leaves,1024,D3DFMT_A32B32G32R32F,&farms))
            return false;
        for (UINT i:{1u,0u}) {
            const UINT bytes=i ? h.skin : h.fixed;
            if (FAILED(d->CreateVertexBuffer(bytes,D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&vb[i],nullptr))
                || !file.upload(vb[i],bytes)) return false;
        }
        if (FAILED(d->CreateIndexBuffer(h.indices,D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&ib,nullptr))
            || !file.upload(ib,h.indices) || !file.texture(d,&atlas) || !treeCuts.read(file,h.models)) return false;
        const BYTE* shaders[]={improvementVS,machineVS,emitterVS,cropVS,wonderVS};
        for (UINT i=0;i<_countof(shaders);++i)
            if (FAILED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(shaders[i]),&vertex[i]))) return false;
        // One reusable triangle list. Its indices are leaf/vertex addresses,
        // not transformed vertices of every farm on the map.
        UINT count=0;
        for (UINT i=0;i<3;++i) {
            if (!h.width[i] || h.width[i]%3 || h.width[i]>65535/h.slots) return false;
            width[i]=h.width[i];
            count=(std::max)(count,maxSlots*width[i]);
        }
        const D3DVERTEXELEMENT9 layout[]={
            {0,0,D3DDECLTYPE_FLOAT1,0,D3DDECLUSAGE_POSITION,0},
            {1,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,1},
            {1,16,D3DDECLTYPE_FLOAT1,0,D3DDECLUSAGE_TEXCOORD,2},
            {1,20,D3DDECLTYPE_FLOAT1,0,D3DDECLUSAGE_TEXCOORD,6},D3DDECL_END()};
        if (FAILED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(improvementPS),&pixel))
            || FAILED(d->CreateVertexDeclaration(layout,&cropDecl))
            || FAILED(d->CreateVertexBuffer(count*4,D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&slots,nullptr))
            || FAILED(d->CreateIndexBuffer(count*2,D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&order,nullptr)))
            return false;
        void* dst;
        if (FAILED(slots->Lock(0,0,&dst,0))) return false;
        for (UINT i=0;i<count;++i) static_cast<float*>(dst)[i]=float(i);
        if (FAILED(slots->Unlock()) || FAILED(order->Lock(0,0,&dst,0))) return false;
        for (UINT i=0;i<count;++i) static_cast<WORD*>(dst)[i]=WORD(i);
        if (FAILED(order->Unlock())) return false;
        for (UINT i=0;i<h.models;++i)
            if (!strncmp(models[i].tag,"@feature:",9) && features.size()<1023)
                features.push_back(i);
            else if (!strncmp(models[i].tag,"@wonder:",8) && models[i].moving && wonders.size()<31)
            {
                wonders.push_back(i);
                features.push_back(i); // Some feature and natural wonder tags are shared.
            }
        offset=UINT(buckets.size());
        crops=offset+h.models;
        buckets.resize(crops+2);
        active=true;
        return true;
    }

    UINT change(UINT key,int x,int y,const char* tag,const char* type,const char* bonus,
                const char* era,const char* style,UINT flags,UINT banks,int yields) {
        auto old=sites.find(key);
        if (old!=sites.end()) {
            if (old->second.farm.buildings) fieldsGPU.dirty=true;
            sites.erase(old);
        }
        if (!tag || !type || !bonus || !era || !style) return 0;
        Site site;
        site.flags=flags&511;
        site.bank=flags>>10;
        bool combined=false;
        const bool vertical=!strcmp(type,"IMPROVEMENT_VERTICAL_FARM");
        if (!(flags&256) && (vertical || !strcmp(type,"IMPROVEMENT_FARM"))) {
            static const char* kinds[]={"BONUS_CORN","BONUS_RICE","BONUS_WHEAT","BONUS_POTATOES"};
            UINT kind=0;
            for (UINT i=0;i<4;++i) if (!strcmp(bonus,kinds[i])) kind=i+1;
            if (farms.select(site.farm,era,style,vertical,kind,flags,x,y,(std::max)(0,yields),banks)
                && (site.farm.houses || site.farm.count))
                combined=site.farm.overlay || (kind==1 && site.farm.count);
            else site.farm={};
        }
        // An era or art style outside the farm directory can still supply
        // the improvement's own NIF, including the idle/worked KFM pair.
        if (!site.farm.buildings) {
            auto& layout=site.layout;
            PlotCatalog::Context c{type,bonus,era,style,flags,banks,yields};
            catalog.select(layout,c,farms.header->firstModel);
            if (!layout.primary && (!layout.improvement || layout.pieces.empty())) {
                for (UINT i=0;i<farms.header->firstModel-1;++i) if (!strcmp(models[i].tag,tag)) {
                    if ((flags&1) && i+1<models.size() && !strcmp(models[i+1].tag,"@worked")) ++i;
                    layout.primary=i+1;
                    break;
                }
                if (!layout.primary) return 0;
                // Standalone static art can hang below its authored origin.
                // IMP stores such meshes centred on their lowest point.
                const Entry& model=models[layout.primary-1];
                if (!model.moving && !site.bank && !(flags&256)) {
                    static constexpr Origin origins[]={
#include "ImprovementOrigins.h"
                        {nullptr,0,0,0,0}
                    };
                    for (const auto& o:origins) {
                        if (o.count!=model.count || strcmp(o.tag,model.tag)) continue;
                        layout.x=o.x;
                        layout.y=o.y;
                        site.originZ=o.z;
                        break;
                    }
                }
            }
            // A plantation can consume a bPlace=0 bonus without producing
            // any leaves. Do not add the standalone wild resource NIF.
            combined=layout.bonus && (!layout.pieces.empty() || c.improvement=="IMPROVEMENT_PLANTATION");
        }
        const auto& layout=site.layout;
        const auto& farm=site.farm;
        if (farm.buildings) fieldsGPU.dirty=true;
        if (site.bank) site.layout.rotation=((4-(site.bank&3))&3)*90;
        // Match the local offset used by the shader for either river bank.
        site.trees.add(treeCuts,layout.primary,layout.x,layout.y,float(layout.rotation),
                       1.f,site.bank && site.bank!=9 ? .5f : 0.f);
        auto add=[&](const FarmLayouts::Piece& p) {
            site.trees.add(treeCuts,p.model,p.x/16384.f,p.y/16384.f,p.turn*45.f);
        };
        for (const auto& p:layout.pieces) add(p);
        for (UINT i=0;i<farm.houses;++i) add(farm.buildings[i]);
        for (UINT i=0;i<farm.count;++i)
            if (!(farm.banks & (farm.fields[i].area>>4))) add(farm.fields[i]);
        site.trees.add(treeCuts,farm.overlay);
        sites.emplace(key,std::move(site));
        return 1+2*combined;
    }

    UINT feature(const char* tag,int variety) const {
        if (!active || unsigned(variety)>=16) return 0;
        // The DLL publishes 16 XML varieties. Avoid the x86 variadic CRT here.
        char prefix[]="@feature:00:";
        size_t length=sizeof("@feature:")-1;
        if (variety>=10) prefix[length++]='1';
        prefix[length++]=char('0'+variety%10);
        prefix[length++]=':';
        for (UINT i=0;i<features.size();++i) {
            const char* entry=models[features[i]].tag;
            if ((!strncmp(entry,prefix,length) && !strcmp(entry+length,tag))
                || (!variety && !strncmp(entry,"@wonder:",8) && !strcmp(entry+8,tag))) return i+1;
        }
        return 0;
    }

    UINT wonder(const char* tag) const {
        if (active) for (UINT i=0;i<wonders.size();++i)
            if (!strcmp(models[wonders[i]].tag+8,tag)) return i+1;
        return 0;
    }
    void selectWonder(Builder& build,UINT id,float x,float y,float sea) const {
        if (id && id<=wonders.size())
            build.add(offset+wonders[id-1],{x,y,0,0,sea});
    }

    UINT clearance(UINT key,UINT corner) const {
        auto it=sites.find(key);
        if (it==sites.end()) return 0;
        const auto& a=it->second;
        const int cut=a.farm.treeCut ? a.farm.treeCut-1 : a.layout.cut;
        return a.trees.merge(corner,cut<0 ? 0 : (std::min)(cut/2+1,63));
    }

    // Same 8 samples per tile and NW-SE diagonal as ground() in MapHeight.
    // Test four inset corners (PLOT_LAYOUT_NODE_WATERINESS = .2).
    static bool dry(const MapModels& map,const BYTE* heights,int x,int y,const FarmLayouts::Plot& p) {
        if (!heights) return true;
        const int stride=(map.w+1)*16+1;
        for (int i=0;i<4;++i) {
            const float u=(i&1 ? .8f : -.8f)*p.u,v=(i&2 ? .8f : -.8f)*p.v;
            float a=x+.5f+p.x+(p.diagonal ? (u-v)*.70710678f : u);
            float b=y+.5f+p.y+(p.diagonal ? (u+v)*.70710678f : v);
            if (map.wrap&1) a-=floorf(a/map.w)*map.w;
            if (map.wrap&2) b-=floorf(b/map.h)*map.h;
            if (!(a>=0 && a<map.w && b>=0 && b<map.h)) return false;
            a=(a+.5f)*8;
            b=(map.h-b+.5f)*8;
            const BYTE* h=heights+2*(int(a)+int(b)*stride);
            a-=int(a); b-=int(b);
            const float z=h[0]*(1-(std::max)(a,b))+h[2*stride+2]*(std::min)(a,b)+
                (a>b ? h[2]*(a-b) : h[2*stride]*(b-a));
            if (z<map.objects.sea) return false;
        }
        return true;
    }

    void fields(const MapModels& map,Builder& build,UINT key,float x,float y,
                const FarmLayouts::Selection& farm) const {
        const int tx=key%map.w,ty=key/map.w;
        struct Neighbor { int dx,dy; UINT key; const FarmLayouts::Selection* farm; };
        Neighbor adjacent[8];
        UINT count=0;
        for (int dy=-1;dy<=1;++dy) for (int dx=-1;dx<=1;++dx) {
            if (!dx && !dy) continue;
            int a=tx+dx,b=ty+dy;
            if (map.wrap&1) a=(a+map.w)%map.w;
            if (map.wrap&2) b=(b+map.h)%map.h;
            if (a<0 || b<0 || a>=map.w || b>=map.h) continue;
            const UINT k=b*map.w+a;
            auto it=sites.find(k);
            if (it!=sites.end() && it->second.farm.buildings)
                adjacent[count++]={dx,dy,k,&it->second.farm};
        }

        // Resolve conflicts symmetrically, even across pages and wrapped seams.
        // Prefer the leaf closer to its own center, then the absolute plot key.
        UINT masks[11]={}; // Up to 255 leaves, 24 per instance.
        AcquireSRWLockShared(&LandscapeCache::lock);
        const auto& source=LandscapeCache::surfaces[LandscapeCache::Heights];
        const BYTE* heights=LandscapeCache::width==map.w && LandscapeCache::height==map.h &&
            UINT64((map.w+1)*16+1)*((map.h+1)*16+1)==source.bytes ? source.data : nullptr;
        auto fits=[&](const FarmLayouts::Plot& p) {
            if (!dry(map,heights,tx,ty,p)) return false;
            const float r=p.x*p.x+p.y*p.y;
            for (UINT n=0;n<count;++n) {
                const auto& other=adjacent[n];
                const auto& b=*other.farm;
                // Cultivated rice, wheat and potatoes use a single plot-sized
                // overlay instead of a list of individual soil leaves.
                if (b.overlay && p.overlaps({0,0,.5f,.5f,false},other.dx,other.dy)) return false;
                for (UINT j=0;j<b.houses;++j) {
                    const auto& house=b.buildings[j];
                    const float half=(j ? 1.f : 4.f)/24;
                    if (p.overlaps({house.x/16384.f,house.y/16384.f,half,half,(house.turn&1)!=0},
                                   other.dx,other.dy)) return false;
                }
                for (UINT j=0;j<b.count;++j) {
                    const auto& q=b.fields[j];
                    if (b.banks & (q.area>>4)) continue;
                    const float d=(float(q.x)*q.x+float(q.y)*q.y)/(16384.f*16384.f);
                    if (r<d || (r==d && key<other.key)) continue;
                    const auto shape=farms.footprint(b,j);
                    if (p.overlaps(shape,other.dx,other.dy) &&
                        dry(map,heights,tx+other.dx,ty+other.dy,shape)) return false;
                }
            }
            return true;
        };
        for (UINT i=0;i<farm.count;++i)
            if (!(farm.banks & (farm.fields[i].area>>4)) && fits(farms.footprint(farm,i)))
                masks[i/maxSlots]|=1u<<(i%maxSlots);
        ReleaseSRWLockShared(&LandscapeCache::lock);
        for (UINT i=0;i<farm.count;i+=maxSlots) {
            if (!masks[i/maxSlots]) continue;
            const Instance field={x,y,float(farm.fields-farms.pieces+i),
                                  float((std::min)(maxSlots,farm.count-i)),float(masks[i/maxSlots])};
            build.add(crops,field);
            if (farm.corn) build.add(crops+1,field);
        }
    }

    void select(const MapModels& map,Builder& build,UINT key,float x,float y,float sea) const {
        auto it=sites.find(key);
        if (it==sites.end()) return;
        const Site& a=it->second;
        const auto& farm=a.farm;
        const auto& layout=a.layout;
        if (UINT id=layout.primary) {
            UINT flags=a.flags;
            if (a.bank) {
                const UINT role=a.bank==9 ? 3 : a.bank>4 ? 2 : 1;
                flags+=role*512;
            }
            // Match the particle and wonder streams. 0 = ground, 1 = field,
            // values above 1 are the actual elevation of the water plane.
            if (a.originZ<0) build.add(offset+id-1,{x,y,layout.x,layout.y,a.originZ});
            else build.add(offset+id-1,{x+layout.x,y+layout.y,float(layout.rotation),float(flags),sea});
        }
        auto part=[&](const FarmLayouts::Piece& p) {
            build.add(offset+p.model-1,{x,y,float(p.x),float(p.y),-2.f-(a.flags*8+p.turn)});
        };
        for (auto& p:layout.pieces) part(p);
        for (UINT i=0;i<farm.houses;++i) part(farm.buildings[i]);
        if (farm.overlay) part({0,0,farm.overlay,0,0});
        if (!farm.count) return;
        if (fieldsGPU.disabled) { fields(map,build,key,x,y,farm); return; }
        for (UINT i=0;i<farm.count;i+=maxSlots) {
            Instance chunk={x,y,float(farm.fields-farms.pieces+i),
                            float((std::min)(maxSlots,farm.count-i)),-1.f-i};
            build.add(crops,chunk);
            if (farm.corn) build.add(crops+1,chunk);
        }
    }
    void prepare(const std::vector<Bucket>& buckets) {
        visible.clear();
        for (UINT i=0;i<draws.size();++i)
            if (!buckets[offset+draws[i].model-1].empty()) visible.push_back(i);
    }
    bool draw(IDirect3DDevice9* d,const ObjectArt& art,const std::vector<Bucket>& buckets) {
        if (visible.empty() && buckets[crops].empty()) return true;
        const DWORD clock=GetTickCount();
        const float time[]={1.f/rows,(clock%64000)*.001f,1.f/height,(clock%4096000)/4096000.f};
        if (FAILED(d->SetTexture(1,atlas)) || FAILED(d->SetTexture(D3DVERTEXTEXTURESAMPLER1,poses))
            || FAILED(d->SetVertexShaderConstantF(10,time,1)) || FAILED(d->SetVertexShaderConstantF(11,pivots,32))
            || FAILED(d->SetPixelShaderConstantF(2,atlasScale,1)) || FAILED(d->SetPixelShader(pixel))) return false;
        for (DWORD s:{D3DVERTEXTEXTURESAMPLER1,D3DVERTEXTEXTURESAMPLER2}) {
            d->SetSamplerState(s,D3DSAMP_MINFILTER,D3DTEXF_POINT);
            d->SetSamplerState(s,D3DSAMP_MAGFILTER,D3DTEXF_POINT);
            d->SetSamplerState(s,D3DSAMP_MIPFILTER,D3DTEXF_NONE);
        }
        d->SetRenderState(D3DRS_DEPTHBIAS,0);
        if (!buckets[crops].empty()) {
            if (FAILED(d->SetTexture(D3DVERTEXTEXTURESAMPLER2,leaves)) || FAILED(d->SetVertexShader(vertex[3]))
                || FAILED(d->SetIndices(order)) || FAILED(d->SetVertexDeclaration(cropDecl))
                || FAILED(d->SetStreamSource(0,slots,0,4))) return false;
            if (fieldsGPU.output && (!MapPass::bind(d,D3DVERTEXTEXTURESAMPLER1,fieldsGPU.plots,3) ||
                                     !MapPass::bind(d,D3DVERTEXTEXTURESAMPLER3,fieldsGPU.output))) return false;
            static const UINT states[]={0x038a1200,0x03461200,0x010512ed};
            for (UINT pass=0;pass<3;++pass) {
                const Bucket& b=buckets[crops+(pass!=0)];
                if (b.empty()) continue;
                const UINT count=width[pass]*maxSlots;
                const float desc[]={float(width[pass]),float(pass),
                                    fieldsGPU.output ? 1.f/fieldsGPU.columns : 0,
                                    fieldsGPU.output ? 1.f/fieldsGPU.rows : 0};
                if (!ObjectArt::setMaterial(d,states[pass])
                    || FAILED(d->SetVertexShaderConstantF(9,desc,1))
                    || !b.draw(d,0,count,0,count/3)) return false;
            }
            if (fieldsGPU.output && FAILED(d->SetTexture(D3DVERTEXTEXTURESAMPLER1,poses))) return false;
        }
        if (FAILED(d->SetIndices(ib))) return false;
        UINT stream=~0u,shader=~0u,state=~0u;
        for (UINT i:visible) {
            const Draw& p=draws[i];
            const Entry& model=models[p.model-1];
            const UINT vs=(p.state&0x04000000) ? 2 : (p.state&0x08000000) ? 4 : model.moving;
            if (stream!=model.moving) {
                stream=model.moving;
                if (FAILED(d->SetVertexDeclaration(art.decl[1+stream]))
                    || FAILED(d->SetStreamSource(0,vb[stream],0,stream ? 40 : 24))) return false;
            }
            if (shader!=vs && FAILED(d->SetVertexShader(vertex[shader=vs]))) return false;
            if (state!=p.state && !ObjectArt::setMaterial(d,state=p.state)) return false;
            if (!buckets[offset+p.model-1].draw(d,model.first,model.count,p.start,p.faces)) return false;
        }
        return true;
    }
};
