// Included once by CvGame.cpp. Configuration and ownership change on main.
#include "Diagnostics.h"
#include "CvRandom.h"
#include "CvInitCore.h"
#include "DynamicViewportOptions.h"
#include "DiagnosticProfile.h"
#include "DiagnosticTrend.h"
namespace Diagnostics {
static Trend trend;
static Profile profile;
static unsigned counters[11][2];
static Scope* current=NULL;
static bool measuring=false;
static long long frequency;
static long long counter(){
    LARGE_INTEGER value;
    QueryPerformanceCounter(&value);
    return value.QuadPart;
}
static bool simulation(){
    return measuring && (!WorldTurn::pending() || WorldTurn::onWorker());
}
void count(int option,bool reused){
    if(simulation())++counters[option][reused];
}
void begin(){
    measuring=false;
    memset(counters,0,sizeof(counters));
    if(!state)return;
    state->heartbeat=GetTickCount();
    state->paused=0;
    state->watching=1;
    memset(&profile,0,sizeof(profile));
    LARGE_INTEGER f;
    measuring=QueryPerformanceFrequency(&f)!=0;
    frequency=f.QuadPart;
}
void Scope::expose(){
    state->kind=-1;
    state->owner=item.owner;state->id=item.id;state->group=item.group;
    state->x=item.x;state->y=item.y;
    state->kind=kind;
}
Scope::Scope(Kind k,int owner,int id,int group,int role,int x,int y):kind(k),enabled(simulation()){
    if(!enabled)return;
    item.owner=owner;item.id=id;item.group=group;item.role=role;item.x=x;item.y=y;
    item.iterations=item.failed=0;
    parent=current;current=this;
    if(parent && k==PathSearch && parent->item.owner==owner)item.id=parent->item.id;
    expose();
    start=counter();
}
Scope::~Scope(){
    if(!enabled)return;
    current=parent;
    if(!measuring)return;
    item.us=(unsigned)((counter()-start)*1000000/frequency);
    state->heartbeat=GetTickCount();
    profile.add(kind,item);
    if(parent)parent->expose();
    else state->kind=-1;
}
void cancel(){
    measuring=false;
    if(state)state->watching=0;
}
void finish(int ms){
    measuring=false;
    if(!state)return;
    const bool slow=trend.observe(ms);
    event(slow?"slow.ms":"baseline.ms",ms,trend.median,trend.remaining,state->extended);
    for(int i=1;i<=10;++i)
        if(counters[i][0] || counters[i][1])event("option",i,counters[i][0],counters[i][1]);
    for(unsigned i=0;i<Profile::Owners;++i){
        const Profile::Totals& t=profile.owners[i];
        if(t.paths || t.us[0] || t.us[1] || t.us[2]){
            event("player.us",i,(int)t.us[0],(int)t.us[1],(int)t.us[2]);
            event("paths",i,t.paths,t.failures,t.iterations);
            event("path.ms",i,(int)(t.us[3]/1000));
        }
    }
    const char* const names[]={"top.player","top.city","top.unit","top.path"};
    for(int k=0;k<Kinds;++k){
        const Top& top=profile.top[k];
        for(unsigned i=0;i<top.count;++i){
            const Work& w=top.items[i];
            event(names[k],w.owner,w.id,w.group,w.us);
            if(k==PathSearch)event("search",w.x,w.y,w.iterations,w.failed);
            else if(k!=PlayerTurn)event("location",w.x,w.y,w.role);
        }
    }
    state->watching=0;
}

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
    if(p->watching && !strcmp(name,"phase"))p->heartbeat=GetTickCount();
    writeEvent(p,name,a,b,c,d);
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
    if(!state->build[0]){
        memset(&trend,0,sizeof(trend));
        identify();
    }
    state->turn=GC.getGame().getGameTurn();
    state->extended=trend.remaining || getBugOptionBOOL("AutoSave__ExtendedDiagnostics",false);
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
    graphicsMemory();
    event("assets",CvInitCore::currentAssetChecksum());
    event("rng",GC.getGame().getSorenRand().getSeed(),GC.getGame().getMapRand().getSeed());
}
}
