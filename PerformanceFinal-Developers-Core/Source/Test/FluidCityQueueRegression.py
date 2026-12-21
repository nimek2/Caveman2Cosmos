"""Exercise real Fluid city preview, city accessors and FIFO publication on x86."""
import re
from NativeRegression import ROOT, function, compile_and_run

def read(name):
    return (ROOT/'Sources'/name).read_text(encoding='latin1')

def body(name):
    return re.sub(r'^#(?:include|pragma)[^\n]*\n', '', read(name), flags=re.M)

messages = read('CvMessageData.h')
packet_classes = ''
packet_code = ''
for name in ('CvNetPushOrder', 'CvNetPopOrder'):
    cls = function(messages, 'class '+name+' :')+';'
    cls = re.sub(r'^\s*virtual void (?:Debug|PutInBuffer|SetFromBuffer)\([^\n]*\n', '\n', cls, flags=re.M)
    packet_classes += cls+'\n'
    for sig in (name+'::'+name+'()', name+'::'+name+'(PlayerTypes', 'void '+name+'::Execute()'):
        packet_code += function(read('CvMessageData.cpp'), sig)+'\n'

city_header = read('CvCity.h')
city_methods = '\n'.join(function(city_header, s) for s in (
    'bst::optional<OrderData> getHeadOrder()', 'bst::optional<OrderData> getTailOrder()',
    'OrderData getOrderAt(', 'DllExport int getNumOrdersQueued()'))
city_code = '\n'.join(function(read('CvCity.cpp'), s) for s in (
    'int CvCity::getOrderQueueLength()', 'const std::vector<OrderData>& CvCity::getOrderQueueForRead()',
    'OrderData CvCity::getOrderData('))

