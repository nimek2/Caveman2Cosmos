#pragma once
#include <vector>
#include <map>
#include <set>
#include <string>

// Content stays in the x64 worker. The render thread publishes only two
// normalized paths and consumes finished, self-contained UNT2 payloads.
struct UnitRequests {
    using Key=std::pair<std::string,std::string>;
    struct Request { char nif[256],kfm[256]; };
    struct Pending {
        std::wstring stem;
        std::set<const void*> dirty;
    };
    std::wstring root;
    std::map<Key,Pending> pending;
    std::set<Key> failed,unchanged;
    std::set<const void*> ready;
    ULONGLONG nextPoll=0;
    FILETIME changed={};

    void configure(const wchar_t* game) {
        wchar_t path[MAX_PATH];
        const auto n=GetEnvironmentVariableW(L"C2C_UNIT_CACHE",path,MAX_PATH);
        if (n>=MAX_PATH) return;
        std::wstring dir=n ? path : std::wstring(game)+L"d3d9.unitcache";
        DWORD flags=GetFileAttributesW(dir.c_str());
        if (dir.size()<MAX_PATH-32 && flags!=INVALID_FILE_ATTRIBUTES && (flags&FILE_ATTRIBUTE_DIRECTORY))
            root=dir+L"\\";
    }
    static std::wstring name(const Request& request) {
        UINT64 hash=14695981039346656037ULL;
        const BYTE* ptr=reinterpret_cast<const BYTE*>(&request);
        for (UINT i=0;i<sizeof(request);++i) hash=(hash^ptr[i])*1099511628211ULL;
        std::wstring hex(16,L'0');
        for (int i=15;i>=0;--i) {
            hex[i]=L"0123456789abcdef"[hash&15];
            hash>>=4;
        }
        return hex;
    }
    static bool exists(const std::wstring& path) {
        return GetFileAttributesW(path.c_str())!=INVALID_FILE_ATTRIBUTES;
    }
    static bool describe(const Key& key,Request& request) {
        if (key.first.size()>=256 || key.second.size()>=256) return false;
        request={};
        memcpy(request.nif,key.first.data(),key.first.size());
        memcpy(request.kfm,key.second.data(),key.second.size());
        return true;
    }
    static bool publish(const std::wstring& file,const Request& request) {
        HANDLE f=CreateFileW(file.c_str(),GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);
        if (f==INVALID_HANDLE_VALUE) return GetLastError()==ERROR_FILE_EXISTS;
        DWORD bytes;
        const bool ok=WriteFile(f,&request,sizeof(request),&bytes,nullptr) && bytes==sizeof(request);
        CloseHandle(f);
        if (!ok) DeleteFileW(file.c_str());
        return ok;
    }
    struct Event { UINT code; float seconds,x,y,z; char tag[96]; };
    struct Keys {
        std::wstring path;
        std::vector<Event> entries;
        void load(const Key& key) {
            if (path.empty()) return;
            HANDLE f=CreateFileW(path.c_str(),GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
            if (f==INVALID_HANDLE_VALUE) return;
            path.clear();
            LARGE_INTEGER size;
            Request expected;
            struct { char magic[4]; Request paths; } h;
            DWORD n;
            if (GetFileSizeEx(f,&size) && size.QuadPart>sizeof(h) && size.QuadPart<=sizeof(h)+512*sizeof(Event)
                && (size.QuadPart-sizeof(h))%sizeof(Event)==0 && describe(key,expected)
                && ReadFile(f,&h,sizeof(h),&n,nullptr) && n==sizeof(h) && !memcmp(h.magic,"UEV1",4)
                && !memcmp(&h.paths,&expected,sizeof(expected))) {
                const DWORD bytes=DWORD(size.QuadPart-sizeof(h));
                entries.resize(bytes/sizeof(Event));
                if (!ReadFile(f,entries.data(),bytes,&n,nullptr) || n!=bytes) entries.clear();
            }
            CloseHandle(f);
        }
    };
    enum Channel { Combat, Movement, Mission, Work };
    void requestKeys(Keys& keys,const Key& key,Channel channel=Combat) {
        Request request;
        if (root.empty() || key.second.empty() || !describe(key,request)) return;
        auto stem=root+name(request);
        static const wchar_t* const outputs[]={L".fight",L".gait",L".act",L".wrk"};
        static const wchar_t* const jobs[]={L".battle",L".stride",L".actions",L".work"};
        keys.path=stem+outputs[channel];
        if (!exists(keys.path)) publish(stem+jobs[channel],request);
    }
    // These ground rigs previously baked the elephant mount's bind pose.
    // Replace only their mesh on demand, preserving all existing KF sidecars.
    static bool relocatedSkin(const Key& key) {
        return key.first=="art/units/ballista/khmer_elephantballista.nif" ||
            key.first=="art/units/carroballista/khmer_elephantballista.nif";
    }
    // Existing UNT2 meshes remain available during the material check.
    // Only rigs using the affected NIF shaders receive a local override.
    std::wstring find(const Key& key,const void* plot,bool packed,bool& legacy) {
        Request request;
        if (root.empty() || failed.count(key) || unchanged.count(key) || !describe(key,request)) return {};
        auto it=pending.find(key);
        if (it==pending.end()) {
            auto stem=root+name(request);
            if (relocatedSkin(key)) stem+=L"-bind2";
            const auto old=stem+L".unt";
            stem+=L"-mat";
            if (exists(stem+L".unt")) return stem+L".unt";
            legacy=!packed && exists(old);
            if (exists(stem+L".keep")) {
                if (packed) { unchanged.insert(key); return {}; }
                if (legacy) { legacy=false; return old; }
            }
            auto file=stem+(packed || legacy ? L".probe" : L".req");
            if (publish(file,request))
                it=pending.emplace(key,Pending{std::move(stem),{}}).first;
            if (it!=pending.end() && plot) it->second.dirty.insert(plot);
            return legacy ? old : std::wstring();
        }
        if (plot) it->second.dirty.insert(plot);
        return {};
    }
    // A filename hash is only an index. Verify the full model/animation
    // pair before trusting either the header or the payload.
    static bool header(HANDLE f,const Key& key,UINT& bytes) {
        LARGE_INTEGER size;
        Request expected;
        struct { char magic[4]; Request paths; } h;
        DWORD n;
        if (!GetFileSizeEx(f,&size) || size.QuadPart<sizeof(h)+20 ||
            size.QuadPart>sizeof(h)+8*1024*1024 || !describe(key,expected) ||
            !ReadFile(f,&h,sizeof(h),&n,nullptr) || n!=sizeof(h) ||
            memcmp(h.magic,"UNS2",4) || memcmp(&h.paths,&expected,sizeof(expected))) return false;
        bytes=UINT(size.QuadPart-sizeof(h));
        return true;
    }
    const void* completed() {
        if (ready.empty() && !pending.empty() && GetTickCount64()>=nextPoll) {
            nextPoll=GetTickCount64()+500;
            WIN32_FILE_ATTRIBUTE_DATA data;
            if (!GetFileAttributesExW((root+L"changed").c_str(),GetFileExInfoStandard,&data) ||
                CompareFileTime(&changed,&data.ftLastWriteTime)==0) return nullptr;
            changed=data.ftLastWriteTime;
            for (auto it=pending.begin();it!=pending.end();) {
                const auto& entry=it->second;
                if (exists(entry.stem+L".unt")) ready.insert(entry.dirty.begin(),entry.dirty.end());
                else if (exists(entry.stem+L".req") || exists(entry.stem+L".probe")) { ++it; continue; }
                else if (exists(entry.stem+L".keep")) unchanged.insert(it->first);
                else if (exists(entry.stem+L".miss")) failed.insert(it->first);
                else { ++it; continue; }
                it=pending.erase(it);
            }
        }
        if (ready.empty()) return nullptr;
        const void* result=*ready.begin();
        ready.erase(ready.begin());
        return result;
    }
};
