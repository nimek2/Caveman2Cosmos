#pragma once
#include <set>
#include "unitVS.h"
#include "unitPortraitVS.h"
#include "unitPS.h"
#include "unitMarkVS.h"
#include "unitMarkPS.h"
#include "FastArt.h"
#include "UnitKfm.h"
#include "UnitRequests.h"
#include "UnitEffects.h"
#include "../../Sources/UnitMotion.h"

#include <cstdlib>
#include <string>

namespace UnitBuffers {
    // Optional CPU-side timing for a single motion request. Never perform
    // file I/O under the device lock or time unrelated draws on other threads.
    struct MotionLog {
        struct File {
            HANDLE handle=INVALID_HANDLE_VALUE;
            File() {
                WCHAR path[MAX_PATH];
                const DWORD n=GetEnvironmentVariableW(L"C2C_UNIT_MOTION_LOG",path,_countof(path));
                if (n && n<_countof(path))
                    handle=CreateFileW(path,FILE_APPEND_DATA,FILE_SHARE_READ,nullptr,OPEN_ALWAYS,FILE_ATTRIBUTE_NORMAL,nullptr);
            }
            ~File() { if (handle!=INVALID_HANDLE_VALUE) CloseHandle(handle); }
        };
        static HANDLE output() {
            static File file;
            return file.handle;
        }
        LARGE_INTEGER stamps[24];
        ULONGLONG cycles[24];
        LONGLONG gaitTicks=0;
        unsigned gaitReads=0;
        const char* names[24];
        unsigned count=0;
        void mark(const char* phase) {
            if (count==_countof(stamps)) return;
            names[count]=phase;
            if (!QueryThreadCycleTime(GetCurrentThread(),&cycles[count])) cycles[count]=0;
            QueryPerformanceCounter(&stamps[count++]);
        }
        void write(const UnitMotion::Request& request,bool accepted) const {
            LARGE_INTEGER frequency;
            QueryPerformanceFrequency(&frequency);
            std::string line;
            auto number=[&](LONGLONG value,char separator) {
                char digits[24];
                _i64toa_s(value,digits,sizeof(digits),10);
                line+=digits;
                line+=separator;
            };
            number(stamps[0].QuadPart,'\t');
            number(frequency.QuadPart,'\t');
            number(accepted,'\t');
            number(request.count,'\t');
            number(request.actor ? request.actor->count : 0,'\t');
            // Gait file reads are a subset of keys. All stage times are QPC ticks.
            line+="reads=";
            number(gaitReads,'\t');
            line+="gait=";
            number(gaitTicks,'\t');
            for (unsigned i=1;i<count;++i) {
                line+="cpu_";
                line+=names[i];
                line+='=';
                number(cycles[i] && cycles[i-1] ? cycles[i]-cycles[i-1] : 0,'\t');
                line+=names[i];
                line+='=';
                number(stamps[i].QuadPart-stamps[i-1].QuadPart,i+1<count ? '\t' : '\n');
            }
            DWORD written;
            WriteFile(output(),line.data(),DWORD(line.size()),&written,nullptr);
        }
    };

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
    struct Image {
        UINT w=0,h=0;
        std::vector<BYTE> pixels;
        IDirect3DTexture9* tex=nullptr;
    };
    struct Mark {
        Image* image=nullptr;
        std::vector<Point> points;
        IDirect3DVertexBuffer9* vb=nullptr;
        IDirect3DIndexBuffer9* ib=nullptr;
        bool bind(IDirect3DDevice9* d) {
            if (!vb) {
                const UINT bytes=UINT(points.size()*sizeof(Point));
                void* dst;
                if (!bytes || FAILED(d->CreateVertexBuffer(bytes,D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&vb,nullptr)))
                    return false;
                if (FAILED(vb->Lock(0,0,&dst,0))) { MapModels::release(vb); return false; }
                memcpy(dst,points.data(),bytes);
                vb->Unlock();
            }
            if (!ib) {
                void* dst;
                if (FAILED(d->CreateIndexBuffer(UINT(points.size()*2),D3DUSAGE_WRITEONLY,D3DFMT_INDEX16,
                                               D3DPOOL_DEFAULT,&ib,nullptr))) return false;
                if (FAILED(ib->Lock(0,0,&dst,0))) { MapModels::release(ib); return false; }
                for (WORD i=0;i<points.size();++i) static_cast<WORD*>(dst)[i]=i;
                ib->Unlock();
            }
            auto& img=*image;
            if (!img.tex) {
                D3DLOCKED_RECT rect;
                if (FAILED(d->CreateTexture(img.w,img.h,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&img.tex,nullptr))) return false;
                if (FAILED(img.tex->LockRect(0,&rect,nullptr,0))) { MapModels::release(img.tex); return false; }
                for (UINT i=0;i<img.h;++i)
                    memcpy(static_cast<BYTE*>(rect.pBits)+i*rect.Pitch,img.pixels.data()+i*img.w*4,img.w*4);
                img.tex->UnlockRect(0);
            }
            return SUCCEEDED(d->SetStreamSource(0,vb,0,sizeof(Point))) && SUCCEEDED(d->SetIndices(ib))
                && SUCCEEDED(d->SetTexture(1,img.tex));
        }
    };
    void reset() {
        for (auto& item:marks) {
            MapModels::release(item.second.vb);
            MapModels::release(item.second.ib);
        }
        for (auto& item:images) MapModels::release(item.second.tex);
    }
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
            if (!meta.count) {
                // A reusable strip, advanced and faded by the waypoint clock.
                for (int j=0;j<16;++j) for (int corner:{0,1,2,2,1,3})
                    m.points.push_back({0,0,float(corner&1),(j+(corner>>1))/16.f});
            }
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
    // Fall back to the catalogue light until BtS supplies its outdoor
    // directional light. One set of constants is shared by all formations.
    float sun[3][4]={{.545f,-.516f,.661f,0},{.8f,.8f,.8f,0},{.43137f,.43137f,.43137f,0}};
    void setSun(const D3DLIGHT9& l) {
        const auto& v=l.Direction;
        const float length=sqrtf(v.x*v.x+v.y*v.y+v.z*v.z);
        if (!(length>0)) return;
        sun[0][0]=-v.x/length; sun[0][1]=-v.y/length; sun[0][2]=-v.z/length;
        memcpy(sun[1],&l.Diffuse,sizeof(l.Diffuse));
        memcpy(sun[2],&l.Ambient,sizeof(l.Ambient));
    }
    struct Instance {
        float x,y,slot,pose,dx,dy,c,s,r,g,b,phase;
        // In battle the phase is clock-driven. The fixed frame slot holds
        // the fade row, and the other two scalars time the fall independently.
        float row=-1,frame=0,deathStart=0,fadeTicks=0;
        float bank=0,light=1,baseZ=0,extra=0;
        float start=0,rate=0,track=0,segments=0;
        float rounds=0,soldier=0,strike=-1,death=-1;
        float ticks=0,approach=0,ranged=0,hit=0;
        float fadeIn=0,fadeOut=0,heading=0,turn=0;
        float melee=0,exchange=0,react=-1,interval=0;
        float strikeTicks=0,deathTicks=0,flank=0,hold=0;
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
        // Members are the active prefix. Keep the tail mirrored in the VB
        // so restoring a culled formation can reuse an unchanged slot.
        void assign(UINT i,const Instance& value) {
            if (i==data.size()) data.push_back(value);
            else {
                if (!memcmp(&data[i],&value,sizeof(value))) return;
                data[i]=value;
            }
            change(i);
        }
        UINT add(Figure& f,const Instance& value) {
            UINT i=UINT(members.size());
            members.push_back(&f);
            assign(i,value);
            return i;
        }
        void change(UINT i) {
            first=(std::min)(first,i);
            end=(std::max)(end,i+1);
        }
        void lost() {
            MapModels::release(vb);
            capacity=0;
        }
        bool upload(IDirect3DDevice9* d) {
            const UINT n=UINT(members.size());
            // A dirty or invalidated tail has no matching copy on the device.
            if (end>n || capacity<n) data.resize(n);
            if (capacity<n) {
                lost();
                UINT count=(n+7)&~7u;
                if (FAILED(d->CreateVertexBuffer(count*sizeof(Instance),D3DUSAGE_WRITEONLY|D3DUSAGE_DYNAMIC,0,D3DPOOL_DEFAULT,&vb,nullptr)))
                    return false;
                capacity=count;
                first=0; end=n;
            }
            end=(std::min)(end,n);
            if (first>=end) return true;
            void* ptr=nullptr;
            UINT bytes=(end-first)*sizeof(Instance);
            // Replacing the entire live range need not wait for the previous draw.
            const DWORD flags=first==0 && end==n ? D3DLOCK_DISCARD : 0;
            if (flags) data.resize(n);
            if (FAILED(vb->Lock(first*sizeof(Instance),bytes,&ptr,flags))) return false;
            memcpy(ptr,&data[first],bytes);
            if (FAILED(vb->Unlock())) return false;
            first=~0u; end=0;
            return true;
        }
    };
    struct Model {
        UnitRequests::Keys keys,steps;
        bool requestedKeys=false;
        FastArt::Block block;
        std::wstring external;
        UnitRequests::Key externalKey;
        UINT64 offset=0;
        UINT bytes=0,refs=0;
        Group group;
        Header h={};
        UINT rows=0;
        float keel=0;
        UnitRequests::Sample sample={};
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
    Model* portrait=nullptr;
    UnitRequests::Pivot portraitPivot;
    D3DVIEWPORT9 portraitView={};
    float portraitMatrix[16]={},portraitScale=0,portraitColor[4]={0,0,0,1};
    IDirect3DVertexShader9* portraitVS=nullptr;
    IDirect3DVertexDeclaration9* portraitDecl=nullptr;
    UnitMarks marks;
    UnitRequests requests;
    UnitEffects fx;
    struct Figure {
        Model* model;
        UINT slot=~0u;
        Instance data;
        UnitMotion::Style style={};
        UINT role=0;
        UnitMarks::Mark* shadow=nullptr;
        UnitMarks::Mark* trail=nullptr;
        const char* tread=nullptr;
        DWORD idleEnd=0;
        const void* owner=nullptr;
        ULONGLONG due=0;
        int pc=0;
        float value=0;
        bool branch=false;
        UINT seed=0,variant=0;
        UINT markSlot[2]={~0u,~0u};
    };
    // Many models share a ground shadow or a wake. Only moving figures
    // need a wake. The mark shader uses the figure's own scale and timing.
    std::map<UnitMarks::Mark*,Group> stamps[2];
    static void detach(Group& g,UINT i,UINT channel) {
        if (i+1!=g.members.size()) {
            Figure* moved=g.members.back();
            if (channel<2) moved->markSlot[channel]=i;
            else moved->slot=i;
            g.members[i]=moved;
            g.assign(i,g.data[g.members.size()-1]);
        }
        g.members.pop_back();
    }
    struct Stack {
        const void* owner=nullptr;
        bool shown=false,working=false;
        std::vector<Figure> figures;
        std::vector<Point> path;
        DWORD start=0,duration=0;
        int route=-1;
        UINT rest=0,enter=0;
        std::vector<UnitMotion::Round> rounds;
        UINT side=0,regular=0;
        // At contact the visual origin is offset to the side. Keep
        // the course between the ordered tiles for the final heading.
        float firstHeading=0;
        bool ranged=false, resumeFortified=false;
        UnitMotion::Sequence sequence={};
        UnitMotion::Flyby flyby={};
    };
    // A resolved battle is removed just before the two real move orders.
    // Retain only the end pose for a matching immediate continuation.
    struct BattleExit {
        const void* unit=nullptr;
        const void* from=nullptr;
        const void* target=nullptr;
        const Model* model=nullptr;
        DWORD time=0;
        float x=0,y=0,heading=0;
    } exits[2];
    void rememberExit(const Stack& s) {
        if (s.rounds.empty() || !s.rounds.back().alive[s.side]) return;
        const DWORD now=GetTickCount();
        if (now-s.start+300<s.duration) return; // cancelled or hidden
        const auto& a=s.path[0];
        const auto& b=s.path[1];
        const float dx=b.x-a.x,dy=b.y-a.y;
        const float heading=atan2f(dx,-dy);
        for (const auto& f:s.figures) {
            const auto& v=f.data;
            if (v.soldier<0 || v.soldier>=s.rounds.back().alive[s.side]) continue;
            if (!v.hold && !v.exchange) continue;
            const float angle=v.approach && !v.hold ? 3.14159265f : v.exchange;
            auto& leave=exits[s.side];
            leave={s.owner,a.key,s.side ? nullptr : b.key,f.model,now,0,0,heading-angle};
            if (v.hold) {
                leave.x=dx*v.approach+cosf(heading)*v.flank;
                leave.y=dy*v.approach+sinf(heading)*v.flank;
            }
            break;
        }
    }
    static constexpr UINT maximum=4096,budget=64*1024*1024;
    std::map<std::pair<std::string,std::string>,Model> catalog;
    std::map<std::string,UnitKfm> kfms;
    std::map<const void*,Stack> active;
    std::set<Model*> groups;
    IDirect3DVertexDeclaration9* decl=nullptr;
    IDirect3DVertexShader9* markVS=nullptr;
    IDirect3DPixelShader9* markPS=nullptr;
    IDirect3DVertexDeclaration9* markDecl=nullptr;
    IDirect3DVertexShader9* vs=nullptr;
    IDirect3DPixelShader9* ps=nullptr;
    UINT width=0,height=0,wrap=0;
    static constexpr UINT routeWidth=128,routeCount=128;
    IDirect3DTexture9* routes=nullptr;
    bool restorePaths=false;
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
        MapModels::release(portraitVS); MapModels::release(portraitDecl);
        marks.reset();
        fx.reset();
        MapModels::release(markVS); MapModels::release(markPS); MapModels::release(markDecl);
        for (auto& pass:stamps) for (auto& entry:pass) entry.second.lost();
        if (routes) restorePaths=true;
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
        if (file!=INVALID_HANDLE_VALUE) return !catalog.empty() || !requests.root.empty();
        if (!requests.root.empty()) return true;
        wchar_t path[MAX_PATH];
        const DWORD n=GetModuleFileNameW(nullptr,path,MAX_PATH);
        if (!n || n>=MAX_PATH) return false;
        wchar_t* name=wcsrchr(path,L'\\');
        if (!name || name-path+14>=MAX_PATH) return false;
        requests.configure(std::wstring(path,name+1).c_str());
        wcscpy_s(name+1,MAX_PATH-(name+1-path),L"d3d9.units");
        file=CreateFileW(path,GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
        if (file==INVALID_HANDLE_VALUE) return !requests.root.empty();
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
    // Workers own immutable inputs only. Plot cookies stay on the presentation
    // thread and are revalidated against the current map before publication.
    struct Preparation {
        UnitRequests::Key key;
        std::wstring file;
        FastArt::Block block,kfm;
        UnitKfm animation;
        std::atomic<bool> done{false};
        static DWORD WINAPI read(void* ptr) {
            std::unique_ptr<std::shared_ptr<Preparation>> holder(static_cast<std::shared_ptr<Preparation>*>(ptr));
            auto& p=**holder;
            if (!p.block) p.block=FastArt::open(p.file);
            UnitRequests::Request expected;
            const UINT offset=4+sizeof(expected);
            FastArt::View h;
            if (!p.block || p.block.bytes<offset+sizeof(Header) || p.block.bytes>offset+8*1024*1024 ||
                !UnitRequests::describe(p.key,expected) || !h.map(p.block.slice(0,offset)) ||
                memcmp(h.data(),"UNS2",4) || memcmp(h.data()+4,&expected,sizeof(expected))) p.block={};
            if (p.block) {
                p.block=p.block.slice(offset,p.block.bytes-offset);
                FastArt::warm(p.block);
                FastArt::View v;
                if (p.kfm && v.map(p.kfm)) {
                    std::vector<BYTE> data(v.data(),v.data()+v.size());
                    if (p.animation.decode(data,p.animation.events)) p.animation.loaded=true;
                }
            }
            p.done.store(true,std::memory_order_release);
            return 0;
        }
    };
    struct Pending {
        std::shared_ptr<Preparation> job;
        std::set<const void*> plots;
    };
    std::map<UnitRequests::Key,Pending> preparing;
    void install(const Preparation& p) {
        auto result=catalog.try_emplace(UnitRequests::Key{"#"+p.key.first,p.key.second});
        if (!result.second) return;
        auto& m=result.first->second;
        m.externalKey=p.key;
        m.block=p.block;
        m.bytes=UINT(p.block.bytes);
        if (p.animation.loaded) m.kfm=&kfms.emplace(p.key.second,p.animation).first->second;
    }
    const void* completed() {
        for (auto i=preparing.begin();i!=preparing.end();) {
            auto& p=*i->second.job;
            if (!p.done.load(std::memory_order_acquire)) { ++i; continue; }
            if (p.block) install(p);
            else requests.failed.insert(p.key);
            // Retry failures too so the game can immediately restore native art.
            requests.ready.insert(i->second.plots.begin(),i->second.plots.end());
            i=preparing.erase(i);
        }
        return requests.completed();
    }
    using Directory=std::map<UnitRequests::Key,Model>;
    Directory::iterator resolve(const UnitRequests::Key& key,const void* plot) {
        auto old=catalog.find(key);
        if (requests.root.empty() || (extended && old!=catalog.end() && !UnitRequests::relocatedSkin(key))) return old;
        // Keep the original mesh usable until the new block has passed validation.
        UnitRequests::Key variant={"#"+key.first,key.second};
        auto it=catalog.find(variant);
        if (it!=catalog.end()) return it;
        auto loading=preparing.find(key);
        if (loading!=preparing.end() && plot) {
            loading->second.plots.insert(plot);
            return old;
        }
        const auto path=requests.find(key,plot);
        if (path.empty()) return old;
        if (FastArt::enabled && plot && loading==preparing.end()) {
            auto job=std::make_shared<Preparation>();
            job->file=path; job->key=key; job->kfm=FastArt::find(key.second);
            auto holder=new std::shared_ptr<Preparation>(job);
            if (FastArt::enqueue(Preparation::read,holder)) {
                preparing.emplace(key,Pending{job,{plot}});
                return old;
            }
            delete holder;
        }
        // A live action cannot be deferred until the next viewport update.
        HANDLE h=CreateFileW(path.c_str(),GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
        if (h==INVALID_HANDLE_VALUE) return old;
        UINT bytes;
        const bool valid=UnitRequests::header(h,key,bytes);
        CloseHandle(h);
        if (!valid) { requests.failed.insert(key); return old; }
        it=catalog.try_emplace(variant).first;
        auto& m=it->second;
        if (old!=catalog.end()) m.kfm=old->second.kfm;
        m.external=path;
        m.externalKey=key;
        m.bytes=bytes;
        return it;
    }
    bool upload(IDirect3DDevice9* d,Model& m) {
        if (m.vb) return true;
        if (resident+m.bytes>budget) {
            for (auto& pair:catalog) {
                Model& old=pair.second;
                if (!old.refs && old.vb && portrait!=&old) {
                    old.reset();
                    resident-=old.bytes;
                    if (resident+m.bytes<=budget) break;
                }
            }
        }
        if (resident+m.bytes>budget) return false;
        FastArt::Block source=m.block;
        if (!source) {
            if (!m.external.empty()) {
                HANDLE local=CreateFileW(m.external.c_str(),GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
                if (local==INVALID_HANDLE_VALUE) return false;
                UINT bytes;
                if (UnitRequests::header(local,m.externalKey,bytes) && bytes==m.bytes)
                    source=FastArt::open(local).slice(4+sizeof(UnitRequests::Request),bytes);
                CloseHandle(local);
            } else source=FastArt::open(file).slice(m.offset,m.bytes);
        }
        FastArt::View data;
        if (!data.map(source) || data.size()<sizeof(Header)) return false;
        memcpy(&m.h,data.ptr,sizeof(Header));
        data.ptr+=sizeof(Header);
        data.length-=sizeof(Header);
        const auto& h=m.h;
        if (!h.vertices || h.vertices>65535 || !h.indices || h.indices>65535 || h.indices%3
            || !h.rows || h.rows>1024 || (h.rows&1) || (h.grid!=1 && h.grid!=2 && h.grid!=4)
            || !(h.span>0 && h.span<=12)) return false;
        const UINT vb=h.vertices*40, ib=h.indices*2, pose=vb+ib+h.grid*h.grid*(128*128+64*64+32*32);
        if (sizeof(Header)+pose>m.bytes) return false;
        size_t palette=pose;
        m.clips.clear();
        if (extended || m.block || !m.external.empty()) {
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
        // Retain one vertex and the first idle bone for the optional HUD
        // pivot lookup. The full model is only mapped during this upload.
        memcpy(m.sample.vertex,data.data(),sizeof(m.sample.vertex));
        memcpy(m.sample.idle,data.data()+palette,sizeof(m.sample.idle));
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
    static inline constexpr D3DVERTEXELEMENT9 elements[]={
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
        {1,80,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,9},
        {1,96,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,10},
        {1,112,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,11},
        {1,128,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,12},
        {1,144,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,13},
        {1,160,D3DDECLTYPE_FLOAT4,0,D3DDECLUSAGE_TEXCOORD,14},D3DDECL_END()};
    bool create(IDirect3DDevice9* d) {
        D3DCAPS9 caps={};
        if (FAILED(d->GetDeviceCaps(&caps)) || !MapHeights::supported(d,caps,D3DFMT_A16B16G16R16F) || !open()) return false;
        D3DVERTEXELEMENT9 marksLayout[sizeof(elements)/sizeof(elements[0])-4];
        marksLayout[0]=elements[0];
        std::copy(elements+5,std::end(elements),marksLayout+1);
        return SUCCEEDED(d->CreateVertexDeclaration(marksLayout,&markDecl))
            && SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(unitMarkVS),&markVS))
            && SUCCEEDED(d->CreatePixelShader(reinterpret_cast<const DWORD*>(unitMarkPS),&markPS))
            && SUCCEEDED(d->CreateVertexDeclaration(elements,&decl))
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
    // Projectile art is resolved by the existing on-demand unit worker.
    // Only the XML description and the compact KF event list live here.
    struct Ammo {
        UnitRequests::Key key;
        UnitRequests::Keys keys;
        float scale,speed,arc;
    };
    std::map<std::string,Ammo> ammunition;

    bool configureProjectiles(const UnitMotion::Projectile* art,UINT count) {
        ammunition.clear();
        for (UINT i=0;i<count;++i) {
            const auto& e=art[i];
            if (!e.tag || !e.path || !(e.scale>0 && e.scale<100 && e.speed>0 && e.speed<1.e6f &&
                e.arc>=0 && e.arc<=100)) continue;
            const auto file=path(e.path);
            if (file.size()<5 || file.size()>=256) continue;
            const bool animated=file.substr(file.size()-4)==".kfm";
            if (!animated && file.substr(file.size()-4)!=".nif") continue;
            // KF labels are normalized to uppercase by the x64 reader.
            std::string tag=e.tag;
            for (char& c:tag) if (c>='a' && c<='z') c-='a'-'A';
            Ammo& a=ammunition[tag];
            a.key={file.substr(0,file.size()-4)+".nif",animated ? file : ""};
            a.scale=e.scale; a.speed=e.speed; a.arc=e.arc;
            // No geometry is uploaded until the first actual shot.
            resolve(a.key,nullptr);
            if (animated) requests.requestKeys(a.keys,a.key);
        }
        return !ammunition.empty();
    }

    // Append to the firing formation before publish() makes any figure
    // addresses live. Cancellation, fog, model pins and reset are shared.
    void launchProjectiles(IDirect3DDevice9* d,Stack& s,UnitMotion::Events& events,
                           const UINT* firstCue,UINT launchers) {
        if (!launchers || ammunition.empty()) return;
        const UINT end=events.count;
        UINT launcher=0;
        for (UINT i=firstCue[0];i<end && used<maximum;++i) {
            auto& cue=events.cues[i];
            if (cue.tag[0]!='E' || cue.milliseconds>=s.duration) continue;
            // The KF launch node belongs to the firing figure, including
            // archers on a separate tower. Only XML projectiles get a path.
            while (launcher+1<launchers && firstCue[launcher+1]<=i) ++launcher;
            const auto& source=s.figures[launcher];
            auto found=ammunition.find(cue.tag);
            if (found==ammunition.end()) continue;
            auto& a=found->second;
            auto it=resolve(a.key,nullptr);
            if (it==catalog.end() || !upload(d,it->second)) continue;
            auto& model=it->second;
            model.indexActions(false);
            const float x=s.path[0].x+cue.x, y=s.path[0].y+cue.y;
            const float dx=s.path[1].x-x,dy=s.path[1].y-y;
            const float distance=sqrtf(dx*dx+dy*dy);
            const float seconds=distance*step/a.speed;
            if (!(seconds>.001f && seconds<60)) continue;
            const UINT hit=cue.milliseconds+UINT(seconds*1000+.5f);
            const int fly=model.action(10),burst=model.action(22);
            const auto& pose=source.data;
            const float scale=sqrtf(pose.c*pose.c+pose.s*pose.s);
            const float size=a.scale*scale/distance;
            Instance v={x,y,s.path[0].slot,0,dx,dy,-size*dy,size*dx,1,1,1,0};
            v.start=float(s.start&65535)*.001f;
            v.rate=1.f/seconds;
            v.rounds=-4;
            v.row=clipRow(model,fly);
            v.strike=clipRow(model,burst);
            v.ticks=fly<0 ? 0 : seconds/model.clips[fly].seconds;
            v.deathTicks=burst<0 ? 0 : model.clips[burst].seconds;
            v.death=s.path[1].slot;
            v.hit=cue.milliseconds*.001f;
            v.ranged=cue.z;
            v.approach=a.arc*distance*scale*.125f;
            s.figures.push_back({&model,~0u,v,{},3});
            ++model.refs;
            ++used;
            bool explosion=false;
            if (burst>=0) {
                a.keys.load(a.key);
                // Impact keys are local to the projectile, at the other
                // end of the unwrapped route, not at the launcher.
                auto landing=s.figures.back();
                landing.data.dx=landing.data.dy=0;
                const UINT old=events.count;
                emit(events,s,landing,burst,float(hit),1000*v.deathTicks,1,1,0,0,&a.keys,true);
                for (UINT j=old;j<events.count;++j)
                    if (!strncmp(events.cues[j].tag,"EFFECT_",7)) explosion=true;
            }
            // Do not also ask the EXE to spawn the same model in place.
            cue.milliseconds=hit;
            strcpy_s(cue.tag,explosion ? "PROJECTILE_EXPLODE" : "PROJECTILE_HIT");
        }
    }

    // Use the same clock as the work loop. No model or game pointer is
    // dereferenced by the other process. A replacement cancels pending hits.
    std::map<Model*,std::pair<UnitRequests::Key,UnitRequests::Keys>> workKeys;
    std::multimap<ULONGLONG,UnitMotion::WorkSound> workSounds;
    unsigned pollWork(UnitMotion::WorkSound* out,unsigned capacity) {
        const auto now=GetTickCount64();
        unsigned count=0;
        while (!workSounds.empty() && workSounds.begin()->first<=now && count<capacity) {
            auto it=workSounds.begin();
            if (now-it->first<=250) out[count++]=it->second;
            workSounds.erase(it);
        }
        return count;
    }
    void queueWork(Stack& s,Figure& f,const Clip& clip,ULONGLONG now,UINT length) {
        const auto it=workKeys.find(f.model);
        if (it==workKeys.end()) return;
        auto& keys=it->second;
        keys.second.load(keys.first);
        for (const auto& e:keys.second.entries) {
            if (e.code!=clip.code || !(e.seconds>=0 && e.seconds<=clip.seconds)
                || strncmp(e.tag,"AS3D_",5) || e.tag[95]) continue;
            const auto due=now+UINT(length*e.seconds/clip.seconds+.5f);
            auto span=workSounds.equal_range(due);
            if (std::any_of(span.first,span.second,[&](const auto& item) {
                return item.second.actor==s.owner && !strcmp(item.second.tag,e.tag);
            })) continue;
            UnitMotion::WorkSound sound={s.owner};
            memcpy(sound.tag,e.tag,sizeof(sound.tag));
            workSounds.emplace(due,sound);
        }
    }
    void drop(Stack& s) {
        if (!s.figures.empty() && s.figures.front().slot!=~0u && !fx.items.empty())
            fx.cancel(s.owner);
        if (s.working) {
            for (auto it=workSounds.begin();it!=workSounds.end();)
                if (it->second.actor==s.owner) it=workSounds.erase(it);
                else ++it;
        }
        if (s.route>=0) occupied[s.route]=false;
        for (Figure& f:s.figures) {
            if (f.due) {
                auto range=timers.equal_range(f.due);
                for (auto it=range.first;it!=range.second;++it)
                    if (it->second==&f) { timers.erase(it); break; }
            }
            Model& model=*f.model;
            --model.refs;
            if (f.slot==~0u) continue;
            for (UINT k=0;k<2;++k) if (f.markSlot[k]!=~0u)
                detach(stamps[k].at(k ? f.trail : f.shadow),f.markSlot[k],k);
            detach(model.group,f.slot,2);
            if (model.group.members.empty()) groups.erase(&model);
        }
        used-=UINT(s.figures.size());
    }
    // A stack is published only after all required variants are ready.
    bool build(IDirect3DDevice9* d,Stack& s,const void* owner,UINT count,const char* const* nif,const char* const* kfm,
               const float* sizes,const float* params,const UnitMotion::Actor* actor,const void* plot=nullptr,bool* pending=nullptr) {
        if (failed || !count || count>32 || count+used>maximum) return false;
        if (!decl && !create(d)) { failed=true; return false; }
        s.owner=owner;
        if (actor && (actor->style[0].mechanical&UnitMotion::PromotionReady))
            fx.open(d,requests.root);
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
                const int firstAction=s.sequence.entries[0].code;
                s.working=plot && firstAction>=50 && firstAction<=67;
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
                const UnitRequests::Key key={(air ? "@air/" : "")+path(nif[i]),path(kfm[i] ? kfm[i] : "")};
                auto it=resolve(key,plot);
                if (it==catalog.end() || !upload(d,it->second)) {
                    if (role) continue;
                    if (pending && it==catalog.end()) *pending=preparing.count(key)!=0;
                    drop(s);
                    return false;
                }
                model=&it->second;
                model->indexActions(air);
                if (s.working && !role && !model->clips.empty()) {
                    auto slot=workKeys.try_emplace(model);
                    if (slot.second) {
                        auto& pair=slot.first->second;
                        pair.first=!model->block && model->external.empty() ? it->first : model->externalKey;
                        requests.requestKeys(pair.second,pair.first,UnitRequests::Work);
                    }
                }
                if (!air && role!=1 && !model->requestedKeys && !model->clips.empty()) {
                    model->requestedKeys=true;
                    const auto& key=!model->block && model->external.empty() ? it->first : model->externalKey;
                    requests.requestKeys(model->keys,key);
                    if (model->action(10)>=0) requests.requestKeys(model->steps,key,UnitRequests::Movement);
                }
            }
            const UINT j=first+i, row=j/cols, width=(std::min)(cols,total-row*cols);
            const auto* spot=actor && actor->placed ? &actor->spots[i] : nullptr;
            const float u=spot ? spot->x : (float(j%cols)-.5f*(width-1))*spacing;
            const float v=spot ? spot->y : (float(row)-.5f*(rows-1))*spacing;
            const float limit=total==1 || patrol ? .81f : (air ? .95f : 1.35f)*spacing;
            const float size=spot && actor->style[i].belowWater ? (std::min)(sizes[i],.65f/model->h.span)
                : spot ? sizes[i] : (std::min)(sizes[i],limit/model->h.span);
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
            if (fig.style.mechanical&UnitMotion::Mechanical) fig.data.light=0;
            if (fig.style.shadow) fig.shadow=marks.find(path(fig.style.shadow));
            if (fig.style.trail) {
                const auto name=path(fig.style.trail);
                if (name=="art/shared/tanktread.dds") fig.tread="art/shared/tanktread.dds";
                if (name=="art/shared/wheeltread.dds") fig.tread="art/shared/wheeltread.dds";
                fig.trail=marks.find(name);
            }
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
        if (!stack.figures.empty() && stack.rounds.empty() && !stack.flyby.action) {
            const auto& lead=stack.figures.front();
            if (lead.style.mechanical&UnitMotion::PromotionReady) {
                const Instance& v=lead.data;
                const float route[]={v.start,v.rate,v.track,v.segments};
                fx.emit(stack.owner,"EFFECT_PROMOTION_UNIT",v.rate>0 ? stack.start : GetTickCount(),
                        v.x,v.y,v.slot,0,v.rate>0 ? route : nullptr);
            }
        }
        for (Figure& f:stack.figures) {
            if (f.role!=3 && stack.sequence.count && stack.rounds.empty()) {
                f.owner=stack.owner;
                schedule(f,stack);
            }
            f.slot=f.model->group.add(f,f.data);
            for (UINT k=0;k<2;++k) {
                auto mark=k ? f.trail : f.shadow;
                if (!mark || (k && (f.data.rate<=0 || f.data.rounds>0 || f.data.pose>=2))) continue;
                Instance v=f.data;
                v.r=f.style.shadowScale;
                v.g=k ? f.style.width : 0;
                v.b=f.style.length/step;
                v.phase=(std::max)(.1f,f.style.delay+f.style.falloff);
                f.markSlot[k]=stamps[k][mark].add(f,v);
            }
            groups.insert(f.model);
        }
    }
    void erase(const void* key) {
        auto it=active.find(key);
        if (it!=active.end()) { drop(it->second); active.erase(it); }
    }
    void clearScene(bool keepIdle) {
        if (!keepIdle) portrait=nullptr;
        exits[0]=exits[1]=BattleExit{};
        // Only temporary actors installed by prepare() own a path row.
        for (auto it=active.begin();it!=active.end();) {
            if (keepIdle && it->second.route<0) { ++it; continue; }
            drop(it->second);
            it=active.erase(it);
        }
        restorePaths=false;
        fx.clear();
    }
    bool place(IDirect3DDevice9* d,const void* key,const UnitMotion::Actor* a,int x,int y,int w,int h,float size) {
        if (!a) {
            if (!key) { clearScene(false); preparing.clear(); }
            else erase(key);
            return true;
        }
        Stack next;
        // A local file queued for validation does not need a temporary native
        // model. Both success and failure wake this plot. Missing files and
        // legacy callers without a plot index still use the original path.
        bool pending=false;
        const bool indexed=key && reinterpret_cast<uintptr_t>(key)<=UINT64(w)*h;
        if (!build(d,next,a->key,a->count,a->nif,a->kfm,a->scale,a->params,a,key,&pending))
            return indexed && pending;
        width=w; height=h; step=size; wrap=a->wrap;
        for (auto& f:next.figures) {
            f.data.x=x+.5f; f.data.y=y+.5f;
            f.data.slot=a->ground;
        }
        // Recreate a paged-out stance without replaying the order that entered it.
        // A live formation changing stance still plays the entire XML path.
        next.resumeFortified=paging && a->params[1]==1.f && !next.sequence.mission && !active.count(a->key);
        erase(a->key);
        Stack& s=active[a->key];
        s=std::move(next);
        publish(s);
        return true;
    }

    // Interpret the XML path only at a clip boundary. The vertex shader
    // supplies the intermediate poses. All variation is local to the figure.
    bool advance(Stack& s,Figure& f,ULONGLONG clock) {
        const DWORD now=DWORD(clock);
        const auto& path=s.sequence;
        if (!path.count || f.pc==-1 || (f.idleEnd && LONG(now-f.idleEnd)<0)) return false;
        auto& a=f.data;
        const Model& m=*f.model;
        const bool initial=!f.idleEnd;
        if (initial) f.seed=UINT(a.phase*65536.f)^now;
        for (unsigned limit=0;limit<2*path.count;++limit) {
            if (f.pc<0 || UINT(f.pc)>=path.count) {
                if (path.mission) {
                    f.pc=-1;
                    a.row=-1; a.pose=0;
                    return true;
                }
                f.pc=0;
            }
            const auto& cmd=path.entries[f.pc++];
            const float arg=cmd.value;
            switch (cmd.code) {
            case UnitMotion::Random:
                f.seed=1664525u*f.seed+1013904223u;
                f.value=(f.seed>>8)/16777216.f;
                break;
            case UnitMotion::Set: f.value=arg; break;
            case UnitMotion::Branch: f.branch=arg!=0; break;
            case UnitMotion::Add: f.value+=arg; break;
            case UnitMotion::Greater: f.branch=f.value>arg; break;
            case UnitMotion::Less: f.branch=f.value<arg; break;
            case UnitMotion::Load: f.value=f.variant/32.f; break;
            case UnitMotion::Select: f.variant=UINT(int(f.value*32))%32; break;
            // SKIP_IF -1 repeats the preceding category. Fetch already
            // advanced pc past the branch itself.
            case UnitMotion::Skip: if (f.branch) f.pc+=int(arg)-1; break;
            case UnitMotion::Increment: f.variant=(f.variant+1)%32; break;
            case UnitMotion::Ranged: f.branch=s.ranged; break;
            case UnitMotion::ClearDamage: a.extra=float(f.style.hover); break;
            case UnitMotion::Damage: f.variant=f.style.damage; a.extra=float(f.style.hover+2*f.variant); break;
            default: {
                if (cmd.code<0 || cmd.code>=1000) break;
                // Skip only matched melee/ranged FORTIFY -> FORTIFIED pairs.
                if (initial && s.resumeFortified && (cmd.code==20 || cmd.code==30)
                    && UINT(f.pc)<path.count && path.entries[f.pc].code==cmd.code+1) continue;
                const int i=m.action(cmd.code,f.variant);
                // Keep the idle interval in the path when a variant is absent.
                const bool fort=i==Model::fortified;
                const float row=i<0 ? -1.f : float(m.h.rows+UINT(i)*(m.h.rows/2));
                const float pose=fort ? 1.f : 0.f;
                const float rate=i>=0 ? roundf(64.f/m.clips[i].seconds) : m.rates[UINT(pose)];
                const bool changed=initial || row!=a.row || pose!=a.pose;
                const float cycles=rate*(now%64000)/64000.f;
                const bool resume=initial && s.resumeFortified && (cmd.code==21 || cmd.code==31);
                if (changed && !resume && !(initial && !cmd.code)) a.phase=ceilf(cycles)-cycles;
                a.row=row;
                a.pose=pose;
                a.frame=-(std::max)(rate,1.f);
                const float cycle=cycles+a.phase;
                f.idleEnd=now+DWORD(ceilf((1.f-(cycle-floorf(cycle)))*64000.f/(std::max)(rate,1.f)));
                if (s.working && !f.role && i>=0)
                    queueWork(s,f,m.clips[i],clock,f.idleEnd-now);
                return changed;
            }
            }
        }
        // An operator-only cycle must not spin each frame.
        f.idleEnd=now+1000;
        a.pose=0; a.row=-1;
        return true;
    }

    // XML operators run at clip boundaries only. Exclude plain rest loops
    // from the timer queue entirely: the shader owns their clock.
    std::multimap<ULONGLONG,Figure*> timers;
    void schedule(Figure& f,Stack& s) {
        const ULONGLONG now=GetTickCount64();
        if (advance(s,f,now) && f.slot!=~0u) {
            f.model->group.assign(f.slot,f.data);
        }
        if (f.pc!=-1 && s.sequence.count>1) {
            f.due=now+(std::max)(DWORD(1),f.idleEnd-DWORD(now));
            timers.emplace(f.due,&f);
        }
    }
    void runTimers() {
        while (!timers.empty() && timers.begin()->first<=GetTickCount64()) {
            Figure* f=timers.begin()->second;
            timers.erase(timers.begin());
            f->due=0;
            schedule(*f,active.at(f->owner));
        }
    }
    struct Waypoint { float x,y,z,angle; };
    bool sendPath(IDirect3DDevice9* d,const Stack& s,UnitBuffers::MotionLog* log=nullptr) {
        if (!routes && FAILED(d->CreateTexture(routeWidth,routeCount,1,0,D3DFMT_A32B32G32R32F,
                                               D3DPOOL_DEFAULT,&routes,nullptr))) return false;
        if (log) log->mark("texture");
        IDirect3DSurface9* staging=nullptr;
        if (FAILED(d->CreateOffscreenPlainSurface(UINT(s.path.size()+s.rounds.size()),1,D3DFMT_A32B32G32R32F,
                                                  D3DPOOL_SYSTEMMEM,&staging,nullptr))) return false;
        if (log) log->mark("staging");
        IDirect3DSurface9* dst=nullptr;
        D3DLOCKED_RECT l;
        bool ok=false;
        if (SUCCEEDED(staging->LockRect(&l,nullptr,0))) {
            if (log) log->mark("lock");
            Waypoint* row=static_cast<Waypoint*>(l.pBits);
            for (size_t i=0;i<s.path.size();++i) {
                const auto& a=s.path[i];
                const auto& b=s.path[i+1<s.path.size() ? i+1 : i];
                row[i]={a.x,a.y,a.slot, !i ? s.firstHeading : i+1<s.path.size() ? atan2f(b.x-a.x,a.y-b.y) : row[i-1].angle};
            }
            // The simulation has already chosen the result. Each texel is one
            // round for this army. No units or random streams are touched here.
            UINT alive=s.regular;
            for (size_t i=0;i<s.rounds.size();++i) {
                const auto& round=s.rounds[i];
                row[s.path.size()+i]={float(alive),float(round.alive[s.side]),float(round.wave),float(round.ranged)};
                alive=round.alive[s.side];
            }
            POINT point={0,s.route};
            if (log) log->mark("fill");
            if (SUCCEEDED(staging->UnlockRect())) {
                if (log) log->mark("unlock");
                if (SUCCEEDED(routes->GetSurfaceLevel(0,&dst))) {
                    if (log) log->mark("surface");
                    ok=SUCCEEDED(d->UpdateSurface(staging,nullptr,dst,&point));
                    if (log) log->mark("upload");
                }
            }
        }
        MapModels::release(dst);
        staging->Release();
        if (log) log->mark("release");
        return ok;
    }

    bool prepare(IDirect3DDevice9* d,const UnitMotion::Request& q,Stack& s,UnitBuffers::MotionLog* log=nullptr) {
        if (!q.actor || !q.actor->key || !q.tiles || q.count<2 || q.count>routeWidth ||
            !q.milliseconds || q.milliseconds>60000 || q.width<=0 || q.height<=0 || !(q.step>0)) return false;
        UINT row=0;
        while (row<routeCount && occupied[row]) ++row;
        if (row==routeCount) return false;
        const auto& a=*q.actor;
        if (!build(d,s,a.key,a.count,a.nif,a.kfm,a.scale,a.params,&a)) return false;
        if (log) log->mark("model");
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
        if (s.flyby.action) {
            const auto& a=s.flyby;
            const float length=(std::max)(.001f,sqrtf(a.dx*a.dx+a.dy*a.dy));
            s.path[0].x-=a.before*a.dx/length;
            s.path[0].y-=a.before*a.dy/length;
            s.path[1].x+=a.after*a.dx/length;
            s.path[1].y+=a.after*a.dy/length;
        }
        s.firstHeading=atan2f(s.path[1].x-s.path[0].x,s.path[0].y-s.path[1].y);
        bool resume=false;
        float heading=0;
        for (auto& pose:exits) {
            if (pose.unit!=s.owner) continue;
            pose.unit=nullptr;
            if (!s.rounds.empty() || s.sequence.count || s.flyby.action || s.figures.empty()
                || pose.model!=s.figures.front().model || GetTickCount()-pose.time>350
                || pose.from!=s.path.front().key || (pose.target && pose.target!=s.path[1].key)) continue;
            s.path[0].x+=pose.x;
            s.path[0].y+=pose.y;
            heading=pose.heading;
            resume=true;
        }
        if (log) log->mark("path");
        if (s.rounds.empty() && !sendPath(d,s,log)) { drop(s); return false; }
        s.start=GetTickCount(); s.duration=q.milliseconds;
        for (auto& f:s.figures) {
            Instance& inst=f.data;
            inst.start=float(s.start&65535)*.001f;
            inst.rate=1000.f/s.duration;
            inst.track=(s.route+.5f)/routeCount;
            inst.segments=float(q.count-1)*(f.style.smooth ? -1.f : 1.f);
            if (s.sequence.count && s.rounds.empty()) {
                inst.x=s.path[0].x; inst.y=s.path[0].y; inst.slot=s.path[0].slot;
                inst.rate=0;
                continue;
            }
            if (s.flyby.action) {
                const auto& flightPlan=s.flyby;
                inst.pose=4;
                inst.extra=flightPlan.height;
                inst.segments=1;
                const int attack=f.model->action(flightPlan.action);
                if (attack>=0 && flightPlan.action!=10) {
                    inst.strike=clipRow(*f.model,attack);
                    inst.hit=flightPlan.before/(std::max)(1.f,flightPlan.before+flightPlan.after);
                    inst.ticks=s.duration*.001f/f.model->clips[attack].seconds;
                }
                continue;
            }
            // Only the first genuine close-combat round can start an
            // approach. Ranged exchanges have no run track in either direction.
            if (!s.rounds.empty()) continue;
            const int run=f.model->action(10);
            if (run>=0) {
                inst.row=float(f.model->h.rows+run*(f.model->h.rows/2));
                const auto& model=*f.model;
                const auto& clip=model.clips[run];
                const float seconds=s.duration*.001f;
                const float nominal=clip.seconds*fabsf(inst.segments);
                // A padded order may be longer than the authored gait. Loop
                // at the KF rate instead of playing a single slow stride.
                const float rate=(std::max)(1.f,nominal/seconds);
                const float speed=f.style.maxSpeed>0 ? (std::min)(rate,f.style.maxSpeed) : rate;
                inst.frame=-seconds*speed/clip.seconds;
                inst.fadeIn=(std::min)(.24f,(model.kfm ? model.kfm->transition(1000,clip.code) : .12f)/seconds);
                inst.fadeOut=(std::min)(.24f,(model.kfm ? model.kfm->transition(clip.code,1000) : .12f)/seconds);
                inst.interval=seconds/clip.seconds;
            }
            if (resume) {
                inst.heading=heading;
                inst.turn=(std::max)(3.141593f,10.f*s.duration*.001f/(q.count-1));
            } else if (f.style.turnRate>0 && f.style.turnRate<36000.f && s.rounds.empty()) {
                inst.heading=f.style.heading;
                inst.turn=f.style.turnRate*.017453293f*s.duration*.001f/(q.count-1);
            }
        }
        return true;
    }
    static float clipRow(const Model& m,int action) {
        return action<0 ? -1.f : float(m.h.rows+action*(m.h.rows/2));
    }
    // Invert the shader clock frac(phase + cycles*t) at submission time.
    // One audio track per formation, but each foot has its own marker.
    void runKeys(UnitMotion::Events* out,const Stack& s,const UnitMotion::Actor& a,
                   const Figure& f,UINT index,float begin,float duration,float cycles,bool returning=false,UnitBuffers::MotionLog* log=nullptr) {
        const Model& m=*f.model;
        const int run=m.action(10);
        if (run<0 || !(cycles>0 && cycles<=4096) || !(duration>0)) return;
        if (!m.steps.path.empty()) {
            LARGE_INTEGER beginRead,endRead;
            if (log) QueryPerformanceCounter(&beginRead);
            f.model->steps.load({path(a.nif[index]),path(a.kfm[index] ? a.kfm[index] : "")});
            if (log) {
                QueryPerformanceCounter(&endRead);
                log->gaitTicks+=endRead.QuadPart-beginRead.QuadPart;
                ++log->gaitReads;
            }
        }
        const auto& v=f.data;
        const auto& clip=m.clips[run];
        const bool route=s.rounds.empty();
        const Point& origin=route ? s.path.back() : s.path.front();
        for (const auto& key:m.steps.entries) {
            if (key.code!=clip.code || !(key.seconds>=0 && key.seconds<=clip.seconds)
                || key.tag[95] || !(fabsf(key.x)<8 && fabsf(key.y)<8 && fabsf(key.z)<8)) continue;
            const bool effect=!strncmp(key.tag,"EFFECT_",7);
            if (!effect && (!out || strncmp(key.tag,"AS3D_",5))) continue;
            const float delta=key.seconds/clip.seconds-v.phase;
            for (float offset=delta-floorf(delta);offset<cycles;offset+=1.f) {
                const float t=offset/cycles;
                const UINT ms=UINT(begin+t*duration+.5f);
                if (ms>=s.duration || ms>=begin+duration) break;
                float progress=route ? (f.style.smooth ? t*t*(3-2*t) : t)*fabsf(v.segments)
                                     : v.approach*(returning ? 1-t : t);
                const UINT i=(std::min)(UINT(progress),UINT(s.path.size()-2));
                const Point& p=s.path[i];
                const Point& q=s.path[i+1];
                const float dx=q.x-p.x,dy=q.y-p.y;
                UnitMotion::Cue cue={};
                cue.side=s.side;
                cue.milliseconds=ms;
                cue.x=p.x-origin.x+dx*(progress-i);
                cue.y=p.y-origin.y+dy*(progress-i);
                cue.z=(p.slot-origin.slot+(q.slot-p.slot)*(progress-i))/step;
                if (!route && v.flank!=0) {
                    const float shift=v.flank*(returning ? 1-t : t)/sqrtf(dx*dx+dy*dy);
                    cue.x-=dy*shift;
                    cue.y+=dx*shift;
                }
                cue.angle=0;
                if (effect) {
                    const float heading=atan2f(dx,-dy);
                    const float cs=cosf(heading),sn=sinf(heading);
                    // Match battleTurn: rotate the attachment, not the formation slot.
                    const float u=returning ? (std::min)(1.f,t*(v.exchange!=0 ? 2.f : 4.f)) : 0.f;
                    const float turn=heading+atan2f(v.s,v.c)-v.exchange-(3.14159265f-v.exchange)*u*u*(3-2*u);
                    const float size=sqrtf(v.c*v.c+v.s*v.s);
                    cue.x+=cs*v.dx-sn*v.dy+size*(cosf(turn)*key.x-sinf(turn)*key.y);
                    cue.y+=sn*v.dx+cs*v.dy+size*(sinf(turn)*key.x+cosf(turn)*key.y);
                    if (fx.emit(s.owner,key.tag,s.start+ms,origin.x+cue.x,origin.y+cue.y,
                                         origin.slot+cue.z*step,turn)) continue;
                    cue.angle=turn*57.2957795f;
                    cue.z+=key.z*size;
                }
                if (!out || out->count>=out->capacity) continue;
                memcpy(cue.tag,key.tag,sizeof(cue.tag));
                out->cues[out->count++]=cue;
            }
        }
    }

    // Schedule once per battle. The caller resolves audio and particle IDs
    // on the graphics thread, only for keys that become due while visible.
    static void emit(UnitMotion::Events& out,const Stack& s,const Figure& f,int action,
                     float begin,float window,float slice,float advance,float flank,float angle,
                     const UnitRequests::Keys* mission=nullptr,bool combat=false,float cutoff=0) {
        if (action<0 || out.count>=out.capacity) return;
        const Clip& clip=f.model->clips[action];
        const Instance& v=f.data;
        const float dx=s.path[1].x-s.path[0].x,dy=s.path[1].y-s.path[0].y;
        const float heading=mission && !combat ? 0.f : atan2f(dx,-dy),cs=cosf(heading),sn=sinf(heading);
        const float turn=heading-angle+atan2f(v.s,v.c);
        const float size=sqrtf(v.c*v.c+v.s*v.s);
        const float x=dx*advance+cs*(v.dx+flank)-sn*v.dy;
        const float y=dy*advance+sn*(v.dx+flank)+cs*v.dy;
        for (const auto& e:(mission ? *mission : f.model->keys).entries) {
            if (e.code!=clip.code || !(e.seconds>=0 && e.seconds<=clip.seconds)
                || !(fabsf(e.x)<8 && fabsf(e.y)<8 && fabsf(e.z)<8) || e.tag[95]) continue;
            float offset=e.seconds*(std::min)(1000.f,window*slice/clip.seconds);
            if (cutoff>0 && offset>=cutoff*slice) continue;
            if (out.count==out.capacity) break;
            const UINT ms=UINT(begin*slice+offset+.5f);
            // Multiple figures in a wave can strike in unison. Keep
            // every emitter, but do not play the identical KF sound twice.
            if (combat && !strncmp(e.tag,"AS3D_",5) &&
                std::any_of(out.cues,out.cues+out.count,[&](const auto& c) {
                    return c.side==s.side && c.milliseconds==ms && !strcmp(c.tag,e.tag);
                })) continue;
            auto& cue=out.cues[out.count++];
            cue.side=s.side;
            cue.milliseconds=ms;
            cue.x=x+size*(cosf(turn)*e.x-sinf(turn)*e.y);
            cue.y=y+size*(sinf(turn)*e.x+cosf(turn)*e.y);
            cue.z=size*(v.baseZ+e.z);
            cue.angle=turn*57.2957795f;
            memcpy(cue.tag,e.tag,sizeof(cue.tag));
            // AncientSpy.kf uses two names that differ from Audio3DScripts.xml.
            if (mission) {
                if (!strcmp(e.tag,"AS3D_UN_OPEN_BOOK")) strcpy_s(cue.tag,"AS3D_UN_BOOK_OPEN");
                if (!strcmp(e.tag,"AS3D_UN_FOOT_SAND")) strcpy_s(cue.tag,"AS3D_UN_FOOT_UNIT_SAND");
            }
        }
    }
    bool battle(IDirect3DDevice9* d,const UnitMotion::Duel& plan,UnitMotion::Events* events) {
        if (!plan.rounds || !plan.count || plan.count>routeWidth-2 ||
            !(plan.slice>0) || plan.actors[0].key==plan.actors[1].key) return false;
        Stack next[2];
        for (UINT i=0;i<2;++i) {
            auto& s=next[i];
            const auto& actor=plan.actors[i];
            const UnitMotion::Tile tiles[]={plan.tiles[i],plan.tiles[1-i]};
            const UnitMotion::Request request={plan.width,plan.height,plan.step,plan.milliseconds,2,tiles,&actor};
            s.rounds.assign(plan.rounds,plan.rounds+plan.count);
            s.side=i;
            if (!prepare(d,request,s)) { if (i) drop(next[0]); return false; }
            if (!sendPath(d,s)) { drop(s); if (i) drop(next[0]); return false; }
        }
        UINT melee=0;
        const bool volley=plan.actors[0].ranged && plan.actors[1].ranged;
        if (volley) melee=plan.count;
        else if (plan.actors[0].ranged || plan.actors[1].ranged)
            while (melee<plan.count && plan.rounds[melee].ranged) ++melee;
        fx.open(d,requests.root);
        const DWORD start=GetTickCount();
        for (auto& s:next) {
            // Cancel the previous stack before queuing this one's future footsteps.
            erase(s.owner);
            UINT firstCue[32], launchers=0;
            s.start=start;
            UINT n=0;
            const auto& a=plan.actors[s.side];
            const auto& other=plan.actors[1-s.side];
            for (auto& f:s.figures) {
                if (events) firstCue[launchers++]=events->count;
                Instance& v=f.data;
                const Model& m=*f.model;
                v.start=float(start&65535)*.001f;
                v.rounds=float(plan.count);
                v.soldier=f.role ? -1.f : float(n++);
                if (f.style.exempt) v.soldier=-1;
                // The separate XML tower is never a soldier or casualty.
                // Its archers keep their ranged strike on a melee assault.
                const bool tower=f.role==2 && (f.style.mechanical&UnitMotion::Siege);
                if (tower) v.soldier=-2;
                const int attack=m.action(a.ranged || tower ? 32 : 22,n);
                v.strike=clipRow(m,attack);
                v.react=clipRow(m,m.action(23,n));
                v.exchange=f.style.exchange;
                // Ships exchange broadsides in waves. Queue a reserve ship
                // at its home plot until the previous ship has sunk.
                UINT engage=melee;
                const bool naval=f.style.belowWater && v.exchange!=0;
                if (naval) while (engage<plan.count) {
                    const UINT alive=engage ? plan.rounds[engage-1].alive[s.side] : s.regular;
                    if (n+plan.rounds[engage].wave>alive) break;
                    ++engage;
                }
                v.melee=!engage ? 0.f : 4.f+6.f*engage;
                const float window=6*plan.slice*.001f;
                const UINT event=attack<0 ? 1000 : m.clips[attack].code;
                v.fadeIn=(std::min)(.18f,(m.kfm ? m.kfm->transition(1000,event) : .12f)/window);
                v.fadeOut=(std::min)(.18f,(m.kfm ? m.kfm->transition(event,1000) : .12f)/window);
                const int death=m.action(a.ranged ? 33 : 24,n);
                v.death=clipRow(m,death);
                v.strikeTicks=attack<0 ? 6.f : m.clips[attack].seconds*1000.f/plan.slice;
                v.deathTicks=death<0 ? 6.f : m.clips[death].seconds*1000.f/plan.slice;
                v.ticks=float(plan.milliseconds)/plan.slice;
                const float dx=s.path[1].x-s.path[0].x,dy=s.path[1].y-s.path[0].y;
                const float distance=(std::max)(1.f,sqrtf(dx*dx+dy*dy));
                const bool close=!s.side && engage<plan.count && v.soldier>=0;
                const float avg=.5f*(f.style.range+other.style[0].range);
                const float separation=avg>0 ? avg : .35f;
                v.approach=close ? (std::clamp)(1.f-separation/distance,0.f,.9f) : 0.f;
                if (v.approach>0) {
                    const int run=m.action(10);
                    v.row=clipRow(m,run);
                    // The run clock advances in seconds, independently of
                    // the fraction of a plot covered before contact.
                    if (run>=0) v.interval=plan.slice*.001f/m.clips[run].seconds;
                    v.flank=-sinf(v.exchange)*.85f;
                    v.hold=events && events->advance && (!plan.rounds[plan.count-1].alive[1]
                        || events->advance==UnitMotion::AdvanceAfterRetreat) ? 1.f : 0.f;
                }
                v.ranged=float(a.ranged);
                v.hit=other.ranged && other.style[0].deathDelay>0 ?
                    (std::min)(.85f,other.style[0].deathDelay*1000.f/(6*plan.slice)) : .46f;
                // A casualty can finish its own KF while the next wave is
                // already fighting. Never bring the body back with survivors.
                int fade=-1;
                const UINT rank=v.soldier<0 ? 1 : n;
                if (rank>plan.rounds[plan.count-1].alive[s.side]) {
                    UINT k=0;
                    while (rank<=plan.rounds[k].alive[s.side]) ++k;
                    const float delay=k==engage && engage ? 2.f : 0.f;
                    v.deathStart=4+6.f*k+delay+v.hit*(6-delay);
                    v.hold=1;
                    if (k<engage) v.approach=v.flank=0;
                    // Match the actual KFM page, even after XML fallback.
                    if (death>=0) {
                        const UINT code=m.clips[death].code;
                        if (code%1000==24 || code%1000==33)
                            for (UINT j=0;j<m.clips.size();++j)
                                if (m.clips[j].code==code+1) { fade=int(j); break; }
                    }
                    v.frame=clipRow(m,fade);
                    v.fadeTicks=fade<0 ? 0 : m.clips[fade].seconds*1000.f/plan.slice;
                    // Use the full fall before trimming a fade at battle end.
                    const float left=(std::max)(.001f,v.ticks-v.deathStart);
                    v.deathTicks=(std::min)(v.deathTicks,left);
                    v.fadeTicks=(std::min)(v.fadeTicks,left-v.deathTicks);
                }
                if (v.soldier<0 && !tower) continue;
                if (v.approach>0 && v.interval>0) {
                    const UINT previous=engage ? plan.rounds[engage-1].alive[s.side] : s.regular;
                    const float crossing=v.melee>0 ? 2.f : 4.f;
                    if (n<=previous)
                        runKeys(n==(naval ? previous : 1) ? events : nullptr,s,a,f,n-1,
                                v.melee*plan.slice,crossing*plan.slice,crossing*v.interval);
                    const UINT survivors=plan.rounds[plan.count-1].alive[s.side];
                    if (!v.hold && n<=survivors) {
                        const float back=naval ? 3.f : 6.f;
                        runKeys(n==(naval ? survivors : 1) ? events : nullptr,s,a,f,n-1,
                                (10+6*plan.count-back)*plan.slice,back*plan.slice,back*v.interval,true);
                    }
                }
                if (!events || events->count==events->capacity) continue;
                const UINT index=tower ? a.count-1 : n-1;
                if (!m.keys.path.empty())
                    f.model->keys.load({path(a.nif[index]),path(a.kfm[index] ? a.kfm[index] : "")});
                const auto& keys=m.keys;
                if (keys.entries.empty()) continue;
                const int hurt=m.action(23,n);
                UINT alive=s.regular;
                for (UINT k=0;k<plan.count && alive && (tower || n<=alive);++k) {
                    const auto& round=plan.rounds[k];
                    const float delay=k==engage && engage ? 2.f : 0.f;
                    const float begin=4+6.f*k+delay;
                    const float window=6-delay;
                    const bool contact=k>=engage;
                    const float advance=contact ? v.approach : 0,flank=contact ? v.flank : 0;
                    // Use the same rotating wave as unitVS, including all
                    // hulls firing broadsides and every casualty in a round.
                    const bool activeWave=v.exchange!=0 ? n+round.wave>alive : (n-1+k*round.wave)%alive<round.wave;
                    const bool strike=tower || (activeWave && (!round.ranged || a.ranged));
                    const UINT after=round.alive[s.side];
                    const bool casualty=!tower && n>after;
                    const float hit=begin+v.hit*window;
                    if (strike)
                        emit(*events,s,f,attack,begin,(std::min)(window,v.strikeTicks),plan.slice,
                             advance,flank,v.exchange,&keys,true,casualty ? v.hit*window : 0.f);
                    if (!tower && !strike && after<alive && !casualty)
                        emit(*events,s,f,hurt,hit,window*(1-v.hit),plan.slice,advance,flank,v.exchange,&keys,true);
                    if (casualty) {
                        emit(*events,s,f,death,hit,v.deathTicks,plan.slice,advance,flank,v.exchange,&keys,true);
                        if (v.fadeTicks>0)
                            emit(*events,s,f,fade,hit+v.deathTicks,v.fadeTicks,plan.slice,advance,flank,v.exchange,&keys,true);
                    }
                    alive=after;
                }
            }
            if (events) launchProjectiles(d,s,*events,firstCue,launchers);
            install(s);
        }
        return true;
    }
    void install(Stack& next) {
        erase(next.owner);
        Stack& s=active[next.owner];
        s=std::move(next);
        publish(s);
    }
    // Keep KF mission keys separate so older combat and movement sidecars
    // and prebuilt model packs remain valid.
    std::map<UnitRequests::Key,UnitRequests::Keys> missionKeys;
    UnitMotion::ActionResult perform(IDirect3DDevice9* d,unsigned category,const UnitMotion::Request& q,
                                      UnitMotion::Events* events,unsigned* start,unsigned* duration,bool exact) {
        const auto& a=*q.actor;
        if (!a.regular || a.regular>a.count || a.count>32) return UnitMotion::Unsupported;
        UnitRequests::Keys* cues[32]={};
        bool pending=false, animated=false;
        for (UINT i=0;i<a.regular;++i) {
            if (!a.nif[i] || !a.kfm[i]) return UnitMotion::Unsupported;
            if (!*a.kfm[i]) {
                if (exact) continue;
                return UnitMotion::Unsupported;
            }
            animated=true;
            UnitRequests::Key key={path(a.nif[i]),path(a.kfm[i])};
            auto it=resolve(key,nullptr);
            if (it==catalog.end() && !requests.pending.count(key)) return UnitMotion::Unsupported;
            auto entry=missionKeys.try_emplace(key);
            auto& keys=entry.first->second;
            if (entry.second) requests.requestKeys(keys,key,UnitRequests::Mission);
            if (!q.tiles) continue;
            if (!keys.path.empty()) keys.load(key);
            if (!keys.path.empty() || it==catalog.end()) pending=true;
            cues[i]=&keys;
        }
        if (!animated) return UnitMotion::NoClip;
        if (!q.tiles || pending) return UnitMotion::Loading;
        Stack next;
        if (!start || !duration || !events || !prepare(d,q,next)) return UnitMotion::Unsupported;
        float seconds=0;
        for (UINT i=0;i<a.regular;++i) {
            auto& f=next.figures[i];
            auto& m=*f.model;
            int clip=cues[i] ? m.action(category) : -1;
            // The legacy caller substitutes a fidget for a missing activation.
            // Button actions on their own clock require the requested KF.
            if (clip>=0 && m.clips[clip].code%1000!=category) clip=-1;
            if (!exact && clip<0 && category==15) {
                clip=m.action(1);
                if (clip>=0 && m.clips[clip].code%1000!=1) clip=-1;
            }
            if (clip<0) {
                // Some mixed settler groups have an idle-only companion.
                f.data.rate=0;
                f.data.row=-1;
                continue;
            }
            const float length=m.clips[clip].seconds;
            if (!(length>0 && length<=60)) continue;
            seconds=(std::max)(seconds,length);
            // Use the GPU's existing non-looping KF path at authored speed.
            auto& v=f.data;
            v.rounds=-1;
            v.row=clipRow(m,clip);
            v.ticks=1.f/length;
            v.hit=v.turn=v.fadeIn=v.fadeOut=0;
            v.segments=1;
            f.trail=nullptr;
            if (std::find(cues,cues+i,cues[i])==cues+i)
                emit(*events,next,f,clip,0,1000.f*length,1,0,0,0,cues[i]);
        }
        if (!seconds) { drop(next); return exact ? UnitMotion::NoClip : UnitMotion::Unsupported; }
        std::stable_sort(events->cues,events->cues+events->count,[](const auto& a,const auto& b){
            return a.milliseconds<b.milliseconds;
        });
        next.start=*start=GetTickCount();
        next.duration=*duration=(std::max)(1u,UINT(1000*seconds+.5f));
        for (auto& f:next.figures) {
            auto& v=f.data;
            v.start=float(next.start&65535)*.001f;
            if (v.rounds==-1) { v.rate=1000.f/next.duration; v.ticks*=seconds; }
            else { v.rate=0; v.row=-1; v.x=next.path[0].x; v.y=next.path[0].y; }
        }
        install(next);
        return UnitMotion::Started;
    }

    bool special(IDirect3DDevice9* d,UnitMotion::SpecialMode mode,const UnitMotion::Request& q,
                 UnitMotion::Events* events,unsigned* start,unsigned* duration) {
        const auto& a=*q.actor;
        if (mode==UnitMotion::Warm) {
            const UnitRequests::Key key={path(a.nif[0]),path(a.kfm[0])};
            auto it=resolve(key,nullptr);
            if (it==catalog.end() || it->second.keys.path.empty()) {
                UnitRequests::Keys keys;
                requests.requestKeys(it==catalog.end() ? keys : it->second.keys,key);
            }
            return true;
        }
        const bool dropTroops=mode==UnitMotion::Parachute;
        Stack next;
        if (!start || !duration || !prepare(d,q,next)) return false;
        if (next.figures.empty()) { drop(next); return false; }
        DWORD length=0;
        // Space out the landings without stretching the KF descent.
        const float last=dropTroops ? float(next.figures.size()-1) : 0;
        const float stagger=(std::min)(.4f,1.f/(std::max)(1.f,last));
        float delay=0;
        for (auto& f:next.figures) {
            auto& m=*f.model;
            const int action=m.action(dropTroops ? 42 : 10);
            if (action<0 || (dropTroops && m.clips[action].code%1000!=42)) { drop(next); return false; }
            const int ignition=dropTroops ? -1 : m.action(71);
            const float lead=ignition<0 ? 0 : m.clips[ignition].seconds;
            const float seconds=lead+m.clips[action].seconds+last*stagger;
            if (!(seconds>0 && seconds<=60)) { drop(next); return false; }
            auto& v=f.data;
            v.rounds=-float(mode);
            v.row=clipRow(m,action);
            v.strike=clipRow(m,ignition);
            v.hit=lead/seconds;
            v.fadeIn=v.fadeOut=v.turn=0;
            v.segments=1;
            f.trail=f.shadow=nullptr;
            if (dropTroops) {
                v.ticks=seconds/m.clips[action].seconds;
                v.hit=delay/seconds;
                delay+=stagger;
            } else {
                v.dx=v.dy=0;
                v.c=a.scale[0]; v.s=0;
                const float dx=next.path[1].x-next.path[0].x,dy=next.path[1].y-next.path[0].y;
                v.approach=sqrtf(dx*dx+dy*dy);
            }
            if (&f==&next.figures.front()) {
                length=(std::max)(1u,UINT(seconds*1000+.5f));
                if (dropTroops && events) {
                    if (!m.keys.path.empty()) m.keys.load({path(a.nif[0]),path(a.kfm[0])});
                    emit(*events,next,f,action,0,1000.f*m.clips[action].seconds,1,0,0,0);
                }
            }
        }
        next.start=*start=GetTickCount();
        next.duration=*duration=length;
        for (auto& f:next.figures) {
            f.data.start=float(next.start&65535)*.001f;
            f.data.rate=1000.f/length;
        }
        install(next);
        return true;
    }

    // Use the same combat sidecars and DefaultTo variants as a ranged round.
    // The XML path still owns the strike and the transition back to fortified.
    UnitMotion::ActionResult bombard(IDirect3DDevice9* d,const UnitMotion::Request& q,
                                      UnitMotion::Events& events,unsigned& start,bool pillage) {
        const auto& a=*q.actor;
        if (!a.regular || a.regular>a.count || a.count>32 || !a.sequence.count
            || a.sequence.count>32 || (!pillage && a.sequence.entries[0].code!=32)) return UnitMotion::Unsupported;
        if (pillage) {
            // BtS selects a variant before MELEE_FORTIFY, MELEE_STRIKE.
            const auto* end=a.sequence.entries+a.sequence.count;
            const auto* first=std::find_if(a.sequence.entries,end,[](const auto& e){return e.code<1000;});
            if (first==end || first->code!=20 || first+1==end || first[1].code!=22)
                return UnitMotion::Unsupported;
        }
        Stack next;
        if (!prepare(d,q,next)) {
            for (UINT i=0;i<a.regular;++i)
                if (a.nif[i] && a.kfm[i] && requests.pending.count({path(a.nif[i]),path(a.kfm[i])}))
                    return UnitMotion::Loading;
            return UnitMotion::Unsupported;
        }
        bool strike=false;
        UINT meleeHit=0;
        // The native crew deploys first, then releases the shot. Do not
        // synthesize that pose on a rig where DefaultTo resolves elsewhere.
        auto& seq=next.sequence;
        const Model& lead=*next.figures.front().model;
        const int deploy=lead.action(30);
        const bool setup=!pillage && (a.style[0].mechanical&UnitMotion::Siege) && deploy>=0
            && lead.clips[deploy].code%1000==30 && seq.count<32
            && 1000*lead.clips[deploy].seconds+700<q.milliseconds;
        if (setup) {
            for (UINT k=seq.count;k>0;--k) seq.entries[k]=seq.entries[k-1];
            ++seq.count;
            seq.entries[0]={30,0};
        }
        UINT firstCue[32];
        for (UINT i=0;i<a.regular;++i) {
            firstCue[i]=events.count;
            auto& f=next.figures[i];
            auto& m=*f.model;
            // Execute the XML operators once so the KF keys and the pose
            // use the same variant and the actual end of the ready clip.
            const auto now=GetTickCount64();
            if (pillage) advance(next,f,now);
            const int clip=m.action(pillage ? 22 : 32,f.variant);
            if (clip<0) continue;
            if (!m.keys.path.empty()) {
                m.keys.load({path(a.nif[i]),path(a.kfm[i] ? a.kfm[i] : "")});
                if (!m.keys.path.empty()) { drop(next); return UnitMotion::Loading; }
            }
            // Each muzzle has its own position. Play a shared sound only
            // once per animation and timestamp, even for a whole battery.
            const UINT first=firstCue[i];
            const auto& keys=m.keys;
            const float stagger=setup && a.regular>1 ? 240.f*i/(a.regular-1) : 0;
            float begin=pillage ? float(f.idleEnd-DWORD(now)) : stagger;
            if (begin>=q.milliseconds) continue;
            if (setup) {
                const float ms=1000*lead.clips[deploy].seconds;
                emit(events,next,f,m.action(30),begin,ms,1,0,0,0,&keys);
                begin+=ms;
                if (stagger) f.idleEnd=GetTickCount()+DWORD(stagger);
            }
            strike=true;
            emit(events,next,f,clip,begin,q.milliseconds-begin,1,0,0,0,&keys);
            if (pillage && !meleeHit && m.clips[clip].code%1000==22) {
                // RangedDeathTime is unrelated to the melee swing. Estimate
                // contact inside the actual strike, after the ready pose.
                const float window=(std::min)(1000.f*m.clips[clip].seconds,q.milliseconds-begin);
                meleeHit=UINT(begin+window*.46f+.5f);
                for (UINT j=first;j<events.count;++j) {
                    const auto& cue=events.cues[j];
                    if (!strncmp(cue.tag,"AS3D_UN_SWING",13) || !strncmp(cue.tag,"EFFECT_",7))
                        meleeHit=(std::max)(meleeHit,cue.milliseconds);
                }
            }
            UINT keep=first;
            for (UINT j=first;j<events.count;++j) {
                const auto& cue=events.cues[j];
                if (!strncmp(cue.tag,"AS3D_",5) && std::any_of(events.cues,events.cues+first,
                    [&](const auto& x){return x.milliseconds==cue.milliseconds && !strcmp(x.tag,cue.tag);})) continue;
                events.cues[keep++]=cue;
            }
            events.count=keep;
        }
        if (!strike) { drop(next); return UnitMotion::NoClip; }
        start=next.start=GetTickCount();
        if (!pillage) launchProjectiles(d,next,events,firstCue,a.regular);
        if (meleeHit && events.count<events.capacity) {
            auto& hit=events.cues[events.count++];
            hit={};
            hit.milliseconds=meleeHit;
            strcpy_s(hit.tag,"MELEE_HIT");
        }
        if (setup && events.count<events.capacity) {
            bool hasProjectile=false;
            for (UINT i=0;i<events.count;++i)
                if (!strncmp(events.cues[i].tag,"PROJECTILE_",11)) hasProjectile=true;
            if (!hasProjectile) {
                auto& hit=events.cues[events.count++];
                hit={};
                hit.milliseconds=UINT(1000*(lead.clips[deploy].seconds+a.style[0].deathDelay)+.5f);
                strcpy_s(hit.tag,"PROJECTILE_HIT");
            }
        }
        std::stable_sort(events.cues,events.cues+events.count,[](const auto& a,const auto& b){
            return a.milliseconds<b.milliseconds;
        });
        install(next);
        return UnitMotion::Started;
    }

    bool move(IDirect3DDevice9* d,const void* key,const UnitMotion::Request* q,
              UnitMotion::Events* events,unsigned* start,UnitBuffers::MotionLog* log) {
        if (!q) {
            const auto it=active.find(key);
            if (it!=active.end()) rememberExit(it->second);
            erase(key);
            return true;
        }
        Stack next;
        if (!prepare(d,*q,next,log)) return false;
        if (log) log->mark("pose");
        if (start) *start=next.start;
        const bool run=!next.flyby.action && !next.sequence.count;
        if (run && fx.open(d,requests.root))
            for (auto& f:next.figures) if (f.tread) f.trail=nullptr;
        if (log) log->mark("effects");
        install(next);
        if (log) log->mark("install");
        if (run) {
            const auto& stack=active.at(q->actor->key);
            for (UINT i=0;i<stack.figures.size() && i<q->actor->count;++i) {
                const auto& f=stack.figures[i];
                if (f.role) continue;
                runKeys(i ? nullptr : events,stack,*q->actor,f,i,0,float(stack.duration),-f.data.frame,false,log);
                if (!f.tread || !fx.atlas) continue;
                const auto& v=f.data;
                const float scale=sqrtf(v.c*v.c+v.s*v.s);
                const float width=step*f.style.width*scale;
                // The plot pivot is inside the hull. The first imprint
                // belongs under the rear of the moving tracks.
                const float rear=.48f*scale*f.model->h.span;
                for (UINT j=1;j<stack.path.size();++j) {
                    const auto& a=stack.path[j-1];
                    const auto& b=stack.path[j];
                    const float dx=b.x-a.x,dy=b.y-a.y;
                    const float length=sqrtf(dx*dx+dy*dy);
                    if (!(length>0)) continue;
                    const float side=v.dx/length,back=(rear+v.dy)/length;
                    const float span=stack.duration/float(stack.path.size()-1);
                    fx.emit(stack.owner,f.tread,stack.start+DWORD((j-1)*span),
                        .5f*(a.x+b.x)-dx*back-dy*side,.5f*(a.y+b.y)-dy*back+dx*side,
                        .5f*(a.slot+b.slot),atan2f(dx,-dy),
                        nullptr,width,step*length,f.style.delay,f.style.falloff,span*.001f);
                }
            }
        }
        if (log) log->mark("keys");
        return true;
    }

    bool selectPortrait(IDirect3DDevice9* d,const UnitMotion::Preview* p) {
        portrait=nullptr;
        if (!p || !p->nif || !*p->nif || !p->kfm || !std::isfinite(p->scale) || p->scale==0 ||
            p->x<0 || p->y<0 || p->width<=0 || p->height<=0 || failed || !open()) return false;
        const UnitRequests::Key key={(p->view==UnitMotion::AirView ? "@air/" : "")+path(p->nif),path(p->kfm)};
        auto it=resolve(key,nullptr);
        if (it==catalog.end() || !upload(d,it->second) || !portraitShaders(d)) return false;
        portrait=&it->second;
        portraitPivot.select(requests,key,portrait->sample,portrait->keel);
        portraitView={DWORD(p->x),DWORD(p->y),DWORD(p->width),DWORD(p->height),0.f,1.f};
        portraitScale=180.f*fabsf(p->scale); // UnitArt encodes positions in plot widths.
        portraitColor[0]=p->r; portraitColor[1]=p->g; portraitColor[2]=p->b;

        // BtS uses a 45 degree diagonal FOV and frames 70 world units
        // vertically at the target. The GUI passes a zoom of one.
        const float w=float(p->width),h=float(p->height);
        const float focal=sqrtf(w*w+h*h)/tanf(22.5f*.017453293f);
        const float fx=focal/w,fy=focal/h,distance=35.f*fy;
        const bool sea=p->view==UnitMotion::SeaView,air=p->view==UnitMotion::AirView;
        const float yaw=(sea ? -20.f : air ? -30.f : 30.f)*.017453293f;
        const float pitch=(sea ? 15.f : air ? 30.f : 0.f)*.017453293f;
        const float sy=sinf(yaw),cy=cosf(yaw),sp=sinf(pitch),cp=cosf(pitch);
        const float target=sea ? 10.f : 28.f;
        const float dz=(air ? 28.f : .1f)-target;
        const float z=5000.f/(5000.f-5.f);
        const float projection[]={
             cy*fx,   -sy*fx,    0,    0,
             sy*sp*fy, cy*sp*fy, cp*fy,cp*fy*dz,
             sy*cp*z,  cy*cp*z, -sp*z, z*(distance-sp*dz-5.f),
             sy*cp,    cy*cp,   -sp,   distance-sp*dz};
        memcpy(portraitMatrix,projection,sizeof(projection));
        return true;
    }

    bool portraitShaders(IDirect3DDevice9* d) {
        if ((!decl && !create(d)) || !ps) return false;
        if (!portraitDecl) {
            // Only the five vertex elements of the mesh are needed.
            D3DVERTEXELEMENT9 mesh[6];
            std::copy(elements,elements+5,mesh);
            mesh[5]=D3DDECL_END();
            if (FAILED(d->CreateVertexDeclaration(mesh,&portraitDecl))) return false;
        }
        return portraitVS || SUCCEEDED(d->CreateVertexShader(reinterpret_cast<const DWORD*>(unitPortraitVS),&portraitVS));
    }

    void drawPortrait(IDirect3DDevice9* d,const D3DVIEWPORT9& saved) {
        const auto& v=portraitView;
        if (!portrait || failed ||
            v.X+v.Width>saved.Width || v.Y+v.Height>saved.Height ||
            !portraitShaders(d) || !upload(d,*portrait)) return;
        portraitPivot.update();
        Model& m=*portrait;
        if (FAILED(d->SetViewport(&v)) ||
            FAILED(d->Clear(0,nullptr,D3DCLEAR_ZBUFFER,0,1.f,0))) return;
        const float clock[]={float(GetTickCount()%64000)/64000.f,1.f/m.rows,float(m.h.grid),portraitScale};
        const DWORD sampler=D3DVERTEXTEXTURESAMPLER1;
        d->SetVertexDeclaration(portraitDecl);
        d->SetVertexShader(portraitVS);
        d->SetPixelShader(ps);
        d->SetVertexShaderConstantF(0,portraitMatrix,4);
        d->SetVertexShaderConstantF(10,clock,1);
        d->SetVertexShaderConstantF(13,portraitColor,1);
        d->SetVertexShaderConstantF(14,portraitPivot.offset,1);
        d->SetPixelShaderConstantF(0,sun[0],3);
        d->SetTexture(sampler,m.poses);
        d->SetTexture(1,m.atlas);
        d->SetStreamSourceFreq(0,1);
        d->SetStreamSource(0,m.vb,0,40);
        d->SetIndices(m.ib);
        d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,m.h.vertices,0,m.h.indices/3);
    }

    void render(IDirect3DDevice9* d,const float* clip,const MapSurface& surface) {
        if (groups.empty() || failed || (!decl && !create(d))) return;
        const MapHeights& field=surface.field;
        const float grid[]={float(width),float(height),step,surface.borders.coast.sea};
        const float inv[]={field.tw ? 1.f/field.tw : 0,field.th ? 1.f/field.th : 0,
                           wrap&1?1.f:0.f,wrap&2?1.f:0.f};
        if (!timers.empty()) runTimers();
        const DWORD now=GetTickCount();
        const float mode[]={surface.texture && field.valid(width,height) ? 1.f : 0.f,
                            float(now&65535)*.001f,0,float(now>>16)};
        // New orders upload their paths immediately. Only a lost device
        // invalidates the rows of orders that are already in flight.
        if (restorePaths) {
            for (const auto& item:active)
                if (item.second.route>=0 && !sendPath(d,item.second)) { failed=true; return; }
            restorePaths=false;
        }
        const DWORD z=D3DVERTEXTEXTURESAMPLER0;
        if (FAILED(d->SetVertexDeclaration(decl)) || FAILED(d->SetVertexShader(vs)) || FAILED(d->SetPixelShader(ps)) ||
            FAILED(d->SetVertexShaderConstantF(0,clip,4)) || FAILED(d->SetVertexShaderConstantF(7,grid,1)) ||
            FAILED(d->SetVertexShaderConstantF(8,inv,1)) || FAILED(d->SetTexture(z,field.terrain)) || FAILED(d->SetTexture(z+2,routes)) ||
            FAILED(d->SetVertexShaderConstantF(12,mode,1)) || FAILED(d->SetPixelShaderConstantF(0,sun[0],3)) ||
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
        d->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE);
        d->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA);
        d->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
        d->SetRenderState(D3DRS_BLENDOP,D3DBLENDOP_ADD);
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
        bool cull=false;
        for (Model* m:groups) {
            Group& g=m->group;
            // Sail panels and tank skirts have opposing faces with separate
            // normals at identical depths. Drawing both makes them flicker.
            const auto& style=g.members.front()->style;
            const auto* tread=g.members.front()->tread;
            const bool hull=(style.belowWater && style.exchange!=0) ||
                (tread && !strcmp(tread,"art/shared/tanktread.dds"));
            if (cull!=hull) {
                cull=hull;
                d->SetRenderState(D3DRS_CULLMODE,cull ? D3DCULL_CW : D3DCULL_NONE);
            }
            if (!upload(d,*m) || !g.upload(d)) { failed=true; return; }
            const float anim[]={float(now%64000)*(6.2831853f/64000.f),1.f/m->rows,float(m->h.grid),zoom};
            if (FAILED(d->SetVertexShaderConstantF(10,anim,1)) ||
                FAILED(d->SetTexture(1,m->atlas)) || FAILED(d->SetTexture(z+1,m->poses)) ||
                FAILED(d->SetStreamSource(0,m->vb,0,40)) || FAILED(d->SetIndices(m->ib)) ||
                FAILED(d->SetStreamSource(1,g.vb,0,sizeof(Instance))) ||
                FAILED(d->SetStreamSourceFreq(0,D3DSTREAMSOURCE_INDEXEDDATA|UINT(g.members.size()))) ||
                FAILED(d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,m->h.vertices,0,m->h.indices/3))) {
                failed=true; return;
            }
        }
        if (cull) d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE);
        fx.draw(d,requests.root,now,sun[0]);
        if (marks.marks.empty()) return;
        d->SetStreamSourceFreq(1,D3DSTREAMSOURCE_INSTANCEDATA|1);
        d->SetVertexDeclaration(markDecl);
        d->SetVertexShader(markVS);
        d->SetPixelShader(markPS);
        d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE);
        for (auto& pass:stamps) for (auto& entry:pass) {
            Group& g=entry.second;
            if (g.members.empty()) continue;
            auto mark=entry.first;
            if (g.upload(d) && mark->bind(d) &&
                SUCCEEDED(d->SetStreamSource(1,g.vb,0,sizeof(Instance))) &&
                SUCCEEDED(d->SetStreamSourceFreq(0,D3DSTREAMSOURCE_INDEXEDDATA|UINT(g.members.size()))))
                d->DrawIndexedPrimitive(D3DPT_TRIANGLELIST,0,0,UINT(mark->points.size()),0,UINT(mark->points.size()/3));
        }
    }
};
