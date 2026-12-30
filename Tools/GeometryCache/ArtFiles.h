#pragma once
#include <cstdio>
#include <memory>
#include <string>

struct ArtFiles {
    struct Source { std::wstring file; UINT offset,length; };
    using File=std::unique_ptr<FILE,decltype(&fclose)>;
    static File open(const std::wstring& path) {
        FILE* f=nullptr;
        _wfopen_s(&f,path.c_str(),L"rb");
        return File(f,fclose);
    }
    // Decode the FPK directory only. Callers retain offsets for the files they need.
    template<class Visit>
    static void scan(const std::wstring& filename,Visit visit) {
        File f=open(filename);
        BYTE header[9];
        UINT count;
        if (!f || !fread(header,9,1,f.get()) || memcmp(header,"\4\0\0\0FPK_",8) ||
            !fread(&count,4,1,f.get()) || count>200000) return;
        for (UINT i=0;i<count;++i) {
            char name[1024];
            UINT len,info[4];
            if (!fread(&len,4,1,f.get()) || !len || len>sizeof(name) ||
                !fread(name,(len+3)&~3u,1,f.get()) || !fread(info,16,1,f.get())) return;
            if (len<4 || info[2]>65536 || info[3]>0x7fffffff) continue;
            for (UINT j=0;j<len;++j) name[j]=char(BYTE(name[j])-1);
            visit(name,len,info[3],info[2]);
        }
    }
    template<class Visit>
    static void files(const std::wstring& pattern,Visit visit) {
        WIN32_FIND_DATAW item;
        HANDLE handle=FindFirstFileW(pattern.c_str(),&item);
        if (handle==INVALID_HANDLE_VALUE) return;
        std::unique_ptr<void,decltype(&FindClose)> search(handle,FindClose);
        do { visit(item); } while (FindNextFileW(handle,&item));
    }
    static std::wstring folder(HMODULE module) {
        wchar_t name[MAX_PATH];
        const DWORD n=GetModuleFileNameW(module,name,MAX_PATH);
        if (!n || n>=MAX_PATH || !wcsrchr(name,L'\\')) return {};
        wcsrchr(name,L'\\')[1]=0;
        return name;
    }
};
