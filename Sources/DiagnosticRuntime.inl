// Included once by CvGame.cpp. Configuration and ownership change on main.
#include "Diagnostics.h"
#include "CvRandom.h"
#include "CvInitCore.h"
#include "DynamicViewportOptions.h"
namespace Diagnostics {
bool active(){return state!=NULL;}
// The reporting process already owns the destination and ring. This path
// allocates nothing and does not call the engine, BUG or the Python runtime.
bool fault(EXCEPTION_POINTERS* info){
    Data* p=state;
    if(!p || !p->ready || !alive() || InterlockedCompareExchange(&p->crash,-1,0)!=0)return false;
    p->exceptionThread=GetCurrentThreadId();
    p->exceptionPointers=(unsigned)(size_t)info;
    if(info && info->ExceptionRecord){
        p->exceptionAddress=(unsigned)(size_t)info->ExceptionRecord->ExceptionAddress;
        p->exceptionCode=info->ExceptionRecord->ExceptionCode;
    }
    InterlockedExchange(&p->crash,1);
    for(int i=0;i<100 && !p->dumped && alive();++i)Sleep(50);
    return p->dumped==1;
}
bool detailed(){return state && state->extended;}
void event(const char* name,int a,int b,int c,int d){
    Data* p=state;
    if(!p)return;
    const long ticket=InterlockedIncrement(&p->written);
    if(ticket<=0)return;
    Record& r=p->ring[(ticket-1)%Capacity];
    InterlockedExchange(&r.sequence,0);
    r.time=GetTickCount();r.thread=GetCurrentThreadId();r.turn=p->turn;
    r.a=a;r.b=b;r.c=c;r.d=d;
    unsigned n=0;
    for(;name[n] && n+1<sizeof(r.label);++n)r.label[n]=name[n]<' '?'_':name[n];
    r.label[n]=0;
    InterlockedExchange(&r.sequence,ticket);
}
static void identify(){
    HMODULE dll=GetModuleHandleW(L"CvGameCoreDLL.dll");
    if(!dll)return;
    const BYTE* base=(const BYTE*)dll;
    const IMAGE_NT_HEADERS* pe=(const IMAGE_NT_HEADERS*)(base+((const IMAGE_DOS_HEADER*)base)->e_lfanew);
    const IMAGE_DATA_DIRECTORY& debug=pe->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_DEBUG];
    char guid[48]="none";
    for(unsigned i=0;i<debug.Size/sizeof(IMAGE_DEBUG_DIRECTORY);++i){
        const IMAGE_DEBUG_DIRECTORY& e=((const IMAGE_DEBUG_DIRECTORY*)(base+debug.VirtualAddress))[i];
        if(e.Type==IMAGE_DEBUG_TYPE_CODEVIEW && e.AddressOfRawData && e.SizeOfData>=24){
            const BYTE* code=base+e.AddressOfRawData;
            if(!memcmp(code,"RSDS",4))for(unsigned j=0;j<20;++j)sprintf(guid+2*j,"%02x",code[4+j]);
        }
    }
    sprintf(state->build,"Diagnostic Saves 1\nWindows x86 V5\nPE timestamp=%lu image=%lu\nRSDS GUID+age (raw)=%s\ncompiled=%s %s\n",
        pe->FileHeader.TimeDateStamp,pe->OptionalHeader.SizeOfImage,guid,__DATE__,__TIME__);
}
void configure(){
    if(!BackgroundAutoSave::useV5Format() || !getBugOptionBOOL("AutoSave__DiagnosticSaves",true)){
        if(state){BackgroundAutoSave::collect();stop();}
        return;
    }
    if(!state){
        CvString user;
        CvDLLPythonIFaceBase* py=gDLL->getPythonIFace();
        WCHAR root[MAX_PATH];
        if(!py||!py->isInitialized()||!py->callFunction("CvAppInterface","getAutoSaveUserDirectory",NULL,&user)
            ||user.empty()||!MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,user.c_str(),-1,root,MAX_PATH)
            ||!start(root))return;
    }
    if(!state->build[0])identify();
    state->turn=GC.getGame().getGameTurn();
    state->extended=getBugOptionBOOL("AutoSave__ExtendedDiagnostics",false);
    static const char* const keys[]={
        "MainInterface__LimitSceneRedraw","MainInterface__SmartTurnProcessing","MainInterface__PersistentAIPlans",
        "MainInterface__AdaptiveCityManagement","MainInterface__AdaptiveEmpireManagement","MainInterface__SmartUnitProcessing",
        "MainInterface__SmartMapProcessing","MainInterface__SmartWorkerManagement","MainInterface__SmartPathfinding",
        "MainInterface__SmartGarrisonManagement","MainInterface__SmartTransportManagement","MainInterface__SmartPlotProcessing",
        "MainInterface__SmartPythonProcessing","MainInterface__FluidEndTurn"};
    int mask=0;
    for(int i=0;i<14;++i)if(getBugOptionBOOL(keys[i],true))mask|=1<<i;
    event("config",mask,state->extended,GC.getGame().getActivePlayer(),GC.getGame().getCurrentMap());
    const DynamicViewportOptions::Settings& view=DynamicViewportOptions::get();
    event("viewport",view.enabled,view.width,view.height,view.aheadX*256+view.aheadY);
    event("assets",CvInitCore::currentAssetChecksum());
    event("rng",GC.getGame().getSorenRand().getSeed(),GC.getGame().getMapRand().getSeed());
}
}
