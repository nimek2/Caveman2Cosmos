#pragma once
#include "ArtFiles.h"
#include <atomic>
#include <map>
#include <deque>
#include <set>
#include <vector>

// Native FPK sections and the renderer's already converted payloads share
// the same read-only reader. No archive cursor, engine object or D3D call
// crosses onto an I/O worker.
namespace FastArt {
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
        ~View() { if (base) UnmapViewOfFile(base); }
        bool map(const Block& b) {
            if (base) { UnmapViewOfFile(base); base=ptr=nullptr; }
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
    static std::vector<Block> archives;
    static std::shared_ptr<Index> directory;

    // Bound concurrent transient mappings on x86 to a single reader. The
    // pool thread exits as soon as the queue is empty. It never waits for
    // the presentation thread, even during a map switch or a device reset.
    using Task=std::pair<LPTHREAD_START_ROUTINE,void*>;
    static SRWLOCK lock=SRWLOCK_INIT;
    static std::deque<Task> tasks;
    static DWORD WINAPI drain(void*) {
        AcquireSRWLockExclusive(&lock);
        while (!tasks.empty()) {
            Task task=tasks.front();
            ReleaseSRWLockExclusive(&lock);
            task.first(task.second);
            AcquireSRWLockExclusive(&lock);
            tasks.pop_front();
        }
        ReleaseSRWLockExclusive(&lock);
        return 0;
    }
    static bool enqueue(LPTHREAD_START_ROUTINE function,void* arg) {
        AcquireSRWLockExclusive(&lock);
        bool ok=false;
        try {
            tasks.emplace_back(function,arg);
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
    static void index(Index& records,const Block& archive,bool cooked) {
        if (!archive) return;
        Reader file;
        file.block=archive;
        BYTE h[9]; UINT count;
        if (!file.read(h,9) || memcmp(h,"\4\0\0\0FPK_",8) || !file.read(&count,4) || count>200000) return;
        for (UINT i=0;i<count;++i) {
            char path[1024];
            UINT n,info[4];
            if (!file.read(&n,4) || !n || n>sizeof(path) ||
                !file.read(path,(n+3)&~3u) || !file.read(info,16)) return;
            if (n<4 || (!cooked && info[2]>65536)) continue;
            for (UINT j=0;j<n;++j) path[j]=char(BYTE(path[j])-1);
            if (!cooked && _strnicmp(path+n-4,".kfm",4)) continue;
            Block b=archive.slice(info[3],info[2]);
            if (b) records[normal(std::string(path,n))]=b;
        }
    }
    struct Init {
        std::vector<Block> inputs;
        std::wstring root,mod;
        std::shared_ptr<Index> output;
        std::atomic<bool> ready{false};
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
    static DWORD WINAPI prepare(void* arg) {
        std::unique_ptr<std::shared_ptr<Init>> holder(static_cast<std::shared_ptr<Init>*>(arg));
        auto& job=**holder;
        // Mod archives are registered first. Iterate backwards so they win.
        auto result=std::make_shared<Index>();
        for (auto i=job.inputs.rbegin();i!=job.inputs.rend();++i) index(*result,*i,false);
        // With the FPK RAM option off, use a private read-only view of the
        // same archives. The game never has to resolve a path for us.
        if (job.inputs.empty()) {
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
                for (const auto& path:paths) index(*result,open(path),false);
            }
        }
        auto packed=open(job.root+L"d3d9.fpk");
        if (packed) index(*result,packed,true);
        ArtFiles::files(job.root+L"C2CMap*.bin",[&](const WIN32_FIND_DATAW& f) {
            const std::wstring name=f.cFileName;
            const auto key=normal(std::string(name.begin(),name.end()));
            if (!result->count(key)) {
                auto b=open(job.root+name);
                if (b) result->emplace(key,b);
            }
        });
        job.output=result;
        job.ready.store(true,std::memory_order_release);
        for (const auto& entry:*result)
            if (!entry.first.compare(0,6,"c2cmap")) warm(entry.second);
        return 0;
    }
    static void start(bool on) {
        enabled=on;
        if (!on) { loading.reset(); directory.reset(); return; }
        if (loading || directory) return;
        auto job=std::make_shared<Init>();
        job->inputs=archives;
        job->root=ArtFiles::folder(nullptr);
        if (HMODULE mod=GetModuleHandleW(L"CvGameCoreDLL.dll")) job->mod=ArtFiles::folder(mod);
        auto p=new std::shared_ptr<Init>(job);
        if (enqueue(prepare,p)) loading=job;
        else delete p;
    }
    static Block find(const std::string& name) {
        if (!enabled) return {};
        if (loading && loading->ready.load(std::memory_order_acquire)) {
            directory=loading->output;
            loading.reset();
        }
        if (!directory) return {};
        const auto it=directory->find(name);
        return it!=directory->end() ? it->second : Block{};
    }
}
