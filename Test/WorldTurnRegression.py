"""Exercise the production world runtime with Python 2.4, real threads and messages."""
from pathlib import Path
import os, re, subprocess, sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from NativeRegression import ROOT, native_sdk, function

runtime = (ROOT/'Sources/WorldTurnRuntime.inl').read_text(encoding='latin1')
gameUpdate = function((ROOT/'Sources/CvGame.cpp').read_text(encoding='latin1'), 'void CvGame::update()')
assert 'WorldTurn::poll();' in gameUpdate and 'WorldTurn::initialize();' not in gameUpdate
runtime = re.sub(r'^#(?:include|pragma)[^\n]*\n', '', runtime, flags=re.M)
mission = function((ROOT/'Sources/CvMessageData.cpp').read_text(encoding='latin1'), 'void CvNetPushMission::Execute()')
playerPopup = function((ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1'), 'void CvPlayer::addPopup(')
deferPlayerPopup = function((ROOT/'Sources/WorldTurnPresentation.inl').read_text(), 'bool deferPlayerPopup(')
ending = function((ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1'), 'void CvPlayer::changeEndTurn(')
bridge=(ROOT/'Sources/WorldTurnEngineBridge.inl').read_text()
cachedMethods='\n'.join(function(bridge,signature)for signature in (' bool isCityScreenUp()',' bool isCitySelected(CvCity * pCity)',' void setDirty(InterfaceDirtyBits',' bool isDirty(InterfaceDirtyBits',' void addPopup(',' void popupLaunch(',' void addMessage('))
pythonCalls=(ROOT/'Sources/CvPython.h').read_text(encoding='latin1')
assert 'gDLL->getPythonIFace()->callFunction' not in pythonCalls
assert pythonCalls.count('WorldTurn::pythonInvoke(')==6
assert pythonCalls.count('WorldTurn::pythonInvokeResult(')==6
assert pythonCalls.count('&& !usingDefault')==4
promotionMethod=function(bridge,' void updatePromotionLayers(')
for signature in (' CvWString getObjectText(', ' void logMsg(', ' bool getGraphicOption(', ' PyObject* MakeFunctionArgs(', ' bool isInitialized(', ' bool pythonUsingDefaultImpl(', ' FAStarNode * GetLastNode('):
    assert 'call.presentationBarrier=false' in function(bridge,signature),signature
assert 'call.presentationBarrier=false' not in function(bridge,' void destroyEntity(')
code = r'''
#define NOMINMAX
#include <windows.h>
#include <Python.h>
#include <cassert>
#include <algorithm>
#include <vector>
#include <string>
#include <stdexcept>
#include <cstdio>
#include <cstring>
#include <cstdarg>
#include <map>
#include <set>
#include "WorldTurnRpc.h"
#include "ValueTask.h"
#include "FrozenWorldView.h"
#include "WorldInputPreview.h"
#include "WorldUnitPreview.h"
#include "WorldTurnPopup.h"
#include <deque>
struct Win32{static void update_hooks(){}};
typedef int PlayerTypes;enum{NO_PLAYER=-1,MAX_PLAYERS=2,MPOPTION_SIMULTANEOUS_TURNS=0};
enum GameMessageTypes{GAMEMESSAGE_TURN_COMPLETE,GAMEMESSAGE_PUSH_MISSION,GAMEMESSAGE_DO_COMMAND,GAMEMESSAGE_AUTO_MISSION,GAMEMESSAGE_AUTO_MOVES,GAMEMESSAGE_JOIN_GROUP,GAMEMESSAGE_CITY};
DWORD mainThread;int livingMessages=0;std::vector<int> effects;
bool nativePopupVisible=false;bool exercisePopups=false;int popupInfosAlive=0,notifications=0;std::vector<int> popupEvents;
void popupOnPromotion();
typedef int PopupStates;typedef int InterfaceMessageTypes;typedef int ColorTypes;typedef std::wstring CvWString;
struct CvPopupInfo{int tag;explicit CvPopupInfo(int t):tag(t){++popupInfosAlive;}~CvPopupInfo(){--popupInfosAlive;}};
struct CvPopup{int tag;explicit CvPopup(int t):tag(t){}};CvPopup rawPopup(22);
struct CvSelectionGroup{void pushMission(int m,int,int,int,bool,bool){assert(GetCurrentThreadId()==mainThread);if(WorldTurn::pending()){const unsigned before=(unsigned)effects.size();assert(!WorldTurn::pump());assert(effects.size()==before);}effects.push_back(m);}void setForceUpdate(bool){}void AI_update(){}};
struct CvUnit{CvSelectionGroup group;CvSelectionGroup* getGroup(){return &group;}};
struct CvCity{int getX(){return 0;}int getY(){return 0;}};
struct CvPlayer{int id;bool alive,human,m_bEndTurn,m_bForcedCityCycle,idle,trait,autoMoves;CvUnit units[2];bool dead[2];std::deque<CvPopupInfo*> m_listPopups;void addPopup(CvPopupInfo*,bool);const std::deque<CvPopupInfo*>& getPopups()const{return m_listPopups;}
 CvPlayer():id(0),alive(true),human(true),m_bEndTurn(false),m_bForcedCityCycle(false),idle(false),trait(false),autoMoves(false){dead[0]=dead[1]=false;}
 bool isAlive(){return alive;}bool isHumanPlayer(bool=false){return human;}bool isTurnActive(){return true;}bool isNPC(){return false;}
 CvUnit* getUnit(int n){return n>=0&&n<2&&!dead[n]?&units[n]:NULL;}int getID(){return id;}
 bool hasIdleCity(){return idle;}CvCity* getIdleCity(){static CvCity c;return &c;}void resetIdleCities(){idle=false;}
 void setForcedCityCycle(bool b){m_bForcedCityCycle=b;}bool canLeaderPromote(){return trait;}void doPromoteLeader(){trait=false;}
 void setAutoMoves(bool b){autoMoves=b;if(b)effects.push_back(900);}
 void changeEndTurn(bool,bool=false);void setEndTurn(bool b){if(!WorldTurn::deferEndTurn(id,b))changeEndTurn(b);}
}players[2];
#define GET_PLAYER(n) players[n]
struct Game{int owner,turn;Game():owner(0),turn(10){}bool isNetworkMultiPlayer(){return false;}bool isHotSeat(){return false;}bool isPbem(){return false;}bool isMPOption(int){return false;}bool isSimultaneousTeamTurns(){return false;}int getActivePlayer(){return owner;}int getGameTurn(){return turn;}void logNetMsgData(const char*,...){}};
struct Viewport{void bringIntoView(int,int){}};
struct Globals{Game game;Viewport view;Game& getGame(){return game;}Viewport* getCurrentViewport(){return &view;}}GC;
typedef int InterfaceDirtyBits;int dirtyWrites=0;bool dirtyState[8]={false};
struct Interface{bool isPopupUp(){return nativePopupVisible;}bool isPopupQueued(){return false;}void setEndTurnMessage(bool){}void addMessage(int,bool,int,const wchar_t*,const char*){}void addMessage(PlayerTypes,bool,int,CvWString,const char*,InterfaceMessageTypes,LPCSTR,ColorTypes,int,int,bool,bool){assert(GetCurrentThreadId()==mainThread);++notifications;}
 void addPopup(CvPopupInfo* p,PlayerTypes player,bool immediate,bool front){assert(GetCurrentThreadId()==mainThread&&player==0&&immediate&&!front);popupEvents.push_back(p->tag);nativePopupVisible=true;delete p;}
 void popupLaunch(CvPopup* p,bool ok,PopupStates state,int scroll){assert(GetCurrentThreadId()==mainThread&&ok&&state==3&&scroll==9);popupEvents.push_back(p->tag);nativePopupVisible=true;}
 void addSelectedCity(CvCity*,bool){}void selectCity(CvCity*,bool){}bool isCityScreenUp(){assert(GetCurrentThreadId()==mainThread);return false;}bool isCitySelected(CvCity*){assert(GetCurrentThreadId()==mainThread);return false;}void setDirty(int bit,bool v){assert(GetCurrentThreadId()==mainThread);dirtyState[bit]=v;++dirtyWrites;}bool isDirty(int bit){assert(GetCurrentThreadId()==mainThread);return dirtyState[bit];}};
typedef Interface CvDLLInterfaceIFaceBase;
typedef std::wstring CvWString;

int pythonArgBuilds=0,pythonExecutions=0,pythonDefaultReads=0,pythonSideEffect=0;
struct PythonBackend {
 bool defaultImpl;
 PythonBackend():defaultImpl(false){}
 bool pythonUsingDefaultImpl(){assert(GetCurrentThreadId()==mainThread);++pythonDefaultReads;return defaultImpl;}
 bool callFunction(const char* module,const char* fn,void* args=NULL){
  assert(GetCurrentThreadId()==mainThread&&PyThreadState_Get()!=NULL);
  ++pythonExecutions;defaultImpl=!strcmp(fn,"default_impl");
  PyObject* m=PyImport_AddModule(const_cast<char*>(module));PyObject* f=PyDict_GetItemString(PyModule_GetDict(m),fn);
  if(!f)return false;
  PyObject* result=PyObject_CallObject(f,(PyObject*)args);
  if(!result){PyErr_Clear();return false;}
  Py_DECREF(result);return true;
 }
 bool callFunction(const char* module,const char* fn,void* args,long* value){
  assert(GetCurrentThreadId()==mainThread&&PyThreadState_Get()!=NULL);
  ++pythonExecutions;defaultImpl=!strcmp(fn,"default_impl");
  if(!strcmp(fn,"cpp_failure"))throw std::runtime_error("batched Python failure");
  PyObject* m=PyImport_AddModule(const_cast<char*>(module));PyObject* f=PyDict_GetItemString(PyModule_GetDict(m),fn);
  if(!f)return false;
  PyObject* result=PyObject_CallObject(f,(PyObject*)args);
  if(!result){PyErr_Clear();return false;}
  long n=PyInt_AsLong(result);Py_DECREF(result);
  if(PyErr_Occurred()){PyErr_Clear();return false;}*value=n;return true;
 }
}pythonBackend;
struct PythonArgs {
 PyObject* tuple;
 explicit PythonArgs(int value):tuple(Py_BuildValue("(i)",value)){assert(tuple);}
 ~PythonArgs(){Py_DECREF(tuple);}
 void* makeFunctionArgs()const{assert(GetCurrentThreadId()==mainThread);++pythonArgBuilds;return tuple;}
};
struct CvUnitEntity {bool alive;int updates;CvUnitEntity():alive(true),updates(0){}};
struct CvDLLEntityIFaceBase {void updatePromotionLayers(CvUnitEntity* e){assert(GetCurrentThreadId()==mainThread&&e->alive);++e->updates;}};

int objectReads=0,objectVersion=0,objectLogs=0;
void checkTextThread();
class CvDLLUtilityIFaceBase{Interface iface;public:
 CvWString getObjectText(CvWString tag,unsigned form,bool noSubs){checkTextThread();++objectReads;return tag+(form?L"/form":L"/base")+(noSubs?L"/literal":L"/subs")+(objectVersion?L"/new":L"/old");}
 void setCurrentLanguage(int){checkTextThread();++objectVersion;}
 void addText(const char*,const wchar_t*,const wchar_t*,const wchar_t*){checkTextThread();++objectVersion;}
 void logMsg(const char*,const char* text,bool,bool){checkTextThread();++objectLogs;if(strcmp(text,"throw")==0)throw std::runtime_error("cpp log failure");}
// TEXT_API
PythonBackend* getPythonIFace(){return &pythonBackend;}Interface* getInterfaceIFace(){return &iface;}virtual CvWString getTextRaw(CvWString tag,...){assert(GetCurrentThreadId()==mainThread);if(wcscmp(tag.c_str(),L"plain")==0)return L"plain";va_list a;va_start(a,tag);if(wcscmp(tag.c_str(),L"wide")==0){assert(wcscmp(va_arg(a,const wchar_t*),L"Tibet")==0);va_end(a);return L"wide";}assert(va_arg(a,int)==31);assert(strcmp(va_arg(a,const char*),"text")==0);assert(va_arg(a,double)==2.5);assert(va_arg(a,int)==1);va_end(a);return L"typed";}}engine;
struct TextProxy:CvDLLUtilityIFaceBase{CvWString getTextRaw(CvWString,...){assert(false&&"Raw proxy text must never be called");return L"";}};
CvDLLUtilityIFaceBase* gDLL=&engine;
class CvMessageData{GameMessageTypes type;public:CvMessageData(GameMessageTypes t):type(t){++livingMessages;}virtual~CvMessageData(){--livingMessages;}GameMessageTypes getType(){return type;}virtual void Execute()=0;};
class CvNetPushMission:public CvMessageData{public:PlayerTypes m_ePlayer;int m_iUnitID,m_eMission,m_iData1,m_iData2,m_iFlags;bool m_bShift;
 CvNetPushMission(int u,int m,bool shift=false):CvMessageData(GAMEMESSAGE_PUSH_MISSION),m_ePlayer(0),m_iUnitID(u),m_eMission(m),m_iData1(0),m_iData2(0),m_iFlags(0),m_bShift(shift){}
 PlayerTypes planningPlayer()const{return m_ePlayer;}int planningUnit()const{return m_iUnitID;}bool planningShift()const{return m_bShift;}void Execute();};
struct PromotionMessage: CvMessageData{int promotion;explicit PromotionMessage(int p):CvMessageData(GAMEMESSAGE_DO_COMMAND),promotion(p){}void Execute(){assert(GetCurrentThreadId()==mainThread);effects.push_back(1000+promotion);if(exercisePopups&&promotion==17)popupOnPromotion();}};
struct CityMessage: CvMessageData{CityMessage(GameMessageTypes t=GAMEMESSAGE_CITY):CvMessageData(t){}void Execute(){assert(GetCurrentThreadId()==mainThread);effects.push_back(800);}};
struct CyArgsList{void* makeFunctionArgs(){return NULL;}};
struct CvEventReporter{static CvEventReporter& getInstance(){static CvEventReporter e;return e;}void genericEvent(const char*,void*){}};
namespace TurnWorkProfile{void finishTurn(int){}}
struct CvPlotPaging{static void logWorldRefresh(int){}static void beginWorldRefresh(){}static void resetWorldRefresh(){}};
namespace WorldTurn{void rememberInputSelection(int){}void installEngineFacade(){}void removeEngineFacade(){}CvDLLUtilityIFaceBase* originalDll(){return &engine;}void advanceUnitPresentation();void clearUnitPresentation();}
#define PROFILE_EXTRA_FUNC()
#define FAssertMsg(a,b) assert(a)
#define FErrorMsg(a) assert(false)
#define SAFE_DELETE(p) {delete p;p=NULL;}
#define foreach_(decl,expr) for(decl=NULL;false;)
bool getBugOptionBOOL(const char*,bool){return false;}
'''+runtime+'\n#include "WorldTurnPython.h"\n'+(ROOT/'Sources/WorldTurnPopupPython.inl').read_text()+'\n#include "WorldTurnText.h"\n'+mission+'\n'+ending+'\n'+playerPopup+'\nnamespace WorldTurn{'+deferPlayerPopup+'}\n'+r'''
namespace WorldTurn{int engineViewRefreshes=0;struct EngineReadView{bool isCityScreenUp;std::set<CvCity*> selectedCities;}engineReadView;bool engineViewReady=false;
int presentationClears=0;bool clearedWhileAnimating=false;
void advanceUnitPresentation(){}
void clearUnitPresentation(){++presentationClears;if(active->unitPreview.animating())clearedWhileAnimating=true;active->unitPreview.units.clear();active->unitPreview.revealed.clear();active->unitPreview.visible.clear();}
void refreshEngineView(){assert(GetCurrentThreadId()==mainThread);++engineViewRefreshes;engineReadView.isCityScreenUp=false;engineViewReady=true;}
void captureEngineView(){refreshEngineView();}
int previewDraws=0;void prepareInputPresentation(){assert(inputPresentation()&&pending());}
void previewMessage(CvMessageData* message){if(message->getType()==GAMEMESSAGE_DO_COMMAND){PromotionMessage* p=static_cast<PromotionMessage*>(message);active->preview.add(0,0,p->promotion,true);}}
void redrawInputPresentation(){assert(GetCurrentThreadId()==mainThread&&inputPresentation()&&pending());if(active->preview.has(0,0,17)){assert(previewPromotion(0,0,17)&&previewLevels(0,0)==1);assert(effects.empty());++previewDraws;}}

void flushEngineBatch(){assert(GetCurrentThreadId()==mainThread);flushGlows();for(std::map<std::pair<int,int>,bool>::const_iterator i=active->dirty.begin();i!=active->dirty.end();++i)gDLL->getInterfaceIFace()->setDirty(i->first.second,i->second);active->dirty.clear();}
class CacheProbe{CvDLLInterfaceIFaceBase* backend;public:CacheProbe():backend(gDLL->getInterfaceIFace()){}
'''+cachedMethods+r'''
};
class PromotionProbe{CvDLLEntityIFaceBase* backend;public:PromotionProbe(CvDLLEntityIFaceBase* b):backend(b){}
'''+promotionMethod+r'''
};}
static PyObject* markPopup(PyObject*,PyObject* args){int tag;if(!PyArg_ParseTuple(args,"i",&tag))return NULL;assert(GetCurrentThreadId()==mainThread&&!WorldTurn::inSimulation());if(WorldTurn::active)assert(WorldTurn::active->messages.empty());popupEvents.push_back(tag);nativePopupVisible=true;Py_INCREF(Py_None);return Py_None;}
static PyMethodDef markDefinition={"_mark",markPopup,METH_VARARGS,NULL};
void setupPopupPython(){PyObject* m=PyImport_AddModule("CvPythonExtensions");PyObject* d=PyModule_GetDict(m);PyDict_SetItemString(d,"__builtins__",PyEval_GetBuiltins());PyObject* mark=PyCFunction_New(&markDefinition,NULL);assert(mark);PyDict_SetItemString(d,"_mark",mark);Py_DECREF(mark);PyObject* r=PyRun_String("class CyPopup(object):\n def launch(self,tag):\n  _mark(tag)\n",Py_file_input,d,d);if(!r)PyErr_Print();assert(r);Py_DECREF(r);}
void popupOnPromotion(){assert(PyRun_SimpleString("import CvPythonExtensions as e; p=e.CyPopup(); p.launch(44); del p")==0);}
int forwarded=0;std::vector<UINT> inputOrder;HWND testWindow=NULL;
LRESULT CALLBACK fixtureWindow(HWND h,UINT m,WPARAM w,LPARAM l){if(m==WorldTurnView::FrozenView::replayMessageId()){WorldTurnView::Input e;if(!WorldTurnView::FrozenView::takeReplay(h,w,l,e))return 0;WorldTurnView::FrozenView::ReplayScope modifiers(e.modifiers);return fixtureWindow(h,e.message,e.w,e.l);}LRESULT result;if(WorldTurnView::FrozenView::filter(h,m,w,l,WorldTurn::engineRpcActive(),result))return result;if(m==WM_LBUTTONDOWN||m==WM_LBUTTONUP||m==WM_KEYDOWN||m==WM_MOUSEMOVE){if(m==WM_LBUTTONUP&&WorldTurn::inputPresentation())assert(WorldTurn::deferMessage(new PromotionMessage(17)));++forwarded;inputOrder.push_back(m);}return DefWindowProc(h,m,w,l);}
void viewTest(){
 WNDCLASS cls={0};cls.lpfnWndProc=fixtureWindow;cls.hInstance=GetModuleHandle(NULL);cls.lpszClassName="WorldViewFixture";cls.hCursor=LoadCursor(NULL,IDC_ARROW);assert(RegisterClass(&cls));
 HWND w=CreateWindow(cls.lpszClassName,"fixture",WS_OVERLAPPEDWINDOW,0,0,400,250,NULL,NULL,cls.hInstance,NULL);assert(w);
 WorldTurnView::FrozenView view;view.begin();SendMessage(w,WM_LBUTTONDOWN,MK_SHIFT,MAKELPARAM(10,20));PostMessage(w,WM_KEYDOWN,VK_CONTROL,0);PostMessage(w,WM_LBUTTONUP,0,MAKELPARAM(30,40));PostMessage(w,WM_MOUSEMOVE,0,1);PostMessage(w,WM_MOUSEMOVE,0,2);view.collect();assert(forwarded==0);view.end(true);
 assert(view.firstCollectQpc>0&&view.firstInputQpc>0&&view.releasedQpc>=view.firstCollectQpc);
 HCURSOR hand=LoadCursor(NULL,IDC_HAND);assert(hand);SetCursor(hand);view.begin();SetCursor(cls.hCursor);
 LRESULT cursorResult=0;assert(WorldTurnView::FrozenView::filter(w,WM_SETCURSOR,0,MAKELPARAM(HTCLIENT,WM_MOUSEMOVE),false,cursorResult));assert(cursorResult==TRUE&&GetCursor()==hand&&view.cursorRestores==1);
 assert(!WorldTurnView::FrozenView::filter(w,WM_SETCURSOR,0,MAKELPARAM(HTCLIENT,WM_MOUSEMOVE),true,cursorResult));view.end(false);
 SetCursor(NULL);view.begin();SetCursor(cls.hCursor);assert(WorldTurnView::FrozenView::filter(w,WM_SETCURSOR,0,MAKELPARAM(HTCLIENT,WM_MOUSEMOVE),false,cursorResult));assert(GetCursor()==NULL);view.end(false);SetCursor(cls.hCursor);
 assert(forwarded==0);MSG message;while(PeekMessage(&message,NULL,0,0,PM_REMOVE))DispatchMessage(&message);
 assert(forwarded==4&&inputOrder[0]==WM_LBUTTONDOWN&&inputOrder[1]==WM_KEYDOWN&&inputOrder[2]==WM_LBUTTONUP&&inputOrder[3]==WM_MOUSEMOVE&&view.begins==1&&view.ends==1);
 view.begin();SendMessage(w,WM_MOUSEMOVE,0,2);view.end(true);assert(PeekMessage(&message,w,WorldTurnView::FrozenView::replayMessageId(),WorldTurnView::FrozenView::replayMessageId(),PM_REMOVE));WorldTurnView::Input rejected;assert(!WorldTurnView::FrozenView::takeReplay(w,message.wParam+1,message.lParam,rejected));DispatchMessage(&message);assert(forwarded==5);
 view.begin();view.previewBegin();LRESULT blocked=0;
 assert(WorldTurnView::FrozenView::filter(w,WM_CLOSE,0,0,true,blocked));
 assert(WorldTurnView::FrozenView::filter(w,WM_KEYDOWN,VK_ESCAPE,0,true,blocked));
 assert(!WorldTurnView::FrozenView::filter(w,WM_LBUTTONUP,0,MAKELPARAM(200,150),true,blocked));
 view.previewEnd();view.end(false);assert(forwarded==5);testWindow=w;
 puts("PASS frozen original-window input capture/FIFO/coalescing/cancel; no game callback before publication");
}
int deferredCalls=0,deferredLiving=0;
struct Deferred:WorldTurn::Call{Deferred(){++deferredLiving;}~Deferred(){--deferredLiving;}void execute(){assert(GetCurrentThreadId()==mainThread);assert(WorldTurn::pending());const unsigned n=WorldTurn::active->task.submissions();assert(!WorldTurn::begin(NULL,NULL)&&WorldTurn::active->task.submissions()==n);++deferredCalls;}};
int glowValue=-1,glowCalls=0,glowLiving=0;
struct Glow:WorldTurn::Call{int value;explicit Glow(int v):value(v){++glowLiving;}~Glow(){--glowLiving;}void execute(){assert(GetCurrentThreadId()==mainThread);glowValue=value;++glowCalls;}};
int worldValue=0,completions=0;bool failRpc=false;
struct EngineCall:WorldTurn::Call{int* result;void execute(){assert(GetCurrentThreadId()==mainThread);assert(PyThreadState_Get()==WorldTurn::active->mainPython||!WorldTurn::active->released);PyObject* p=Py_BuildValue("s","main");assert(p);Py_DECREF(p);if(failRpc)throw std::runtime_error("specific RPC failure");*result=37;}};
void world(void*){
 if(WorldTurn::onWorker()){assert(WorldTurn::onWorker());assert(PyThreadState_Get()==WorldTurn::active->python);}else assert(GetCurrentThreadId()==mainThread);
 int out=0;EngineCall call;call.result=&out;WorldTurn::dispatch(call,"engine test");assert(out==37);

 // Real Python2.4 functions, immediate side effects and borrowed argument lifetime.
 assert(PyRun_SimpleString("import __main__; __main__._batch_value=0\ndef _batch_add(x):\n global _batch_value\n _batch_value += x\n return _batch_value\ndef default_impl(x):\n return x+1\ndef _batch_fail(x):\n raise ValueError('expected')\ndef _batch_noargs():\n return 19\n")==0);
 const unsigned beforePython=WorldTurn::active->calls;
 const int oldArgs=pythonArgBuilds,oldDefaults=pythonDefaultReads;
 PythonArgs args(7);const int refs=args.tuple->ob_refcnt;long value=-1;bool usingDefault=false;
 assert(WorldTurn::pythonInvokeResult("__main__","_batch_add",&args,&value)&&value==7);
 assert(WorldTurn::pythonInvokeResult("__main__","_batch_add",&args,&value)&&value==14);
 assert(WorldTurn::pythonInvokeResult("__main__","default_impl",&args,&value,&usingDefault)&&value==8&&usingDefault);
 assert(pythonDefaultReads==oldDefaults+1);
 assert(WorldTurn::pythonInvoke("__main__","_batch_add",&args,&usingDefault)&&!usingDefault);
 assert(pythonDefaultReads==oldDefaults+2);
 value=123;usingDefault=true;
 assert(!WorldTurn::pythonInvokeResult("__main__","_batch_fail",&args,&value,&usingDefault)&&value==123&&!usingDefault);
 assert(!WorldTurn::pythonInvoke("__main__","_batch_missing",&args));
 assert(WorldTurn::pythonInvokeResult("__main__","_batch_noargs",static_cast<const PythonArgs*>(NULL),&value)&&value==19);
 assert(pythonArgBuilds==oldArgs+6&&args.tuple->ob_refcnt==refs);
 assert(WorldTurn::active->calls==beforePython+(WorldTurn::onWorker()?7:0));
 // Failure returns across the existing RPC exception channel; no partial result.
 value=456;bool pythonException=false;
 try{WorldTurn::pythonInvokeResult("__main__","cpp_failure",&args,&value);}catch(const std::exception& e){pythonException=std::string(e.what())=="batched Python failure";}
 assert(pythonException&&value==456&&args.tuple->ob_refcnt==refs);
 float floating=2.5f;bool boolean=true;assert(wcscmp(worldTurnText(L"tag",31,"text",floating,boolean).c_str(),L"typed")==0);
 TextProxy proxy;CvDLLUtilityIFaceBase* text=&proxy;
 assert(wcscmp(text->getText(L"plain").c_str(),L"plain")==0);
 assert(wcscmp(text->getText(L"wide",L"Tibet").c_str(),L"wide")==0);
 assert(wcscmp(text->getText(L"tag",31,"text",floating,boolean).c_str(),L"typed")==0);
 if(WorldTurn::onWorker()&&WorldTurn::continuous()){
  WorldTurn::CacheProbe cache;const unsigned before=WorldTurn::active->calls;
  for(int i=0;i<500;++i){assert(!cache.isCityScreenUp());assert(!cache.isCitySelected(NULL));cache.setDirty(1,true);cache.setDirty(1,false);assert(!cache.isDirty(1));}
  assert(WorldTurn::active->calls==before&&WorldTurn::active->dirty.size()==1);
  CvUnitEntity entity;
  for(int i=0;i<500;++i)WorldTurn::queueGlow(new Glow(i),&entity);
  assert(glowLiving==1&&WorldTurn::active->glows.size()==1);const int oldGlows=glowCalls;

  CvDLLEntityIFaceBase entityBackend;WorldTurn::PromotionProbe promotions(&entityBackend);
  for(int i=0;i<500;++i)promotions.updatePromotionLayers(&entity);
  assert(entity.updates==0&&WorldTurn::active->glows.size()==2&&WorldTurn::active->promotionIndex.size()==1);
  const int beforePureWrites=dirtyWrites,beforePureRefresh=WorldTurn::engineViewRefreshes;
  EngineCall pure;pure.result=&out;pure.presentationBarrier=false;
  WorldTurn::dispatch(pure,"read-only test");
  assert(dirtyWrites==beforePureWrites&&glowCalls==oldGlows&&entity.updates==0);
  assert(WorldTurn::engineViewRefreshes==beforePureRefresh);
  const int oldWrites=dirtyWrites;WorldTurn::dispatch(call,"flush barrier");
  assert(entity.updates==1&&WorldTurn::active->promotionIndex.empty());
  assert(WorldTurn::engineViewRefreshes==beforePureRefresh+1);
  entity.alive=false; // Destruction after a barrier cannot leave a queued stale pointer.
assert(dirtyWrites==oldWrites+1&&!dirtyState[1]&&glowCalls==oldGlows+1&&glowValue==499&&glowLiving==0);
  int oldDeferred=deferredCalls;assert(WorldTurn::deferCompletion(new Deferred,"CvDLLUtilityIFaceBase::callUpdater"));assert(WorldTurn::deferCompletion(new Deferred,"CvDLLUtilityIFaceBase::callUpdater"));assert(deferredLiving==1&&deferredCalls==oldDeferred);
 }
 if(exercisePopups&&WorldTurn::continuous()){
  WorldTurn::CacheProbe proxy;const int before=notifications;
  proxy.addMessage(0,false,1,L"informational",NULL,0,NULL,0,0,0,false,false);assert(notifications==before+1);
  players[0].addPopup(new CvPopupInfo(77),true);assert(players[0].m_listPopups.empty());
  proxy.addPopup(new CvPopupInfo(11),0,true,false);proxy.popupLaunch(&rawPopup,true,3,9);
  assert(PyRun_SimpleString("import CvPythonExtensions as e; p=e.CyPopup(); p.launch(33); del p")==0);
  assert(popupEvents.empty()&&WorldTurn::active->popups.size()==4);
 }
 for(int i=0;i<24;++i){PyObject* p=Py_BuildValue("i",i);assert(p);Py_DECREF(p);assert(!WorldTurn::previewPromotion(0,0,17));++worldValue;Sleep(1);WorldTurn::checkpoint();}
 if(!WorldTurn::active->collectMethodStats)assert(WorldTurn::active->methods.empty());
 else if(WorldTurn::onWorker())assert(WorldTurn::active->methods["Python::callWithArgs"].rpc==7&&WorldTurn::active->methods["Python::callWithoutArgs"].rpc==1);
 puts("PASS fused Python arguments/call/override: one RPC, real Python2.4 immediate effects, failure and reference lifetime; promotion coalescing and pure-read barriers; optional diagnostics independent of updater deduplication");
 ++GC.game.turn;++completions;
}
void resetPlan(){WorldTurn::active->planning=true;WorldTurn::active->endRequested=false;players[0].m_bEndTurn=false;players[0].autoMoves=false;effects.clear();}
int renderedFrames=0;
void drain(){int count=0;while(WorldTurn::pending()){assert(++count<10000);if(!WorldTurn::pump()){
 if(WorldTurn::inputPresentation()){
  assert(WorldTurn::active->renderPending&&WorldTurn::engineRpcActive()&&!WorldTurn::active->released);
  assert(WorldTurn::active->status==WorldTurn::RPC||WorldTurn::active->status==WorldTurn::PARKED);
  const int stable=worldValue;Sleep(2);assert(worldValue==stable&&WorldTurn::previewPromotion(0,0,17));++renderedFrames;
 }
 Sleep(1);
}}}
int exitCallbacks=0;
volatile LONG holdCallbackDone=0;
void holdWorld(void*){InterlockedExchange(&holdCallbackDone,1);}
static PyObject* previousExit(PyObject*,PyObject*){
 assert(Py_IsInitialized()&&PyThreadState_Get()!=NULL);
 assert(WorldTurn::active==NULL&&ValueTask::allIdle());++exitCallbacks;
 Py_INCREF(Py_None);return Py_None;
}
static PyMethodDef previousExitDefinition={"previousExit",previousExit,METH_NOARGS,NULL};
void setPreviousExit(){PyObject* callback=PyCFunction_New(&previousExitDefinition,NULL);assert(callback);assert(PySys_SetObject("exitfunc",callback)==0);Py_DECREF(callback);}
int main(int argc,char** argv){
 WorldTurn::poll();assert(WorldTurn::active==NULL&&!WorldTurn::worldRuntimeInstalled);
 const bool finalize=argc>1&&strncmp(argv[1],"--finalize",10)==0;
 const bool animationBoundary=argc>1&&strcmp(argv[1],"--animation-boundary")==0;
 const bool hold=animationBoundary||(argc>1&&strcmp(argv[1],"--minimum-hold")==0);
 const bool bugOptions=argc>1&&strcmp(argv[1],"--bug-options")==0;
 const bool serial=argc>1&&strncmp(argv[1],"--serial",8)==0;const bool continuousMode=hold||finalize||(argc>1&&(strcmp(argv[1],"--continuous")==0||strcmp(argv[1],"--serial-continuous")==0||bugOptions));
 mainThread=GetCurrentThreadId();_putenv(bugOptions?"C2C_WORLD_WORKER=":serial?"C2C_WORLD_WORKER=2":"C2C_WORLD_WORKER=1");if(bugOptions)WorldTurn::setDynamicTurns(true);_putenv(bugOptions?"C2C_WORLD_CONTINUOUS=":continuousMode?"C2C_WORLD_CONTINUOUS=1":"C2C_WORLD_CONTINUOUS=0");_putenv("C2C_WORLD_WORKER_SLICE_MS=1");Py_NoSiteFlag=1;Py_Initialize();setupPopupPython();if(finalize)setPreviousExit();WorldTurn::poll();assert(WorldTurn::active==NULL&&!WorldTurn::worldRuntimeInstalled);WorldTurn::initialize();
 viewTest();
 if(hold){
  _putenv("C2C_WORLD_MIN_DURATION_MS=250");const DWORD start=GetTickCount();
  assert(WorldTurn::begin(holdWorld,NULL));
  while(!InterlockedCompareExchange(&holdCallbackDone,0,0)){assert(GetTickCount()-start<2000);Sleep(1);}
  WorldTurn::mainAcquire();assert(WorldTurn::pending()&&effects.empty());
  const int clears=WorldTurn::presentationClears;
  if(animationBoundary){WorldTurn::UnitMotionPreview motion;motion.moving=true;motion.until=GetTickCount()+60000;WorldTurn::active->unitPreview.units[std::make_pair(0,0)]=motion;}
  assert(WorldTurn::deferMessage(new CvNetPushMission(0,701)));
  PostMessage(testWindow,WM_LBUTTONUP,0,MAKELPARAM(200,150));
  drain();assert(GetTickCount()-start>=240&&WorldTurn::active->inputFrames>0&&renderedFrames>0);
  assert(effects.size()==2&&effects[0]==701&&effects[1]==1017);effects.clear();
  assert(WorldTurn::presentationClears==clears+1&&WorldTurn::active->unitPreview.units.empty());
  if(animationBoundary)assert(WorldTurn::clearedWhileAnimating);
  assert(WorldTurn::pump()&&WorldTurn::pump());
  assert(WorldTurn::active->executed==2&&effects.empty()&&WorldTurn::presentationClears==clears+1);
  _putenv("C2C_WORLD_MIN_DURATION_MS=120000");holdCallbackDone=0;
  assert(WorldTurn::begin(holdWorld,NULL));const DWORD cancelStart=GetTickCount();
  if(animationBoundary){WorldTurn::mainAcquire();WorldTurn::UnitMotionPreview motion;motion.moving=true;WorldTurn::active->unitPreview.units[std::make_pair(0,0)]=motion;}
  assert(WorldTurn::deferMessage(new CvNetPushMission(0,702)));WorldTurn::shutdown();
  assert(GetTickCount()-cancelStart<2000&&effects.empty()&&livingMessages==0);
  DestroyWindow(testWindow);Py_Finalize();
  puts("PASS diagnostic minimum Fluid duration, input after callback completion, publication/cleanup during animation, nested and repeated pump without duplicate merge, and immediate cancellation of a 120-second hold");return 0;
 }
 if(finalize){
  for(int cycle=0;cycle<2;++cycle){
   if(cycle){Py_Initialize();setupPopupPython();setPreviousExit();WorldTurn::initialize();}
   // Reload must not accumulate exit callbacks or retain references belonging
   // to a previous interpreter. A previously installed callback is preserved.
   PyObject* hook=PySys_GetObject("_c2c_world_exit_hook");assert(hook);
   WorldTurn::shutdown();WorldTurn::initialize();assert(PySys_GetObject("_c2c_world_exit_hook")==hook);
   assert(WorldTurn::begin(world,NULL));
   const bool pending=strcmp(argv[1],"--finalize-pending")==0;
   if(!pending)drain();else{
    WorldTurn::mainAcquire();WorldTurn::CacheProbe proxy;proxy.addPopup(new CvPopupInfo(55),0,true,false);
    assert(PyRun_SimpleString("import CvPythonExtensions as e; p=e.CyPopup(); p.launch(66); del p")==0);
    assert(WorldTurn::active->popups.size()==2);
   }
   // Match Civ4's quit order: Python finalization precedes CvGame teardown.
   Py_Finalize();assert(!Py_IsInitialized()&&WorldTurn::active==NULL&&ValueTask::allIdle());
   assert(WorldTurn::popupClass==NULL&&WorldTurn::popupOriginal==NULL&&WorldTurn::popupWrapper==NULL&&WorldTurn::popupModule==NULL);
   assert(popupInfosAlive==0&&popupEvents.empty()&&exitCallbacks==cycle+1);
   WorldTurn::shutdown(); // Later native destruction is idempotent.
  }
  DestroyWindow(testWindow);puts("PASS Python2.4 finalization before native teardown, idle/pending worker cancellation, owned popup cleanup, prior exit callback chaining, reload idempotence and interpreter restart");return 0;
 }
 WorldTurn::acceptedEndTurn(1);assert(WorldTurn::endTurnQpc==0);
 WorldTurn::acceptedEndTurn(0,true);const __int64 accepted=WorldTurn::endTurnQpc;assert(accepted>0&&WorldTurn::endTurnSource==2);
 WorldTurn::acceptedEndTurn(0);assert(WorldTurn::endTurnQpc==accepted&&WorldTurn::endTurnSource==2);
 if(continuousMode){
  const unsigned submissions=WorldTurn::active->task.submissions(),creations=WorldTurn::active->task.creations();
  PyThreadState* gil=PyThreadState_Get();DestroyWindow(testWindow);
  assert(!WorldTurn::begin(world,NULL));
  assert(worldValue==0&&!WorldTurn::pending()&&WorldTurn::active->status==WorldTurn::IDLE&&!WorldTurn::active->planning);
  assert(WorldTurn::active->task.submissions()==submissions&&WorldTurn::active->task.creations()==creations);
  assert(PyThreadState_Get()==gil);
  testWindow=CreateWindow("WorldViewFixture","fixture",WS_OVERLAPPEDWINDOW,0,0,400,250,NULL,NULL,GetModuleHandle(NULL),NULL);assert(testWindow);
 }

 exercisePopups=continuousMode;
 // Idle actions pass through immediately, including promotions and missions.
 CvMessageData* idle=new PromotionMessage(3);assert(!WorldTurn::deferMessage(idle));idle->Execute();delete idle;
 assert(effects.size()==1&&effects[0]==1003);effects.clear();assert(!WorldTurn::planningView(0));
 if(serial){assert(WorldTurn::begin(world,NULL));assert(!WorldTurn::pending()&&WorldTurn::active->messages.empty());}
 else{
  assert(WorldTurn::begin(world,NULL));assert(WorldTurn::pending());
  if(bugOptions){WorldTurn::setDynamicTurns(false);assert(WorldTurn::mode()==0&&WorldTurn::enabled()&&WorldTurn::pending());}
  assert(WorldTurn::deferMessage(new CvNetPushMission(0,101)));
  assert(WorldTurn::deferMessage(new CityMessage));
  assert(WorldTurn::deferMessage(new CvNetPushMission(0,102,true)));
  if(continuousMode)PostMessage(testWindow,WM_LBUTTONUP,0,MAKELPARAM(200,150));
  const unsigned submitted=WorldTurn::active->task.submissions();assert(!WorldTurn::begin(NULL,NULL)&&WorldTurn::active->task.submissions()==submitted);
  drain();assert(WorldTurn::active->messages.empty()&&!WorldTurn::active->planning);
  assert(effects.size()==(continuousMode?4:3));assert(effects[0]==101&&effects[1]==800&&effects[2]==102);
  if(continuousMode){assert(effects[3]==1017&&WorldTurn::previewDraws>0&&WorldTurn::active->inputFrames>0&&renderedFrames>0);assert(!WorldTurn::active->preview.has(0,0,17));}
 }
 if(continuousMode){
  assert(players[0].m_listPopups.size()==1&&players[0].m_listPopups.front()->tag==77&&popupEvents.empty());
  const unsigned effectCount=(unsigned)effects.size();players[0].setEndTurn(true);assert(effects.size()==effectCount&&WorldTurn::active->endRequested);
  const unsigned delivered=WorldTurn::active->popupReleased;WorldTurn::poll();assert(WorldTurn::active->popupReleased==delivered);
  delete players[0].m_listPopups.front();players[0].m_listPopups.clear();nativePopupVisible=true;
  WorldTurn::poll();assert(popupEvents.empty());
  const int expected[]={11,22,33,44};const int total=serial?3:4;
  for(int n=0;n<total;++n){
   nativePopupVisible=false;WorldTurn::poll();assert((int)popupEvents.size()==n+1&&popupEvents[n]==expected[n]&&nativePopupVisible);
   const unsigned count=WorldTurn::active->popupReleased;WorldTurn::poll();assert(WorldTurn::active->popupReleased==count);
  }
  nativePopupVisible=false;WorldTurn::poll();assert(!WorldTurn::active->popupAwaiting&&popupInfosAlive==0&&WorldTurn::active->popups.empty());assert(effects.size()==effectCount+1&&effects.back()==900);effects.pop_back();players[0].m_bEndTurn=false;players[0].autoMoves=false;
 }
 if(bugOptions){assert(WorldTurn::mode()==0&&WorldTurn::enabled());const int stable=worldValue;assert(!WorldTurn::begin(world,NULL)&&worldValue==stable&&!WorldTurn::pending());WorldTurn::setDynamicTurns(true);}
 exercisePopups=false;popupEvents.clear();
 assert(worldValue==24&&completions==1);effects.clear();
 // A new action after publication must execute in this turn, without End Turn.
 idle=new PromotionMessage(4);assert(!WorldTurn::deferMessage(idle));idle->Execute();delete idle;
 assert(effects.size()==1&&effects[0]==1004);effects.clear();
 players[0].idle=true;players[0].setEndTurn(true);assert(effects.empty());
 players[0].idle=false;players[0].trait=true;players[0].setEndTurn(true);assert(effects.empty());
 players[0].setEndTurn(true);assert(effects.size()==1&&effects[0]==900);effects.clear();players[0].m_bEndTurn=false;
 // End Turn while computation is pending: commit FIFO first, then automoves.
 assert(WorldTurn::begin(world,NULL));
 if(!serial){assert(WorldTurn::deferMessage(new CvNetPushMission(0,201)));players[0].setEndTurn(true);assert(effects.empty());assert(WorldTurn::active->endRequested);drain();assert(effects.size()==2&&effects[0]==201&&effects[1]==900);}
 else{players[0].setEndTurn(true);assert(effects.size()==1&&effects[0]==900);}
 effects.clear();players[0].m_bEndTurn=false;
 if(!serial){
  assert(WorldTurn::active->task.creations()==1);
  assert(WorldTurn::begin(world,NULL));assert(WorldTurn::deferMessage(new CvNetPushMission(0,301)));GC.game.owner=1;drain();assert(effects.empty()&&WorldTurn::active->messages.empty());GC.game.owner=0;
  // A missing unit is resolved against the final world and is skipped safely.
  assert(WorldTurn::begin(world,NULL));assert(WorldTurn::deferMessage(new CvNetPushMission(1,401)));players[0].dead[1]=true;drain();assert(effects.empty());players[0].dead[1]=false;
  failRpc=true;assert(WorldTurn::begin(world,NULL));bool caught=false;try{drain();}catch(const std::exception&e){caught=std::string(e.what())=="specific RPC failure";}assert(caught&&!WorldTurn::pending());failRpc=false;
  assert(WorldTurn::begin(world,NULL));assert(WorldTurn::deferMessage(new PromotionMessage(77)));
  if(continuousMode){WorldTurn::mainAcquire();WorldTurn::CacheProbe proxy;proxy.addPopup(new CvPopupInfo(55),0,true,false);assert(PyRun_SimpleString("import CvPythonExtensions as e; p=e.CyPopup(); p.launch(66); del p")==0);assert(WorldTurn::active->popups.size()==2);WorldTurn::mainRelease();}
  WorldTurn::shutdown();assert(effects.empty()&&popupEvents.empty()&&popupInfosAlive==0);
 }else WorldTurn::shutdown();
 assert(PyRun_SimpleString("import CvPythonExtensions as e; p=e.CyPopup(); p.launch(77); del p")==0);assert(popupEvents.size()==1&&popupEvents[0]==77);
 assert(livingMessages==0&&ValueTask::allIdle()&&deferredLiving==0&&glowLiving==0);DestroyWindow(testWindow);Py_Finalize();
 puts("PASS one popup at a time until acknowledgement, FIFO after worker and merged orders; Python2.4 launch held by owned references; informational addMessage immediate; actual runtime pending-only FIFO, automatic same-turn commit, idle immediate actions, promotion preview invisible to worker, exclusive input frames, End Turn/publication barrier, cancellation/death/owner changes, Python2.4 GIL/RPC and stable worker");

}
'''
# Python 2.4 predates PyGILState_Check. Reading the current state is the assertion.
code=code.replace('assert(PyGILState_Check()==1);','assert(PyThreadState_Get()!=NULL);')

# Extract the actual optimized wrappers into the existing threaded/Python suite.
textMethods='\n'.join(function(bridge,s).replace('uint32_t','unsigned') for s in (' CvWString getObjectText(', ' void setCurrentLanguage(', ' void addText(', ' void logMsg('))
extra=r"""
namespace WorldTurn {class TextProbe {CvDLLUtilityIFaceBase* backend;public:TextProbe():backend(originalDll()){}
METHODS
};}
void checkTextThread(){assert(GetCurrentThreadId()==mainThread);assert(PyThreadState_Get()!=NULL);
 assert(!WorldTurn::active->released);
}
void textProbe(){
 WorldTurn::TextProbe p;if(!getenv("C2C_FLUID_OPT"))assert(WorldTurn::fluidOptMode()==5);const int before=objectReads;const bool cached=(WorldTurn::fluidOptMode()&1)&&WorldTurn::onWorker()&&WorldTurn::continuous();
 CvWString expected=L"alpha/base/literal";expected+=objectVersion?L"/new":L"/old";
 for(int i=0;i<9;++i)assert(wcscmp(p.getObjectText(L"alpha",0,true).c_str(),expected.c_str())==0);
 p.getObjectText(L"alpha",1,true);p.getObjectText(L"alpha",0,false);p.getObjectText(L"alpha",0,false);
 assert(objectReads==before+(cached?4:12));
 p.setCurrentLanguage(1);int old=objectReads;assert(wcscmp(p.getObjectText(L"alpha",0,true).c_str(),L"alpha/base/literal/new")==0);p.getObjectText(L"alpha",0,true);assert(objectReads==old+(cached?1:2));
 p.addText("TXT_KEY_X",L"value",L"",L"");old=objectReads;p.getObjectText(L"alpha",0,true);assert(objectReads==old+1);
 CvWString a(L"x\0a",3),b(L"x\0b",3);old=objectReads;p.getObjectText(a,0,true);p.getObjectText(b,0,true);assert(objectReads==old+2);
 p.logMsg("fixture.log","value",false,false);bool caught=false;try{p.logMsg("fixture.log","throw",false,false);}catch(const std::exception& e){caught=strcmp(e.what(),"cpp log failure")==0;}assert(caught);
 if(WorldTurn::onWorker())assert(PyThreadState_Get()==WorldTurn::active->python);
}
""".replace('METHODS',textMethods)
code=code.replace('void world(void*){',extra+'\nvoid world(void*){\n textProbe();')
assert 'textProbe();' in code

# The runtime owns city previews as well as promotions. Keep the actual queue
# container in this thread/GIL fixture; full city packets are exercised by
# FluidCityQueueRegression and the native game fixture.
city_preview = (ROOT/'Sources/WorldCityQueuePreview.h').read_text()
city_preview = re.sub(r'^#(?:include|pragma)[^\n]*\n', '', city_preview, flags=re.M)
code = code.replace('#include "WorldInputPreview.h"', '#include "WorldInputPreview.h"\n'
    'enum { ORDER_MAINTAIN=3 }; struct OrderData { int eOrderType; };\n'
    '#include "WorldCitizenPreview.h"\n' + city_preview)

text_api = re.search(r'template<class\.\.\. Args> CvWString getText\([^;]+;',
    (ROOT/'Sources/CvDLLUtilityIFaceBase.h').read_text()).group(0)
code = code.replace('// TEXT_API', text_api)
sdk=native_sdk();repo=sdk.parents[1];winsdk=repo/'deps/Microsoft SDKs/Windows/v6.0';python=repo/'deps/Python24'
out=Path(os.environ.get('C2C_NATIVE_TEST_OUTPUT',str(ROOT/'Build/NativeAIRegression/world-turn')))
out.mkdir(parents=True,exist_ok=True);(out/'fixture.cpp').write_text(code,encoding='ascii')
env=dict(os.environ);env.pop('C2C_FLUID_OPT',None);env['PATH']=str(sdk/'bin')+os.pathsep+str(python/'libs')+os.pathsep+env['PATH']
compiler=repo/'PerformanceFinalClang23_2026-11-25/llvm/bin/clang-cl.exe'
assert 'clang version 23.1.6' in subprocess.check_output([str(compiler),'--version'],text=True)
modern=repo/'OpenCiv4/deps/msvc/VC/Tools/MSVC/14.44.35207';winsdk=repo/'OpenCiv4/deps/msvc/Windows Kits/10';ver='10.0.26100.0'
includes=[modern/'include',winsdk/'Include'/ver/'ucrt',winsdk/'Include'/ver/'shared',winsdk/'Include'/ver/'um',python/'include',ROOT/'Sources']
libs=[repo/'CrossCompilerDeterminism/msvc/lib/x86',winsdk/'Lib'/ver/'ucrt/x86',winsdk/'Lib'/ver/'um/x86',python/'libs']
cmd=[str(compiler),'--target=i686-pc-windows-msvc','/nologo','/W0','/O2','/MD','/EHsc','/std:c++14','/D_CRT_SECURE_NO_WARNINGS','/DC2C_WORKER120_DIAGNOSTICS=1','/clang:-fuse-ld=lld',*['/I'+str(p) for p in includes],'/Fefixture.exe','fixture.cpp','/link',*['/LIBPATH:'+str(p) for p in libs],'python24.lib','user32.lib']

with (out/'build.log').open('wb')as log:r=subprocess.run(cmd,cwd=out,env=env,stdout=log,stderr=subprocess.STDOUT)
if r.returncode:print((out/'build.log').read_text(encoding='latin1'));r.check_returncode()
cases=[(a,False) for a in ([],['--serial'],['--continuous'],['--serial-continuous'],['--bug-options'],['--finalize-idle'],['--finalize-pending'],['--minimum-hold'],['--animation-boundary'])]+[(['--continuous'],True)]
for args,stats in cases:
 env.pop('C2C_WORLD_WORKER_LOG',None)
 if stats:env['C2C_WORLD_WORKER_LOG']=str(out/'stats.tsv')
 r=subprocess.run([str(out/'fixture.exe')]+args,cwd=out,env=env,capture_output=True,timeout=40)
 print((r.stdout+r.stderr).decode(errors='replace'));(out/('stats-worker.log' if stats else args[0][2:]+'.log' if args else 'worker.log')).write_bytes(r.stdout+r.stderr);r.check_returncode()

for opt in (0,1,4,5):
 env['C2C_FLUID_OPT']=str(opt)
 r=subprocess.run([str(out/'fixture.exe'),'--continuous'],cwd=out,env=env,capture_output=True,timeout=60)
 (out/('optimization-'+str(opt)+'.log')).write_bytes(r.stdout+r.stderr)
 print((r.stdout+r.stderr).decode(errors='replace'));r.check_returncode()
print('PASS ordinary Fluid optimizations: default enabled, exact tag/form/NUL cache, language/dictionary/job invalidation, original GIL/exception/input/lifetime protocol and all diagnostic modes')
