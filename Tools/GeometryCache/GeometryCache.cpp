// Optional x86 bridge for the existing Civ4 renderer.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d9.h>
static HMODULE systemD3D;
static FARPROC original(const char* name) {
    if (!systemD3D) {
        char path[MAX_PATH];
        UINT n=GetSystemDirectoryA(path,MAX_PATH);
        if (!n || n+10>=MAX_PATH) return 0;
        lstrcatA(path,"\\d3d9.dll");
        systemD3D=LoadLibraryA(path);
    }
    return systemD3D ? GetProcAddress(systemD3D,name) : 0;
}

#include <shellapi.h>
#include <memory>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <type_traits>
#include "Forward.h"
#include "TerrainStore.h"

// BUG starts after CreateDevice. Read the previous session's options only
// when the executable and the explicit launch mod both match.
static bool settingsPath(WCHAR (&path)[MAX_PATH]) {
    DWORD len=GetModuleFileNameW(nullptr,path,MAX_PATH);
    if (!len || len>=MAX_PATH) return false;
    WCHAR* exe=wcsrchr(path,L'\\');
    if (!exe || _wcsicmp(exe+1,L"Civ4BeyondSword.exe")) return false;
    *exe=0;
    const WCHAR suffix[]=L"\\Mods\\Caveman2Cosmos\\UserSettings\\BUG Main Interface.ini";
    if (exe-path+_countof(suffix)>MAX_PATH) return false;
    lstrcatW(path,suffix);
    int argc;
    HMODULE shell=LoadLibraryExW(L"shell32.dll",nullptr,LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!shell) return false;
    auto parse=reinterpret_cast<decltype(&CommandLineToArgvW)>(GetProcAddress(shell,"CommandLineToArgvW"));
    LPWSTR* argv=parse ? parse(GetCommandLineW(),&argc) : nullptr;
    FreeLibrary(shell);
    if (!argv) return false;
    bool enabled=false;
    for (int i=1;i<argc;++i) {
        if (_wcsnicmp(argv[i],L"mod=",4)) continue;
        WCHAR* mod=argv[i]+4;
        while (*mod==L' ') ++mod;
        if (!*mod && i+1<argc) mod=argv[++i];
        for (WCHAR* p=mod;*p;++p) if (*p==L'/') *p=L'\\';
        enabled=!_wcsicmp(mod,L"mods\\Caveman2Cosmos") || !_wcsicmp(mod,L"Caveman2Cosmos");
    }
    LocalFree(argv);
    return enabled;
}

static bool option(const WCHAR* path,const WCHAR* key,bool defaultOn=false) {
    WCHAR value[16];
    GetPrivateProfileStringW(L"Main",key,defaultOn ? L"true" : L"",value,_countof(value),path);
    return !_wcsicmp(value,L"true") || !_wcsicmp(value,L"1");
}

static IDirect3D9* nativeFactory(UINT sdk) {
    auto fn=reinterpret_cast<decltype(&Direct3DCreate9)>(original("Direct3DCreate9"));
    return fn ? fn(sdk) : nullptr;
}


// Reading the INI only decides whether to wrap the device. BUG in the mod
// DLL confirms the option and full-map mode before any buffers are paged.
static bool enabled=false,paging=false,unitRenderer=false;
extern "C" __declspec(dllexport) void __cdecl C2CGeometryCache1(bool requested) {
    enabled=paging=requested;
}

template<class T,class Derived> struct Object : Forward<T> {
    LONG refs=1;
    using Forward<T>::actual;
    explicit Object(T* ptr) : Forward<T>(ptr) {}
    ~Object() { if (actual) actual->Release(); }
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID id,void** out) override {
        if (!out) return E_POINTER;
        if (id==__uuidof(IUnknown) || id==__uuidof(T) ||
            (std::is_base_of_v<IDirect3DResource9,T> && id==__uuidof(IDirect3DResource9))) {
            *out=static_cast<T*>(this);
            AddRef();
            return S_OK;
        }
        return actual ? actual->QueryInterface(id,out) : E_NOINTERFACE;
    }
    ULONG STDMETHODCALLTYPE AddRef() override { return InterlockedIncrement(&refs); }
    ULONG STDMETHODCALLTYPE Release() override {
        ULONG n=InterlockedDecrement(&refs);
        if (!n) delete static_cast<Derived*>(this);
        return n;
    }
};

