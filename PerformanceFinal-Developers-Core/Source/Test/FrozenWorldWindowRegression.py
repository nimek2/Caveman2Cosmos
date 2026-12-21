"""Real Win32 window lifetime/geometry checks; does not start Civilization IV."""
from pathlib import Path
import json, os, subprocess, sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from NativeRegression import ROOT, native_sdk, function

code = r'''
#include <windows.h>
#include <cassert>
#include <cstdio>
#include <map>
#include <string>
#include <boost155/foreach.hpp>
#define foreach_ BOOST_155_FOREACH
#include "FrozenWorldView.h"
@LEGACY@
@HOOKS@
static HWND create(int width,int height){
 HWND h=CreateWindowA("WorldWindowLifetimeFixture","fixture",WS_OVERLAPPEDWINDOW,
  0,0,width,height,NULL,NULL,GetModuleHandle(NULL),NULL);assert(h);return h;
}
static const char* property="C2C.WorldView.WindowIdentity.v1";
int main(){
 WNDCLASSA wc={0};wc.lpfnWndProc=DefWindowProcA;wc.hInstance=GetModuleHandle(NULL);
 wc.lpszClassName="WorldWindowLifetimeFixture";assert(RegisterClassA(&wc));
 HWND game=create(500,350);
 Win32::update_hooks();WNDPROC original=g_prev_wnd_proc[game];
 assert(original&&original!=&WndProcWrapper);
 overlayNext=reinterpret_cast<WNDPROC>(SetWindowLongPtr(game,GWL_WNDPROC,reinterpret_cast<LONG_PTR>(&overlay)));
 assert(overlayNext==&WndProcWrapper);Win32::update_hooks();
 assert(reinterpret_cast<WNDPROC>(GetWindowLongPtr(game,GWL_WNDPROC))==&overlay&&g_prev_wnd_proc[game]==original);
 SendMessage(game,WM_USER+17,0,0);assert(overlayCalls==1&&wrapperCalls==1);
 @REPRO@
 {
  WorldTurnView::FrozenView view;view.begin();assert(view.windowFound);
  assert(GetPropA(game,property)==reinterpret_cast<HANDLE>(&view));view.end(false);
  assert(SetWindowPos(game,NULL,0,0,100,70,SWP_NOMOVE|SWP_NOZORDER|SWP_NOACTIVATE));
  RECT r={0};assert(GetClientRect(game,&r)&&r.right<200&&r.bottom<150);
  view.begin();assert(view.windowFound);view.end(false);
  // A larger unrelated root must not replace the verified game window.
  HWND auxiliary=CreateWindowA("STATIC","auxiliary",WS_OVERLAPPEDWINDOW,
   0,0,800,600,NULL,NULL,GetModuleHandle(NULL),NULL);assert(auxiliary);
  view.begin();assert(view.windowFound);
  assert(GetPropA(game,property)==reinterpret_cast<HANDLE>(&view));
  assert(!GetPropA(auxiliary,property));view.end(false);
  // A lost HWND identity stamp must be rediscovered, including a recycled handle.
  assert(RemovePropA(game,property));view.begin();assert(view.windowFound);
  assert(GetPropA(game,property)==reinterpret_cast<HANDLE>(&view));view.end(false);
  assert(DestroyWindow(game));game=create(100,70);
  g_prev_wnd_proc[game]=&overlay; // Stale map entry from a previous HWND lifetime.
  Win32::update_hooks();assert(g_prev_wnd_proc[game]!=&overlay&&g_prev_wnd_proc[game]!=&WndProcWrapper);
  assert(reinterpret_cast<WNDPROC>(GetWindowLongPtr(game,GWL_WNDPROC))==&WndProcWrapper);
  view.begin();assert(view.windowFound);
  assert(GetPropA(game,property)==reinterpret_cast<HANDLE>(&view));
  assert(!GetPropA(auxiliary,property));view.end(false);
  assert(DestroyWindow(game));game=NULL;
  view.begin();assert(!view.windowFound);
  LRESULT result=0;assert(!WorldTurnView::FrozenView::filter(auxiliary,WM_KEYDOWN,'A',0,false,result));
  view.end(false);assert(DestroyWindow(auxiliary));
  game=create(100,70);view.begin();assert(view.windowFound);
  // Destruction releases both interception and the HWND identity stamp.
 }
 assert(!GetPropA(game,property));LRESULT result=0;
 assert(!WorldTurnView::FrozenView::filter(game,WM_KEYDOWN,'A',0,false,result));
 assert(DestroyWindow(game));assert(UnregisterClassA(wc.lpszClassName,wc.hInstance));
 puts("PASS hidden real Win32 windows: cached small geometry, class pinning, lost identity, replacement HWND, missing-window passthrough and destructor cleanup");
}
'''
legacy = Path(sys.argv[1]) if len(sys.argv)>1 else None
legacy_include = ''
repro = ''
if legacy:
    assert legacy.is_file()
    legacy_include = '#define WorldTurnView LegacyWorldTurnView\n#include '+json.dumps(str(legacy))+'\n#undef WorldTurnView'
    repro = '''{
     LegacyWorldTurnView::FrozenView old;old.begin();assert(old.windowFound);old.end(false);
     assert(SetWindowPos(game,NULL,0,0,100,70,SWP_NOMOVE|SWP_NOZORDER|SWP_NOACTIVATE));
     old.begin();assert(!old.windowFound);old.end(false);
     assert(SetWindowPos(game,NULL,0,0,500,350,SWP_NOMOVE|SWP_NOZORDER|SWP_NOACTIVATE));
     puts("REPRODUCED previous production header: valid small game window rejected");
    }'''
