// Exercise the real request and filename policies without patching a game process.
#include <cwchar>
using WCHAR = wchar_t;
using DWORD = unsigned;
using CvWString = std::wstring;
struct Profile {
    bool isInitialized() { return true; }
    bool callFunction(const char*, const char*, void*, CvString* path) {
        path->assign("C:\\profile");
        return true;
    }
};
struct Host : Profile {
    int calls = 0;
    Host* getEngineIFace() { return this; }
    Profile* getPythonIFace() { return this; }
    void AutoSave(bool) { ++calls; }
    void setTimeStr(CvWString& s,int,bool) { s=L"AD-1312"; }
} GAMETEXT, *gDLL = &GAMETEXT;
using CvDLLPythonIFaceBase = Profile;
int interval = 2, retention = 3;
int GetPrivateProfileIntW(const WCHAR*, const WCHAR* key, int, const WCHAR*) {
    return !wcscmp(key,L"AutoSaveInterval") ? interval : retention;
}
enum { CP_UTF8, MB_ERR_INVALID_CHARS };
int MultiByteToWideChar(int,int,const char* in,int,WCHAR* out,int n) {
    return int(mbstowcs(out,in,n));
}
namespace AutoSaveWriter {
    enum { MAX_PATH_CHARS = 512 };
    @suffix@
    @numeric@
}
namespace Diagnostics {
    bool armed=false,only=false;
    int attempts=0;
    bool prepare(const WCHAR*,bool,int,WCHAR*) { ++attempts; return false; }
}
namespace BackgroundAutoSave {
    bool unavailable = false, capture = true;
    int count = 0, drains = 0;
    void collect() { ++drains; }
    bool directory(const WCHAR*) { return true; }
    bool submit(const WCHAR* output,DWORD keep) {
        assert(wcsstr(output,L"\\Saves\\single\\auto\\AutoSave_"));
        assert(AutoSaveWriter::numeric_autosave(wcsrchr(output,L'\\') + 1) == int(keep!=0));
        if (keep) assert(keep == unsigned(retention));
        ++count;
        return capture;
    }
    @enabled@
    @target@
    @request@
    void testRequests() {
        setting = -1; GC.mp = false;
        GC.turn = 3;
        request(true);
        request(false);
        assert(count==1 && !gDLL->calls);
        GC.turn = 4;
        request(false);
        assert(count==2 && !gDLL->calls);
        capture = false;
        request(false);
        assert(count==3 && gDLL->calls==1);
        interval = 0;
        request(true);
        interval = 1;
        retention = 0;
        request(false);
        assert(count==3 && gDLL->calls==1);
        retention = -1;
        request(false);
        retention = 3;
        diagnosticRequested=true;
        setting = 0;
        request(false);
        GC.mp = true;
        setting = 1;
        request(false);
        GC.mp = false;
        unavailable = true;
        request(false);
        assert(useV5Format() && count==3 && gDLL->calls==5 && drains==10);
        assert(Diagnostics::attempts==0);
        unavailable=false;
        request(false);
        assert(Diagnostics::attempts==1);
        request(true);
        assert(Diagnostics::attempts==2);
        for(int version=0;version<=6;version++){
            noteFormat(version);
            assert(diagnosticFormat()==(version==5));
        }
        diagnosticRequested=false;
    }
}
