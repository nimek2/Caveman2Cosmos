"""Actual packet/preview/publication and city write guards; governor scoring is a fixture stand-in."""
import re
from NativeRegression import ROOT, function, compile_and_run

def read(name):return (ROOT/'Sources'/name).read_text('latin1')
def stripped(name):return re.sub(r'^#(?:include|pragma)[^\n]*\n','',read(name),flags=re.M)
runtime=read('WorldTurnRuntime.inl')
city=read('CvCity.cpp');ai=read('CvCityAI.cpp');packets=read('CvMessageData.cpp')
packet_class=function(read('CvMessageData.h'),'class CvNetDoTask :')+';'
packet_class=re.sub(r'^\s*virtual void (?:Debug|PutInBuffer|SetFromBuffer)\([^\n]*\n','\n',packet_class,flags=re.M)
city_methods='\n'.join(function(city,s) for s in (
 'int CvCity::getSpecialistCount(', 'int CvCity::getForceSpecialistCount(',
 'int CvCity::getWorkingPopulation()', 'int CvCity::getSpecialistPopulation()',
 'bool CvCity::isCitizensAutomated()', 'bool CvCity::isWorkingPlot(int iIndex)',
 'void CvCity::setSpecialistCount(', 'void CvCity::changeSpecialistCount(',
 'void CvCity::setForceSpecialistCount(', 'void CvCity::setWorkingPlot(',
 'void CvCity::setCitizensAutomated(', 'void CvCity::alterSpecialistCount(',
 'void CvCity::alterWorkingPlot(', 'bool CvCity::isSpecialistValid(',
 'void CvCity::clearWorkingOverride('))
ai_methods=function(ai,'static int citizenEmphasisDelta(const CvCityAI& city,')+'\n'+'\n'.join(function(ai,s) for s in (
 'bool CvCityAI::AI_isEmphasize(EmphasizeTypes', 'bool CvCityAI::AI_isEmphasizeSpecialist(',
 'void CvCityAI::AI_setEmphasize(EmphasizeTypes','void CvCityAI::AI_setEmphasizeSpecialist(',
 'void CvCityAI::AI_setAssignWorkDirty(', 'int CvCityAI::AI_specialYieldMultiplier(',
 'int CvCityAI::AI_getEmphasizeAvoidGrowthCount()', 'int CvCityAI::AI_getEmphasizeGreatPeopleCount()',
 'int CvCityAI::AI_getEmphasizeAvoidAngryCitizensCount()', 'int CvCityAI::AI_getEmphasizeAvoidUnhealthyCitizensCount()',
 'bool CvCityAI::AI_isEmphasizeYield(', 'bool CvCityAI::AI_isEmphasizeCommerce(',
 'bool CvCityAI::AI_isAnyCommerceOrYieldEmphasis()'))
