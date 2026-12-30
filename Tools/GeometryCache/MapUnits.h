#pragma once
#include <set>
#include "unitVS.h"
#include "unitPS.h"
#include "UnitKfm.h"
#include "../../Sources/UnitMotion.h"

namespace UnitBuffers {
    static constexpr UINT poseWidth=64*3, posePitch=poseWidth*8;
    static bool uploadPalette(IDirect3DDevice9* d,UINT rows,const BYTE* data,IDirect3DTexture9*& poses) {
        constexpr auto format=D3DFMT_A16B16G16R16F;
        IDirect3DTexture9* staging=nullptr;
        if (FAILED(d->CreateTexture(poseWidth,rows,1,0,format,D3DPOOL_DEFAULT,&poses,nullptr))
            || FAILED(d->CreateTexture(poseWidth,rows,1,0,format,D3DPOOL_SYSTEMMEM,&staging,nullptr))) return false;
        D3DLOCKED_RECT lock;
        bool ok=SUCCEEDED(staging->LockRect(0,&lock,nullptr,0));
        if (ok) {
            for (UINT y=0;y<rows;++y)
                memcpy(static_cast<BYTE*>(lock.pBits)+lock.Pitch*y,data+posePitch*y,posePitch);
            ok=SUCCEEDED(staging->UnlockRect(0)) && SUCCEEDED(d->UpdateTexture(staging,poses));
        }
        staging->Release();
        return ok;
    }
    static bool uploadBuffers(IDirect3DDevice9* d,UINT vb,UINT ib,const BYTE* data,UINT side,
                              IDirect3DVertexBuffer9*& shape,IDirect3DIndexBuffer9*& indices,IDirect3DTexture9*& atlas) {
        if (FAILED(d->CreateVertexBuffer(vb,D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&shape,nullptr))
            || FAILED(d->CreateIndexBuffer(ib,D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,D3DPOOL_DEFAULT,&indices,nullptr))) return false;
        void* ptr;
        if (FAILED(shape->Lock(0,0,&ptr,0))) return false;
        memcpy(ptr,data,vb); data+=vb;
        if (FAILED(shape->Unlock()) || FAILED(indices->Lock(0,0,&ptr,0))) return false;
        memcpy(ptr,data,ib); data+=ib;
        if (FAILED(indices->Unlock())) return false;
        // One temporary system-memory copy, released as soon as the atlas is in VRAM.
        IDirect3DTexture9* staging=nullptr;
        if (FAILED(d->CreateTexture(side,side,3,0,D3DFMT_DXT5,D3DPOOL_DEFAULT,&atlas,nullptr))
            || FAILED(d->CreateTexture(side,side,3,0,D3DFMT_DXT5,D3DPOOL_SYSTEMMEM,&staging,nullptr))) return false;
        bool ok=true;
        for (UINT level=0;level<3 && ok;++level) {
            D3DLOCKED_RECT lock;
            if (FAILED(staging->LockRect(level,&lock,nullptr,0))) { ok=false; break; }
            const UINT row=(4*side)>>level;
            for (UINT y=0;y<((side/4)>>level);++y,data+=row)
                memcpy(static_cast<BYTE*>(lock.pBits)+lock.Pitch*y,data,row);
            ok=SUCCEEDED(staging->UnlockRect(level));
        }
        ok=ok && SUCCEEDED(d->UpdateTexture(staging,atlas));
        staging->Release();
        return ok;
    }
}
struct UnitMarks {
    struct Point { float x,y,u,v; };
    struct Vertex { float x,y,slot,alpha,dx,dy,u,v; };
    struct Image {
        UINT w=0,h=0;
        std::vector<BYTE> pixels;
        std::vector<Vertex> batch;
        IDirect3DTexture9* tex=nullptr;
    };
    struct Mark { Image* image=nullptr; std::vector<Point> points; };
    std::map<std::string,Mark> marks;
    std::map<std::string,Image> images;
    template<class Source> bool load(Source& file) {
        UINT n;
        if (!file.read(&n,4) || n>4096) return false;
        for (UINT i=0;i<n;++i) {
            struct { char name[256]; UINT w,h; } meta;
            if (!file.read(&meta,sizeof(meta)) || meta.name[255] || !meta.w || !meta.h ||
                meta.w>2048 || meta.h>2048) return false;
            auto& img=images[meta.name];
            img.w=meta.w; img.h=meta.h;
            img.pixels.resize(4*img.w*img.h);
            if (!file.read(img.pixels.data(),UINT(img.pixels.size()))) return false;
        }
        if (!file.read(&n,4) || n>4096) return false;
        for (UINT i=0;i<n;++i) {
            struct { char key[256],tex[256]; UINT count; } meta;
            if (!file.read(&meta,sizeof(meta)) || meta.tex[255] || meta.key[255] ||
                meta.count>4096 || meta.count%3 || !images.count(meta.tex)) return false;
            auto& m=marks[meta.key];
            m.image=&images[meta.tex];
            m.points.resize(meta.count);
            if (meta.count && !file.read(m.points.data(),meta.count*sizeof(Point))) return false;
        }
        return true;
    }
    Mark* find(const std::string& key) {
        auto it=marks.find(key);
        return it!=marks.end() ? &it->second : nullptr;
    }
};
// The local catalogue is indexed once. Only referenced models enter the
// default pool. No copy of a mesh or a clip is retained in the x86 heap.
struct FormationMesh {
    // Little-endian offsets. Explicit words avoid tail padding on x86.
    struct Entry { char nif[256], kfm[256]; UINT low,high,bytes; };
    struct Header { UINT vertices,indices,rows,grid; float span; };
    struct Instance {
        float x,y,slot,pose,dx,dy,c,s,r,g,b,phase;
        float row=-1,frame=0,groundX=0,groundY=0;
        float bank=0,light=1,baseZ=0,extra=0;
        float start=0,rate=0,track=0,segments=0;
    };
    struct Clip { UINT code; float seconds; };
    struct Point { const void* key; float x,y,slot; };
    struct Flight { float idle,height,radius; DWORD period; };
    static inline Flight flight={};
    static inline UnitMotion::Defaults defaults={};
    struct Figure;
    struct Group {
        std::vector<Instance> data;
        std::vector<Figure*> members;
        IDirect3DVertexBuffer9* vb=nullptr;
        UINT capacity=0,first=~0u,end=0;
        void change(UINT i) {
            first=(std::min)(first,i);
            end=(std::max)(end,i+1);
        }
        void lost() {
            MapModels::release(vb);
            capacity=0;
        }
        bool upload(IDirect3DDevice9* d) {
            const UINT n=UINT(data.size());
            if (capacity<n) {
                lost();
                UINT count=(n+7)&~7u;
                if (FAILED(d->CreateVertexBuffer(count*sizeof(Instance),D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&vb,nullptr)))
                    return false;
                capacity=count;
                first=0; end=n;
            }
            end=(std::min)(end,n);
            if (first>=end) return true;
            void* ptr=nullptr;
            UINT bytes=(end-first)*sizeof(Instance);
            if (FAILED(vb->Lock(first*sizeof(Instance),bytes,&ptr,0))) return false;
            memcpy(ptr,&data[first],bytes);
            if (FAILED(vb->Unlock())) return false;
            first=~0u; end=0;
            return true;
        }
    };
    struct Model {
        UINT64 offset=0;
        UINT bytes=0,refs=0;
        Group group;
        Header h={};
        UINT rows=0;
        float keel=0;
        struct Anchor { float x,y; };
        std::vector<Anchor> anchors;
        float rates[2]={};
        std::vector<Clip> clips;
        UnitKfm* kfm=nullptr;
        static constexpr int fortified=-2;
        std::map<UINT,std::vector<int>> actions;
        void indexActions(bool air) {
            if (!actions.empty()) return;
            // Map logical KFM slots to physical clip pages once. In particular
            // a missing 2033 must not make both death variants play 1033.
            std::map<UINT,int> slots;
            for (size_t i=0;i<clips.size();++i) slots[clips[i].code]=int(i);
            const auto* ids=kfm ? &kfm->read() : nullptr;
            if (!air) {
                // UnitArt stores 1021 in the second resident loop, or 1031
                // on ranged-only rigs. Earlier packs have no event directory.
                if (!ids || ids->empty() || std::find(ids->begin(),ids->end(),1021)!=ids->end())
                    slots[1021]=fortified;
                else if (std::find(ids->begin(),ids->end(),1031)!=ids->end())
                    slots.emplace(1031,fortified);
            }
            for (const auto& slot:slots) actions[slot.first%1000];
            if (ids) for (UINT code:*ids)
                if (actions.count(code%1000)) slots.emplace(code,-1);
            for (const auto& slot:slots) actions[slot.first%1000].push_back(slot.second);
        }
        // An absent category follows XML DefaultTo. An absent variant of
        // a present category occupies its own slot and resolves to idle.
        int action(UINT base,UINT seed=0) const {
            UINT previous=0;
            for (UINT depth=0;base && base<1000 && depth<1000;++depth) {
                const auto it=actions.find(base);
                if (it!=actions.end()) return it->second[seed%it->second.size()];
                const UINT next=defaults.next[base];
                if (next==base || next==previous) break;
                previous=base;
                base=next;
            }
            return -1;
        }
        IDirect3DVertexBuffer9* vb=nullptr;
        IDirect3DIndexBuffer9* ib=nullptr;
        IDirect3DTexture9 *atlas=nullptr,*poses=nullptr;
        void reset() {
            group.lost();
            MapModels::release(vb); MapModels::release(ib);
            MapModels::release(atlas); MapModels::release(poses);
        }
    };
    UnitMarks marks;
    struct Figure {
        Model* model;
        UINT slot=~0u;
        Instance data;
        UnitMotion::Style style={};
        UINT role=0;
        UnitMarks::Mark* shadow=nullptr;
        UnitMarks::Mark* trail=nullptr;
        float drawn=0,travelled=0;
        UINT64 trailId=0;
        Instance current={};
        DWORD idleEnd=0;
        int pc=0;
        float value=0;
        bool branch=false;
        UINT seed=0,variant=0;
    };
    struct Stack {
        const void* owner=nullptr;
        bool shown=false;
        std::vector<Figure> figures;
        std::vector<Point> path;
        DWORD start=0,duration=0;
        int route=-1;
        UINT rest=0,enter=0;
        std::vector<UnitMotion::Round> rounds;
        UINT side=0,regular=0;
        float slice=0,meleeAt=0,hitDelay=0;
        bool ranged=false;
        UnitMotion::Sequence sequence={};
        UnitMotion::Flyby flyby={};
    };
    static constexpr UINT maximum=4096,budget=64*1024*1024;
    std::map<std::pair<std::string,std::string>,Model> catalog;
    std::map<std::string,UnitKfm> kfms;
    std::map<const void*,Stack> active;
    std::set<Model*> groups;
    IDirect3DVertexDeclaration9* decl=nullptr;
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    UINT width=0,height=0,wrap=0;
    static constexpr UINT routeWidth=128,routeCount=128;
    IDirect3DTexture9* routes=nullptr;
    bool occupied[routeCount]={};
    float step=0;
    HANDLE file=INVALID_HANDLE_VALUE;
    UINT used=0,resident=0;
    struct ScaleKey { float distance,value; };
    std::vector<ScaleKey> curve;
    bool failed=false,extended=false;