struct Guard {
    CRITICAL_SECTION& cs;
    explicit Guard(CRITICAL_SECTION& lock):cs(lock) { EnterCriticalSection(&cs); }
    ~Guard() { LeaveCriticalSection(&cs); }
};

#include "LandscapeCache.h"
#include "TerrainBuffers.h"
#include "MapMarkers.h"
#include "MapCamera.h"
#include "MapGlobe.h"

bool LandscapeCache::prepareGround(BYTE* scene) {
    Device* d=surfaceDevice;
    if (!d || d->terrain.disabled) return false;
    Guard guard(d->cs);
    d->surface.field.dirty=true;
    const bool ready=d->ground.build(d->actual,d->surface.field,scene);
    MapCoast& coast=d->surface.borders.coast;
    coast.active=ready && waterEnabled() && coast.open(d->actual);
    coast.groundOnly=false;
    if (coast.active) coast.sea=*reinterpret_cast<float*>(scene+0x2c);
    return ready;
}

bool __fastcall LandscapeCache::drawCamera(BYTE* manager,const BYTE* camera) {
    if (!manager) return false;
    const BYTE* scene=*reinterpret_cast<BYTE**>(manager+0x8c);
    if (!scene || (Grid::scene && scene!=Grid::scene)) return false;
    // The owned scene was already rendered once at the world dispatcher.
    // Auxiliary views must neither resubmit it nor run the native queue.
    if (Grid::exclusive && scene==Grid::scene) return true;
    Device* d=surfaceDevice;
    if (!d || !camera || d->terrain.lost || !(*reinterpret_cast<const DWORD*>(0xc87340)&2)) return false;
    Guard guard(d->cs);
    const float* clip=reinterpret_cast<const float*>(camera+0xac);
    IDirect3DStateBlock9* saved=nullptr;
    if (FAILED(d->actual->CreateStateBlock(D3DSBT_ALL,&saved))) return false;
    drawLayers(*d,clip,clip[15]==1 && clip[14]==0);
    saved->Apply();
    saved->Release();
    return false;
}

void LandscapeCache::drawLayers(Device& deviceState,const float* clip,bool overview) {
    Device* d=&deviceState;
    MapGround& ground=d->ground;
    const bool showUnits=unitRenderer && !overview && !d->unitsHidden;
    const bool drawRings=showUnits && !d->rings.batch.empty();
    const bool drawUnits=showUnits && !d->units.groups.empty();
    const bool drawFlags=unitRenderer && !overview && d->flags.pending();
    auto& patches=ground.patches;
    const bool drawGround=Grid::active && ground.active && patches.select(clip);
    if (Grid::exclusive && !drawGround) return;
    if (!drawGround && !drawUnits && !drawRings && (!drawFlags || !d->flags.view.nativeGround)) return;
    IDirect3DDevice9* device=d->actual;
    const bool drawn=drawGround && ground.draw(device,d->surface,clip,overview);
    if (drawn) {
        d->boundTerrain=true;
        auto& frame=d->visible[d->landscapeFrame&1];
        if (paging) for (const auto& p:patches.origins) {
            Footprint f={p.x,p.x+4*plotSize,p.y-4*plotSize,p.y};
            f.known=true;
            frame.push_back(f);
        }
        if (d->surface.texture) {
            device->SetStreamSourceFreq(0,1);
            device->SetStreamSourceFreq(1,1);
            d->surface.draw(device,d->terrain,&patches,overview);
        }
    } else if (drawGround) d->surface.discard();
    if (drawRings && (drawn || !Grid::active))
        d->rings.draw(device,clip,d->surface);
    if (drawUnits && (drawn || !Grid::active))
        d->units.render(device,clip,d->surface);
    if (drawFlags && (drawn || d->flags.view.nativeGround))
        d->flags.render(device,clip,d->surface);
}

// The last terrain view is a key for AMR's screen picks. Share the
// projection already used for patch culling, without a device readback.
extern "C" __declspec(dllexport) bool __cdecl C2CMapView1(int w,int h,float* clip) {
    Device* d=surfaceDevice;
    if (!d || !clip) return false;
    Guard guard(d->cs);
    const auto& p=d->ground.patches;
    if (!LandscapeCache::Grid::active || !d->ground.active || d->terrain.disabled || d->terrain.lost ||
        !p.cached || p.halfX*2!=w || p.halfY*2!=h || d->surface.field.dirty ||
        (p.previous[15]==1 && p.previous[14]==0)) return false;
    memcpy(clip,p.previous,sizeof(p.previous));
    return true;
}