source=r'''
#define NOMINMAX
#include <windows.h>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <map>
#include <vector>
#include <string>
#include <stdexcept>
#include "WorldCitizenPreview.h"
#include "WorldTurnRpc.h"
#define PROFILE_EXTRA_FUNC()
#define FASSERT_BOUNDS(a,b,c) assert((c)>=(a)&&(c)<(b))
#define FASSERT_NOT_NEGATIVE(a) assert((a)>=0)
#define FAssertMsg(a,b) assert(a)
#define FErrorMsg(a) assert(false)
typedef int PlayerTypes;typedef int SpecialistTypes;typedef int EmphasizeTypes;typedef int YieldTypes;typedef int CommerceTypes;
enum {NUM_CITY_PLOTS=6,NUM_YIELD_TYPES=3,NUM_COMMERCE_TYPES=4,CITY_HOME_PLOT=0,SKIP_CITY_HOME_PLOT=1,NO_SPECIALIST=-1,NO_PLAYER=-1,PLAYEROPTION_MODDER_3=0};
enum TaskTypes {NO_TASK=-1,TASK_CHANGE_SPECIALIST,TASK_CHANGE_WORKING_PLOT,TASK_CLEAR_WORKING_OVERRIDE,TASK_SET_AUTOMATED_CITIZENS,TASK_SET_EMPHASIZE,TASK_EMPHASIZE_SPECIALIST,TASK_OTHER};
enum GameMessageTypes {GAMEMESSAGE_DO_TASK,GAMEMESSAGE_TURN_COMPLETE};
struct CvMessageData {GameMessageTypes type;explicit CvMessageData(GameMessageTypes t):type(t){}virtual~CvMessageData(){}GameMessageTypes getType()const{return type;}virtual void Execute()=0;};
PACKET_CLASS
DWORD mainThread;int worldWrites=0;bool validOwner=true;
namespace DefenseNeedEvents{void changed(){++worldWrites;}}
namespace WorldTurn {
struct Empty {void clear(){}};
struct State {
 int owner;bool cancel,replaying,planning,endRequested,inputFrame,projectingCitizen;
 unsigned queued,dropped,executed;CitizenPreviews citizens;Empty preview,cityPreview;
 std::vector<CvMessageData*> messages,publicationMessages;
 State():owner(0),cancel(false),replaying(false),planning(true),endRequested(false),inputFrame(false),projectingCitizen(false),queued(0),dropped(0),executed(0){}
}state,*active=&state;
bool onWorker(){return GetCurrentThreadId()!=mainThread;}bool pending(){return active->planning||active->replaying;}
bool planningView(int owner){return pending()&&!onWorker()&&!active->replaying&&owner==active->owner;}
bool ownerValid(){return validOwner;}
INPUT_PRESENTATION
PREVIEW_CITIZENS
PROJECTING
}
class CvCityAI;
struct CvPlot {
 int number,owner;CvCity* working;CvCity* overrideCity;CvCity* city;
 CvPlot():number(0),owner(0),working(NULL),overrideCity(NULL),city(NULL){}
 int getX()const{return number;}int getY()const{return 0;}int getOwner()const{return owner;}bool isOwned()const{return owner>=0;}
 CvCity* getPlotCity()const{return city;}
 CvCity* getWorkingCity()const{bool found;CvCity* p=WorldTurn::previewWorkingCity(*this,found);return found?p:working;}
 void setWorkingCityOverride(const CvCity*);
};
struct CvEmphasizeInfo {int id;int getYieldChange(int y)const{return id==y;}int getCommerceChange(int c)const{return id==7&&c==0;}
 bool isAvoidGrowth()const{return id==3;}bool isGreatPeople()const{return id==4;}bool isAvoidAngryCitizens()const{return id==5;}bool isAvoidUnhealthyCitizens()const{return id==6;}};
struct Game {int getActivePlayer(){return 0;}void logNetMsgData(const char*,...){}};
struct Map {int plotNum(int x,int){return x;}};
struct Globals {Game game;Map map;int priority[NUM_CITY_PLOTS];
 Globals(){for(int i=0;i<NUM_CITY_PLOTS;++i)priority[i]=i;}
 int getNumSpecialistInfos(){return 3;}int getNumEmphasizeInfos(){return 8;}int getDEFAULT_SPECIALIST(){return 0;}
 CvEmphasizeInfo getEmphasizeInfo(int i){CvEmphasizeInfo e={i};return e;}
 const int* getCityPlotPriority(){return priority;}Map& getMap(){return map;}Game& getGame(){return game;}
}GC;
CvPlot tiles[2][NUM_CITY_PLOTS];
class CvCity {
public:
 int id,m_paiSpecialistCount[3],m_paiForceSpecialistCount[3],m_iWorkingPopulation,m_iSpecialistPopulation;
 bool m_pabWorkingPlot[NUM_CITY_PLOTS],m_bPlotWorkingMasked,m_bCitizensAutomated;
 CvCity(int n=0):id(n),m_iWorkingPopulation(2),m_iSpecialistPopulation(1),m_bPlotWorkingMasked(false),m_bCitizensAutomated(false){
  memset(m_paiSpecialistCount,0,sizeof(m_paiSpecialistCount));memset(m_paiForceSpecialistCount,0,sizeof(m_paiForceSpecialistCount));
  memset(m_pabWorkingPlot,0,sizeof(m_pabWorkingPlot));m_paiSpecialistCount[0]=1;m_pabWorkingPlot[0]=m_pabWorkingPlot[1]=m_pabWorkingPlot[2]=true;
 }
 virtual~CvCity(){}int getOwner()const{return 0;}int getID()const{return id;}int getGameTurnFounded()const{return 1;}
 int getPopulation()const{return 3;}int getNumCityPlots()const{return NUM_CITY_PLOTS;}
 int getSpecialistCount(int)const;int getForceSpecialistCount(int)const;int getWorkingPopulation()const;int getSpecialistPopulation()const;
 bool isCitizensAutomated()const;bool isWorkingPlot(int)const;
 void setSpecialistCount(int,int);void changeSpecialistCount(int,int);void setForceSpecialistCount(int,int);
 void setWorkingPlot(int,bool);void setCitizensAutomated(bool);void alterSpecialistCount(int,int);void alterWorkingPlot(int);void clearWorkingOverride(int);
 bool isSpecialistValid(int,int=0)const;
 int getMaxSpecialistCount()const{return 3;}int getMaxSpecialistCount(int)const{return 3;}
 int extraFreeSpecialists()const{return -getSpecialistPopulation();}int extraPopulation()const{return 3-getWorkingPopulation()-getSpecialistPopulation();}
 bool isCitySelected(){return true;}bool canWork(const CvPlot* p)const{return p&&p->getWorkingCity()==this;}
 CvPlot* getCityIndexPlot(int index)const{return &tiles[id][index];}int getCityPlotIndex(const CvPlot* p)const{return p->number%NUM_CITY_PLOTS;}
 void changeSpecialistPopulation(int n){m_iSpecialistPopulation+=n;++worldWrites;}void processSpecialist(int,int){++worldWrites;}
 void invalidateLocalEconomyProduction(){++worldWrites;}void processWorkingPlot(int i,int n){if(i)m_iWorkingPopulation+=n;++worldWrites;}
 virtual void AI_setAssignWorkDirty(bool)=0;virtual void AI_assignWorkingPlots()=0;virtual bool AI_addBestCitizen(bool,bool)=0;virtual bool AI_removeWorstCitizen(int=NO_SPECIALIST)=0;
 virtual bool AI_isEmphasize(int)const=0;virtual bool AI_isEmphasizeSpecialist(int)const=0;
 bool isHuman()const{return true;}bool isProduction()const{return false;}int getProductionProgress()const{return 0;}bool isProductionAutomated()const{return true;}
 void doTask(TaskTypes,int,int,bool,bool,bool,bool);
};
class CvCityAI:public CvCity {
public:
 bool m_pbEmphasize[8],m_pbEmphasizeSpecialist[3],m_bAssignWorkDirty;
 int m_aiSpecialYieldMultiplier[3],m_aiEmphasizeYieldCount[3],m_aiEmphasizeCommerceCount[4];
 int m_iEmphasizeAvoidGrowthCount,m_iEmphasizeGreatPeopleCount,m_iEmphasizeAvoidAngryCitizensCount,m_iEmphasizeAvoidUnhealthyCitizensCount;
 explicit CvCityAI(int n=0):CvCity(n),m_bAssignWorkDirty(false),m_iEmphasizeAvoidGrowthCount(0),m_iEmphasizeGreatPeopleCount(0),m_iEmphasizeAvoidAngryCitizensCount(0),m_iEmphasizeAvoidUnhealthyCitizensCount(0){
  memset(m_pbEmphasize,0,sizeof(m_pbEmphasize));memset(m_pbEmphasizeSpecialist,0,sizeof(m_pbEmphasizeSpecialist));
  memset(m_aiSpecialYieldMultiplier,0,sizeof(m_aiSpecialYieldMultiplier));memset(m_aiEmphasizeYieldCount,0,sizeof(m_aiEmphasizeYieldCount));memset(m_aiEmphasizeCommerceCount,0,sizeof(m_aiEmphasizeCommerceCount));
 }
 bool AI_isEmphasize(int)const;bool AI_isEmphasizeSpecialist(int)const;void AI_setEmphasize(int,bool);void AI_setEmphasizeSpecialist(int,bool);
 int AI_specialYieldMultiplier(int)const;void AI_setAssignWorkDirty(bool);
 int AI_getEmphasizeAvoidGrowthCount()const;int AI_getEmphasizeGreatPeopleCount()const;
 int AI_getEmphasizeAvoidAngryCitizensCount()const;int AI_getEmphasizeAvoidUnhealthyCitizensCount()const;
 bool AI_isEmphasizeYield(int)const;bool AI_isEmphasizeCommerce(int)const;bool AI_isAnyCommerceOrYieldEmphasis()const;
 void AI_chooseProduction(){++worldWrites;}
 // Deterministic scoring/governor stand-ins. The real governor is exercised by
 // the game test; here the point is routing every write through production guards.
 void AI_assignWorkingPlots(){
  WorldTurn::CitizenPreviewState* view=WorldTurn::editCitizenPreview(getOwner(),getID());int* multipliers=view?view->specialYield:m_aiSpecialYieldMultiplier;
  multipliers[0]=AI_isEmphasize(0)?99:0;
  for(int i=0;i<3;++i)setSpecialistCount(i,0);
  for(int i=1;i<NUM_CITY_PLOTS;++i)setWorkingPlot(i,false);
  const int specialists=AI_isEmphasize(1)?2:AI_isEmphasize(0)?0:1;
  setSpecialistCount(1,specialists);
  for(int i=1;i<=3-specialists;++i)setWorkingPlot(i,true);
  AI_setAssignWorkDirty(false);
 }
 bool AI_removeWorstCitizen(int ignored=NO_SPECIALIST){
  for(int i=0;i<3;++i)if(i!=ignored&&getSpecialistCount(i)>getForceSpecialistCount(i)){changeSpecialistCount(i,-1);return true;}
  for(int i=NUM_CITY_PLOTS-1;i>0;--i)if(isWorkingPlot(i)){setWorkingPlot(i,false);return true;}return false;
 }
 bool AI_addBestCitizen(bool workers,bool specialists){
  if(workers)for(int i=1;i<NUM_CITY_PLOTS;++i)if(!isWorkingPlot(i)&&canWork(getCityIndexPlot(i))){setWorkingPlot(i,true);return true;}
  if(specialists){changeSpecialistCount(0,1);return true;}return false;
 }
}cities[2]={CvCityAI(0),CvCityAI(1)};
struct Player {CvCity* getCity(int id){return id>=0&&id<2?&cities[id]:NULL;}bool isSpecialistValid(int)const{return true;}bool isOption(int){return true;}}player;
#define GET_PLAYER(x) player
CvPlot* plotCity(int,int,int i){return i<2?&tiles[i][0]:NULL;}
enum {CitizenButtons_DIRTY_BIT,ColoredPlots_DIRTY_BIT,InfoPane_DIRTY_BIT,CityScreen_DIRTY_BIT,MiscButtons_DIRTY_BIT,SelectionButtons_DIRTY_BIT,Help_DIRTY_BIT};
struct CvDLLInterfaceIFaceBase {void setDirty(int,bool){}};
class CvDLLUtilityIFaceBase {public:CvDLLInterfaceIFaceBase ui;CvDLLInterfaceIFaceBase* getInterfaceIFace(){return &ui;}}dll,*gDLL=&dll;
namespace WorldTurn {CvDLLUtilityIFaceBase* originalDll(){return gDLL;}}
CITY_METHODS
AI_METHODS
CITIZEN_IMPLEMENTATION
namespace WorldTurn {void previewMessage(CvMessageData* message){previewCitizenMessage(message);}
DEFER_MESSAGE
CLEAR_MESSAGES
PUBLISH_MESSAGES
}
PACKET_CODE
void CvPlot::setWorkingCityOverride(const CvCity* p){
 if(WorldTurn::previewWorkingCityOverride(*this,p))return;
 overrideCity=const_cast<CvCity*>(p);if(working&&working!=p)working->setWorkingPlot(working->getCityPlotIndex(this),false);working=overrideCity;++worldWrites;
}
void CvCity::doTask(TaskTypes task,int first,int second,bool option,bool,bool,bool){
 switch(task){
  case TASK_CHANGE_SPECIALIST:alterSpecialistCount(first,second);break;
  case TASK_CHANGE_WORKING_PLOT:alterWorkingPlot(first);break;
  case TASK_CLEAR_WORKING_OVERRIDE:clearWorkingOverride(first);break;
  case TASK_SET_AUTOMATED_CITIZENS:setCitizensAutomated(option);break;
  case TASK_SET_EMPHASIZE:static_cast<CvCityAI*>(this)->AI_setEmphasize(first,option);break;
  case TASK_EMPHASIZE_SPECIALIST:static_cast<CvCityAI*>(this)->AI_setEmphasizeSpecialist(first,option);break;
  default:break;
 }
}
std::vector<int> assignment(const CvCityAI& c){std::vector<int> out;
 out.push_back(c.isCitizensAutomated());out.push_back(c.getWorkingPopulation());out.push_back(c.getSpecialistPopulation());
 for(int i=0;i<3;++i){out.push_back(c.getSpecialistCount(i));out.push_back(c.getForceSpecialistCount(i));out.push_back(c.AI_isEmphasizeSpecialist(i));out.push_back(c.AI_specialYieldMultiplier(i));}
 for(int i=0;i<NUM_CITY_PLOTS;++i)out.push_back(c.isWorkingPlot(i));
 for(int i=0;i<8;++i)out.push_back(c.AI_isEmphasize(i));
 for(int i=0;i<3;++i)out.push_back(c.AI_isEmphasizeYield(i));
 for(int i=0;i<4;++i)out.push_back(c.AI_isEmphasizeCommerce(i));
 out.push_back(c.AI_getEmphasizeAvoidGrowthCount());out.push_back(c.AI_getEmphasizeGreatPeopleCount());
 out.push_back(c.AI_getEmphasizeAvoidAngryCitizensCount());out.push_back(c.AI_getEmphasizeAvoidUnhealthyCitizensCount());
 out.push_back(c.AI_isAnyCommerceOrYieldEmphasis());return out;
}
void setup(){
 WorldTurn::state=WorldTurn::State();validOwner=true;
 cities[0]=CvCityAI(0);cities[1]=CvCityAI(1);
 cities[0].m_aiEmphasizeCommerceCount[2]=cities[1].m_aiEmphasizeCommerceCount[2]=1; // Existing forced culture.
 for(int c=0;c<2;++c)for(int i=0;i<NUM_CITY_PLOTS;++i){tiles[c][i]=CvPlot();tiles[c][i].number=c*NUM_CITY_PLOTS+i;tiles[c][i].working=&cities[c];if(!i)tiles[c][i].city=&cities[c];}
 worldWrites=0;
}
struct Action {TaskTypes task;int a,b;bool option;Action(TaskTypes t,int x=0,int y=0,bool o=false):task(t),a(x),b(y),option(o){}};
DWORD WINAPI workerReads(void*){assert(!WorldTurn::previewCitizens(0,0));assert(cities[0].getSpecialistCount(0)==1&&cities[0].getWorkingPopulation()==2);return 0;}
int main(){mainThread=GetCurrentThreadId();
 for(int mask=0;mask<8;++mask){
  setup();std::vector<Action> actions;
  actions.push_back(Action(TASK_CHANGE_SPECIALIST,1,1));actions.push_back(Action(TASK_CHANGE_WORKING_PLOT,1));
  actions.push_back(Action(TASK_CHANGE_SPECIALIST,1,-1));actions.push_back(Action(TASK_SET_AUTOMATED_CITIZENS,0,0,true));
  for(int i=0;i<8;++i){actions.push_back(Action(TASK_SET_EMPHASIZE,i,0,true));actions.push_back(Action(TASK_SET_EMPHASIZE,i,0,false));}
  actions.push_back(Action(TASK_EMPHASIZE_SPECIALIST,2,0,true));actions.push_back(Action(TASK_EMPHASIZE_SPECIALIST,2,0,false));
  actions.push_back(Action(TASK_SET_AUTOMATED_CITIZENS,0,0,(mask&1)!=0));
  if(mask&2)actions.push_back(Action(TASK_CHANGE_WORKING_PLOT,2));
  if(mask&4)actions.push_back(Action(TASK_CHANGE_SPECIALIST,2,1));
  for(unsigned i=0;i<actions.size();++i){Action a=actions[i];cities[1].doTask(a.task,a.a,a.b,a.option,false,false,false);}
  const int referenceWrites=worldWrites;const std::vector<int> expected=assignment(cities[1]),before=assignment(cities[0]);
  WorldTurn::active->inputFrame=true;
  for(unsigned i=0;i<actions.size();++i){Action a=actions[i];assert(WorldTurn::deferMessage(new CvNetDoTask(0,0,a.task,a.a,a.b,a.option,false,false,false)));assert(worldWrites==referenceWrites);}
  assert(assignment(cities[0])==expected);
  HANDLE thread=CreateThread(NULL,0,workerReads,NULL,0,NULL);assert(thread);assert(WaitForSingleObject(thread,5000)==WAIT_OBJECT_0);CloseHandle(thread);
  WorldTurn::active->inputFrame=false;assert(assignment(cities[0])==before);
  WorldTurn::publishMessages();assert(assignment(cities[0])==expected&&worldWrites==2*referenceWrites&&WorldTurn::active->executed==actions.size());
  assert(!WorldTurn::active->citizens.find(0,0));WorldTurn::publishMessages();assert(worldWrites==2*referenceWrites);
 }
 // An overlapping plot moves between view cities without touching its live owner
 // or the old city's population. Clearing an override uses the real priority rule.
 setup();cities[1].m_pabWorkingPlot[2]=false;cities[1].m_pabWorkingPlot[4]=true;
 tiles[0][4].working=&cities[1];
 WorldTurn::active->inputFrame=true;WorldTurn::active->projectingCitizen=true;
 tiles[0][4].setWorkingCityOverride(&cities[0]);
 assert(tiles[0][4].working==&cities[1]&&tiles[0][4].getWorkingCity()==&cities[0]);
 assert(!cities[1].isWorkingPlot(4)&&cities[1].m_pabWorkingPlot[4]&&worldWrites==0);
 bool found=false;assert(WorldTurn::previewWorkingCity(tiles[0][4],found,true)==&cities[0]&&found);
 tiles[0][4].setWorkingCityOverride(NULL);
 assert(tiles[0][4].getWorkingCity()==&cities[0]); // First equal-priority city.
 assert(!WorldTurn::previewWorkingCity(tiles[0][4],found,true)&&found);
 WorldTurn::active->projectingCitizen=false;WorldTurn::active->inputFrame=false;
 assert(tiles[0][4].getWorkingCity()==&cities[1]&&cities[1].isWorkingPlot(4));
 WorldTurn::active->cancel=true;WorldTurn::publishMessages();
 assert(WorldTurn::active->citizens.workingCities.empty()&&WorldTurn::active->citizens.workingOverrides.empty()&&worldWrites==0);
 for(int cancel=0;cancel<2;++cancel){setup();WorldTurn::active->inputFrame=true;const std::vector<int> before=assignment(cities[0]);
  assert(WorldTurn::deferMessage(new CvNetDoTask(0,0,TASK_SET_EMPHASIZE,0,0,true,false,false,false)));
  WorldTurn::active->inputFrame=false;WorldTurn::active->cancel=cancel!=0;validOwner=cancel!=0;WorldTurn::publishMessages();
  assert(assignment(cities[0])==before&&worldWrites==0&&WorldTurn::active->dropped==1&&!WorldTurn::active->citizens.find(0,0));
 }
 puts("PASS citizen task/assignment projection: all priorities and specialist emphasis, multi-worker governor routing, count/population balance, worker isolation, no early economy/production/events, FIFO once and cancellation/owner changes");
}
'''
replacements={
 'PACKET_CLASS':packet_class,'CITY_METHODS':city_methods,'AI_METHODS':ai_methods,
 'CITIZEN_IMPLEMENTATION':stripped('WorldTurnCitizens.inl'),
 'INPUT_PRESENTATION':function(runtime,'bool inputPresentation()'),
 'PREVIEW_CITIZENS':function(runtime,'const CitizenPreviewState* previewCitizens('),
 'PROJECTING':function(runtime,'bool projectingCitizenInput()'),
 'DEFER_MESSAGE':function(runtime,'bool deferMessage('),
 'CLEAR_MESSAGES':function(runtime,'inline void clearMessages('),
 'PUBLISH_MESSAGES':function(runtime,'inline void publishMessages()'),
 'PACKET_CODE':'\n'.join(function(packets,s) for s in ('CvNetDoTask::CvNetDoTask()','CvNetDoTask::CvNetDoTask(PlayerTypes','void CvNetDoTask::Execute()')),
}
for key,value in replacements.items():source=source.replace(key,value)
compile_and_run(source,'FluidCitizenPreview',architecture='x86')