    ~FormationMesh() {
        reset();
        if (file!=INVALID_HANDLE_VALUE) CloseHandle(file);
    }
    void reset() {
        MapModels::release(routes);
        MapModels::release(decl); MapModels::release(vs);
        MapModels::release(ps);
        for (auto& pair:catalog) pair.second.reset();
        resident=0;
    }
    bool read(void* dst,DWORD bytes) {
        DWORD done=0;
        return ReadFile(file,dst,bytes,&done,nullptr) && done==bytes;
    }
    bool open() {
        if (file!=INVALID_HANDLE_VALUE) return !catalog.empty();
        wchar_t path[MAX_PATH];
        const DWORD n=GetModuleFileNameW(nullptr,path,MAX_PATH);
        if (!n || n>=MAX_PATH) return false;
        wchar_t* name=wcsrchr(path,L'\\');
        if (!name || name-path+14>=MAX_PATH) return false;
        wcscpy_s(name+1,MAX_PATH-(name+1-path),L"d3d9.units");
        file=CreateFileW(path,GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
        if (file==INVALID_HANDLE_VALUE) return false;
        struct { char magic[4]; UINT count; } head;
        LARGE_INTEGER size;
        if (!GetFileSizeEx(file,&size) || !read(&head,sizeof(head)) || (memcmp(head.magic,"UNT1",4) && memcmp(head.magic,"UNT2",4))
            || !head.count || head.count>32768) return false;
        extended=!memcmp(head.magic,"UNT2",4);
        const UINT stride=extended ? sizeof(Entry) : sizeof(Entry)-sizeof(UINT);
        std::vector<BYTE> entries(head.count*stride);
        if (!read(entries.data(),UINT(entries.size()))) return false;
        if (extended) {
            UINT keys;
            if (!read(&keys,sizeof(keys)) || keys>128) return false;
            curve.resize(keys);
            if (keys && !read(curve.data(),keys*sizeof(ScaleKey))) return false;
            if (!marks.load(*this)) return false;
            for (UINT i=0;i<keys;++i)
                if (!(curve[i].value>0) || (i && !(curve[i].distance>curve[i-1].distance))) return false;
        }
        for (UINT i=0;i<head.count;++i) {
            Entry e={};
            memcpy(&e,entries.data()+i*stride,stride);
            if (!extended) { e.bytes=e.high; e.high=0; }
            const UINT64 offset=(UINT64(e.high)<<32)|e.low;
            if (e.nif[255] || e.kfm[255] || e.bytes<sizeof(Header) || e.bytes>8*1024*1024
                || offset>UINT64(size.QuadPart) || e.bytes>UINT64(size.QuadPart)-offset) {
                catalog.clear();
                return false;
            }
            Model& m=catalog[{e.nif,e.kfm}];
            m.offset=offset; m.bytes=e.bytes;
            const std::string key=FormationMesh::path(e.kfm);
            if (extended && key.size()>4 && key.compare(key.size()-4,4,".kfm")==0 &&
                key.front()!='/' && key.find(':')==std::string::npos && key.find("..")==std::string::npos)
                m.kfm=&kfms[key];
        }
        UnitKfm::locate(kfms);
        return true;
    }
    bool upload(IDirect3DDevice9* d,Model& m) {
        if (m.vb) return true;
        if (resident+m.bytes>budget) {
            for (auto& pair:catalog) {
                Model& old=pair.second;
                if (!old.refs && old.vb) {
                    old.reset();
                    resident-=old.bytes;
                    if (resident+m.bytes<=budget) break;
                }
            }
        }
        if (resident+m.bytes>budget) return false;
        LARGE_INTEGER offset;
        offset.QuadPart=m.offset;
        if (!SetFilePointerEx(file,offset,nullptr,FILE_BEGIN) || !read(&m.h,sizeof(m.h))) return false;
        const auto& h=m.h;
        if (!h.vertices || h.vertices>65535 || !h.indices || h.indices>65535 || h.indices%3
            || !h.rows || h.rows>1024 || (h.rows&1) || (h.grid!=1 && h.grid!=2 && h.grid!=4)
            || !(h.span>0 && h.span<=12)) return false;
        const UINT vb=h.vertices*40, ib=h.indices*2, pose=vb+ib+h.grid*h.grid*(128*128+64*64+32*32);
        if (sizeof(Header)+pose>m.bytes) return false;
        std::vector<BYTE> data(m.bytes-sizeof(Header));
        if (!read(data.data(),UINT(data.size()))) return false;
        size_t palette=pose;
        m.clips.clear();
        if (extended) {
            UINT count;
            if (data.size()-palette<sizeof(count)) return false;
            memcpy(&count,data.data()+palette,sizeof(count));
            palette+=sizeof(count);
            if (data.size()-palette<sizeof(float)) return false;
            memcpy(&m.keel,data.data()+palette,sizeof(float));
            if (!(m.keel>=-128 && m.keel<=0)) return false;
            palette+=sizeof(float);
            if (count>64 || data.size()-palette<count*sizeof(Clip)) return false;
            m.clips.resize(count);
            if (count) memcpy(m.clips.data(),data.data()+palette,count*sizeof(Clip));
            for (const auto& c:m.clips) if (!(c.seconds>0 && c.seconds<=120)) return false;
            palette+=count*sizeof(Clip);
            UINT attached;
            if (data.size()-palette<4) return false;
            memcpy(&attached,data.data()+palette,4);
            palette+=4;
            if (attached>1) return false;
            m.anchors.resize(attached*(count+2)*64);
            const size_t bytes=m.anchors.size()*sizeof(Model::Anchor);
            if (data.size()-palette<bytes) return false;
            if (attached) memcpy(m.anchors.data(),data.data()+palette,bytes);
            palette+=bytes;
        }
        m.rates[0]=data[36]; m.rates[1]=data[37];
        m.rows=h.rows+UINT(m.clips.size())*(h.rows/2);
        if (m.rows>2048 || palette+m.rows*UnitBuffers::posePitch!=data.size()) return false;
        const WORD* index=reinterpret_cast<const WORD*>(data.data()+vb);
        for (UINT i=0;i<h.indices;++i) if (index[i]>=h.vertices) return false;
        if (!UnitBuffers::uploadBuffers(d,vb,ib,data.data(),128*h.grid,m.vb,m.ib,m.atlas)
            || !UnitBuffers::uploadPalette(d,m.rows,data.data()+palette,m.poses)) {
            m.reset();
            return false;
        }
        resident+=m.bytes;
        return true;
    }
    // Each resident model owns a single immutable pose atlas. The budget
    // already charges the entire payload, so clip addresses never move
    // when another soldier starts an action on this skeleton.
    bool create(IDirect3DDevice9* d) {
        D3DCAPS9 caps={};
        if (FAILED(d->GetDeviceCaps(&caps)) || !MapHeights::supported(d,caps,D3DFMT_A16B16G16R16F) || !open()) return false;
        const D3DVERTEXELEMENT9 elements[]={
            {0,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_POSITION,0},
            {0,16,D3DDECLTYPE_FLOAT2,0,D3DDECLUSAGE_TEXCOORD,1},
            {0,24,D3DDECLTYPE_SHORT4,0,D3DDECLUSAGE_TEXCOORD,2},
            {0,32,D3DDECLTYPE_UBYTE4N,0,D3DDECLUSAGE_TEXCOORD,3},
            {0,36,D3DDECLTYPE_UBYTE4,0,D3DDECLUSAGE_TEXCOORD,4},
            {1,0,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,0},
            {1,16,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,5},
            {1,32,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,6},
            {1,48,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,7},
            {1,64,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,8},
            {1,80,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,9},D3DDECL_END()};
        return SUCCEEDED(d->CreateVertexDeclaration(elements,&decl))
            && SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(unitVS),&vs))
            && SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(unitPS),&ps));
    }
    static std::string path(const char* raw) {
        std::string s(raw);
        for (char& c:s) {
            if (c=='\\') c='/';
            if (c>='A' && c<='Z') c+='a'-'A';
        }
        return s;
    }
    void drop(Stack& s) {
        if (s.route>=0) occupied[s.route]=false;
        for (Figure& f:s.figures) {
            Model& model=*f.model;
            --model.refs;
            if (f.slot==~0u) continue;
            Group& g=model.group;
            if (f.slot!=g.data.size()-1) {
                g.members[f.slot]=g.members.back();
                g.members[f.slot]->slot=f.slot;
                g.data[f.slot]=g.data.back();
                g.change(f.slot);
            }
            g.members.pop_back();
            g.data.pop_back();
            if (g.data.empty()) groups.erase(&model);
        }
        used-=UINT(s.figures.size());
    }
    // All variants must be ready before the game gives up the native model.
    bool build(IDirect3DDevice9* d,Stack& s,const void* owner,UINT count,const char* const* nif,const char* const* kfm,
               const float* sizes,const float* params,const UnitMotion::Actor* actor) {
        if (failed || !count || count>32 || count+used>maximum) return false;
        if (!decl && !create(d)) { failed=true; return false; }
        s.owner=owner;
        if (actor) s.flyby=actor->flyby;
        s.regular=actor ? actor->regular : count;
        s.figures.reserve(count);
        const bool air=params[1]>=2, patrol=params[1]==3;
        if (patrol) s.rest=70;
        if (!air) {
            s.rest=UINT(params[6]);
            s.enter=UINT(params[7]);
            if (actor && actor->sequence.count) {
                s.sequence=actor->sequence;
                s.ranged=actor->ranged!=0;
                s.enter=s.rest=0;
            }
        }
        const UINT first=air ? UINT(params[6]) : 0, total=air ? UINT(params[7]) : count;
        const UINT cols=UINT(ceilf(sqrtf(float(total)))),rows=(total+cols-1)/cols;
        const float spacing=(air ? 1.f : .74f)/cols;
        const float c=patrol ? 1.f : cosf(params[0]),sn=patrol ? 0.f : sinf(params[0]);
        for (UINT i=0;i<count;++i) {
            const UINT role=actor ? actor->role[i] : 0;
            if (role && (!nif[i] || !*nif[i])) continue;
            Model* model=nullptr;
            if (i && !role && nif[i]==nif[i-1] && kfm[i]==kfm[i-1]) model=s.figures.back().model;
            else {
                auto it=catalog.find({(air ? "@air/" : "")+path(nif[i]),path(kfm[i] ? kfm[i] : "")});
                if (it==catalog.end() || !upload(d,it->second)) { if (role) continue; drop(s); return false; }
                model=&it->second;
                model->indexActions(air);
            }
            const UINT j=first+i, row=j/cols, width=(std::min)(cols,total-row*cols);
            const auto* spot=actor && actor->placed ? &actor->spots[i] : nullptr;
            const float u=spot ? spot->x : (float(j%cols)-.5f*(width-1))*spacing;
            const float v=spot ? spot->y : (float(row)-.5f*(rows-1))*spacing;
            const float limit=total==1 || patrol ? .81f : (air ? .95f : 1.35f)*spacing;
            const float size=spot ? sizes[i] : (std::min)(sizes[i],limit/model->h.span);
            // Patrol layout.x holds the initial angle. The shader supplies the tangent.
            const float dx=patrol ? 6.2831853f*j/total : (air ? u : c*u-sn*v);
            const float dy=patrol ? 0.f : (air ? v : sn*u+c*v);
            const float fc=spot ? cosf(params[0]+spot->turn) : c;
            const float fs=spot ? sinf(params[0]+spot->turn) : sn;
            s.figures.push_back({model,~0u,{0,0,0,params[1]==5 ? 0.f : params[1],dx,dy,fc*size,fs*size,
                                        params[2],params[3],params[4],params[5]+i*.317f},actor ? actor->style[i] : UnitMotion::Style{},role});
            auto& fig=s.figures.back();
            if (actor && actor->selectedSpacing>0) {
                const UINT slot=actor->selectedIndex-1;
                const float r=actor->selectedSpacing*(1+slot/4);
                const float angle=.785398163f+(slot%4)*1.570796327f;
                fig.data.dx+=r*cosf(angle);
                fig.data.dy+=r*sinf(angle);
            }
            if (fig.style.mechanical) fig.data.light=0;
            if (fig.style.shadow) fig.shadow=marks.find(path(fig.style.shadow));
            if (fig.style.trail) fig.trail=marks.find(path(fig.style.trail));
            fig.style.trail=nullptr;
            fig.style.shadow=nullptr;
            if (s.figures.back().style.belowWater) s.figures.back().data.baseZ=model->keel;
            fig.data.extra=2.f*fig.style.damage+float(fig.style.hover);
            if (patrol) s.figures.back().data.bank=s.figures.back().style.bank;
            ++model->refs;
            ++used;
        }
        return true;
    }

    // A fixed slot per soldier. A departure dirties only the soldier moved
    // into the gap. Camera motion and idle loops never touch this stream.
    void publish(Stack& stack) {
        for (Figure& f:stack.figures) {
            Group& g=f.model->group;
            f.slot=UINT(g.data.size());
            g.members.push_back(&f);
            g.data.push_back(f.data);
            g.change(f.slot);
            groups.insert(f.model);
        }
    }
    void erase(const void* key) {
        auto it=active.find(key);
        if (it!=active.end()) { drop(it->second); active.erase(it); }
    }
    bool place(IDirect3DDevice9* d,const void* key,const UnitMotion::Actor* a,int x,int y,int w,int h,float size) {
        if (!a) {
            if (!key) while (!active.empty()) erase(active.begin()->first);
            else erase(key);
            return true;
        }
        Stack next;
        if (!build(d,next,a->key,a->count,a->nif,a->kfm,a->scale,a->params,a)) return false;
        width=w; height=h; step=size; wrap=a->wrap;
        for (auto& f:next.figures) {
            f.data.x=x+.5f; f.data.y=y+.5f;
            f.data.slot=a->ground;
        }
        erase(a->key);
        Stack& s=active[a->key];
        s=std::move(next);
        publish(s);
        return true;
    }

    struct Waypoint { float x,y,z,angle; };
    bool sendPath(IDirect3DDevice9* d,const Stack& s) {
        if (!routes && FAILED(d->CreateTexture(routeWidth,routeCount,1,0,D3DFMT_A32B32G32R32F,
                                               D3DPOOL_DEFAULT,&routes,nullptr))) return false;
        IDirect3DSurface9* staging=nullptr;
        if (FAILED(d->CreateOffscreenPlainSurface(UINT(s.path.size()),1,D3DFMT_A32B32G32R32F,
                                                  D3DPOOL_SYSTEMMEM,&staging,nullptr))) return false;
        IDirect3DSurface9* dst=nullptr;
        D3DLOCKED_RECT l;
        bool ok=false;
        if (SUCCEEDED(staging->LockRect(&l,nullptr,0))) {
            Waypoint* row=static_cast<Waypoint*>(l.pBits);
            for (size_t i=0;i<s.path.size();++i) {
                const auto& a=s.path[i];
                const auto& b=s.path[i+1<s.path.size() ? i+1 : i];
                row[i]={a.x,a.y,a.slot, i+1<s.path.size() ? atan2f(b.x-a.x,a.y-b.y) : row[i-1].angle};
            }
            POINT point={0,s.route};
            if (SUCCEEDED(staging->UnlockRect()) && SUCCEEDED(routes->GetSurfaceLevel(0,&dst)))
                ok=SUCCEEDED(d->UpdateSurface(staging,nullptr,dst,&point));
        }
        MapModels::release(dst);
        staging->Release();
        return ok;
    }

    bool prepare(IDirect3DDevice9* d,const UnitMotion::Request& q,Stack& s) {
        if (!q.actor || !q.actor->key || !q.tiles || q.count<2 || q.count>routeWidth ||
            !q.milliseconds || q.milliseconds>60000 || q.width<=0 || q.height<=0 || !(q.step>0)) return false;
        UINT row=0;
        while (row<routeCount && occupied[row]) ++row;
        if (row==routeCount) return false;
        const auto& a=*q.actor;
        if (!build(d,s,a.key,a.count,a.nif,a.kfm,a.scale,a.params,&a)) return false;
        s.route=int(row);
        occupied[row]=true;
        width=q.width; height=q.height; step=q.step; wrap=a.wrap;
        for (UINT i=0;i<q.count;++i) {
            const auto& t=q.tiles[i];
            Point p{t.key,t.x+.5f,t.y+.5f,t.z};
            if (i) {
                const auto& prev=s.path.back();
                if (wrap&1) p.x+=width*roundf((prev.x-p.x)/width);
                if (wrap&2) p.y+=height*roundf((prev.y-p.y)/height);
            }
            s.path.push_back(p);
        }
        if (!sendPath(d,s)) { drop(s); return false; }
        s.start=GetTickCount(); s.duration=q.milliseconds;
        for (auto& f:s.figures) {
            Instance& inst=f.data;
            inst.start=float(s.start&65535)*.001f;
            inst.rate=1000.f/s.duration;
            inst.track=(s.route+.5f)/routeCount;
            inst.segments=float(q.count-1)*(f.style.smooth ? -1.f : 1.f);
            const int run=f.model->action(10);
            if (run>=0) {
                inst.row=float(f.model->h.rows+run*(f.model->h.rows/2));
                inst.frame=-fabsf(inst.segments);
            }
        }
        return true;
    }
    void install(Stack& next) {
        erase(next.owner);
        Stack& s=active[next.owner];
        s=std::move(next);
        publish(s);
    }
    bool move(IDirect3DDevice9* d,const void* key,const UnitMotion::Request* q) {
        if (!q) { erase(key); return true; }
        Stack next;
        if (!prepare(d,*q,next)) return false;
        install(next);
        return true;
    }

    void render(IDirect3DDevice9* d,const float* clip,const MapSurface& surface) {
        if (groups.empty() || failed || (!decl && !create(d))) return;
        const MapHeights& field=surface.field;
        const float grid[]={float(width),float(height),step,surface.borders.coast.sea};
        const float inv[]={field.tw ? 1.f/field.tw : 0,field.th ? 1.f/field.th : 0,
                           wrap&1?1.f:0.f,wrap&2?1.f:0.f};
        const DWORD now=GetTickCount();
        const float mode[]={surface.texture && field.valid(width,height) ? 1.f : 0.f,
                            float(now&65535)*.001f,0,0};
        if (!routes) for (const auto& item:active)
            if (item.second.route>=0 && !sendPath(d,item.second)) { failed=true; return; }
        const DWORD z=D3DVERTEXTEXTURESAMPLER0;
        if (FAILED(d->SetVertexDeclaration(decl)) || FAILED(d->SetVertexShader(vs)) || FAILED(d->SetPixelShader(ps)) ||
            FAILED(d->SetVertexShaderConstantF(0,clip,4)) || FAILED(d->SetVertexShaderConstantF(7,grid,1)) ||
            FAILED(d->SetVertexShaderConstantF(8,inv,1)) || FAILED(d->SetTexture(z,field.terrain)) || FAILED(d->SetTexture(z+2,routes)) ||
            FAILED(d->SetVertexShaderConstantF(12,mode,1)) ||
            FAILED(d->SetStreamSourceFreq(1,D3DSTREAMSOURCE_INSTANCEDATA|1))) return;
        for (DWORD s:{DWORD(0),DWORD(1),z,z+1,z+2}) {
            DWORD filter=s==1?D3DTEXF_LINEAR:D3DTEXF_POINT;
            d->SetSamplerState(s,D3DSAMP_MINFILTER,filter);
            d->SetSamplerState(s,D3DSAMP_MAGFILTER,filter);
            d->SetSamplerState(s,D3DSAMP_MIPFILTER,s==1?D3DTEXF_LINEAR:D3DTEXF_NONE);
            d->SetSamplerState(s,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP);
            d->SetSamplerState(s,D3DSAMP_ADDRESSV,D3DTADDRESS_CLAMP);
            d->SetSamplerState(s,D3DSAMP_SRGBTEXTURE,FALSE);
        }
        d->SetRenderState(D3DRS_ZENABLE,TRUE);
        d->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL);
        d->SetRenderState(D3DRS_DEPTHBIAS,0);
        d->SetRenderState(D3DRS_ALPHABLENDENABLE,FALSE);
        d->SetRenderState(D3DRS_ALPHATESTENABLE,FALSE);
        d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE);
        d->SetRenderState(D3DRS_ZWRITEENABLE,TRUE);
        const float distance=fabsf(clip[3*4+3]);
        float zoom=distance<=600 ? 1.f : distance<4000 ? 1.f+(distance-600)/6800.f :
                (std::min)(2.f,1.5f+(distance-4000)/12000.f);
        if (!curve.empty()) {
            zoom=curve.front().value;
            for (size_t i=1;i<curve.size() && distance>curve[i-1].distance;++i) {
                const auto& a=curve[i-1];
                const auto& b=curve[i];
                zoom=a.value+(b.value-a.value)*(std::min)(1.f,(distance-a.distance)/(b.distance-a.distance));
            }
        }
        const float air[]={flight.idle*zoom,flight.height,flight.radius,flight.period ? float(now%flight.period)/flight.period : 0.f};
        d->SetVertexShaderConstantF(11,air,1);
        for (Model* m:groups) {
            Group& g=m->group;
            if (!upload(d,*m) || !g.upload(d)) { failed=true; return; }
            const float anim[]={float(now%64000)*.001f*6.2831853f,1.f/m->rows,float(m->h.grid),zoom};
            if (FAILED(d->SetVertexShaderConstantF(10,anim,1)) ||
                FAILED(d->SetTexture(1,m->atlas)) || FAILED(d->SetTexture(z+1,m->poses)) ||
                FAILED(d->SetStreamSource(0,m->vb,0,40)) || FAILED(d->SetIndices(m->ib)) ||
                FAILED(d->SetStreamSource(1,g.vb,0,sizeof(Instance))) ||
                FAILED(d->SetStreamSourceFreq(0,D3DSTREAMSOURCE_INDEXEDDATA|UINT(g.data.size()))) ||
                FAILED(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,m->h.vertices,0,m->h.indices/3))) {
                failed=true; return;
            }
        }
    }
};