bool LandscapeCache::coastReady() {
    return Grid::active && surfaceDevice && surfaceDevice->surface.borders.coast.active;
}

extern "C" __declspec(dllexport) bool __cdecl C2CMapGround1(MapGround::Compose compose,int x,int y) {
    Device* d=surfaceDevice;
    if (!d || !enabled || !LandscapeCache::installed) return false;
    Guard guard(d->cs);
    if (compose) {
        if (!LandscapeCache::installGround()) return false;
        d->ground.compose=compose;
        return true;
    }
    return d->ground.change(x,y);
}

extern "C" __declspec(dllexport) unsigned __cdecl C2CMapSurface2(
    UINT width,UINT height,float scale,UINT wrap,const DWORD* cells) {
    Device* d=surfaceDevice;
    if (!d || (cells && (!enabled || !LandscapeCache::installed || d->terrain.disabled ||
        (!paging && !LandscapeCache::Grid::active)))) return 0;
    Guard guard(d->cs);
    return d->surface.update(d->actual,width,height,scale,wrap,cells);
}

// Version 3 adds crossing flags in formerly unused bits of each cell.
extern "C" __declspec(dllexport) unsigned __cdecl C2CMapSurface3(
    UINT width,UINT height,float scale,UINT wrap,const DWORD* cells) {
    return C2CMapSurface2(width,height,scale,wrap,cells);
}

extern "C" __declspec(dllexport) void __cdecl C2CUnitDefaults1(const UnitMotion::Defaults* links) {
    if (links) FormationMesh::defaults=*links;
}

extern "C" __declspec(dllexport) unsigned __cdecl C2CMapWork1(UnitMotion::WorkSound* out,unsigned count) {
    Device* d=surfaceDevice;
    if (!d || !unitRenderer || !out || !count) return 0;
    Guard guard(d->cs);
    return d->units.pollWork(out,count);
}

extern "C" __declspec(dllexport) unsigned __cdecl C2CMapUnitReady1() {
    Device* d=surfaceDevice;
    if (!d || !unitRenderer) return 0;
    Guard guard(d->cs);
    return unsigned(reinterpret_cast<uintptr_t>(d->units.completed()));
}

extern "C" __declspec(dllexport) bool __cdecl C2CMapRings1(const UnitMotion::RingView* frame) {
    Device* d=surfaceDevice;
    if (!d || !unitRenderer) return false;
    Guard guard(d->cs);
    if (frame && !d->units.open()) return false;
    return d->rings.set(d->actual,frame,d->units.requests.root);
}

// Autoplay can hide stationary formations without discarding their GPU slots.
extern "C" __declspec(dllexport) bool __cdecl C2CMapUnitVisibility1(bool visible) {
    Device* d=surfaceDevice;
    if (!d || !unitRenderer) return false;
    Guard guard(d->cs);
    if (!visible) d->units.clearScene(true);
    d->unitsHidden=!visible;
    return true;
}

extern "C" __declspec(dllexport) bool __cdecl C2CUnitPreview1(
    const UnitMotion::Actor* actor,int x,int y,int w,int h) {
    Device* d=surfaceDevice;
    if (!d || !LandscapeCache::Grid::exclusive) return false;
    Guard guard(d->cs);
    return d->units.selectPortrait(d->actual,d->terrain.lost ? nullptr : actor,x,y,w,h);
}

extern "C" __declspec(dllexport) bool __cdecl C2CMapUnits1(
    const void* key,const UnitMotion::Actor* a,int x,int y,int w,int h,float step) {
    Device* d=surfaceDevice;
    if (!d || !unitRenderer) return false;
    Guard guard(d->cs);
    if (a && (d->terrain.lost || d->terrain.disabled ||
        (LandscapeCache::Grid::active && !d->surface.field.valid(w,h)))) return false;
    return d->units.place(d->actual,key,a,x,y,w,h,step);
}

extern "C" __declspec(dllexport) bool __cdecl C2CAirSettings(float idle,float height,float radius,float speed) {
    if (!(idle>0 && height>0 && radius>0 && speed>0 && speed<=360)) return false;
    FormationMesh::flight={idle,height,radius,DWORD(360000.f/speed+.5f)};
    return true;
}

