#pragma once
#include "ArtFiles.h"
#include "UnitRequests.h"
#include <atomic>
#include <memory>
#include <map>
#include <deque>
#include <set>
#include <vector>

// Native FPK sections and the renderer's already converted payloads share
// the same read-only reader. No archive cursor, engine object or D3D call
// crosses onto an I/O worker.
namespace FastArt {
    // A mounted archive can be reached through a junction. File identity
    // lets the worker reuse the exact section while preserving mod priority.
    using FileId=std::pair<DWORD,UINT64>;
    static FileId identify(HANDLE file) {
        BY_HANDLE_FILE_INFORMATION info;
        if (!GetFileInformationByHandle(file,&info)) return {};
        return {info.dwVolumeSerialNumber,(UINT64(info.nFileIndexHigh)<<32)|info.nFileIndexLow};
    }
    struct Section {
        HANDLE handle=nullptr;
        UINT64 bytes=0;
        ~Section() { if (handle) CloseHandle(handle); }
    };
    using Storage=std::shared_ptr<Section>;
    struct Block {
        Storage section;
        UINT64 first=0,bytes=0;
        explicit operator bool() const { return section!=nullptr; }
        Block slice(UINT64 start,UINT64 count) const {
            if (!section || start>bytes || !count || count>bytes-start) return {};
            return {section,first+start,count};
        }
    };
    static Block open(HANDLE file) {
        LARGE_INTEGER size;
        if (file==INVALID_HANDLE_VALUE || !GetFileSizeEx(file,&size) || size.QuadPart<=0) return {};
        auto s=std::make_shared<Section>();
        s->handle=CreateFileMappingW(file,nullptr,PAGE_READONLY,0,0,nullptr);
        if (!s->handle) return {};
        s->bytes=UINT64(size.QuadPart);
        return {s,0,s->bytes};
    }
    static Block open(const std::wstring& path) {
        HANDLE f=CreateFileW(path.c_str(),GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_DELETE,nullptr,
                             OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
        if (f==INVALID_HANDLE_VALUE) return {};
        Block b=open(f);
        CloseHandle(f);
        return b;
    }
    struct View {
        const BYTE* base=nullptr;
        const BYTE* ptr=nullptr;
        UINT length=0;
        View()=default;
        View(const View&)=delete;
        void reset() {
            if (base) UnmapViewOfFile(base);
            base=ptr=nullptr;
            length=0;
        }
        ~View() { reset(); }
        bool map(const Block& b) {
            reset();
            if (!b || !b.bytes || b.bytes>8*1024*1024) return false;
            const UINT skip=UINT(b.first&65535);
            base=static_cast<const BYTE*>(MapViewOfFile(b.section->handle,FILE_MAP_READ,
                DWORD(b.first>>32),DWORD(b.first)-skip,SIZE_T(b.bytes)+skip));
            if (!base) return false;
            ptr=base+skip;
            length=UINT(b.bytes);
            return true;
        }
        const BYTE* data() const { return ptr; }
        UINT size() const { return length; }
        BYTE operator[](UINT i) const { return ptr[i]; }
    };
    struct Reader {
        Block block;
        View window;
        UINT64 pos=0,start=0;
        DWORD tell() const { return DWORD(pos); }
        bool seek(DWORD n) { if (n>block.bytes) return false; pos=n; return true; }
        Block take(UINT n) {
            const Block part=block.slice(pos,n);
            if (part) pos+=n;
            return part;
        }
        bool read(void* dest,UINT n) {
            if (n>block.bytes-pos) return false;
            while (n) {
                if (!window.ptr || pos-start>=window.length) {
                    start=pos;
                    if (!window.map(block.slice(pos,(std::min)(block.bytes-pos,UINT64(1024*1024))))) return false;
                }
                const UINT at=UINT(pos-start),take=(std::min)(n,window.length-at);
                memcpy(dest,window.ptr+at,take);
                dest=static_cast<BYTE*>(dest)+take;
                pos+=take; n-=take;
            }
            return true;
        }
    };
    static void missing(const std::string& what) {
        // Called from the render thread only. Also works with BtS logging off.
        static std::set<std::string> seen;
        if (!seen.insert(what).second) return;
        const auto path=ArtFiles::folder(nullptr)+L"d3d9.missing.log";
        HANDLE f=CreateFileW(path.c_str(),FILE_APPEND_DATA,FILE_SHARE_READ,nullptr,OPEN_ALWAYS,0,nullptr);
        if (f==INVALID_HANDLE_VALUE) { OutputDebugStringA(what.c_str()); return; }
        DWORD done;
        const auto line=std::to_string(GetCurrentProcessId())+" "+what+"\r\n";
        WriteFile(f,line.data(),DWORD(line.size()),&done,nullptr);
        CloseHandle(f);
    }
    // The optional read-only companion FPK contains unchanged .bin/.unt
    // blocks. It lives outside Assets so BtS never indexes these resources.
    using Index=std::map<std::string,Block>;
    using Archives=std::map<FileId,Block>;
    static Archives archives;

    // Bound concurrent transient mappings on x86 to a single reader. The
    // pool thread exits as soon as the queue is empty. It never waits for
    // the presentation thread, even during a map switch or a device reset.
    using Task=std::pair<LPTHREAD_START_ROUTINE,void*>;
    static SRWLOCK lock=SRWLOCK_INIT;
    static std::deque<Task> tasks;
    static CONDITION_VARIABLE finished=CONDITION_VARIABLE_INIT;
    static bool complete(const std::atomic<bool>& done) {
        if (done.load(std::memory_order_acquire)) return true;
        AcquireSRWLockExclusive(&lock);
        while (!done.load(std::memory_order_acquire))
            if (!SleepConditionVariableSRW(&finished,&lock,INFINITE,0)) break;
        ReleaseSRWLockExclusive(&lock);
        return done.load(std::memory_order_acquire);
    }
    static DWORD WINAPI drain(void*) {
        AcquireSRWLockExclusive(&lock);
        while (!tasks.empty()) {
            Task task=tasks.front();
            ReleaseSRWLockExclusive(&lock);
            task.first(task.second);
            AcquireSRWLockExclusive(&lock);
            tasks.pop_front();
            WakeAllConditionVariable(&finished);
        }
        ReleaseSRWLockExclusive(&lock);
        return 0;
    }
    static bool enqueue(LPTHREAD_START_ROUTINE function,void* arg,bool urgent=false) {
        AcquireSRWLockExclusive(&lock);
        bool ok=false;
        try {
            if (urgent && !tasks.empty()) tasks.emplace(tasks.begin()+1,function,arg);
            else tasks.emplace_back(function,arg);
            ok=tasks.size()>1 || QueueUserWorkItem(drain,nullptr,WT_EXECUTEDEFAULT);
            if (!ok) tasks.pop_back();
        } catch (...) { ok=false; }
        ReleaseSRWLockExclusive(&lock);
        return ok;
    }
    static bool enabled;
    static std::string normal(std::string name) {
        for (char& ch:name) {
            if (ch=='\\') ch='/';
            if (ch>='A' && ch<='Z') ch+='a'-'A';
        }
        return name;
    }
    static bool index(Index& records,const Block& archive,bool cooked) {
        if (!archive) return false;
        Reader file;
        file.block=archive;
        BYTE h[9]; UINT count;
        if (!file.read(h,9) || memcmp(h,"\4\0\0\0FPK_",8) || !file.read(&count,4) || count>200000) return false;
        for (UINT i=0;i<count;++i) {
            char path[1024];
            UINT n,info[4];
            if (!file.read(&n,4) || !n || n>sizeof(path) ||
                !file.read(path,(n+3)&~3u) || !file.read(info,16)) return false;
            if (n<4 || (!cooked && info[2]>65536)) continue;
            for (UINT j=0;j<n;++j) path[j]=char(BYTE(path[j])-1);
            if (!cooked && _strnicmp(path+n-4,".kfm",4)) continue;
            Block b=archive.slice(info[3],info[2]);
            if (!b && cooked) return false;
            if (b) records[normal(std::string(path,n))]=b;
        }
        if (cooked)
            for (const auto& item:records)
                if (item.second.first<file.pos) return false;
        return true;
    }
    struct Init {
        Archives inputs;
        std::wstring root,mod;
        // Publish both directories together before prefetching the large blocks.
        Index models;
        std::wstring unitRoot;
        std::set<std::string> looseUnits;
        bool packedUnits=false;
        Index animations;
        HANDLE indexed=CreateEventW(nullptr,TRUE,FALSE,nullptr);
        std::atomic<bool> published{false};
        void publish() {
            published.store(true,std::memory_order_release);
            SetEvent(indexed);
        }
        ~Init() { if (indexed) CloseHandle(indexed); }
    };
    static std::shared_ptr<Init> loading;
    // Ask Windows to read ahead on the worker. No permanent CPU-side
    // model copy and at most one MiB of extra mapped VA per reader.
    static void warm(const Block& b) {
        struct Range { void* address; SIZE_T bytes; };
        using Prefetch=BOOL (WINAPI*)(HANDLE,ULONG_PTR,Range*,ULONG);
        static const auto prefetch=reinterpret_cast<Prefetch>(
            GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"PrefetchVirtualMemory"));
        if (!prefetch) return;
        View window;
        for (UINT64 i=0;i<b.bytes;i+=1024*1024) {
            if (!window.map(b.slice(i,(std::min)(UINT64(1024*1024),b.bytes-i)))) return;
            Range range={const_cast<BYTE*>(window.ptr),window.length};
            if (!prefetch(GetCurrentProcess(),1,&range,0)) return;
        }
    }
    // Little-endian offsets. Explicit words avoid tail padding on x86.
    struct UnitEntry { char nif[256],kfm[256]; UINT low,high,bytes; };
    static bool validAnimation(const std::string& key) {
        return key.size()>4 && key.compare(key.size()-4,4,".kfm")==0 && key.front()!='/' &&
            key.find(':')==std::string::npos && key.find("..")==std::string::npos;
    }
    static Block archive(const std::wstring& path,const Archives& inputs) {
        HANDLE file=CreateFileW(path.c_str(),GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_DELETE,nullptr,
                                OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
        if (file==INVALID_HANDLE_VALUE) return {};
        const auto it=inputs.find(identify(file));
        Block block=it!=inputs.end() ? it->second : open(file);
        CloseHandle(file);
        return block;
    }
    static void animations(Init& job,const Block& units) {
        // A legacy UNT2 catalogue may also reference loose KFM overrides.
        // Keep the converter's archive order and check only referenced names.
        std::set<std::string> keys;
        if (units) {
            Reader file;
            file.block=units;
            struct { char magic[4]; UINT count; } h;
            if (file.read(&h,sizeof(h)) && !memcmp(h.magic,"UNT2",4) && h.count<=32768) {
                UnitEntry e;
                for (UINT i=0;i<h.count && file.read(&e,sizeof(e));++i) {
                    if (e.kfm[255]) continue;
                    auto key=normal(e.kfm);
                    if (validAnimation(key)) keys.insert(key);
                }
            }
        }
        for (const auto& folder:{job.root+L"..\\Assets\\",job.root+L"..\\Warlords\\Assets\\",
                                job.root+L"Assets\\",job.mod}) {
            if (folder.empty()) continue;
            std::vector<std::wstring> paths;
            ArtFiles::files(folder+L"*.fpk",[&](const WIN32_FIND_DATAW& item) {
                paths.push_back(folder+item.cFileName);
            });
            std::sort(paths.begin(),paths.end(),[](const auto& a,const auto& b) {
                return _wcsicmp(a.c_str(),b.c_str())<0;
            });
            for (const auto& path:paths) index(job.animations,archive(path,job.inputs),false);
            for (const auto& key:keys) {
                const auto path=folder+std::wstring(key.begin(),key.end());
                if (!UnitRequests::exists(path)) continue;
                Block loose=open(path);
                if (loose && loose.bytes<=65536) job.animations[key]=loose;
            }
        }
    }
    static void prepare(Init& job) {
        auto packed=open(job.root+L"d3d9.fpk");
        if (packed && !index(job.models,packed,true)) job.models.clear();
        for (const auto& item:job.models) {
            const auto& name=item.first;
            if (name.size()>10 && !name.compare(0,6,"units/") && !name.compare(name.size()-4,4,".unt")) {
                job.packedUnits=true;
                break;
            }
        }
        ArtFiles::files(job.root+L"C2CMap*.bin",[&](const WIN32_FIND_DATAW& f) {
            const std::wstring name=f.cFileName;
            const auto key=normal(std::string(name.begin(),name.end()));
            if (!job.models.count(key)) {
                auto b=open(job.root+name);
                if (b) job.models.emplace(key,b);
            }
        });
        auto units=open(job.root+L"d3d9.units");
        if (units) job.models.emplace("d3d9.units",units);
        UnitRequests requests;
        requests.configure(job.root.c_str());
        job.unitRoot=requests.root;
        if (!requests.root.empty()) {
            // Keep only names for individual formations. Open their sections
            // on demand to avoid retaining thousands of Windows handles.
            ArtFiles::files(requests.root+L"*.unt",[&](const WIN32_FIND_DATAW& f) {
                const std::wstring name=f.cFileName;
                job.looseUnits.insert(normal(std::string(name.begin(),name.end())));
            });
            for (const std::string name:{"effects.ufx","selection.rng"}) {
                auto b=open(requests.root+std::wstring(name.begin(),name.end()));
                if (b) job.models.emplace("units/"+name,b);
            }
        }
        animations(job,units);
        job.publish();
        // Keep the large files mapped only in bounded windows. Individual
        // formations are prefetched by the same worker when requested.
        for (const auto& entry:job.models)
            if (!entry.first.compare(0,6,"c2cmap")) warm(entry.second);
    }
    static DWORD WINAPI initialize(void* arg) {
        std::unique_ptr<std::shared_ptr<Init>> holder(static_cast<std::shared_ptr<Init>*>(arg));
        auto& job=**holder;
        try {
            prepare(job);
        } catch (...) {
            if (!job.published.load(std::memory_order_relaxed)) {
                job.models.clear();
                job.looseUnits.clear();
                job.animations.clear();
                job.publish();
            }
        }
        return 0;
    }
    static void start(bool on) {
        enabled=on;
        if (!on) { loading.reset(); return; }
        if (loading) return;
        auto job=std::make_shared<Init>();
        if (!job->indexed) return;
        job->inputs=archives;
        job->root=ArtFiles::folder(nullptr);
        if (HMODULE mod=GetModuleHandleW(L"CvGameCoreDLL.dll")) job->mod=ArtFiles::folder(mod);
        auto p=new std::shared_ptr<Init>(job);
        if (enqueue(initialize,p)) loading=job;
        else delete p;
    }
    // The worker never calls the game or D3D. Once published all lookups
    // are immutable, including the KFM directory used by queued requests.
    static const Init* cache() {
        if (!enabled || !loading) return nullptr;
        if (!loading->published.load(std::memory_order_acquire) &&
            WaitForSingleObject(loading->indexed,INFINITE)!=WAIT_OBJECT_0) return nullptr;
        return loading.get();
    }
    static Block lookup(const Index& entries,const std::string& key) {
        const auto it=entries.find(key);
        return it==entries.end() ? Block{} : it->second;
    }
    static Block model(const std::string& name) {
        const auto* data=cache();
        return data ? lookup(data->models,name) : Block{};
    }
}