win32=(ROOT/'Sources/Win32.cpp').read_text(encoding='latin1')
hooks=win32[win32.index('namespace {'):win32.index('LRESULT CALLBACK WndProcWrapper')]
hooks=hooks.replace('stdext::hash_map<HWND, WNDPROC>','std::map<HWND, WNDPROC>')
hooks+='''
static int overlayCalls=0,wrapperCalls=0;static WNDPROC overlayNext=NULL;
LRESULT CALLBACK WndProcWrapper(HWND h,UINT m,WPARAM w,LPARAM l){if(m==WM_USER+17)++wrapperCalls;return CallWindowProc(g_prev_wnd_proc[h],h,m,w,l);}
LRESULT CALLBACK overlay(HWND h,UINT m,WPARAM w,LPARAM l){if(m==WM_USER+17)++overlayCalls;return CallWindowProc(overlayNext,h,m,w,l);}
struct CvString{static std::string format(const char*,HWND){return "fixture";}};
struct Win32{static void update_hooks();};
'''+function(win32,'void Win32::update_hooks()')
code = code.replace('@LEGACY@',legacy_include).replace('@REPRO@',repro).replace('@HOOKS@',hooks)
sdk=native_sdk();winsdk=sdk.parents[1]/'deps/Microsoft SDKs/Windows/v6.0'
out=Path(os.environ.get('C2C_NATIVE_TEST_OUTPUT',str(ROOT/'Build/NativeAIRegression/world-window')))
out.mkdir(parents=True,exist_ok=True);(out/'fixture.cpp').write_text(code,encoding='ascii')
env=dict(os.environ);env['PATH']=str(sdk/'bin')+os.pathsep+env['PATH']
cmd=[str(sdk/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/Zc:forScope',
     '/I'+str(sdk/'include'),'/I'+str(winsdk/'Include'),'/I'+str(ROOT/'Sources'),
     '/I'+str(sdk.parent/'Boost-1.55.0/include'),
     '/Fefixture.exe','fixture.cpp','/link','/LIBPATH:'+str(sdk/'lib'),
     '/LIBPATH:'+str(winsdk/'Lib'),'user32.lib','gdi32.lib']
with (out/'build.log').open('wb') as log:
    built=subprocess.run(cmd,cwd=out,env=env,stdout=log,stderr=subprocess.STDOUT)
if built.returncode:print((out/'build.log').read_text(encoding='latin1'))
built.check_returncode()
result=subprocess.run([str(out/'fixture.exe')],cwd=out,env=env,capture_output=True,timeout=15)
(out/'result.log').write_bytes(result.stdout+result.stderr)
print((result.stdout+result.stderr).decode(errors='replace'));result.check_returncode()