extern "C" __declspec(dllexport) bool __cdecl C2CMapMotion2(const void* key,const UnitMotion::Request* q,
                                                         UnitMotion::Events* events,unsigned* start) {
    Device* d=surfaceDevice;
    if (!d || !unitRenderer) return false;
    Guard guard(d->cs);
    if (q && (d->terrain.lost || d->terrain.disabled)) return false;
    return d->units.move(d->actual,key,q,events,start);
}

extern "C" __declspec(dllexport) bool __cdecl C2CMapMotion1(const void* key,const UnitMotion::Request* q) {
    return C2CMapMotion2(key,q,nullptr,nullptr);
}

extern "C" __declspec(dllexport) bool __cdecl C2CMapProjectiles1(const UnitMotion::Projectile* art,unsigned count) {
    Device* d=surfaceDevice;
    if (!d || !unitRenderer || !art || count>4096) return false;
    Guard guard(d->cs);
    return d->units.open() && d->units.configureProjectiles(art,count);
}

static UnitMotion::ActionResult strike(bool pillage,
    const UnitMotion::Request* q,UnitMotion::Events* events,unsigned* start) {
    Device* d=surfaceDevice;
    if (!d || !unitRenderer || !q || !q->actor || !events || !events->cues || !start)
        return UnitMotion::Unsupported;
    Guard guard(d->cs);
    if (d->terrain.lost || d->terrain.disabled) return UnitMotion::Unsupported;
    return d->units.bombard(d->actual,*q,*events,*start,pillage);
}

extern "C" __declspec(dllexport) UnitMotion::ActionResult __cdecl C2CMapBombard1(
    const UnitMotion::Request* q,UnitMotion::Events* events,unsigned* start) {
    return strike(false,q,events,start);
}

extern "C" __declspec(dllexport) UnitMotion::ActionResult __cdecl C2CMapPillage1(
    const UnitMotion::Request* q,UnitMotion::Events* events,unsigned* start) {
    return strike(true,q,events,start);
}

static UnitMotion::ActionResult unitAction(unsigned category,const UnitMotion::Request* q,
    UnitMotion::Events* events,unsigned* start,unsigned* duration,bool exact) {
    Device* d=surfaceDevice;
    if (!d || !unitRenderer || !q || !q->actor) return UnitMotion::Unsupported;
    Guard guard(d->cs);
    if (d->terrain.lost || d->terrain.disabled) return UnitMotion::Unsupported;
    return d->units.perform(d->actual,category,*q,events,start,duration,exact);
}

extern "C" __declspec(dllexport) UnitMotion::ActionResult __cdecl C2CMapAction1(unsigned category,
    const UnitMotion::Request* q,UnitMotion::Events* events,unsigned* start,unsigned* duration) {
    return unitAction(category,q,events,start,duration,false);
}

extern "C" __declspec(dllexport) UnitMotion::ActionResult __cdecl C2CMapAction2(unsigned category,
    const UnitMotion::Request* q,UnitMotion::Events* events,unsigned* start,unsigned* duration) {
    return unitAction(category,q,events,start,duration,true);
}

extern "C" __declspec(dllexport) bool __cdecl C2CMapSpecial1(UnitMotion::SpecialMode mode,
    const UnitMotion::Request* q,UnitMotion::Events* events,unsigned* start,unsigned* duration) {
    Device* d=surfaceDevice;
    if (!d || !unitRenderer || !q || !q->actor || !q->actor->count) return false;
    Guard guard(d->cs);
    return !d->terrain.lost && !d->terrain.disabled && d->units.special(d->actual,mode,*q,events,start,duration);
}

extern "C" __declspec(dllexport) bool __cdecl C2CMapBattle2(const UnitMotion::Duel* plan,UnitMotion::Events* events) {
    Device* d=surfaceDevice;
    if (!plan || !d || !unitRenderer) return false;
    Guard guard(d->cs);
    return !d->terrain.lost && !d->terrain.disabled && d->units.battle(d->actual,*plan,events);
}

extern "C" __declspec(dllexport) bool __cdecl C2CMapBattle1(const UnitMotion::Duel* plan) {
    return C2CMapBattle2(plan,nullptr);
}

