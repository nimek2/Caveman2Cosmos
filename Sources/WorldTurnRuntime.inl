#pragma once
#include "WorldTurnRpc.h"
#include "Multitask.h"
#include "CvBugOptions.h"
#include "CvViewport.h"
#include "TurnThreadOptions.h"
#include "FrozenWorldView.h"
#include "Win32.h"
#include "ValueTask.h"
#include "CvGameAI.h"
#include "CvGlobals.h"
#include "CvPlayerAI.h"
#include "CvMessageData.h"
#include "CvPopupInfo.h"
#include "CvCity.h"
#include "CvUnit.h"
#include "CvInfos.h"
#include "CvTeamAI.h"
#include "CvPlot.h"
#include "CvSelectionGroup.h"
#ifdef C2C_PERFORMANCE_PORT_TEST
#include "CvMessageControl.h"
#endif
#include "CvEventReporter.h"
#include "CyArgsList.h"
#include "CvDLLUtilityIFaceBase.h"
#include "CvDLLInterfaceIFaceBase.h"
#include "CvPlotPaging.h"
#include "PlotRefreshQueue.h"
#include "WorldInputPreview.h"
#include "WorldCityQueuePreview.h"
#include "WorldCitizenPreview.h"
#include "WorldUnitPreview.h"
#include <stdexcept>
#include <vector>
#include <map>
#include <string>
namespace Multitask
{
 bool canRequestPlanning(PlayerTypes);
 bool movementSettled(const CvUnit&);
#ifdef C2C_PERFORMANCE_PORT_TEST
 int unpaidCityTicks();
#endif
}
namespace WorldTurn {
static DWORD workerThread=0;
static bool requestedDynamicTurns=true,worldRuntimeInstalled=false;
void setDynamicTurns(bool enabled){requestedDynamicTurns=enabled;}
// Between AI activations the simulation still runs on the owner thread.
// Only the input presentation frame impersonates an active human turn.
static bool early=false,earlyFrame=false;
static volatile LONG worldPending=0;
static volatile LONG publishing=0;
static unsigned rpcDepth=0;static bool testPlanning=false;
// Main-thread logical End Turn marker, captured before queued/automatic moves.
// Autoplay is labelled separately; it is not a physical mouse-click timestamp.
static __int64 endTurnQpc=0;static int endTurnOwner=-1,endTurnNumber=-1,endTurnSource=0;
void rememberInputSelection(int owner);
void acceptedEndTurn(int owner,bool autoplay){
 if(!enabled()||pending()||owner!=(int)GC.getGame().getActivePlayer())return;
 const int turn=GC.getGame().getGameTurn();
 if(endTurnQpc&&endTurnOwner==owner&&endTurnNumber==turn)return;
 LARGE_INTEGER q;QueryPerformanceCounter(&q);endTurnQpc=q.QuadPart;
 endTurnOwner=owner;endTurnNumber=turn;endTurnSource=autoplay?2:1;
 if(!autoplay)rememberInputSelection(owner);
}
int mode(){static const char* p=getenv("C2C_WORLD_WORKER");static int overrideMode=p?atoi(p):-1;return overrideMode>=0?overrideMode:(requestedDynamicTurns?1:0);}
bool enabled(){return (mode()!=0||worldRuntimeInstalled)&&!GC.getGame().isNetworkMultiPlayer()&&!GC.getGame().isHotSeat()&&!GC.getGame().isPbem()&&!GC.getGame().isMPOption(MPOPTION_SIMULTANEOUS_TURNS)&&!GC.getGame().isSimultaneousTeamTurns();}
bool onWorker(){return workerThread!=0&&GetCurrentThreadId()==workerThread;}
bool pending(){return worldPending!=0||publishing!=0||earlyFrame;}
bool continuous(){static const char* p=getenv("C2C_WORLD_CONTINUOUS");return p?atoi(p)!=0:true;}
bool engineRpcActive(){return early||rpcDepth!=0||inSimulation()||inputPresentation();}
int replayModifier(int key){return WorldTurnView::FrozenView::replayModifier(key);}
struct Cancelled{};
struct MethodStat {unsigned rpc,cached,batched;MethodStat():rpc(0),cached(0),batched(0){}};
struct MethodLess{bool operator()(const char* a,const char* b)const{return strcmp(a,b)<0;}};
enum Status {IDLE,RUNNING,PARKED,RPC,DONE};
struct State {
 ValueTask task;HANDLE signal,resume;volatile LONG status,pause,cancel;
 unsigned textEpoch;std::map<std::pair<std::string,unsigned>,CvWString> objectTexts;
 Call* call;PyThreadState* python;PyThreadState* mainPython;bool released,planning,endRequested,replaying,serialRunning;int owner,turn,finishedTurn;
 void(*callback)(void*);void* context;std::vector<CvMessageData*> messages,publicationMessages;
 WorldTurnView::FrozenView view;bool planningHuman;
 // Orders for queues already empty at End Turn belong to the next
 // economic tick. Keep them separate from commands for the following turn.
 std::vector<CvMessageData*> productionOrders;
 std::set<int> productionCities,governors;
 int advanceProduction;
 UnitPreviews unitPreview;
 struct SpyTarget { int plot,owner,city; };
 std::map<const CvMessageData*,SpyTarget> spyTargets;
 std::map<int,int> spyCosts;
 std::map<CvMessageData*,int> specialistTargets;
 // Upgrading replaces the native unit. Reserve the cost in the HUD only
 // and keep the real command in the same FIFO as promotions and movement.
 std::map<int,int> upgrades;
 int64_t reservedGold;
 void clearUpgrades(){upgrades.clear();reservedGold=0;}
 InputPreview preview;CityQueuePreview cityPreview;CitizenPreviews citizens;bool projectingCitizen;bool inputFrame;unsigned inputFrames;bool renderPending;DWORD renderUntil;
 typedef std::map<const char*,MethodStat,MethodLess> Methods;Methods methods;bool collectMethodStats,updaterQueued;
 std::map<std::pair<int,int>,bool> dirty;std::vector<Call*> completion;
 // Non-owning subset. Native contacts have a null popup descriptor.
 std::map<Call*,CvPopupInfo*> decisions;
 // Exactly one EXE dialog may be outstanding. The publication guard
 // is independent: a synchronous response can clear the wait inside execute().
 enum Wait { NONE, DIALOG, RESEARCH, WAR };
 Wait awaiting;
 PlayerTypes warLeader;
 std::vector<Call*> popups;
 bool popupPublishing,popupReady,manualCommerce,refreshDecisions,cityTransition;
 bool waiting() const { return awaiting!=NONE; }
 void acknowledge(Wait kind){ if(awaiting==kind)awaiting=NONE; }
 void publishPopup(Call* call,Wait kind){
  awaiting=kind;
  popupPublishing=true;
  try{call->execute();}
  catch(...){delete call;popupPublishing=false;awaiting=NONE;throw;}
  delete call;popupPublishing=false;++popupReleased;
 }
 void acknowledgeResearch(){
  // A player can choose from the HUD or the tech tree while the chooser
  // is minimized. A different queued popup is not an outstanding choice.
  if(awaiting==RESEARCH && GET_PLAYER((PlayerTypes)owner).getCurrentResearch()!=NO_TECH)
   acknowledge(RESEARCH);
 }unsigned popupQueued,popupReleased,popupDropped;
 std::vector<Call*> glows;std::map<void*,unsigned> glowIndex,promotionIndex;
 __int64 started,finished,workerCpu;unsigned calls,yields,queued,replaced,executed,dropped;char error[512];
 __int64 acceptedQpc;int acceptedSource;
 State():signal(NULL),resume(NULL),status(IDLE),pause(0),cancel(0),textEpoch(0),call(NULL),python(NULL),mainPython(NULL),released(false),planning(false),endRequested(false),replaying(false),serialRunning(false),owner(-1),turn(-1),finishedTurn(-1),callback(NULL),context(NULL),planningHuman(false),reservedGold(0),projectingCitizen(false),inputFrame(false),inputFrames(0),renderPending(false),renderUntil(0),collectMethodStats(false),updaterQueued(false),awaiting(NONE),warLeader(NO_PLAYER),popupPublishing(false),popupReady(false),manualCommerce(false),refreshDecisions(false),cityTransition(false),popupQueued(0),popupReleased(0),popupDropped(0),started(0),finished(0),workerCpu(0),calls(0),yields(0),queued(0),replaced(0),executed(0),dropped(0){error[0]=0;}
};
static State* active=NULL;
// Both tested optimizations are active for ordinary Fluid by default.
// Keep a diagnostic override without depending on the serial-economy experiment.
int fluidOptMode(){
 static const char* setting=getenv("C2C_FLUID_OPT");static const int selected=setting?atoi(setting):5;
 return selected==0||selected==1||selected==4||selected==5?selected:5;
}
typedef std::pair<std::string,unsigned> ObjectTextKey;
inline ObjectTextKey objectTextKey(const CvWString& text,unsigned form){return std::make_pair(std::string(reinterpret_cast<const char*>(text.c_str()),text.size()*sizeof(wchar_t)),form);}
bool cachedObjectText(const CvWString& tag,unsigned form,bool noSubs,CvWString& result){
 if(!(fluidOptMode()&1)||!onWorker()||!continuous()||!noSubs)return false;
 checkpoint();std::map<ObjectTextKey,CvWString>::const_iterator i=active->objectTexts.find(objectTextKey(tag,form));
 if(i==active->objectTexts.end())return false;result=i->second;noteCached("objectText::literalCache");return true;
}
unsigned objectTextEpoch(){return active?active->textEpoch:0;}
void cacheObjectText(const CvWString& tag,unsigned form,bool noSubs,const CvWString& value,unsigned epoch){
 if((fluidOptMode()&1)&&onWorker()&&continuous()&&noSubs&&active->textEpoch==epoch&&active->objectTexts.size()<4096)active->objectTexts[objectTextKey(tag,form)]=value;
}
void invalidateObjectText(){if(active){++active->textEpoch;active->objectTexts.clear();}}


void discardCompletions(){
 State& s=*active;for(unsigned i=0;i<s.completion.size();++i)delete s.completion[i];s.completion.clear();
}
void executeCompletions(bool afterPublication){
 State& s=*active;
 for(unsigned i=0;i<s.completion.size();++i){
  Call* c=s.completion[i];if(!c||c->afterWorldPublication!=afterPublication)continue;
  s.completion[i]=NULL;try{c->execute();}catch(...){delete c;throw;}delete c;
 }
}

void installEngineFacade();void removeEngineFacade();
void refreshEngineView();void captureEngineView();void flushEngineBatch();
void advanceUnitPresentation();
void clearUnitPresentation();
static bool unitFrameDue(){
 const UnitPreviews& p=active->unitPreview;
 return p.enabled && (active->refreshDecisions || !active->inputFrames || (!p.units.empty() && (LONG)(GetTickCount()-p.nextFrame)>=0 && p.animating()));
}
bool cityChoiceClosed();
void prepareInputPresentation(CvCity*);void previewMessage(CvMessageData*);void redrawInputPresentation();
void queueGlow(Call* call,void* entity){State& s=*active;if(s.collectMethodStats)++s.methods["CvDLLEntityIFaceBase::updateEnemyGlow"].batched;std::map<void*,unsigned>::iterator i=s.glowIndex.find(entity);if(i!=s.glowIndex.end()){delete s.glows[i->second];s.glows[i->second]=call;}else{s.glowIndex[entity]=(unsigned)s.glows.size();s.glows.push_back(call);}}
// Separate keys preserve glow and promotion updates for the same live entity.
void queuePromotionLayers(Call* call,void* entity){State& s=*active;
 if(s.collectMethodStats)++s.methods["CvDLLEntityIFaceBase::updatePromotionLayers"].batched;
 std::map<void*,unsigned>::iterator i=s.promotionIndex.find(entity);
 if(i!=s.promotionIndex.end()){delete s.glows[i->second];s.glows[i->second]=call;}
 else{s.promotionIndex[entity]=(unsigned)s.glows.size();s.glows.push_back(call);}
}
void flushGlows(){State& s=*active;std::vector<Call*> calls;calls.swap(s.glows);s.glowIndex.clear();s.promotionIndex.clear();for(unsigned i=0;i<calls.size();++i){try{calls[i]->execute();}catch(...){for(unsigned j=i;j<calls.size();++j)delete calls[j];throw;}delete calls[i];}}
void noteCached(const char* name){if(active&&active->collectMethodStats)++active->methods[name].cached;}
bool batchDirty(int domain,int bit,bool value){if(!onWorker()||!continuous())return false;active->dirty[std::make_pair(domain,bit)]=value;if(active->collectMethodStats)++active->methods[domain?"engine::SetDirty":"interface::setDirty"].batched;return true;}
bool pendingDirty(int domain,int bit,bool& value){if(!onWorker()||!continuous())return false;std::map<std::pair<int,int>,bool>::const_iterator i=active->dirty.find(std::make_pair(domain,bit));if(i==active->dirty.end())return false;value=i->second;return true;}
bool deferCompletion(Call* call,const char* name){if(!onWorker()||!continuous()){delete call;return false;}if(active->collectMethodStats)++active->methods[name].batched;if(strcmp(name,"CvDLLUtilityIFaceBase::callUpdater")==0){if(active->updaterQueued){delete call;return true;}active->updaterQueued=true;}active->completion.push_back(call);return true;}
bool holdPopups(){return active&&continuous()&&!active->popupPublishing&&(early||pending()||active->serialRunning);}
void queuePopup(Call* call,const char* name){active->popups.push_back(call);++active->popupQueued;if(active->collectMethodStats)++active->methods[name].batched;}
void discardPopups(){State& s=*active;s.decisions.clear();for(unsigned i=0;i<s.popups.size();++i){delete s.popups[i];++s.popupDropped;}s.popups.clear();}
void logPopupFlow(const char* action){
 State& s=*active;const char* path=getenv("C2C_WORLD_WORKER_LOG");if(!path||!*path)return;
 const std::string file=std::string(path)+".popup-flow.tsv";FILE* f=fopen(file.c_str(),"a");if(!f)return;fseek(f,0,SEEK_END);
 if(!ftell(f))fprintf(f,"turn\taction\tqueued\treleased\tremaining\tawaiting\tordersCommitted\n");
 fprintf(f,"%d\t%s\t%u\t%u\t%u\t%d\t%u\n",s.turn,action,s.popupQueued,s.popupReleased,(unsigned)s.popups.size(),(int)s.waiting(),s.executed);fclose(f);
}
// A native declaration only offers WAR_RESPONSE and ends trade. Keep the
// barrier for every other conversation, including a different queued leader.
static bool negotiating(){
 return originalDll()->isDiplomacy() && (active->awaiting!=State::WAR ||
     originalDll()->getDiplomacyPlayer()!=active->warLeader);
}
void publishPopups(){
 State& s=*active;if(s.cancel){discardPopups();s.awaiting=State::NONE;return;}
 if(!s.popupReady||worldPending||s.serialRunning||s.popupPublishing||rpcDepth)return;
 if((s.popups.empty()&&!s.waiting()) || originalDll()->isDiplomacy())return;
 CvDLLInterfaceIFaceBase* ui=originalDll()->getInterfaceIFace();
 const int owner=(int)GC.getGame().getActivePlayer();
 if(ui->isPopupUp()||ui->isPopupQueued()||(owner>=0&&owner<MAX_PLAYERS&&!GET_PLAYER((PlayerTypes)owner).getPopups().empty()))return;
 if(s.waiting()){s.awaiting=State::NONE;logPopupFlow("acknowledged");}
 if(s.popups.empty()){
  if(s.endRequested&&s.owner>=0&&GET_PLAYER((PlayerTypes)s.owner).isTurnActive()){s.endRequested=false;GET_PLAYER((PlayerTypes)s.owner).setEndTurn(true);}
  return;
 }
 Call* call=s.popups.front();s.popups.erase(s.popups.begin());s.decisions.erase(call);
 s.publishPopup(call,State::DIALOG);
 logPopupFlow("released");
}
void installPopupPython();void removePopupPython();void installExitPython();
inline __int64 ticks(){LARGE_INTEGER q;QueryPerformanceCounter(&q);return q.QuadPart;}
inline void mainAcquire(){State& s=*active;if(s.released){PyEval_RestoreThread(s.mainPython);s.mainPython=NULL;s.released=false;}}
inline void mainRelease(){State& s=*active;if(!s.released){s.mainPython=PyEval_SaveThread();s.released=true;}}
inline void workerRelease(){PyEval_ReleaseThread(active->python);}
inline void workerAcquire(){PyEval_AcquireThread(active->python);}
bool inSimulation(){return onWorker()||(active&&active->serialRunning);}
bool awaitingEnd(){return active&&active->endRequested;}
bool inputPresentation(){return active&&active->inputFrame&&!onWorker()&&!active->replaying;}
// Only the HUD advances. Simulation code, scripts and saved games still
// observe the native turn until CvGame actually increments it.
int presentationTurn(){
 if(!inputPresentation() || !active->unitPreview.enabled || !active->planningHuman)return -1;
 return active->turn+1;
}
bool choosingProduction(){
 return inputPresentation() && active->view.choosingProduction;
}
bool unitInput(int owner){
 return inputPresentation() && active->unitPreview.enabled && active->owner==owner;
}
bool manualCommerce(int owner){
 return active && active->planning && active->unitPreview.enabled && active->owner==owner
     && active->manualCommerce && GC.getGame().getGameTurn()==active->turn+1;
}
int pendingUpgrade(int owner,int unit){
 if(!unitInput(owner))return -1;
 std::map<int,int>::const_iterator i=active->upgrades.find(unit);
 return i==active->upgrades.end() ? -1 : i->second;
}
int64_t upgradeBudget(int owner){
 return unitInput(owner) ? active->reservedGold : 0;
}
int upgradeCount(int owner){
 return unitInput(owner) ? (int)active->upgrades.size() : -1;
}
const ActionPreview* plannedAction(int owner,int unit){
 if(!unitInput(owner))return NULL;
 const auto& actions=active->unitPreview.actions;
 auto i=actions.find(unit);
 return i==actions.end()?NULL:&i->second;
}
int previewUnitMoves(int owner,int unit,bool* attacked){
 if(attacked)*attacked=false;
 if(!unitInput(owner))return -1;
 if(active->upgrades.count(unit)||active->unitPreview.actions.count(unit))return 0;
 const UnitPreviews::Units& units=active->unitPreview.units;
 UnitPreviews::Units::const_iterator i=units.find(std::make_pair(owner,unit));
 if(i==units.end())return -1;
 const UnitMotionPreview& p=i->second;
 if(attacked)*attacked=p.combatPlot>=0;
 return p.combatPlot>=0 ? 0 : p.moving ? p.pathMoves[p.next] : p.remaining;
}
const std::vector<OrderData>* previewCityOrders(int owner,int city){return inputPresentation()?active->cityPreview.find(owner,city):NULL;}
const CitizenPreviewState* previewCitizens(int owner,int city){return inputPresentation()?active->citizens.find(owner,city):NULL;}
bool projectingCitizenInput(){return inputPresentation()&&active->projectingCitizen;}
bool previewPromotion(int owner,int unit,int promotion){return inputPresentation()&&active->preview.has(owner,unit,promotion);}
int previewLevels(int owner,int unit){return inputPresentation()?active->preview.levels(owner,unit):0;}
int previewRetrains(int owner,int unit){return inputPresentation()?active->preview.retrains(owner,unit):0;}
bool planningView(int owner){if(!active||!pending()||!active->planning||active->replaying||inSimulation()||(rpcDepth&&!inputPresentation())||owner!=active->owner)return false;return active->planningHuman;}
// Copy transient strings before returning to the worker. Drain on the
// main thread at the next synchronous call, or bound a log-only burst.
struct LogBatch : Call
{
 struct Entry { CvDLLUtilityIFaceBase* dll; std::string file,text; bool stamp; };
 std::vector<Entry> entries;
 LogBatch(){presentationBarrier=false;}
 void execute()
 {
  if(entries.empty())return;
  MT_SCOPE(fluidWriteLogs);
  try{
   for(size_t i=0;i<entries.size();++i){
    const Entry& e=entries[i];
    e.dll->logMsg(e.file.c_str(),e.text.c_str(),false,e.stamp);
   }
  }catch(...){entries.clear();throw;}
  entries.clear();
 }
};
static LogBatch logs;
static void drainLogs()
{
 if(logs.entries.empty())return;
 logs.failed=false;logs.error[0]=0;
 dispatch(logs,"log batch");
}
static bool bufferLog(CvDLLUtilityIFaceBase* dll,const char* file,const char* text,bool console,bool stamp)
{
 if(!onWorker()||console||!file||!text||!Multitask::fluidStage(5))return false;
 MT_SCOPE(fluidBufferLogs);
 LogBatch::Entry entry={dll,file,text,stamp};
 logs.entries.push_back(entry);
 if(active->collectMethodStats)++active->methods["CvDLLUtilityIFaceBase::logMsg"].batched;
 if(logs.entries.size()>=64)drainLogs();
 return true;
}
void dispatch(Call& call,const char* name){
 if(!onWorker()){call.execute();return;}State& s=*active;++s.calls;if(s.collectMethodStats)++s.methods[name].rpc;s.call=&call;
 workerRelease();InterlockedExchange(&s.status,RPC);SetEvent(s.signal);WaitForSingleObject(s.resume,INFINITE);workerAcquire();
 if(call.failed)throw std::runtime_error(call.error[0]?call.error:name);
}
void checkpoint(){
 if(!onWorker())return;State& s=*active;if(InterlockedCompareExchange(&s.cancel,0,0))throw Cancelled();
 if(!InterlockedCompareExchange(&s.pause,0,0))return;
 workerRelease();InterlockedExchange(&s.status,PARKED);SetEvent(s.signal);WaitForSingleObject(s.resume,INFINITE);workerAcquire();
 if(InterlockedCompareExchange(&s.cancel,0,0))throw Cancelled();
}
inline __int64 cpuTicks(){FILETIME c,e,k,u;if(!GetThreadTimes(GetCurrentThread(),&c,&e,&k,&u))return 0;ULARGE_INTEGER a,b;a.LowPart=k.dwLowDateTime;a.HighPart=k.dwHighDateTime;b.LowPart=u.dwLowDateTime;b.HighPart=u.dwHighDateTime;return a.QuadPart+b.QuadPart;}
inline void record(){
 MapUnits::reportGraphics(active->turn);
 State& s=*active;const char* path=getenv("C2C_WORLD_WORKER_LOG");if(!path||!*path)return;
 FILE* f=fopen(path,"a");if(!f)return;fseek(f,0,SEEK_END);
 if(ftell(f)==0)fprintf(f,"turn\tworkerThread\tcreations\trpcCalls\tyields\tqueued\texecuted\tdropped\tstartQpc\tendQpc\tworkerCpu100ns\terror\tviewBegins\tviewEnds\tinputCaptured\tinputDelivered\tpaintsBlocked\twindowFound\n");
 fprintf(f,"%d\t%lu\t%u\t%u\t%u\t%u\t%u\t%u\t%I64d\t%I64d\t%I64d\t%s\t%u\t%u\t%u\t%u\t%u\t%d\n",s.turn,(unsigned long)workerThread,s.task.creations(),s.calls,s.yields,s.queued,s.executed,s.dropped,s.started,s.finished,s.workerCpu,s.error,s.view.begins,s.view.ends,s.view.captured,s.view.delivered,s.view.paintBlocked,(int)s.view.windowFound);fclose(f);
 const std::string cursor=std::string(path)+".cursor.tsv";f=fopen(cursor.c_str(),"a");if(f){fseek(f,0,SEEK_END);if(!ftell(f))fprintf(f,"turn\tcursorRestores\tblockedMessage\tinputFrames\tcaptured\tdelivered\tbuffered\tcommitted\n");fprintf(f,"%d\t%u\t%u\t%u\t%u\t%u\t%u\t%u\n",s.turn,s.view.cursorRestores,(unsigned)s.view.blockedMessage,s.inputFrames,s.view.captured,s.view.delivered,s.queued,s.executed);fclose(f);}
 const std::string methods=std::string(path)+".calls.tsv";f=fopen(methods.c_str(),"a");if(!f)return;fseek(f,0,SEEK_END);if(ftell(f)==0)fprintf(f,"turn\tmethod\trpcCalls\tcacheHits\tbatchedCalls\n");
 for(State::Methods::const_iterator i=s.methods.begin();i!=s.methods.end();++i)fprintf(f,"%d\t%s\t%u\t%u\t%u\n",s.turn,i->first,i->second.rpc,i->second.cached,i->second.batched);fclose(f);
 const std::string timing=std::string(path)+".handoff.tsv";f=fopen(timing.c_str(),"a");if(f){LARGE_INTEGER hz;QueryPerformanceFrequency(&hz);fseek(f,0,SEEK_END);
  if(!ftell(f))fprintf(f,"turn\tsource\tacceptedQpc\tfirstCollectQpc\tfirstInputQpc\tuiAllowedQpc\tqpcHz\n");
  fprintf(f,"%d\t%d\t%I64d\t%I64d\t%I64d\t%I64d\t%I64d\n",s.turn,s.acceptedSource,s.acceptedQpc,s.view.firstCollectQpc,s.view.firstInputQpc,s.view.releasedQpc,hz.QuadPart);fclose(f);}
 CvPlotPaging::logWorldRefresh(s.turn);
 const std::string buffer=std::string(path)+".buffer.tsv";f=fopen(buffer.c_str(),"a");if(f){fseek(f,0,SEEK_END);if(!ftell(f))fprintf(f,"turn\tinputFrames\tbuffered\tcommitted\tremaining\tpending\n");fprintf(f,"%d\t%u\t%u\t%u\t%u\t%d\n",s.turn,s.inputFrames,s.queued,s.executed,(unsigned)s.messages.size(),(int)pending());fclose(f);}
 const std::string popup=std::string(path)+".popups.tsv";f=fopen(popup.c_str(),"a");if(f){fseek(f,0,SEEK_END);if(!ftell(f))fprintf(f,"turn\tqueued\treleased\tdropped\tremaining\tordersCommitted\n");fprintf(f,"%d\t%u\t%u\t%u\t%u\t%u\n",s.turn,s.popupQueued,s.popupReleased,s.popupDropped,(unsigned)s.popups.size(),s.executed);fclose(f);}
}
static void run(void*){
 State& s=*active;workerThread=GetCurrentThreadId();workerAcquire();const __int64 cpu=cpuTicks();
 try{s.callback(s.context);drainLogs();}catch(const Cancelled&){}catch(const std::exception& e){strncpy(s.error,e.what(),sizeof(s.error)-1);s.error[sizeof(s.error)-1]=0;}catch(...){strcpy(s.error,"Unhandled world worker exception");}
 logs.entries.clear(); // Discard unpublished diagnostics on cancellation or failure.
 s.workerCpu=cpuTicks()-cpu;s.finished=ticks();workerRelease();InterlockedExchange(&s.status,DONE);SetEvent(s.signal);
}
// Normal UI frames must keep the original EXE interfaces during startup.
// Only begin() needs to allocate Python state and install the engine facade.
// Once initialized, keep publishing deferred popups across ordinary frames.
void poll(){if(active)publishPopups();}
void initialize(){
 if(!enabled())return;if(active){publishPopups();return;}installExitPython();active=new State();State& s=*active;s.owner=(int)GC.getGame().getActivePlayer();s.planning=s.owner>=0&&GET_PLAYER((PlayerTypes)s.owner).isHumanPlayer();
 PyEval_InitThreads();s.python=PyThreadState_New(PyThreadState_Get()->interp);s.signal=CreateEvent(NULL,FALSE,FALSE,NULL);s.resume=CreateEvent(NULL,FALSE,FALSE,NULL);
 if(!s.python||!s.signal||!s.resume)throw std::runtime_error("World worker initialization failed");
 s.planning=false;installEngineFacade();installPopupPython();worldRuntimeInstalled=true;
 if(continuous())Win32::update_hooks();
}
inline bool testQueue(){const char* p=getenv("C2C_WORLD_WORKER_QUEUE_TEST");return p&&atoi(p)!=0;}
inline void planningFrame(){
 if(!testQueue())return;CyArgsList args;testPlanning=true;
 try{CvEventReporter::getInstance().genericEvent("worldWorkerPlanning",args.makeFunctionArgs());}catch(...){testPlanning=false;throw;}testPlanning=false;
}
inline bool ownerValid(){return active&&active->owner>=0&&active->owner<MAX_PLAYERS&&GC.getGame().getActivePlayer()==active->owner&&GET_PLAYER((PlayerTypes)active->owner).isAlive()&&GET_PLAYER((PlayerTypes)active->owner).isHumanPlayer(testQueue());}
inline void clearMessages(std::vector<CvMessageData*>& list){for(unsigned i=0;i<list.size();++i)delete list[i];list.clear();}
// One FIFO, merged immediately after world computation. Nothing waits for the
// next End Turn, and ordinary idle-turn commands never enter this buffer.
#ifdef C2C_PERFORMANCE_PORT_TEST
// Exercise the actual message stream and city queue getters. The test
// changes a real queue only when explicitly requested by the harness.
static int probeCity=-1, probeSlot=-1, probeType=-1;
static bool probePreview;
static std::vector<OrderData> originalOrders;
static bool matchesOrder(CvCity* city,int slot,int unit)
{
 if(!city || city->getNumOrdersQueued()!=slot+1)return false;
 for(size_t i=0;i<originalOrders.size();++i){
  const OrderData& old=originalOrders[i];
  const OrderData live=city->getOrderAt((int)i);
  if(old.eOrderType!=live.eOrderType || old.iData1!=live.iData1 || old.iData2!=live.iData2 || old.bSave!=live.bSave)return false;
 }
 return city->getOrderAt(slot).eOrderType==ORDER_TRAIN
        && city->getOrderAt(slot).getUnitType()==unit;
}
static int panelValue(PyObject* object,const char* name)
{
 PyObject* v=object?PyObject_GetAttrString(object,const_cast<char*>(name)):NULL;
 int value=v && PyInt_Check(v)?(int)PyInt_AsLong(v):-999;
 Py_XDECREF(v);if(PyErr_Occurred())PyErr_Clear();return value;
}
// Exercise the normal command path only in an explicitly requested test game.
static void probeUpgrade(State& s)
{
 const char* path=getenv("C2C_MT_UPGRADE");
 if(!path || !unitInput(s.owner))return;
 CvPlayer& player=GET_PLAYER((PlayerTypes)s.owner);
 const int rate=player.getCommercePercent(COMMERCE_RESEARCH);
 CvMessageControl& control=CvMessageControl::getInstance();
 control.sendModNetMessage(999,s.owner,COMMERCE_RESEARCH,rate>=50?-10:10,0);
 int all=0,available=0,targets=0,free=0;
 foreach_(CvUnit* unit,player.units()){
  ++all;
  if(!unit->canMove() || !unit->plot() || !unit->getGroup() || unit->getGroup()->isBusy())continue;
  ++available;
  foreach_(int target,GC.getUnitInfo(unit->getUnitType()).getUnitUpgradeChain()){
   ++targets;
   if(!unit->canUpgrade((UnitTypes)target,false))continue;
   const int price=unit->upgradePrice((UnitTypes)target);
   if(price<=0){++free;continue;}
   const int id=unit->getID();
   control.sendDoCommand(id,COMMAND_UPGRADE,target,-1,false);
   control.sendDoCommand(id,COMMAND_UPGRADE,target,-1,false);
   FILE* file=fopen(path,"a");
   if(file){
    fprintf(file,"reserve %d %d %d %d %d %d %I64d %d %d %d\n",s.turn,id,(int)unit->getUnitType(),
       target,price,pendingUpgrade(s.owner,id),upgradeBudget(s.owner),upgradeCount(s.owner),unit->movesLeft(),rate);
    fclose(file);
   }
   return;
  }
 }
 FILE* f=fopen(path,"a");
 if(f){fprintf(f,"none %d %d %d %d %d %d\n",all,available,targets,free,rate,GC.getUPGRADE_ROUND_LIMIT());fclose(f);}
}
static void probeOrders(State& s,CvCity* choice)
{
 probeCity=-1;
 if(!getenv("C2C_MT_CITY") || !planningView(s.owner))return;
 CvPlayer& player=GET_PLAYER((PlayerTypes)s.owner);
 PyObject* module=PyImport_AddModule("CvScreensInterface");
 PyObject* hud=module?PyObject_GetAttrString(module,"mainInterface"):NULL;
 PyObject* current=hud?PyObject_GetAttrString(hud,"InCity"):NULL;
 const int tab=panelValue(hud,"iCityTab"),selected=panelValue(current,"iCityID");
 Py_XDECREF(current);Py_XDECREF(hud);
 FILE* trace=fopen((std::string(getenv("C2C_MT_CITY"))+".panel").c_str(),"a");
 if(trace){
  CvCity* head=originalDll()->getInterfaceIFace()->getHeadSelectedCity();
  fprintf(trace,"%d %d %d %d %d %d %d\n",s.turn,choice?choice->getID():-1,
   head?head->getID():-1,selected,tab,(int)s.view.delivered,head?head->getNumOrdersQueued():-1);
  fclose(trace);
 }
 for(int pass=0;pass<2;++pass)
 foreach_(CvCity* city,player.cities()){
  if(choice && !(s.turn%2) && city!=choice)continue;
  if(city->isDisorder() || city->isProductionAutomated() || city->isProductionProcess() ||
     city->isProduction()!=((s.turn+pass)%2!=0))continue;
  int first=-1,second=-1;
  for(int u=0;u<GC.getNumUnitInfos();++u){
   if(!city->canTrain((UnitTypes)u))continue;
   if(first<0)first=u;
   else {second=u;break;}
  }
  if(second<0)continue;
  originalOrders=city->getOrderQueueForRead();
  probeCity=city->getID();probeSlot=city->getNumOrdersQueued();probeType=second;
  CvMessageControl& control=CvMessageControl::getInstance();
  control.sendPushOrder(probeCity,ORDER_TRAIN,first,false,true,false);
  probePreview=matchesOrder(city,probeSlot,first);
  control.sendPushOrder(probeCity,ORDER_TRAIN,second,false,true,false);
  probePreview=probePreview && matchesOrder(city,probeSlot+1,second);
  control.sendPopOrder(probeCity,probeSlot);
  probePreview=probePreview && matchesOrder(city,probeSlot,second);
  return;
 }
}
static void recordOrders(State& s)
{
 const char* path=getenv("C2C_MT_CITY");
 if(!path)return;
 CvCity* city=probeCity<0 ? NULL : GET_PLAYER((PlayerTypes)s.owner).getCity(probeCity);
 FILE* file=fopen(path,"a");
 if(file){
  fprintf(file,"%d %d %d %d %d %d %d %d\n",s.turn,probeCity,probeSlot,probeType,(int)probePreview,
       (int)matchesOrder(city,probeSlot,probeType),city?city->getNumOrdersQueued():-1,Multitask::unpaidCityTicks());
  fclose(file);
 }
 probeCity=-1;
}
#endif
// City AI may have reassigned citizens between preview and publication.
// A manual choice means the count the player saw, subject to current
// capacity. Automated cities retain the native forced-specialist deltas.
int reservedEspionage(int team,int target){
 if(!inputPresentation() || !active->unitPreview.enabled || active->owner<0
    || GET_PLAYER((PlayerTypes)active->owner).getTeam()!=team)return 0;
 auto i=active->spyCosts.find(target);
 return i==active->spyCosts.end()?0:i->second;
}

// The first one or two messages only request a chooser. They must never
// enter the FIFO or trigger interception rolls. Bind the chooser to the
// issuing spy, even if the player selects another stack while it is open.
static bool chooseEspionage(CvNetPushMission& order){
 if(order.planningMission()!=MISSION_ESPIONAGE || order.planningPlayer()!=active->owner)return false;
 CvPlayer& player=GET_PLAYER(order.planningPlayer());
 CvUnit* unit=player.getUnit(order.planningUnit());
 if(!unit || !unit->plot() || !unit->canMove() || !unit->canEspionage(unit->plot()))return true;
 CvPlot* plot=unit->plot();
 const int id=order.planningX(),data=order.planningY();
 if(id<NO_ESPIONAGEMISSION || id>=GC.getNumEspionageMissionInfos())return true;
 const EspionageMissionTypes type=EspionageMissionTypes(id);
 if(type==NO_ESPIONAGEMISSION || (data==-1 && GC.getEspionageMissionInfo(type).isTwoPhases())){
  const ButtonPopupTypes kind=type==NO_ESPIONAGEMISSION?BUTTONPOPUP_DOESPIONAGE:BUTTONPOPUP_DOESPIONAGE_TARGET;
  CvPopupInfo* popup=new CvPopupInfo(kind,id,unit->getID(),active->owner,0,true);
  originalDll()->getInterfaceIFace()->addPopup(popup,order.planningPlayer(),true);
  return true;
 }
 const PlayerTypes target=plot->getOwner();
 if(!player.canDoEspionageMission(type,target,plot,data,unit))return true;
 const int cost=player.getEspionageMissionCost(type,target,plot,data,unit);
 active->spyCosts[GET_PLAYER(target).getTeam()]+=cost;
 const State::SpyTarget value={GC.getMap().plotIndexIfOwned(plot),target,plot->getPlotCity()?plot->getPlotCity()->getID():-1};
 active->spyTargets[&order]=value;
 return false;
}

static void executePlanned(CvMessageData* message,const std::map<CvMessageData*,int>& targets,
                           const std::map<const CvMessageData*,State::SpyTarget>& spies){
 auto spy=spies.find(message);
 if(spy!=spies.end()){
  const CvNetPushMission& order=*static_cast<CvNetPushMission*>(message);
  CvPlayer& player=GET_PLAYER(order.planningPlayer());
  CvUnit* unit=player.getUnit(order.planningUnit());
  CvPlot* plot=unit?unit->plot():NULL;
  const State::SpyTarget& target=spy->second;
  // Validate before CvUnit::espionage can roll for a captured spy.
  if(!plot || GC.getMap().plotIndexIfOwned(plot)!=target.plot || plot->getOwner()!=target.owner
     || (plot->getPlotCity()?plot->getPlotCity()->getID():-1)!=target.city
     || !unit->canMove() || !unit->canEspionage(plot)
     || !player.canDoEspionageMission(EspionageMissionTypes(order.planningX()),plot->getOwner(),plot,order.planningY(),unit))return;
 }
 if(message->getType()==GAMEMESSAGE_DO_TASK){
  std::map<CvMessageData*,int>::const_iterator i=targets.find(message);
  if(i!=targets.end()){
   const CvNetDoTask* task=static_cast<const CvNetDoTask*>(message);
   CvCity* city=GET_PLAYER(task->planningPlayer()).getCity(task->planningCity());
   if(!city)return;
   if(!city->isCitizensAutomated()){
    const SpecialistTypes type=(SpecialistTypes)task->planningData1();
    city->doTask(TASK_CHANGE_SPECIALIST,type,i->second-city->getSpecialistCount(type));
    return;
   }
  }
 }
 message->Execute();
}
// Only the owner thread replaying a player mission after DONE may
// submit live animation while the world is still being published.
static const CvMessageData* publishingPlayerMission=NULL;
bool publishingMission(){return publishing && publishingPlayerMission && !onWorker();}
static StableBattle* matchingBattle(const CvUnit& a,const CvUnit& d){
 if(!publishingMission()||a.getOwner()!=active->owner)return NULL;
 auto& battles=active->unitPreview.battles;
 auto it=battles.find(a.getID());
 if(it==battles.end())return NULL;
 StableBattle& b=it->second;
 if(b.order!=publishingPlayerMission||b.defenderOwner!=d.getOwner()||b.defender!=d.getID()
    ||a.plot()!=GC.getMap().plotByIndex(b.from)||d.plot()!=GC.getMap().plotByIndex(b.to))return NULL;
 return &b;
}
StableBattle* pendingBattle(const CvUnit& a,const CvUnit& d){
 StableBattle* b=matchingBattle(a,d);
 if(!b||!b->plan||b->confirmed||b->attackerDamage!=a.getDamage()||b->defenderDamage!=d.getDamage())return NULL;
 return b;
}
bool previewedBattle(const CvUnit& a,const CvUnit& d,int rounds){
 const StableBattle* b=matchingBattle(a,d);
 const bool matched=b&&b->confirmed&&b->rounds==rounds&&d.getDamage()==b->defenderEnd&&a.getDamage()==b->attackerEnd
     &&(LONG)(GetTickCount()-b->finish)>=0;
 return matched;
}
static const MoveFrame* matchingStep(const CvUnit& unit,const CvPlot* from,const CvPlot* to){
 if(!publishingMission()||!from||!to)return NULL;
 for(const auto& step:active->unitPreview.shown){
  if(step.order==publishingPlayerMission && step.id==unit.getID() && step.owner==unit.getOwner()
     && step.group==unit.getGroupID() && GC.getMap().plotByIndex(step.from)==from
     && GC.getMap().plotByIndex(step.to)==to)return &step;
 }
 return NULL;
}
bool previewedBombard(const CvUnit& unit,const CvPlot* target){
 if(!publishingMission()||unit.getOwner()!=active->owner||!target)return false;
 const auto& shots=active->unitPreview.bombardments;
 auto it=shots.find(unit.getID());
 if(it==shots.end())return false;
 const BombardFrame& shot=it->second;
 return shot.order==publishingPlayerMission && shot.group==unit.getGroupID()
     && GC.getMap().plotByIndex(shot.from)==unit.plot() && GC.getMap().plotByIndex(shot.to)==target;
}
bool previewedMove(const CvUnit& unit,const CvPlot* from,const CvPlot* to){
 return matchingStep(unit,from,to)!=NULL;
}
bool bufferedStep(const CvSelectionGroup& group,const CvPlot& to,int& travelCost){
 if(!publishingMission()||group.getNumUnits()!=1)return false;
 const CvUnit* unit=group.getHeadUnit();
 if(!unit||unit->getOwner()!=active->owner||!unit->canMove()||unit->isCargo()||unit->hasCargo())return false;
 const MoveFrame* step=matchingStep(*unit,unit->plot(),&to);
 if(!step||step->cost<0||!to.isActiveVisible(false)||to.isVisibleEnemyUnit(unit)
    ||unit->getDeclareWarMove(&to)!=NO_TEAM||!unit->canEnterPlot(&to,MoveCheck::IgnoreLoad)
    ||to.movementCost(unit,unit->plot())!=step->cost)return false;
 // groupPathTo still checks entry, amphibious movement and diplomacy.
 // Only reuse a single, unchanged adjacent step, never a path suffix.
 travelCost=step->cost;
 return true;
}
inline void publishMessages(){
 State& s=*active;
 s.spyCosts.clear();
 std::map<const CvMessageData*,State::SpyTarget> spies;
 spies.swap(s.spyTargets);
 s.clearUpgrades();
 std::map<CvMessageData*,int> targets;
 targets.swap(s.specialistTargets);
 if(s.cancel||!ownerValid()){s.dropped+=(unsigned)(s.messages.size()+s.publicationMessages.size());clearMessages(s.messages);clearMessages(s.publicationMessages);s.preview.clear();s.cityPreview.clear();s.citizens.clear();s.endRequested=s.planning=false;return;}
 s.replaying=true;s.planning=false;s.preview.clear();s.cityPreview.clear();s.citizens.clear();
 try{
  for(unsigned i=0;i<s.messages.size();++i){
   CvMessageData* m=s.messages[i];s.messages[i]=NULL;
#ifdef C2C_PERFORMANCE_PORT_TEST
   const char* path=getenv("C2C_MT_UPGRADE");
   CvNetDoCommand* upgrade=path && m->getType()==GAMEMESSAGE_DO_COMMAND ? static_cast<CvNetDoCommand*>(m) : NULL;
   CvPlayer& player=GET_PLAYER((PlayerTypes)s.owner);
   const int64_t before=player.getGold();
#endif
   try{publishingPlayerMission=m->getType()==GAMEMESSAGE_PUSH_MISSION ? m : NULL;
    executePlanned(m,targets,spies);publishingPlayerMission=NULL;
   }catch(...){publishingPlayerMission=NULL;delete m;throw;}
#ifdef C2C_PERFORMANCE_PORT_TEST
   if(upgrade && upgrade->planningCommand()==COMMAND_UPGRADE){
    const CvUnit* old=player.getUnit(upgrade->planningUnit());
    FILE* file=fopen(path,"a");
    if(file){
     fprintf(file,"commit %d %d %I64d %d %d\n",s.turn,upgrade->planningUnit(),before-player.getGold(),
        int(!old || old->isDelayedDeath()),player.getCommercePercent(COMMERCE_RESEARCH));
     fclose(file);
    }
   }
#endif
   delete m;++s.executed;
  }
 }catch(...){s.replaying=false;clearMessages(s.messages);throw;}
 s.messages.clear();s.replaying=false;s.unitPreview.shown.clear();s.unitPreview.battles.clear();s.unitPreview.bombardments.clear();
 s.acknowledgeResearch();
#ifdef C2C_PERFORMANCE_PORT_TEST
 recordOrders(s);
#endif
}
#ifdef C2C_PERFORMANCE_PORT_TEST
// Stamp the first actual preview dispatch separately from merely opening
// input collection or unfreezing the completed world.
static __int64 firstFrame, due, posted, period;
static HWND sampleWindow;
// A virtual user submits another click 400 ms after each redraw. Include
// any overdue time in the latency, even when the owner thread was busy.
static void probeInput()
{
 if (!sampleWindow || posted || !due || ticks()<due) return;
 posted=ticks();
 PostMessage(sampleWindow,WM_LBUTTONDOWN,MK_LBUTTON,MAKELPARAM(640,395));
 PostMessage(sampleWindow,WM_LBUTTONUP,0,MAKELPARAM(640,395));
}
static void probeDelivered()
{
 if (!posted) return;
 const __int64 done=ticks();
 FILE* f=fopen((std::string(getenv("C2C_MT_HANDOFF"))+".input").c_str(),"a");
 if (f){
  fprintf(f,"%d %I64d %I64d %I64d %d\n",active->turn,due,posted,done,(int)early);
  fclose(f);
 }
 due=done+period;
 posted=0;
}
static void sampleInput(bool automatic=false)
{
 firstFrame = due = posted = 0;
 sampleWindow=NULL;
 if(!getenv("C2C_MT_HANDOFF") || !active->planningHuman) return;
 HWND h=FindWindowExA(NULL,NULL,"GFC_StdWindowClass",NULL);
 while(h && GetWindowThreadProcessId(h,NULL)!=GetCurrentThreadId())
  h=FindWindowExA(NULL,h,"GFC_StdWindowClass",NULL);
 if(h){
  sampleWindow=h;
  LARGE_INTEGER hz;QueryPerformanceFrequency(&hz);
  period=hz.QuadPart*2/5;
  due=ticks()+(automatic?period:0);
  if(!automatic)probeInput();
 }
}
static void reportFrame()
{
 const char* path=getenv("C2C_MT_HANDOFF");
 if(!path)return;
 LARGE_INTEGER hz;QueryPerformanceFrequency(&hz);
 State& s=*active;
 FILE* f=fopen(path,"a");
 if(f){
  fprintf(f,"%d\t%d\t%I64d\t%I64d\t%I64d\t%I64d\t%I64d\t%d\t%u\t%u\n",s.turn,s.acceptedSource,s.acceptedQpc,s.view.firstCollectQpc,firstFrame,s.view.releasedQpc,hz.QuadPart,(int)s.planningHuman,s.inputFrames,s.view.delivered);
  fclose(f);
 }
}
#endif
// A rebuild temporarily clears even the active team's visibility and
// detection arrays. Collect clicks as usual, but do not return control to
// the EXE renderer until every plot has a consistent view again.
static volatile LONG rebuildingSight;
void rebuildBarrier(bool begin)
{
 if (onWorker()) InterlockedExchange(&rebuildingSight,begin?1:0);
}
void presentDecision();
static CvCity* productionPrompt(State& s);
inline bool presentInput(CvCity* choice=NULL){
 if (InterlockedCompareExchange(&rebuildingSight,0,0)) return false;
 State& s=*active;bool fixture=false;
#ifdef C2C_WORKER120_DIAGNOSTICS
 static bool tested=false;const char* test=getenv("C2C_WORLD_INPUT_TEST");fixture=!tested&&test&&atoi(test)!=0;
 if(fixture)tested=true;
#endif
 if(!continuous()||s.cancel)return false;
 const bool interactive=choice||fixture||s.refreshDecisions||s.view.hasPreviewInput()||(s.unitPreview.enabled&&!s.inputFrames);
 if(!interactive&&!unitFrameDue())return false;
 if(interactive && !early && s.view.choosingProduction && s.finishedTurn!=s.turn)
  choice=productionPrompt(s);
 s.refreshDecisions=false;
 // The EXE presents its frame only after CvGame::update returns. Keep the
 // worker blocked, the GIL on main and the preview active across that frame.
 // Hand off a usable selection even without a click. Graphics-only frames
 // skip the Python HUD and never recurse into a simulation update.
 ++rpcDepth;s.inputFrame=true;++s.inputFrames;
 try{flushEngineBatch();s.view.previewBegin();if(interactive)prepareInputPresentation(choice);
#ifdef C2C_WORKER120_DIAGNOSTICS
 if(fixture){CyArgsList args;CvEventReporter::getInstance().genericEvent("worldWorkerBufferedInput",args.makeFunctionArgs());}
#endif
 s.view.dispatchPreviewInput();
 if(!s.unitPreview.units.empty())advanceUnitPresentation();
 if(interactive){
  redrawInputPresentation();
  if(s.unitPreview.enabled && !s.decisions.empty())presentDecision();
 }
 if(s.view.hover && interactive && !originalDll()->isDiplomacy()){
  originalDll()->getInterfaceIFace()->updateCursorType();
  s.view.rememberCursor();
 }
 s.view.redrawPreview();
#ifdef C2C_PERFORMANCE_PORT_TEST
 probeDelivered();
 if(!firstFrame){firstFrame=ticks();if(choice)due=firstFrame+period;probeOrders(s,choice);probeUpgrade(s);}
 // Exercise the command buffer on every sampled frame, without changing the budget.
 if(getenv("C2C_MT_HANDOFF") && planningView(s.owner) &&
     GET_PLAYER((PlayerTypes)s.owner).isTurnActive())
  CvMessageControl::getInstance().sendPercentChange(COMMERCE_RESEARCH,0);
#endif
 DWORD duration=16;
#ifdef C2C_WORKER120_DIAGNOSTICS
 if(fixture){CyArgsList args;CvEventReporter::getInstance().genericEvent("worldWorkerPreviewDrawn",args.makeFunctionArgs());const char* hold=getenv("C2C_WORLD_INPUT_HOLD_MS");if(hold)duration=std::max(16,std::min(30000,atoi(hold)));}
#endif
 s.renderUntil=GetTickCount()+duration;s.renderPending=true;}
 catch(...){s.view.previewEnd();s.inputFrame=false;--rpcDepth;throw;}
 --rpcDepth;return true;
}
bool earlyPlanning() { return early; }
bool playerControl(){
 return active && active->planning && active->planningHuman && active->unitPreview.enabled;
}

// Timer and message slices also return to the EXE. Keep the same human
// presentation between updates, even when no mouse event needed a redraw.
// resumePlanning closes it before AI code observes the actual turn owner.
void presentPlanningSlice(){
 if(!early || earlyFrame || !playerControl() || rpcDepth)return;
 earlyFrame=active->inputFrame=true;
 active->view.previewBegin();
 active->renderUntil=GetTickCount();
}

// Observe queued mouse input between groups. The only place that actually
// enters the EXE or Python presentation is the outer CvGame::update loop.
bool wantsPlanningFrame()
{
 if(!early || earlyFrame || rpcDepth || !active) return false;
 static DWORD pollAt=0;
 const DWORD stamp=GetTickCount();
 if((LONG)(stamp-pollAt)<0) return false;
 pollAt=stamp+8;
#ifdef C2C_PERFORMANCE_PORT_TEST
 probeInput();
#endif
 if(active->view.hasPreviewInput() || unitFrameDue()) return true;
 if(active->view.unitCycle){
  MSG key;
  if(PeekMessage(&key,NULL,WM_KEYDOWN,WM_KEYUP,PM_NOREMOVE|PM_NOYIELD) && (key.wParam=='W'||key.wParam==VK_ESCAPE))return true;
 }
 if(active->view.hover && (LONG)(stamp-active->view.nextHover)>=0){
  MSG move;
  if(PeekMessage(&move,NULL,WM_MOUSEMOVE,WM_MOUSEMOVE,PM_NOREMOVE|PM_NOYIELD))return true;
 }
 if (!(HIWORD(GetQueueStatus(QS_MOUSEBUTTON|QS_POSTMESSAGE)) & (QS_MOUSEBUTTON|QS_POSTMESSAGE))) return false;
 MSG msg;
 return PeekMessage(&msg,NULL,WM_LBUTTONDOWN,WM_MOUSELAST,PM_NOREMOVE|PM_NOYIELD)!=0;
}

static bool blockingPopup(){
#ifdef C2C_PERFORMANCE_PORT_TEST
 // The hidden driver leaves its startup dialog paused. Never ignore a
 // popup published by the current planning session.
 if(getenv("C2C_MT_GO") && !active->waiting())return false;
#endif
 return originalDll()->getInterfaceIFace()->isPopupUp();
}

static bool openPlanningView(int owner,bool production)
{
  initialize();
  if(!active || active->waiting()
     || originalDll()->isDiplomacy()) return false;
  if(blockingPopup())return false;
  State& s=*active;
  Win32::update_hooks();
  s.view.begin();
  if(!s.view.windowFound){s.view.end(false);return false;}
  s.owner=owner;s.turn=GC.getGame().getGameTurn();s.planning=s.planningHuman=true;
  s.endRequested=s.popupReady=s.manualCommerce=s.refreshDecisions=s.cityTransition=false;
  s.clearUpgrades();
  s.specialistTargets.clear();
  s.queued=s.executed=s.dropped=s.replaced=s.inputFrames=0;
  s.preview.clear();s.cityPreview.clear();s.citizens.clear();
  s.renderPending=s.inputFrame=false;
  early=true;
  s.unitPreview.shown.clear();s.unitPreview.battles.clear();s.unitPreview.bombardments.clear();
  s.unitPreview.enabled=getBugOptionBOOL("MainInterface__Multitask",true) && GC.getGame().getCurrentMap()==MAP_EARTH;
  s.view.hover=s.unitPreview.enabled;
  // The planning view must not advance income, deals or city production.
  originalDll()->getInterfaceIFace()->setEndTurnMessage(false);
  s.view.choosingProduction=production;
  if(production){
   CvPlayer& player=GET_PLAYER((PlayerTypes)owner);
   foreach_(CvCity* city,player.cities())
    if(player.isIdleCity(city->getID()))s.productionCities.insert(city->getID());
  }
  s.advanceProduction=-1;
  return true;
}

bool canPlanProduction(int owner)
{
 return owner>=0 && !early && !pending() && !inSimulation() && !rpcDepth && continuous()
     && mode()==1 && enabled() && Multitask::canRequestPlanning((PlayerTypes)owner);
}

bool beginProductionPlanning(int owner)
{
 // Verify the window before accepting End Turn. If this fails, the caller
 // keeps its normal idle-city check and the player still owns the turn.
 return canPlanProduction(owner) && openPlanningView(owner,true);
}

// Read only the HUD copy. The live idle list stays unchanged during AI moves.
static CvCity* pendingProduction(State& s){
 CvPlayer& player=GET_PLAYER((PlayerTypes)s.owner);
 foreach_(CvCity* city,player.cities()){
  const int id=city->getID();
  if(!s.productionCities.count(id) || !player.isIdleCity(id) || s.governors.count(id))continue;
  const CityQueuePreview::Queue* queue=s.cityPreview.find(s.owner,id);
  if(!queue || queue->empty())return city;
 }
 return NULL;
}

// Both movement slices and the parked world worker use the same HUD queues.
static CvCity* productionPrompt(State& s){
 CvCity* next=pendingProduction(s);
 if(!next || s.view.blockedMessage==WM_CLOSE || s.view.blockedMessage==WM_SYSCOMMAND){
  s.view.choosingProduction=false;
  return NULL;
 }
 CvDLLInterfaceIFaceBase* ui=originalDll()->getInterfaceIFace();
 if(!s.inputFrames || (!ui->getHeadSelectedCity() && !ui->isCityScreenUp() && !blockingPopup()))
  return next;
 return NULL;
}

// Open one input stream at the first safe update after End Turn.
// Never dispatch into an active unit update.
bool offerPlanning(int owner)
{
 if(pending() || inSimulation() || rpcDepth || !continuous() || mode()!=1 || endTurnSource!=1
    || owner!=endTurnOwner || endTurnNumber!=GC.getGame().getGameTurn()
    || !enabled() || owner<0 || !GET_PLAYER((PlayerTypes)owner).isHumanPlayer()
    || !GET_PLAYER((PlayerTypes)owner).isAlive()) return false;
 CvCity* choice=NULL;
 if(!early){
  if(!openPlanningView(owner,false))return false;
  State& s=*active;
#ifdef C2C_PERFORMANCE_PORT_TEST
  sampleInput(choice!=NULL || s.unitPreview.enabled);
#endif
 }
#ifdef C2C_PERFORMANCE_PORT_TEST
 probeInput();
#endif
 active->view.collect();
 // A remote city is selected only after the EXE completes its viewport
 // transition. Give each stage its own frame without running AI batches
 // between them or dispatching clicks to the temporarily empty map.
 if(active->cityTransition){
  if(GC.getCurrentViewport()->isSelectionInhibitted() && GC.getCurrentViewport()->hasPendingAction()){
   presentPlanningSlice();
   return true;
  }
  active->cityTransition=false;
  active->refreshDecisions=true;
 }
 if(active->view.choosingProduction)choice=productionPrompt(*active);
 // Global work does not consume the queued orders. Start it as soon as
 // movement ends, even if the player still has an empty queue selected.
 if(!choice && !active->view.hasPreviewInput() && !unitFrameDue())return false;
 earlyFrame=true;
 try{if(presentInput(choice))return true;}
 catch(...){earlyFrame=false;throw;}
 earlyFrame=false;
 return false;
}
// Between owner-thread updates, the preview is closed and no world worker
// has started. Resolve independent player choices here, using the same
// validation, prerequisites and Shift handling as ordinary gameplay.
// Messages received later, while the worker runs, stay in the normal FIFO.
static bool earlyDecision(CvMessageData* message)
{
 return message->getType()==GAMEMESSAGE_RESEARCH || message->getType()==GAMEMESSAGE_PERCENT_CHANGE
     || message->getType()==GAMEMESSAGE_ESPIONAGE_CHANGE;
}
// A defender can die before end-of-world replay. Commit its ordinary
// promotion while the owner thread still has exclusive access to the map.
// Never overtake a buffered mission, upgrade or group change for that unit.
static bool takeEarlyPromotion(State& s,size_t index)
{
 if(s.messages[index]->getType()!=GAMEMESSAGE_DO_COMMAND)return false;
 const CvNetDoCommand& cmd=*static_cast<const CvNetDoCommand*>(s.messages[index]);
 const int id=cmd.planningUnit(),promotion=cmd.planningData1();
 if(cmd.planningCommand()!=COMMAND_PROMOTION || cmd.planningPlayer()!=s.owner
    || cmd.planningAll() || cmd.planningData2()>=0 || !s.preview.has(s.owner,id,promotion))return false;
 CvPlayer& player=GET_PLAYER((PlayerTypes)s.owner);
 const CvUnit* unit=player.getUnit(id);
 if(!unit || unit->isDelayedDeath() || !unit->getGroup() || unit->getGroup()->isBusy())return false;
 for(size_t j=0;j<index;++j){
  const CvMessageData* prior=s.messages[j];
  if(prior->getType()==GAMEMESSAGE_DO_COMMAND){
   const CvNetDoCommand& other=*static_cast<const CvNetDoCommand*>(prior);
   if(other.planningAll() || other.planningUnit()==id)return false;
  }else if(prior->getType()==GAMEMESSAGE_PUSH_MISSION){
   const CvUnit* head=player.getUnit(static_cast<const CvNetPushMission*>(prior)->planningUnit());
   if(head && head->getGroup()==unit->getGroup())return false;
  }else if(prior->getType()==GAMEMESSAGE_JOIN_GROUP || prior->getType()==GAMEMESSAGE_AUTO_MISSION)return false;
 }
 s.preview.consume(s.owner,id,promotion);
 return true;
}
static void settleDecisions(State& s)
{
 if(!s.unitPreview.enabled || !s.planning || s.cancel || worldPending || !ownerValid())return;
 for(size_t i=0;i<s.messages.size();){
  CvMessageData* message=s.messages[i];
  if(!earlyDecision(message) && !takeEarlyPromotion(s,i)){++i;continue;}
  const bool slider=message->getType()==GAMEMESSAGE_PERCENT_CHANGE;
  int values[NUM_COMMERCE_TYPES];
  CvPlayer& player=GET_PLAYER((PlayerTypes)s.owner);
  if(slider)for(int c=0;c<NUM_COMMERCE_TYPES;++c)values[c]=player.getCommercePercent((CommerceTypes)c);
  s.messages.erase(s.messages.begin()+i);
  s.replaying=true;
  try{message->Execute();}
  catch(...){s.replaying=false;delete message;throw;}
  s.replaying=false;
  delete message;
  ++s.executed;
  if(slider){
   for(int c=0;c<NUM_COMMERCE_TYPES;++c)
    if(values[c]!=player.getCommercePercent((CommerceTypes)c))s.manualCommerce=s.refreshDecisions=true;
  }else s.refreshDecisions=true;
  if(s.refreshDecisions)logPopupFlow("planning-command");
 }
 s.acknowledgeResearch();
 if(s.refreshDecisions){
  CvDLLInterfaceIFaceBase* ui=originalDll()->getInterfaceIFace();
  ui->setDirty(ResearchButtons_DIRTY_BIT,true);
  ui->setDirty(GameData_DIRTY_BIT,true);
 }
}
static void finishCityInput(){
 // Selection is still being enumerated while the HUD sends its command.
 // Advance only after that callback has fully unwound.
 if(active->view.choosingProduction && active->advanceProduction>=0){
  CvDLLInterfaceIFaceBase* ui=originalDll()->getInterfaceIFace();
  const CvCity* city=ui->getHeadSelectedCity();
  if(city && city->getOwner()==active->owner && city->getID()==active->advanceProduction && !ui->isCityScreenUp())
   ui->clearSelectedCities();
  active->advanceProduction=-1;
 }
 if(cityChoiceClosed())active->refreshDecisions=true;
}
bool resumePlanning()
{
 if(!earlyFrame)return true;
 // Keep the input frame and ownership of the world while the native
 // trade screen can inspect or change either side of the deal.
 if(rpcDepth || (LONG)(GetTickCount()-active->renderUntil)<0 || negotiating())return false;
 finishCityInput();
 active->view.previewEnd();
 // Schedule from resume, not dispatch. Even a slow EXE frame must leave
 // simulation time before the next animation-only interruption.
 active->unitPreview.nextFrame=GetTickCount()+40;
 active->inputFrame=active->renderPending=earlyFrame=false;
 // Keep commands in FIFO order for publishMessages() after world resolution.
 return true;
}

bool begin(void(*callback)(void*),void* context){
 // A second End Turn must not replace the callback/input of an active job.
 if(pending())return false;
 initialize();if(!active||pending()||(mode()==0&&!early))return false;
 const bool continuing=early;
 early=false;
 ValueTask::finishContinuations();State& s=*active;s.callback=callback;s.context=context;s.turn=GC.getGame().getGameTurn();s.owner=(int)GC.getGame().getActivePlayer();s.planning=true;if(!continuing)s.endRequested=false;s.finishedTurn=-1;s.calls=s.yields=0;s.started=ticks();s.finished=s.workerCpu=0;s.error[0]=0;s.cancel=s.pause=0;s.status=RUNNING;
 invalidateObjectText();s.methods.clear();const char* statsPath=getenv("C2C_WORLD_WORKER_LOG");s.collectMethodStats=statsPath&&*statsPath;s.updaterQueued=false;s.planningHuman=s.owner>=0&&GET_PLAYER((PlayerTypes)s.owner).isAlive()&&GET_PLAYER((PlayerTypes)s.owner).isHumanPlayer(testQueue());
 if(!continuing){
  s.unitPreview.enabled=false;
  s.queued=s.executed=s.dropped=s.replaced=s.inputFrames=0;s.preview.clear();s.cityPreview.clear();s.citizens.clear();
 }
 s.renderPending=s.inputFrame=false;s.popupQueued=(unsigned)s.popups.size();s.popupReleased=s.popupDropped=0;s.popupReady=false;
 s.acceptedQpc=endTurnOwner==s.owner&&endTurnNumber==s.turn?endTurnQpc:0;s.acceptedSource=s.acceptedQpc?endTurnSource:0;
 CvPlotPaging::beginWorldRefresh();
 planningFrame();
 if(continuous()){Win32::update_hooks();captureEngineView();if(!continuing)s.view.begin();}
#ifndef C2C_WORLD_NATIVE_FIXTURE
 if(continuous()&&!s.view.windowFound){
  // No worker or GIL handoff has begun. Let CvGame::doTurn execute its normal
  // synchronous path; a transient window state must not terminate the game.
  clearUnitPresentation();s.view.end(false);s.planning=false;s.status=IDLE;s.callback=NULL;s.context=NULL;
  const char* path=getenv("C2C_WORLD_WORKER_LOG");
  if(path&&*path){const std::string name=std::string(path)+".fallback.tsv";FILE* f=fopen(name.c_str(),"a");if(f){fseek(f,0,SEEK_END);if(!ftell(f))fprintf(f,"turn\treason\n");fprintf(f,"%d\tno verified game window; synchronous world resolution\n",s.turn);fclose(f);}}
  return false;
 }
#endif
 if(mode()==2){s.serialRunning=true;try{callback(context);}catch(...){s.serialRunning=false;discardPopups();if(continuous())s.view.end(false);throw;}s.serialRunning=false;s.finished=ticks();publishMessages();s.popupReady=true;publishPopups();if(continuous())s.view.end(true);record();return true;}
 originalDll()->getInterfaceIFace()->setEndTurnMessage(false);
#ifdef C2C_PERFORMANCE_PORT_TEST
 if(continuous()&&!continuing)sampleInput();
#endif
 InterlockedExchange(&worldPending,1);mainRelease();
 if(!s.task.start(run,NULL,false,true)){mainAcquire();InterlockedExchange(&worldPending,0);s.status=IDLE;clearUnitPresentation();if(continuous())s.view.end(true);return false;}
 return true;
}
// CvGame has ended the old turn and incremented the turn number. Execute
// on the owner thread with the worker parked, before the new economy runs.
struct PublishProduction : Call {
 void execute(){
  State& s=*active;
  if(!s.cancel && ownerValid()){
   for(size_t i=0;i<s.productionOrders.size();++i){
    s.productionOrders[i]->Execute();
    ++s.executed;
   }
  }else s.dropped+=(unsigned)s.productionOrders.size();
  clearMessages(s.productionOrders);
  for(std::set<int>::const_iterator i=s.productionCities.begin();i!=s.productionCities.end();++i)
   s.cityPreview.erase(s.owner,*i);
  s.productionCities.clear();
  s.governors.clear();
 }
};
// Keep both simulation clocks on the old turn while the HUD previews the
// next one. Only the owner thread handles input while the worker is parked.
void finishProductionPlanning(int turn){
 if(!onWorker() || active->turn!=turn || !active->view.choosingProduction)return;
 active->finishedTurn=turn;
 InterlockedExchange(&active->pause,1);
 checkpoint();
}
void noteTurnFinished(int turn){
 if(!active)return;
 if(active->turn==turn && !active->productionCities.empty()){
  PublishProduction call;
  dispatch(call,"Fluid production orders");
 }
}
static bool waitForProduction(State& s){
 if(s.finishedTurn!=s.turn || !s.view.choosingProduction || s.cancel || !ownerValid())return false;
 s.view.collect();
 CvCity* choice=productionPrompt(s);
 // Complete the final HUD refresh before the production RPC.
 if(!s.view.choosingProduction)return presentInput();
 // Keep ordinary EXE input live between clicks without waking the worker
 // or rebuilding the HUD on every idle frame.
 if(!presentInput(choice)){
  s.view.previewBegin();
  s.inputFrame=s.renderPending=true;
  s.renderUntil=GetTickCount();
 }
 return true;
}
bool pump(){
 if(!pending())return true;if(rpcDepth)return false;State& s=*active;LARGE_INTEGER hz;QueryPerformanceFrequency(&hz);
 if(s.renderPending){
  // Main owns the live world until the EXE has had its render opportunity.
  // Cancellation must not wait for a private screenshot-fixture hold.
  if(!s.cancel&&((LONG)(GetTickCount()-s.renderUntil)<0 || (s.view.hover && negotiating())))return false;
  if(!s.cancel && s.cityTransition){
   ++rpcDepth;
   GC.getCurrentViewport()->processActionState();
   --rpcDepth;
   if(GC.getCurrentViewport()->hasPendingAction())return false;
   s.cityTransition=false;
   s.refreshDecisions=true;
  }
  if(!s.cancel)finishCityInput();
  s.view.previewEnd();s.inputFrame=s.renderPending=false;
  s.unitPreview.nextFrame=GetTickCount()+40;
  if(s.status==PARKED && waitForProduction(s))return false;
  if(s.status==RPC)s.call=NULL;
  InterlockedExchange(&s.pause,0);mainRelease();InterlockedExchange(&s.status,RUNNING);SetEvent(s.resume);
 }
 const char* budget=getenv("C2C_WORLD_WORKER_SLICE_MS");const int slice=budget?std::max(1,std::min(50,atoi(budget))):8;const __int64 until=ticks()+hz.QuadPart*slice/1000;
 mainRelease();DWORD nextInput=GetTickCount();
 if(s.status==PARKED){InterlockedExchange(&s.pause,0);InterlockedExchange(&s.status,RUNNING);SetEvent(s.resume);}
 for(;;){
  const LONG status=InterlockedCompareExchange(&s.status,0,0);
  if(status==RPC){mainAcquire();++rpcDepth;bool render=false;try{if(s.call!=&logs)logs.execute();if(continuous()&&s.call->presentationBarrier)flushEngineBatch();s.call->execute();if(continuous()){if(s.call->presentationBarrier)refreshEngineView();render=presentInput();}}catch(const std::exception& e){s.call->failed=true;strncpy(s.call->error,e.what(),sizeof(s.call->error)-1);s.call->error[sizeof(s.call->error)-1]=0;}catch(...){s.call->failed=true;strcpy(s.call->error,"Unknown main-thread engine exception");}--rpcDepth;if(render){++s.yields;return false;}s.call=NULL;InterlockedExchange(&s.pause,0);mainRelease();InterlockedExchange(&s.status,RUNNING);SetEvent(s.resume);}
  else if(status==DONE){mainAcquire();s.task.wait();InterlockedExchange(&publishing,1);InterlockedExchange(&worldPending,0);s.status=IDLE;
   ++rpcDepth;clearUnitPresentation();--rpcDepth;
   if(continuous()){if(!s.cancel&&!s.error[0]){++rpcDepth;try{flushEngineBatch();executeCompletions(false);}catch(...){discardCompletions();--rpcDepth;InterlockedExchange(&publishing,0);s.view.end(false);throw;}--rpcDepth;}if(s.cancel||s.error[0])discardCompletions();for(unsigned i=0;i<s.glows.size();++i)delete s.glows[i];s.glows.clear();s.glowIndex.clear();s.promotionIndex.clear();s.dirty.clear();s.finished=ticks();}
   if(s.error[0]){discardPopups();InterlockedExchange(&publishing,0);if(continuous())s.view.end(false);record();throw std::runtime_error(s.error);}
   try{publishMessages();s.popupReady=true;publishPopups();}catch(...){discardCompletions();discardPopups();InterlockedExchange(&publishing,0);if(continuous())s.view.end(false);throw;}
   InterlockedExchange(&publishing,0);
   if(continuous())s.view.end(!s.cancel);
   if(continuous()){if(!s.cancel){++rpcDepth;try{executeCompletions(true);}catch(...){discardCompletions();--rpcDepth;throw;}--rpcDepth;}discardCompletions();}
#ifdef C2C_PERFORMANCE_PORT_TEST
   reportFrame();
#endif
   record();
   if(s.endRequested&&s.awaiting!=State::WAR&&s.owner>=0&&GET_PLAYER((PlayerTypes)s.owner).isTurnActive())GET_PLAYER((PlayerTypes)s.owner).setEndTurn(true);
   return true;
  }else if(status==PARKED){mainAcquire();if(continuous()){if(waitForProduction(s) || presentInput()){++s.yields;return false;}InterlockedExchange(&s.pause,0);mainRelease();InterlockedExchange(&s.status,RUNNING);SetEvent(s.resume);}else{++s.yields;return false;}}
  if(continuous()){const DWORD now=GetTickCount();if((LONG)(now-nextInput)>=0){
#ifdef C2C_PERFORMANCE_PORT_TEST
   probeInput();
#endif
   s.view.collect();if((s.view.hasPreviewInput() || unitFrameDue()) && !rebuildingSight)InterlockedExchange(&s.pause,1);nextInput=now+8;}}
  else if(ticks()>=until)InterlockedExchange(&s.pause,1);
  WaitForSingleObject(s.signal,1);
 }
}
bool deferEndTurn(int owner,bool end){
 if(active&&!inSimulation()&&(!rpcDepth||inputPresentation())&&owner==active->owner&&(!active->popups.empty()||active->waiting())){
  active->endRequested=end;return true;
 }
 if(active && active->view.choosingProduction && planningView(owner))return true;
 if(!active||!planningView(owner))return false;if(!end){active->endRequested=false;return pending();}
 if(pending()){active->endRequested=true;return true;}return false;
}
void autoplayBoundary(int owner){if(testQueue()&&active&&!pending()){acceptedEndTurn(owner,true);testPlanning=true;try{executeOrders(owner);}catch(...){testPlanning=false;throw;}testPlanning=false;}}
void executeOrders(int owner){
 // Retained call site for older drivers; idle input goes directly to the engine.
}
bool reserveUpgrade(CvNetDoCommand& command);
static bool bufferProduction(State& s,CvMessageData* message){
 if(!s.view.choosingProduction || !inputPresentation())return false;
 const GameMessageTypes type=message->getType();
 int id;
 bool advance=false;
 if(type==GAMEMESSAGE_PUSH_ORDER){
  const CvNetPushOrder& add=*static_cast<CvNetPushOrder*>(message);
  id=add.planningCity();
  if(add.planningPlayer()!=s.owner || !s.productionCities.count(id))return false;
  advance=!add.planningCtrl() && !add.planningShift();
  // A replacement supersedes the previous provisional head. A repeated
  // notification for one click must not fire two city production events.
  if(advance && !s.productionOrders.empty() && s.productionOrders.back()->getType()==type){
   const CvNetPushOrder& prev=*static_cast<CvNetPushOrder*>(s.productionOrders.back());
   if(prev.planningCity()==id && !prev.planningCtrl() && !prev.planningShift()
      && prev.planningOrder()==add.planningOrder() && prev.planningData()==add.planningData()
      && prev.planningAlt()==add.planningAlt()){
    delete message;return true;
   }
  }
 }else if(type==GAMEMESSAGE_POP_ORDER){
  const CvNetPopOrder& pop=*static_cast<CvNetPopOrder*>(message);
  id=pop.planningCity();
  if(pop.planningPlayer()!=s.owner || !s.productionCities.count(id))return false;
 }else if(type==GAMEMESSAGE_DO_TASK){
  const CvNetDoTask& task=*static_cast<CvNetDoTask*>(message);
  id=task.planningCity();
  if(task.planningPlayer()!=s.owner || task.planningTask()!=TASK_SET_AUTOMATED_PRODUCTION
     || !s.productionCities.count(id))return false;
  if(task.planningOption()){
   if(!s.governors.insert(id).second){delete message;return true;}
   advance=true;
  }
  else s.governors.erase(id);
 }else return false;
 s.productionOrders.push_back(message);++s.queued;
 if(type!=GAMEMESSAGE_DO_TASK)previewMessage(message);
 if(advance)s.advanceProduction=id;
 s.refreshDecisions=true;
 return true;
}
bool deferMessage(CvMessageData* message){
 if(!active||!pending()||!planningView(active->owner))return false;State& s=*active;
 const GameMessageTypes type=message->getType();
 if(type==GAMEMESSAGE_TURN_COMPLETE){
  if(!s.view.choosingProduction)s.endRequested=true;
  delete message;return true;
 }
 if(bufferProduction(s,message))return true;
 if(type==GAMEMESSAGE_PUSH_MISSION && unitInput(s.owner)
    && chooseEspionage(*static_cast<CvNetPushMission*>(message))){
  delete message;
  return true;
 }
 if(s.unitPreview.enabled && inputPresentation() && type==GAMEMESSAGE_DO_COMMAND
    && reserveUpgrade(*static_cast<CvNetDoCommand*>(message))){
  delete message;
  return true;
 }
 s.messages.push_back(message);++s.queued;if(inputPresentation())previewMessage(message);return true;
}
bool deferEngineMessage(CvMessageData* message){return deferMessage(message);}
void shutdown(){
 if(early && active){
  if(earlyFrame)active->view.previewEnd();
  active->inputFrame=false;
  clearUnitPresentation();
  active->view.end(false);
  early=earlyFrame=false;
 }
 if(!active){CvPlotPaging::resetWorldRefresh();return;}State& s=*active;if(pending()){InterlockedExchange(&s.cancel,1);while(pending())pump();}s.task.shutdown();mainAcquire();
 CvPlotPaging::resetWorldRefresh();endTurnQpc=0;endTurnOwner=endTurnNumber=-1;endTurnSource=0;
 WorldTurnView::FrozenView::cancelPending();
 for(unsigned i=0;i<s.messages.size();++i)delete s.messages[i];s.messages.clear();for(unsigned i=0;i<s.publicationMessages.size();++i)delete s.publicationMessages[i];s.publicationMessages.clear();discardPopups();removePopupPython();removeEngineFacade();
 if(s.python){PyThreadState_Clear(s.python);PyThreadState_Delete(s.python);}if(s.signal)CloseHandle(s.signal);if(s.resume)CloseHandle(s.resume);
 clearMessages(s.productionOrders);
 delete active;active=NULL;workerThread=0;worldRuntimeInstalled=false;
}
}
#include "WorldTurnPopupPython.inl"