source = r'''
#define NOMINMAX
#include <windows.h>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <map>
#include <set>
#include <vector>
#include <utility>
#include <boost155/optional.hpp>
#include "WorldCitizenPreview.h"
namespace bst=boost155;
#define DllExport
#define FAssert(x) assert(x)
#define EXTERNAL_ORDER_IDATA(x) ((x)&0xFFFF)
typedef int PlayerTypes;typedef int UnitTypes;typedef int UnitAITypes;
typedef int BuildingTypes;typedef int ProjectTypes;typedef int ProcessTypes;
enum { NO_PLAYER=-1,AUX_CONTRACT_FLAG_PRE_MERGE=1 };
enum OrderTypes { NO_ORDER=-1,ORDER_TRAIN,ORDER_CONSTRUCT,ORDER_CREATE,ORDER_MAINTAIN,ORDER_LIST };
ORDER_DATA;
const OrderData OrderData::InvalidOrder(NO_ORDER);
CITY_PREVIEW
enum GameMessageTypes { GAMEMESSAGE_PUSH_ORDER,GAMEMESSAGE_POP_ORDER,GAMEMESSAGE_TURN_COMPLETE };
struct CvMessageData {
 GameMessageTypes type;explicit CvMessageData(GameMessageTypes t):type(t){}
 virtual ~CvMessageData(){}GameMessageTypes getType()const{return type;}virtual void Execute()=0;
};
PACKET_CLASSES
namespace WorldTurn {
struct Promotions {void clear(){}};
struct State {
 int owner;bool cancel,replaying,planning,endRequested,inputFrame;
 unsigned queued,dropped,executed;CityQueuePreview cityPreview;CitizenPreviews citizens;Promotions preview;
 std::vector<CvMessageData*> messages,publicationMessages;
 State():owner(0),cancel(false),replaying(false),planning(true),endRequested(false),inputFrame(false),queued(0),dropped(0),executed(0){}
}state,*active=&state;
DWORD mainThread;bool isPending=true,validOwner=true;
bool onWorker(){return GetCurrentThreadId()!=mainThread;}
bool pending(){return isPending;}
bool planningView(int owner){return pending()&&active->planning&&!active->replaying&&!onWorker()&&owner==active->owner;}
bool ownerValid(){return validOwner;}
INPUT_PRESENTATION
PREVIEW_ORDERS
void clearMessages(std::vector<CvMessageData*>& list){for(unsigned i=0;i<list.size();++i)delete list[i];list.clear();}
}
int making=0,events=0,redraws=0;
struct CvCity {
 int owner,id;std::vector<OrderData> m_orderQueue;
 CvCity(int o=0,int c=0):owner(o),id(c){}
 int getOwner()const{return owner;}int getID()const{return id;}
 const std::vector<OrderData>& getOrderQueueForRead()const;
 int getOrderQueueLength()const;OrderData getOrderData(int)const;
 CITY_METHODS
 // Independent minimal game side effects; only real message Execute may enter.
 void popOrder(int index){
  assert(!WorldTurn::inputPresentation()&&!WorldTurn::previewCityOrders(owner,id));
  if(index<0||index>=(int)m_orderQueue.size())return;
  m_orderQueue.erase(m_orderQueue.begin()+index);--making;++events;
 }
 void pushOrder(OrderTypes type,int data,int,bool save,bool pop,bool append){
  assert(!WorldTurn::inputPresentation()&&!WorldTurn::previewCityOrders(owner,id));
  if(pop)popOrder(0);
  OrderData order(type,data,0,save);
  if(type==ORDER_TRAIN)order=OrderData::createUnitOrder(data,7,0xFFFF,0,0xFF,save);
  // Simulate a target that became invalid by the publication boundary.
  if(data==99)return;
  if(!append||m_orderQueue.empty()||m_orderQueue[0].eOrderType==ORDER_MAINTAIN)m_orderQueue.insert(m_orderQueue.begin(),order);
  else m_orderQueue.push_back(order);
  ++making;++events;
 }
};
CITY_CODE
CvCity cities[3]={CvCity(0,0),CvCity(0,1),CvCity(1,0)};
struct Player {int owner;CvCity* getCity(int city){for(int i=0;i<3;++i)if(cities[i].owner==owner&&cities[i].id==city)return &cities[i];return NULL;}}players[2]={{0},{1}};
#define GET_PLAYER(x) players[x]
struct Game {int getActivePlayer(){return 0;}void logNetMsgData(const char*,...){}};
struct UnitInfo {int getDefaultUnitAIType(){return 7;}};
struct Globals {
 Game game;Game& getGame(){return game;}int getNumUnitInfos(){return 100;}
 int getNumBuildingInfos(){return 100;}int getNumProjectInfos(){return 100;}int getNumProcessInfos(){return 100;}
 UnitInfo getUnitInfo(int){return UnitInfo();}
}GC;
enum {InfoPane_DIRTY_BIT,CityScreen_DIRTY_BIT,SelectionButtons_DIRTY_BIT};
struct CvDLLInterfaceIFaceBase {void setDirty(int,bool){}void updatePythonScreens(){++redraws;}};
struct Dll {CvDLLInterfaceIFaceBase ui;CvDLLInterfaceIFaceBase* getInterfaceIFace(){return &ui;}}dll,*gDLL=&dll;
namespace WorldTurn {
Dll* originalDll(){return gDLL;}
PREVIEW_MESSAGE
void previewMessage(CvMessageData* message){previewCityMessage(message);}
DEFER_MESSAGE
PUBLISH_MESSAGES
}
PACKET_CODE
typedef std::vector<OrderData> Queue;
void seed(CvCity& city,int type,int data){city.m_orderQueue.push_back(OrderData((OrderTypes)type,data));++making;}
void reset(){
 assert(WorldTurn::active->messages.empty());
 WorldTurn::state=WorldTurn::State();WorldTurn::isPending=WorldTurn::validOwner=true;
 for(int i=0;i<3;++i)cities[i].m_orderQueue.clear();making=events=redraws=0;
}
void send(CvMessageData* message){assert(WorldTurn::deferMessage(message));}
void push(int city,int type,int data,bool alt=false,bool shift=true,bool ctrl=false){send(new CvNetPushOrder(0,city,(OrderTypes)type,data,alt,shift,ctrl));}
DWORD WINAPI readWorker(void*){
 assert(!WorldTurn::inputPresentation());assert(!WorldTurn::previewCityOrders(0,0));
 assert(cities[0].getOrderQueueLength()==2&&cities[0].getOrderAt(0).iData1==10);
 return 0;
}
int main(){
 WorldTurn::mainThread=GetCurrentThreadId();
 for(int modifiers=0;modifiers<8;++modifiers){
  reset();seed(cities[0],ORDER_CONSTRUCT,10);seed(cities[0],ORDER_CONSTRUCT,11);
  const Queue original=cities[0].m_orderQueue;WorldTurn::active->inputFrame=true;
  push(0,ORDER_CONSTRUCT,20,modifiers&1,modifiers&2,modifiers&4);
  const Queue expected=cities[0].getOrderQueueForRead();
  assert(expected.size()==((modifiers&6)?3:2));
  assert(cities[0].getNumOrdersQueued()==(int)expected.size());
  for(int i=0;i<(int)expected.size();++i)assert(cities[0].getOrderData(i)==expected[i].to_external());
  assert(cities[0].getHeadOrder().get()==expected.front());assert(cities[0].getTailOrder().get()==expected.back());
  assert(cities[0].m_orderQueue==original&&making==2&&events==0);
  HANDLE worker=CreateThread(NULL,0,readWorker,NULL,0,NULL);assert(worker);assert(WaitForSingleObject(worker,5000)==WAIT_OBJECT_0);CloseHandle(worker);
  WorldTurn::active->inputFrame=false;assert(cities[0].getOrderQueueForRead()==original);
  WorldTurn::publishMessages();assert(cities[0].m_orderQueue==expected&&WorldTurn::active->executed==1);
  assert(!WorldTurn::active->cityPreview.find(0,0));WorldTurn::publishMessages();assert(WorldTurn::active->executed==1);
 }
 reset();seed(cities[0],ORDER_CONSTRUCT,10);seed(cities[0],ORDER_CONSTRUCT,11);
 WorldTurn::active->inputFrame=true;
 push(0,ORDER_CONSTRUCT,20);push(0,ORDER_CONSTRUCT,21,false,false,true);
 send(new CvNetPopOrder(0,0,2));push(0,ORDER_CONSTRUCT,22,true,false,false);
 push(1,ORDER_CONSTRUCT,30);push(1,ORDER_TRAIN,40,true,true);
 send(new CvNetPopOrder(0,0,-1));send(new CvNetPopOrder(0,0,100));
 Queue expected0=cities[0].getOrderQueueForRead(),expected1=cities[1].getOrderQueueForRead();
 assert(expected0.size()==3&&expected0[0].iData1==22&&expected0[1].iData1==10&&expected0[2].iData1==20);
 assert(cities[2].getOrderQueueLength()==0&&making==2&&events==0);
 WorldTurn::active->inputFrame=false;WorldTurn::publishMessages();
 assert(cities[0].m_orderQueue==expected0&&cities[1].m_orderQueue==expected1&&WorldTurn::active->executed==8);
 assert(cities[1].getOrderData(1).iData1==40&&cities[1].getOrderData(1).bSave);
 assert(cities[0].getOrderData(-1).eOrderType==NO_ORDER&&cities[0].getOrderData(100).eOrderType==NO_ORDER);
 // Process-head insertion, empty queues, and complete removal.
 reset();seed(cities[0],ORDER_MAINTAIN,5);WorldTurn::active->inputFrame=true;
 push(0,ORDER_CONSTRUCT,20);assert(cities[0].getHeadOrder()->iData1==20&&cities[0].getTailOrder()->iData1==5);
 send(new CvNetPopOrder(0,0,1));send(new CvNetPopOrder(0,0,0));assert(cities[0].getOrderQueueLength()==0);
 WorldTurn::active->inputFrame=false;WorldTurn::publishMessages();assert(cities[0].m_orderQueue.empty()&&making==0);
 // Owner change/cancellation drops commands and every preview; missing cities
 // and unavailable production still use the original live validation at merge.
 for(int cancellation=0;cancellation<2;++cancellation){
  reset();WorldTurn::active->inputFrame=true;push(0,ORDER_CONSTRUCT,20);
  WorldTurn::active->inputFrame=false;WorldTurn::active->cancel=cancellation;WorldTurn::validOwner=!(!cancellation);
  WorldTurn::publishMessages();assert(cities[0].m_orderQueue.empty()&&WorldTurn::active->dropped==1&&!WorldTurn::active->cityPreview.find(0,0));
 }
 reset();WorldTurn::active->inputFrame=true;push(0,ORDER_CONSTRUCT,99);push(999,ORDER_CONSTRUCT,20);
 WorldTurn::active->inputFrame=false;WorldTurn::publishMessages();assert(cities[0].m_orderQueue.empty()&&WorldTurn::active->executed==2);
 WorldTurn::isPending=false;CvNetPushOrder idle(0,0,ORDER_CONSTRUCT,21,false,true,false);
 assert(!WorldTurn::deferMessage(&idle));idle.Execute();assert(cities[0].getOrderAt(0).iData1==21);
 puts("PASS Fluid city queue: all modifier combinations, native/Python reads, worker isolation, independent cities, FIFO exactly once, empty/process heads, removals, cancellation, owner change, live rejection and idle input");
}
'''
replacements = {
    'ORDER_DATA': function(read('CvStructs.h'), 'struct OrderData'),
    'CITY_PREVIEW': body('WorldCityQueuePreview.h'),
    'PACKET_CLASSES': packet_classes, 'PACKET_CODE': packet_code,
    'CITY_METHODS': city_methods, 'CITY_CODE': city_code,
    'INPUT_PRESENTATION': function(read('WorldTurnRuntime.inl'), 'bool inputPresentation()'),
    'PREVIEW_ORDERS': function(read('WorldTurnRuntime.inl'), 'const std::vector<OrderData>* previewCityOrders('),
    'PREVIEW_MESSAGE': function(read('WorldTurnPresentation.inl'), 'bool previewCityMessage('),
    'DEFER_MESSAGE': function(read('WorldTurnRuntime.inl'), 'bool deferMessage('),
    'PUBLISH_MESSAGES': function(read('WorldTurnRuntime.inl'), 'inline void publishMessages()'),
}
for key, value in replacements.items():
    source = source.replace(key, value)
compile_and_run(source, 'FluidCityQueue', architecture='x86')