extern "C" __declspec(dllexport) bool __cdecl C2CMapFlags1(
    int x,int y,const MapFlags::Style* main,const MapFlags::Style* offset,MapFlags::View* setup) {
    Device* d=surfaceDevice;
    if (!d || !unitRenderer || d->terrain.disabled) return false;
    Guard guard(d->cs);
    if (setup) setup->nativeGround=!LandscapeCache::Grid::exclusive && (!LandscapeCache::Grid::active || !d->surface.texture);
    return d->flags.apply(d->actual,x,y,main,offset,setup);
}

extern "C" __declspec(dllexport) bool __cdecl C2CMapEffect1(const char* tag,float x,float y,float z,float angle) {
    Device* d=surfaceDevice;
    if (!d || !enabled || !unitRenderer) return false;
    Guard guard(d->cs);
    if (!d->ground.active || !LandscapeCache::Grid::active || d->terrain.disabled ||
        !d->surface.models.active || !d->surface.texture) return false;
    return d->surface.effects.submit(d->actual,tag,x,y,z,angle);
}

extern "C" __declspec(dllexport) bool __cdecl C2CMapCities1(int x,int y,const MapCities::Selection* selection) {
    Device* d=surfaceDevice;
    if (!d || !enabled) return false;
    Guard guard(d->cs);
    auto& surface=d->surface;
    if (!d->ground.active || !LandscapeCache::Grid::active || d->terrain.disabled) selection=nullptr;
    if (x==-2) surface.effects.cities.clear();
    if (!selection && x>=0 && y>=0) surface.effects.cities.erase(y*surface.models.w+x);
    return surface.cities.select(d->actual,surface.models,x,y,selection);
}

extern "C" __declspec(dllexport) bool __cdecl C2CMapCityEffects1(
        int x,int y,const char* const* names,UINT count,UINT* taken) {
    Device* d=surfaceDevice;
    if (!d || !enabled || !taken) return false;
    Guard guard(d->cs);
    auto& s=d->surface;
    if (!d->ground.active || !LandscapeCache::Grid::active || d->terrain.disabled || !s.models.active ||
        !s.cities.hasLayout(s.models,x,y)) return false;
    return s.effects.city(d->actual,s.models,x,y,names,count,*taken);
}

extern "C" __declspec(dllexport) bool __cdecl C2CMapWall1(const UINT* edges,UINT count) {
    Device* d=surfaceDevice;
    if (!d || !enabled) return false;
    Guard guard(d->cs);
    auto& s=d->surface;
    if (!d->ground.active || !LandscapeCache::Grid::active || d->terrain.disabled || !s.models.active) return false;
    return s.cities.wall(d->actual,s.models,edges,count);
}

// The v2 producer publishes all revealed cities, including those that
// currently lack a native entity. Billboard paging leaves their lots intact.
extern "C" __declspec(dllexport) bool __cdecl C2CMapCities2(int x,int y,const MapCities::Selection* selection) {
    return C2CMapCities1(x,y,selection);
}

// Use native visibility for special displays and older game DLLs.
extern "C" __declspec(dllexport) void __cdecl C2CMapFog1(bool usePlots) {
    if (surfaceDevice) surfaceDevice->ground.plotVisibility=usePlots;
}

// -2 checks the entire rendering path, -1 installs or clears the palette.
// Non-negative offsets patch owner/visibility changes in the shared mask.
static bool mapBorders(int first,const DWORD* data,UINT count,bool allViews) {
    Device* d=surfaceDevice;
    if (!d || !enabled) return false;
    Guard guard(d->cs);
    auto& surface=d->surface;
    if (first>=0) return surface.patch(first,data,count);
    auto& b=surface.borders;
    // After device loss the DLL must resend the palette, even when the
    // model and height textures came back before the next view update.
    if (b.restart) { b.restart=false; return false; }
    // The first complete plot mask is the handoff for the entire scene.
    // Allocate shared GPU resources here, before the first world pass.
    if (LandscapeCache::Grid::exclusive && first==-2 && !b.active && !b.failed &&
        LandscapeCache::Grid::active && d->ground.active && !d->terrain.lost &&
        surface.texture && surface.w==d->ground.w && surface.h==d->ground.h &&
        surface.models.ready(d->actual,surface.field)) {
        surface.cities.ready(d->actual);
        d->flags.ready(d->actual);
        d->units.open();
    }
    if (b.failed || !d->ground.active || !LandscapeCache::Grid::active || !surface.models.active ||
        !surface.models.objects.active || !surface.models.objects.network || !surface.texture) {
        b.active=false;
        return false;
    }
    if (first==-2) return true;
    b.allViews=allViews;
    return b.enable(d->actual,data,count);
}

