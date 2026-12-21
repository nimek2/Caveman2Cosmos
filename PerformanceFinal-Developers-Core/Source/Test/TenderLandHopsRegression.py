"""Exercise the production tender dispatch and its bounded road guide."""
from NativeRegression import ROOT, function, compile_and_run

source = (ROOT / 'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
geometry = function((ROOT / 'Sources/TenderRoadGeometry.h').read_text(), 'class TenderRoadGeometry') + ';\n'
fixture = r'''
#include <cassert>
#include <cstdio>
#include <set>
#include "TenderLandHops.h"
#include "TenderPathCache.h"
#include "PathRoadCorridor.h"
#include "RoadConnectivity.h"
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define AI_PERF_SCOPE(x)
#define AI_PERF_COUNT(x,y)
#define FASSERT_NOT_NEGATIVE(x) assert((x)>=0)
#define IS_NAVAL_AITYPE(x) false
#define IS_AIR_AITYPE(x) false
enum {NO_ROUTE=-1, NO_TEAM=-1, NO_UNIT=-1, NO_UNITAI=-1, DOMAIN_LAND=0, DOMAIN_AIR=2,
 UNITAI_CITY_DEFENSE, UNITAI_ATTACK, UNITAI_CITY_COUNTER, UNITAI_COUNTER, UNITAI_ATTACK_CITY,
 UNITAI_WORKER, UNITAI_HEALER, DEFENSIVE_UNITCAPABILITIES=1, OFFENSIVE_UNITCAPABILITIES=2,
 WORKER_UNITCAPABILITIES=4, HEALER_UNITCAPABILITIES=8, ORDER_TRAIN=1, MOVE_NO_ENEMY_TERRITORY=16,
 AUX_CONTRACT_FLAG_IS_UNIT_CONTRACT=32};
typedef int TeamTypes;typedef int RouteTypes;typedef int DomainTypes;typedef int UnitTypes;typedef int UnitAITypes;
int gUnitLogLevel=0,gCityLogLevel=0;
void logContractBroker(int,const char*,...){}
namespace DefenseDemandPerf {enum{CANCELLED};void count(int){}}
struct CvString {CvString(const char*){}bool empty()const{return true;}void Format(const char*,...){}const char* c_str()const{return "";}const wchar_t* GetCString()const{return L"";}};
struct CvChecksum{int sum;CvChecksum():sum(0){}void add(int n){sum=sum*67+n;}int get()const{return sum;}};
struct Criteria{bool m_bCanCapture=false;int getHash()const{return 0x40000000;}CvString getDescription()const{return CvString("");}};
struct CvCity;
struct CvPlot {
 int x,route,region,owner;bool water,tunnel,visible;CvCity* city;
 int getX()const{return x;}int getY()const{return 0;}int getTeam()const{return owner;}
 bool isWater()const{return water;}bool isSeaTunnel()const{return tunnel;}bool isRevealed(int,bool)const{return visible;}
 int getRouteType()const{return route;}
 bool isRiverCrossing(int)const{return false;}CvCity* getPlotCity()const{return city;}
};
int directionXY(const CvPlot*,const CvPlot*){return 0;}
int stepDistance(int x,int,int y,int){return x>y?x-y:y-x;}
struct CvMap {
 CvPlot plots[64];int accesses;
 CvPlot* plotByIndex(int i){assert(i>=0&&i<64);return &plots[i];}
 CvPlot* plot(int x,int y){return x>=0&&x<64&&y==0?plotByIndex(x):NULL;}
 CvPlot* pathAdjacentPlot(const CvPlot* p,int d){++accesses;return d<2?plot(p->x+(d==0?1:-1),0):NULL;}
 int plotNum(int x,int){return x;}
};
struct CvTeam {int getRouteChange(int)const{return 0;}bool isBridgeBuilding()const{return true;}
 bool isFriendlyTerritory(int team)const{return team==0;}bool isOpenBorders(int)const{return false;}
 int getExtraMoves(int)const{return 0;}} teamObject;
#define GET_TEAM(x) teamObject
namespace RoadConnectivity{unsigned __int64 landGeneration(){return 1;}}
namespace UnitTravelConnectivity{bool land(int,const CvPlot* a,const CvPlot* b){return a->region==b->region;}}
struct CvRouteInfo {int getMovementCost()const{return 10;}int getFlatMovementCost()const{return 10;}};
struct CvUnitInfo {int moves;int getDomainType()const{return DOMAIN_LAND;}int getMoves()const{return moves;}const char* getType()const{return "unit";}const wchar_t* getDescription()const{return L"unit";}};
struct Speed{int getHammerCostPercent()const{return 100;}int getSpeedPercent()const{return 100;}};
struct CvGame{int getGameSpeedType()const{return 0;}};
struct Globals{CvMap map;CvRouteInfo route;CvUnitInfo unit;CvGame game;Speed speed;
 CvMap& getMap(){return map;}int getMOVE_DENOMINATOR()const{return 60;}
 const CvRouteInfo& getRouteInfo(int)const{return route;}const CvUnitInfo& getUnitInfo(int)const{return unit;}
 CvGame& getGame(){return game;}const Speed& getGameSpeedInfo(int)const{return speed;}
 const CvUnitInfo& getUnitAIInfo(int)const{return unit;}} GC;
struct Order {int eOrderType;};
struct CvCity {
 CvPlot* tile;bool trainable;int queued,orders,evaluations,build;
 int getID()const{return tile->x;}CvPlot* plot()const{return tile;}int waterArea()const{return tile->region;}
 int numQueuedUnits(int,const CvPlot*,const Criteria*)const{return queued;}
 int AI_bestUnitAI(int,int& value,bool,bool,const Criteria*){++evaluations;value=100;return trainable?1:NO_UNIT;}
 int AI_bestUnit(int& value,int,int*,bool,int* role,bool,bool,const Criteria* c){*role=UNITAI_ATTACK;return AI_bestUnitAI(*role,value,false,false,c);}
 bool isProduction()const{return false;}Order getOrderData(int)const{Order order={ORDER_TRAIN};return order;}
 int getProductionTurnsLeft(int=0,int=0)const{return build;}int getTotalProductionQueueTurnsLeft()const{return 0;}
 int getPopulation()const{return 8;}bool AI_isDanger()const{return false;}int getProductionUnit()const{return NO_UNIT;}
 CvString getName()const{return CvString("city");}
 void pushOrder(int,int,int,bool,bool,bool,bool,CvPlot*,int,int){++orders;}
} cities[64];
struct Player{int getTeam()const{return 0;}CvCity* getCity(int id){return &cities[id];}} player;
#define GET_PLAYER(x) player
struct CvUnit{CvPlot* plot()const{return NULL;}int getID()const{return 1;}};
struct workRequest{bool bFulfilled,bDefenseDemand;int iAtX,iAtY,iUnitId,iPriority,iMaxPath,eAIType,eUnitFlags;Criteria criteria;};
struct cityTender{int iCityId,iMinPriority;};
struct CvContractBroker {
 void setWorkRequestFulfilled(int i,bool fulfilled){m_workRequests[i].bFulfilled=fulfilled;}
 std::vector<workRequest> m_workRequests;std::vector<cityTender> m_advertisingTenders;std::vector<int> m_advertisingUnits;
 const wchar_t* m_ownerName;int m_eOwner,m_iEmployedUnits;
 CvContractBroker():m_ownerName(L"test"),m_eOwner(0),m_iEmployedUnits(0){}
 CvUnit* findUnit(int)const{return NULL;}bool defenseNeedsDefender(const CvPlot*)const{return true;}
 void finalizeTenderContracts();
};
struct CvPathGenerator {
 int confirmations,origin,limit;bool success;std::vector<int> pathGuide;
 bool generatePathForHypotheticalUnit(const CvPlot* from,const CvPlot* to,int,int,int,int cap,const std::vector<int>* guide){
  ++confirmations;origin=from->x;limit=cap;pathGuide=*guide;
  assert(pathGuide.front()==from->x&&pathGuide.back()==to->x);return success;}
 const CvPathGenerator& getLastPath()const{return *this;}int length()const{return 4;}
} generator;
struct CvSelectionGroup {static CvPathGenerator* getPathGenerator(){return &generator;}};
'''
fixture += geometry
fixture += function(source, 'void CvContractBroker::finalizeTenderContracts()') + r'''
void reset(){
 generator.confirmations=0;generator.success=true;GC.map.accesses=0;GC.unit.moves=1;
 for(int i=0;i<64;++i){CvPlot p={i,i>=10&&i<=20?0:NO_ROUTE,0,0,false,false,true,NULL};GC.map.plots[i]=p;
  CvCity c={&GC.map.plots[i],true,0,0,0,4};cities[i]=c;}
}
void bid(CvContractBroker& broker,int city,int priority=0){cityTender c={city,priority};broker.m_advertisingTenders.push_back(c);}
void request(CvContractBroker& broker,int destination=20,int cap=8){workRequest r={false,false,destination,0,-1,100,cap,UNITAI_ATTACK,0,Criteria()};broker.m_workRequests.push_back(r);}
int main(){
 reset();CvContractBroker a;request(a);bid(a,25);bid(a,7,200);bid(a,7);bid(a,7);bid(a,19);cities[19].trainable=false;
 bid(a,21);cities[21].tile->region=1;
 a.finalizeTenderContracts();
 assert(generator.confirmations==1&&generator.origin==7&&generator.limit==8);
 assert(cities[7].orders==1&&cities[25].orders==0&&cities[7].evaluations==1&&cities[21].evaluations==0);
 assert(a.m_workRequests[0].bFulfilled);
 reset();CvContractBroker b;request(b,20,10);bid(b,25);bid(b,7);generator.success=false;
 b.finalizeTenderContracts();assert(generator.confirmations==1&&generator.origin==7&&generator.limit==10);
 assert(!b.m_workRequests[0].bFulfilled&&cities[7].orders==0&&cities[25].orders==0);
 reset();CvContractBroker c;request(c);bid(c,7);bid(c,25);cities[25].queued=1;
 c.finalizeTenderContracts();assert(generator.confirmations==0&&cities[7].orders==0&&c.m_workRequests[0].bFulfilled);
 reset();CvContractBroker d;request(d);bid(d,20);bid(d,7);
 d.finalizeTenderContracts();assert(generator.confirmations==0&&cities[20].orders==1);
 reset();CvContractBroker e;request(e);request(e);bid(e,7);generator.success=false;
 e.finalizeTenderContracts();assert(generator.confirmations==1&&!e.m_workRequests[0].bFulfilled&&!e.m_workRequests[1].bFulfilled);
 reset();CvContractBroker f;request(f);bid(f,55);
 f.finalizeTenderContracts();assert(generator.confirmations==0&&!f.m_workRequests[0].bFulfilled);
 reset();CvContractBroker g;request(g);bid(g,31);GC.unit.moves=2;
 g.finalizeTenderContracts();assert(generator.confirmations==1&&generator.origin==31&&g.m_workRequests[0].bFulfilled);
 reset();CvContractBroker h;request(h);
 for(int city=4;city<=19;++city){GC.map.plots[city].route=0;bid(h,city);}
 h.finalizeTenderContracts();assert(generator.confirmations==1&&generator.origin==19&&cities[19].orders==1);
 puts("PASS actual broker: closest by road with 3-tile access, disconnected and ineligible cities, duplicate slots, one confirmation for 16 bids, open on failure, local and queued offers, cached repeat and bounded off-road access.");
}
'''
compile_and_run(fixture, 'tender_land_selection')

compile_and_run(r'''
#include <cassert>
#include <cstdio>
#include "TenderLandHops.h"
#include "PathRoadCorridor.h"
struct Line {
 mutable int neighbors;
 Line():neighbors(0){}
 int size()const{return 650;}bool land(int p)const{return p>=0&&p<size();}
 int neighbor(int p,int d)const{++neighbors;int n=p+(d==0?-1:1);return d<2&&land(n)?n:-1;}
 int localCost()const{return 60;}int roadCost(int,int)const{return 10;}
 int distance(int a,int b)const{return a>b?a-b:b-a;}
};
int main(){
 Line world;TenderLandHops field;field.build(world,0);
 assert(world.neighbors==8*TenderLandHops::SEARCH_BUDGET&&field.cost(513)==INT_MAX);
 std::vector<int> guide;appendTenderLine(world,17,15,guide);field.appendGuide(15,guide);
 assert(guide.front()==17&&guide.back()==0);
 PathRoadCorridor corridor;corridor.setGuide(world,guide);
 assert(corridor.allows(0)&&corridor.allows(19)&&!corridor.allows(20));
 guide.clear();guide.push_back(400);corridor.setGuide(world,guide);
 assert(!corridor.allows(0)&&corridor.allows(400));
 puts("PASS bounded 512-hop-field expansions, contiguous guide, two-tile corridor and guide invalidation.");
}
''', 'tender_land_hops')