// The original DLL hands the globe and editor back to BtS. Only the new
// entry point transfers the overhead texture pass along with the main view.
extern "C" __declspec(dllexport) bool __cdecl C2CMapBorders1(int first,const DWORD* data,UINT count) {
    return mapBorders(first,data,count,false);
}
extern "C" __declspec(dllexport) bool __cdecl C2CMapBorders2(int first,const DWORD* data,UINT count) {
    return mapBorders(first,data,count,true);
}

// A null query checks readiness. Resolve XML tags once at map setup and
// accept the second mask only while the matching instance pass is live.
extern "C" __declspec(dllexport) unsigned __cdecl C2CMapImprovements1(
    int x,int y,const char* tag,const char* type,const char* bonus,const char* era,
    const char* style,unsigned flags,unsigned banks,int yields) {
    Device* d=surfaceDevice;
    if (!d || !enabled) return 0;
    Guard guard(d->cs);
    auto& models=d->surface.models;
    if (!models.active || !models.objects.active || !models.improvements.active) return 0;
    if (x==-1 && y==-1) return 1;
    if (UINT(x)>=UINT(models.w) || UINT(y)>=UINT(models.h)) return 0;
    models.invalidate(x,y);
    return models.improvements.change(y*models.w+x,x,y,tag,type,bonus,era,style,flags,banks,yields);
}

extern "C" __declspec(dllexport) unsigned __cdecl C2CMapObjects1(
    const char* tag,int variety,const DWORD* data,UINT count) {
    Device* d=surfaceDevice;
    if (!d || !enabled) return 0;
    Guard guard(d->cs);
    MapModels& models=d->surface.models;
    auto& art=models.objects;
    if (!tag && variety==-3) return models.active && !art.attempted;
    if (!models.active || !art.active) return 0;
    if (tag && variety==-3) return models.improvements.wonder(tag);
    if (tag && variety<=-4 && variety>=-19) return models.improvements.feature(tag,-4-variety);
    if (tag) return art.lookup(tag,variety);
    if (data) {
        if (count!=UINT(models.w*models.h)) return 0;
        if (art.cells.size()!=count) art.cells.assign(count,0);
        for (UINT i=0;i<count;++i) if (art.cells[i]!=data[i]) {
            art.cells[i]=data[i];
            models.invalidate(i%models.w,i/models.w);
        }
    }
    return 1;
}

static bool wrapped=false;
extern "C" __declspec(dllexport) void __cdecl C2CLandscapeCache1(bool requested,bool nativePatches,float scale) {
    LandscapeCache::Grid::exclusive=false;
    enabled=paging=requested;
    if (requested && wrapped && nativePatches && !LandscapeCache::installed) {
        LandscapeCache::installed=LandscapeCache::install(reinterpret_cast<const BYTE*>(GetModuleHandleW(nullptr)),scale);
        if (!LandscapeCache::installed)
            OutputDebugStringA("C2C: unsupported landscape layout, keeping native arrays.\n");
    }
}

// FpkRamStore owns the original handles. Retain read-only references
// without touching the EXE archive locks, stream position or mapped views.
extern "C" __declspec(dllexport) void __cdecl C2CFpkSection1(HANDLE file,HANDLE section,DWORD bytes) {
    if (!section) {
        FastArt::start(false);
        FastArt::archives.clear();
        return;
    }
    if (!file || !bytes || FastArt::archives.size()>=20) return;
    auto s=std::make_shared<FastArt::Section>();
    if (!DuplicateHandle(GetCurrentProcess(),section,GetCurrentProcess(),&s->handle,FILE_MAP_READ,FALSE,0)) return;
    s->bytes=bytes;
    const auto id=FastArt::identify(file);
    if (id.second) FastArt::archives[id]={s,0,bytes};
}

// BUG confirms the three independent choices after device creation.
extern "C" __declspec(dllexport) bool __cdecl C2CFastGPU1(
    bool adaptive,bool terrain,bool units,bool nativePatches,float scale) {
    C2CLandscapeCache1(adaptive || terrain,nativePatches,scale);
    paging=adaptive;
    unitRenderer=units && wrapped && nativePatches && LandscapeCache::installCamera();
    FastArt::start(terrain && unitRenderer && LandscapeCache::installed);
    if (!unitRenderer) RingHooks::enabled=0;
    return unitRenderer;
}

// Asset availability is independent of the ABI. A missing atlas or mesh
// must never hand the world back to the engine after validation.
extern "C" __declspec(dllexport) bool __cdecl C2CMapExclusive2() {
    using namespace LandscapeCache;
    Device* d=surfaceDevice;
    if (!d || !unitRenderer || !enabled || !installed || !d->ground.compose ||
        d->terrain.disabled || !FastArt::enabled) return false;
    const BYTE* image=reinterpret_cast<const BYTE*>(GetModuleHandleW(nullptr));
    if (!MapCamera::compatible(image) || !Globe::installOnce() ||
        !MapMarkers::installOnce() || !RingHooks::install() || !installExclusive(image)) return false;
    RingHooks::enabled=1;
    MapMarkers::own=true;
    Grid::exclusive=true;
    return true;
}

struct Factory final : Object<IDirect3D9,Factory> {
    using Object::Object;
    HRESULT STDMETHODCALLTYPE CreateDevice(UINT adapter,D3DDEVTYPE type,HWND focus,DWORD flags,
        D3DPRESENT_PARAMETERS* pp,IDirect3DDevice9** out) override {
        HRESULT hr=actual->CreateDevice(adapter,type,focus,flags,pp,out);
        if (SUCCEEDED(hr) && out && *out) {
            auto* device=new(std::nothrow) Device(*out);
            if (device) { *out=device; wrapped=true; }
        }
        return hr;
    }
};

extern "C" IDirect3D9* WINAPI Direct3DCreate9(UINT sdk) {
    HMODULE self;
    if (!GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_PIN,
        reinterpret_cast<LPCSTR>(&Direct3DCreate9),&self)) return nullptr;
    IDirect3D9* api=nativeFactory(sdk);
    WCHAR path[MAX_PATH];
    if (!api || !settingsPath(path) || option(path,L"DynamicViewport",false) ||
        (!option(path,L"GeometryCache",true) && !option(path,L"FastTerrainRedraw",true) &&
         !option(path,L"FastGPUUnitRenderer",true))) return api;
    auto* wrapper=new(std::nothrow) Factory(api);
    return wrapper ? wrapper : api;
}

extern "C" int WINAPI D3DPERF_BeginEvent(D3DCOLOR color,LPCWSTR name) {
    typedef int (WINAPI *Fn)(D3DCOLOR,LPCWSTR);Fn fn=reinterpret_cast<Fn>(original("D3DPERF_BeginEvent"));return fn?fn(color,name):-1;
}
extern "C" int WINAPI D3DPERF_EndEvent() {
    typedef int (WINAPI *Fn)();Fn fn=reinterpret_cast<Fn>(original("D3DPERF_EndEvent"));return fn?fn():-1;
}
extern "C" void WINAPI D3DPERF_SetMarker(D3DCOLOR color,LPCWSTR name) {
    typedef void (WINAPI *Fn)(D3DCOLOR,LPCWSTR);Fn fn=reinterpret_cast<Fn>(original("D3DPERF_SetMarker"));if(fn)fn(color,name);
}
extern "C" void WINAPI D3DPERF_SetRegion(D3DCOLOR color,LPCWSTR name) {
    typedef void (WINAPI *Fn)(D3DCOLOR,LPCWSTR);Fn fn=reinterpret_cast<Fn>(original("D3DPERF_SetRegion"));if(fn)fn(color,name);
}
extern "C" void WINAPI D3DPERF_SetOptions(DWORD options) {
    typedef void (WINAPI *Fn)(DWORD);Fn fn=reinterpret_cast<Fn>(original("D3DPERF_SetOptions"));if(fn)fn(options);
}
extern "C" DWORD WINAPI D3DPERF_GetStatus() {
    typedef DWORD (WINAPI *Fn)();Fn fn=reinterpret_cast<Fn>(original("D3DPERF_GetStatus"));return fn?fn():0;
}
extern "C" BOOL WINAPI D3DPERF_QueryRepeatFrame() {
    typedef BOOL (WINAPI *Fn)();Fn fn=reinterpret_cast<Fn>(original("D3DPERF_QueryRepeatFrame"));return fn?fn():FALSE;
}
