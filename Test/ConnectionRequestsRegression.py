"""Execute actual demand producers, registry, validation and worker consumer."""
from NativeRegression import ROOT,function,compile_and_run
import re
cpp=(ROOT/'Sources/ConnectionRequests.cpp').read_text()
road_step=function((ROOT/'Sources/ResourceConnections.inl').read_text(),'struct RoadStep')
cpp=cpp.replace('#include "CityRoadGaps.inl"',road_step+';\n'+(ROOT/'Sources/CityRoadGaps.inl').read_text())
actual=re.sub(r'^#include[^\n]*\n','',cpp,flags=re.M)
worker=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),'bool CvUnitAI::AI_routeCity(')
prefix=r'''
#include <vector>
#include <queue>
#include <map>
#include <set>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#include <cstdlib>
unsigned long GetCurrentThreadId(){return 1;}
#include "WorkerRouteQueryMemo.h"
#include "ConnectionRequests.h"
#include "RoadConnectivity.h"
#include "CivilianRefinement.h"
#include "StagingPathSearch.h"
#define foreach_(item,seq) for(size_t ix=0;ix<(seq).size();++ix) for(bool once=true;once;once=false) for(item=(seq)[ix];once;once=false)
#define AI_PERF_SCOPE(x)
#define AI_PERF_COUNT(x,y)
#define ROAD_MOVEMENT_CALLER(x)
#define PATH_OPP_ELEMENT(x)
#define PROFILE_FUNC()
#define FAssert(x) ((void)0)
#define MAX_INT INT_MAX
#define CITY_PLOTS_RADIUS 3
#define NO_PLAYER -1
typedef int TeamTypes;typedef int PlayerTypes;typedef int RouteTypes;
enum{NO_ROUTE=-1,MAX_PLAYERS=1,MOVE_SAFE_TERRITORY=1,MOVE_AVOID_ENEMY_UNITS=2,MOVE_OUR_TERRITORY=4,MOVE_RECONSIDER_ON_LEAVING_OWNED=8,MOVE_NO_ENEMY_TERRITORY=16,MOVE_WITH_CAUTION=32,MISSIONAI_BUILD=19,MISSION_ROUTE_TO=1,MISSION_MOVE_TO=2};
struct CvCity;struct CvUnitAI;struct CvPlotGroup;
struct CvPlot {
 int id,owner,best,road,land,kind;bool water,acts,enemy,reserved;
 CvCity* city;CvCity* assigned;std::vector<const CvPlot*>links;
 int getX()const{return id%8;}int getY()const{return id/8;}
 int getOwner()const{return owner;}int getTeam()const{return owner;}
 int getArea()const{return land;}bool isWater()const{return water;}
 bool isOwned()const{return owner>=0;}
 int getRouteType()const{return road;}
 bool isSeaTunnel()const{return false;}
 bool isRoute()const{return road!=NO_ROUTE;}bool isImpassable(int)const{return false;}int getBlockadedCount(int)const{return 0;}
 const std::vector<const CvPlot*>&adjacent()const{return links;}
 const std::vector<const CvPlot*>&rect(int,int)const{return links;}
 CvCity*getPlotCity()const{return city;}bool isActsAsCity()const{return acts;}
 bool isExternalFort()const{return kind==1;}CvCity*getExternalFortCity()const{return assigned;}
 bool isResourceOutpost()const{return kind==2;}CvCity*getResourceOutpostCity()const{return assigned;}
 bool isCraftingCamp()const{return kind==4;}
 bool isSpecialWorksite()const{return kind==5;}
 CvCity*getWorkingCity()const{return assigned;}
 const CvPlotGroup*getPlotGroup(int)const;
 bool isVisibleEnemyUnit(const void*)const{return enemy;}
};
struct CvCity {CvPlot*tile;int owner,map;
 int getID()const{return tile->id;}
 const CvPlot*plot()const{return tile;}int getOwner()const{return owner;}int getTeam()const{return owner;}
 int getArea()const{return tile->land;}int getTransportMapID()const{return map;}
 int getX()const{return tile->getX();}int getY()const{return tile->getY();}
};
struct Map {int type;CvPlot plots[64];int getType()const{return type;}int numPlots()const{return 64;}
 int plotNum(int x,int y)const{return y*8+x;}CvPlot*plotByIndex(int i){assert(i>=0&&i<64);return &plots[i];}};
typedef Map CvMap;
struct Game {int turn;int getGameTurn()const{return turn;}};
struct FAStar{};FAStar finder;
struct Info{};
struct Globals {Info info;const Info&getRouteInfo(int)const{return info;}FAStar&getRouteFinder(){return finder;}Map map;Game game;Map&getMap(){return map;}Game&getGame(){return game;}}GC;
int cityScans=0,routeQueries=0,nativePaths=0;
int fortIndexScans=0;
struct CvPlayerAI {std::vector<const CvCity*>towns;std::vector<int>posts;
 void*getSelectionGroup(int)const{return (void*)1;}
 int getRouteConnectivityPreference()const{return 1;}bool isAlive()const{return true;}int getTeam()const{return 0;}int getBestRoute(const CvPlot*p,bool=false)const{++routeQueries;return p?(p->road==1?1:p->best):1;}
 const std::vector<const CvCity*>&cities()const{++cityScans;return towns;}
 const std::vector<int>&getDefensivePostPlotIndices()const{++fortIndexScans;return posts;}
 int AI_plotTargetMissionAIs(const CvPlot*p,int,const void*)const{return p->reserved?1:0;}
}player;
typedef CvPlayerAI CvPlayer;
#define GET_PLAYER(x) ::player
// The actual shared cache is exercised separately by LandConnectionTierRegression.
struct CvPlotGroup {
 const CvPlot*getLandConnectionCity(const CvPlot&a,int tier)const{
  if(a.water)return NULL;bool seen[64]={false};std::vector<const CvPlot*>q(1,&a);seen[a.id]=true;
  for(size_t i=0;i<q.size();++i){if(q[i]!=&a&&q[i]->city)return q[i];
   for(size_t j=0;j<q[i]->links.size();++j){const CvPlot*p=q[i]->links[j];
    if(!seen[p->id]&&!p->water&&p->owner==0&&(p->city||p->acts||(p->road>=0&&std::max(1,p->road)>=tier))){seen[p->id]=true;q.push_back(p);}
   }
  }return NULL;
 }
 bool hasLandConnectionAtTier(const CvPlot&a,const CvPlot&b,int tier)const{
  return !a.water&&!b.water&&a.land==b.land&&getLandConnectionTier(a,b,tier)>=tier;
 }
 static int getRouteTransportTier(int route,int){return route;}
 int getLandConnectionTier(const CvPlot&a,const CvPlot&b,int tier)const{
  bool seen[64]={false};std::vector<const CvPlot*>queue(1,&a);seen[a.id]=true;
  for(size_t i=0;i<queue.size();++i){if(queue[i]==&b)return tier;
   for(size_t j=0;j<queue[i]->links.size();++j){const CvPlot*p=queue[i]->links[j];
    if(!seen[p->id]&&!p->water&&p->owner==0&&(p->city||p->acts||(p->road>=0&&std::max(1,p->road)>=tier))){seen[p->id]=true;queue.push_back(p);}
   }
  }return 0;
 }
}transport;
const CvPlotGroup*CvPlot::getPlotGroup(int)const{return &transport;}
namespace TradeNetworkViews {
 bool landConnectionAtTier(PlayerTypes,const CvPlot&a,const CvPlot&b,int tier){return transport.hasLandConnectionAtTier(a,b,tier);}
 unsigned __int64 landConnectionRevision(PlayerTypes,int=1){return RoadConnectivity::generation();}
}
struct Face {void ForceReset(FAStar*){}bool GeneratePath(FAStar*,int x,int y,int a,int b,bool,int,bool){
  const CvPlot*from=GC.map.plotByIndex(GC.map.plotNum(x,y));const CvPlot*to=GC.map.plotByIndex(GC.map.plotNum(a,b));
  bool seen[64]={false};std::vector<const CvPlot*>q(1,from);seen[from->id]=true;
  for(size_t i=0;i<q.size();++i){if(q[i]==to)return true;for(size_t j=0;j<q[i]->links.size();++j){const CvPlot*p=q[i]->links[j];if(!seen[p->id]&&(p->owner<0||p->owner==0)&&p->road==player.getBestRoute(p)){seen[p->id]=true;q.push_back(p);}}}return false;
 }};
struct DLL {Face face;Face*getFAStarIFace(){return &face;}}dll,*gDLL=&dll;
// Fallback is compiled but memoized native graph is enabled for these cases.
struct DummyFinder:Map{};
int stepDistance(int a,int b,int x,int y){return std::max(abs(a-x),abs(b-y));}
int plotDistance(int a,int b,int x,int y){return stepDistance(a,b,x,y);}
struct Order {int x,y,target;};
struct CvPath {
 std::vector<const CvPlot*>nodes;
 struct const_iterator {const CvPath*p;size_t n;const_iterator(const CvPath*q,size_t i):p(q),n(i){}
  const CvPlot*plot()const{return p->nodes[n];}void operator++(){++n;}
  bool operator!=(const const_iterator&o)const{return n!=o.n;}};
 const_iterator begin()const{return const_iterator(this,0);}const_iterator end()const{return const_iterator(this,nodes.size());}
};
struct Group {std::vector<Order>orders;bool fail,canUpgrade;int queuedAtActivation;CvPath route;
 int id; int getID()const{return id;}
 int getNumUnits()const{return 1;}
 int movesLeft()const{return 1;}
 int baseMoves()const{return 1;}
 bool generatePath(const CvPlot*a,const CvPlot*b,int flags,bool reuse,int* =NULL,int maxTurns=MAX_INT,int =-1,PathWorkBudget* budget=NULL){++nativePaths;assert(reuse&&(flags&MOVE_NO_ENEMY_TERRITORY));
  if(budget){if(budget->stop(1,1))return false;budget->consume(1,1);}
  if(stepDistance(a->getX(),a->getY(),b->getX(),b->getY())>maxTurns)return false;
  route.nodes.clear();int x=a->getX(),y=a->getY();route.nodes.push_back(a);
  while(x!=b->getX()||y!=b->getY()){x+=(b->getX()>x)-(b->getX()<x);y+=(b->getY()>y)-(b->getY()<y);route.nodes.push_back(GC.map.plotByIndex(y*8+x));}return true;}
 const CvPath&getPath()const{return route;}
 int getBestBuildRoute(const CvPlot*p)const{return canUpgrade&&p->road<1?1:NO_ROUTE;}
 void clearMissionQueue(){orders.clear();}
 bool startMission(){queuedAtActivation=(int)orders.size();return !fail;}
 int getLengthMissionQueue()const{return (int)orders.size();}
 bool pushMissionInternal(int,int x,int y,int,bool,bool,int,const CvPlot*p){assert(WorkerRouteQueryMemo::current()==NULL);Order o={x,y,p->id};orders.push_back(o);ConnectionRequests::invalidate();return !fail;}
 void pushMission(int,int x,int y,int,bool,bool,int,const CvPlot*p){assert(WorkerRouteQueryMemo::current()==NULL);Order o={x,y,p->id};orders.push_back(o);}
};
typedef Group CvSelectionGroup;
struct CvUnitAI {int position;bool builds;Group group;
 int getOwner()const{return 0;}int getID()const{return 71;}int getX()const{return position%8;}int getY()const{return position/8;}
 int getTeam()const{return 0;}const CvPlot*plot()const{return GC.map.plotByIndex(position);}
 bool canMoveAllTerrain()const{return false;}
 bool canBuildRoute()const{return builds;}bool AI_plotValid(const CvPlot*p)const{return !p->water;}
 bool atPlot(const CvPlot*p)const{return p->id==position;}
 Group*getGroup(){return &group;}
 const Group*getGroup()const{return &group;}
 bool generatePath(const CvPlot*p,int flags,bool reuse){++nativePaths;assert(reuse&&(flags&MOVE_NO_ENEMY_TERRITORY));return p->land==GC.map.plots[position].land;}
 const CvUnitAI&getUnitInfo()const{return *this;}bool isNoRevealMap()const{return false;}bool willRevealByMove(const CvPlot*)const{return false;}
 bool AI_routeCity();
};
namespace UnitTravelConnectivity {int landChecks=0;bool land(int,const CvPlot*a,const CvPlot*b,bool){++landChecks;return a->land==b->land;}bool landUnitCanReach(const CvUnitAI*u,const CvPlot*p){return p->land==GC.map.plots[u->position].land;}}
bool rankRoads=false;int favoredRoad=-1,tooFar=-1,roadGuides=0;
struct CvWorkerService{static bool UsesCityJobs(const CvUnitAI&){return rankRoads;}};
namespace ContractTravel{bool mayArrive(const CvUnitAI*,const CvPlot*p,int){return p->id!=tooFar;}}
struct TenderRoadGeometry;
struct TenderLandHops{void build(const TenderRoadGeometry&,int,int){++roadGuides;}};
struct TenderRoadGeometry{
 TenderRoadGeometry(int,int){}
 int id(const CvPlot*p)const{return p->id;}
 const TenderLandHops& workerHops(int origin)const{
   static TenderLandHops hops;hops.build(*this,origin,96);return hops;
 }
 int estimate(const CvPlot*p,int from,const TenderLandHops*,int,int&)const{
   return p->id==favoredRoad?0:1+stepDistance(p->getX(),p->getY(),from%8,from/8);
 }
};
'''
# Native global API used only by the disabled fallback.
body=r'''
void setup(CvCity(&cities)[2],CvUnitAI&worker,int fortId=63){
 RoadConnectivity::reset();ConnectionRequests::reset();GC.game.turn=50;GC.map.type=0;player.towns.clear();player.posts.clear();cityScans=routeQueries=nativePaths=0;
 for(int i=0;i<64;++i){CvPlot&p=GC.map.plots[i];p.id=i;p.owner=0;p.best=1;p.road=-1;p.land=1;p.kind=0;p.water=p.acts=p.enemy=p.reserved=false;p.city=p.assigned=NULL;p.links.clear();}
 for(int i=0;i<64;++i)for(int y=-1;y<=1;++y)for(int x=-1;x<=1;++x){int nx=i%8+x,ny=i/8+y;if((x||y)&&nx>=0&&nx<8&&ny>=0&&ny<8)GC.map.plots[i].links.push_back(&GC.map.plots[ny*8+nx]);}
 for(int c=0;c<2;++c){cities[c].tile=&GC.map.plots[c?7:0];cities[c].owner=cities[c].map=0;cities[c].tile->city=&cities[c];player.towns.push_back(&cities[c]);}
 CvPlot&fort=GC.map.plots[fortId];fort.kind=1;fort.acts=true;fort.assigned=&cities[0];player.posts.push_back(fortId);
 worker.position=fortId;worker.group.id=71;worker.builds=true;worker.group.fail=false;worker.group.canUpgrade=true;worker.group.orders.clear();
}
#define start(cities,worker) do{setup(cities,worker,27);ConnectionRequests::publishForts(0);}while(0)
int main(){CvCity cities[2];CvUnitAI worker;setup(cities,worker,27);
 assert(ConnectionRequests::candidates(worker).size()==1); // Workers cannot publish a fort order.
 ConnectionRequests::publishForts(0);
 rankRoads=true;favoredRoad=7;roadGuides=0;
 std::vector<ConnectionRequests::Request> ranked=ConnectionRequests::candidates(worker);
 assert(!ranked.empty()&&ranked[0].source==7&&ranked[0].target==0&&roadGuides==1);
 tooFar=7;
 ranked=ConnectionRequests::candidates(worker);
 for(size_t i=0;i<ranked.size();++i)assert(ranked[i].source!=7);
 tooFar=-1;GC.map.plots[7].reserved=true;
 ranked=ConnectionRequests::candidates(worker);
 for(size_t i=0;i<ranked.size();++i)assert(ranked[i].source!=7&&ranked[i].target!=7);
 rankRoads=false;favoredRoad=-1;start(cities,worker);
 std::vector<ConnectionRequests::Request>jobs=ConnectionRequests::candidates(worker);
 assert(jobs.size()==2&&jobs[0].source==27&&jobs[0].target==0);int scans=cityScans,queries=routeQueries,fortScans=fortIndexScans;
 for(int i=0;i<10000;++i){jobs=ConnectionRequests::candidates(worker);assert(jobs.size()==2);}
 assert(cityScans==scans&&routeQueries==queries&&nativePaths==0&&fortIndexScans==fortScans);
 assert(worker.AI_routeCity());assert(cityScans==scans&&nativePaths==1&&worker.group.orders.size()==1);
 assert(worker.group.orders[0].x==0&&worker.group.orders[0].y==0&&worker.group.orders[0].target==0);
 assert(worker.group.queuedAtActivation==1); // No self-directed empty first leg.
 start(cities,worker);worker.position=26;GC.map.plots[27].reserved=true;
 assert(worker.AI_routeCity());assert(worker.group.queuedAtActivation==2);
 assert(worker.group.orders[1].target==7); // Both legs existed before activation.
 // A demand is not an excuse to walk a corridor on which this worker has
 // no legal road action. Keep that request available for a capable builder.
 start(cities,worker);worker.group.canUpgrade=false;assert(!worker.AI_routeCity()&&worker.group.orders.empty());
 worker.group.canUpgrade=true;assert(worker.AI_routeCity()&&worker.group.orders.size()==1);
 // A failed check is local to this worker and turn. Another worker can claim
 // the request, and cancelling its final mission releases that reservation.
 start(cities,worker);rankRoads=true;worker.group.canUpgrade=false;
 const CvPlot* from=&GC.map.plots[27];const CvPlot* to=&GC.map.plots[0];
 ConnectionRequests::candidates(worker);
 PathWorkBudget first(10,10);
 assert(!ConnectionRequests::probeWorker(worker,from,to,MOVE_NO_ENEMY_TERRITORY,first));
 int failedCalls=nativePaths;
 assert(!ConnectionRequests::probeWorker(worker,from,to,MOVE_NO_ENEMY_TERRITORY,first)&&nativePaths==failedCalls);
 CvUnitAI other=worker;other.group.id=72;other.group.canUpgrade=true;
 assert(ConnectionRequests::probeWorker(other,from,to,MOVE_NO_ENEMY_TERRITORY,first));
 ConnectionRequests::claim(other,from,to);
 ++GC.game.turn;worker.group.canUpgrade=true;failedCalls=nativePaths;
 assert(!ConnectionRequests::probeWorker(worker,from,to,MOVE_NO_ENEMY_TERRITORY,first)&&nativePaths==failedCalls);
 ConnectionRequests::routeMissionEnded(0,0,72,to->getX(),to->getY());
 assert(ConnectionRequests::probeWorker(worker,from,to,MOVE_NO_ENEMY_TERRITORY,first));
 PathWorkBudget exhausted(1,1);
 worker.position=0;
 assert(!ConnectionRequests::probeWorker(worker,from,to,MOVE_NO_ENEMY_TERRITORY,exhausted)&&!exhausted.available());
 rankRoads=false;
 // Source and target reservations prevent the same job being claimed from
 // opposite ends; another unreserved city-city job remains available.
 start(cities,worker);GC.map.plots[27].reserved=true;assert(worker.AI_routeCity());assert(worker.group.orders[0].x==0&&worker.group.orders[0].y==0);
 // Built automatic roads remove a fulfilled request; pillage posts it again.
 setup(cities,worker,27);for(int i=0;i<8;++i)GC.map.plots[i].road=1;
 ConnectionRequests::publishForts(0);
 jobs=ConnectionRequests::candidates(worker);assert(jobs.size()==1);
 GC.map.plots[4].road=-1;RoadConnectivity::invalidate();ConnectionRequests::invalidate();assert(ConnectionRequests::candidates(worker).size()==2);
 // Parent loss/reassignment, capture, water and another landmass never
 // create a nearest-city substitute or an overseas road assignment.
 start(cities,worker);CvPlot& site=GC.map.plots[27];site.assigned=NULL;
 ConnectionRequests::fortSiteChanged(0,&site);ConnectionRequests::publishForts(0);
 assert(ConnectionRequests::candidates(worker).size()==1);
 site.assigned=&cities[1];assert(!ConnectionRequests::active(0,&GC.map.plots[7],&site)); // Too far.
 site.assigned=&cities[0];assert(ConnectionRequests::active(0,&GC.map.plots[0],&site));
 {ConnectionRequests::FortSiteChange change(&site);site.owner=1;}
 assert(!ConnectionRequests::active(0,&GC.map.plots[0],&site));
 assert(ConnectionRequests::candidates(worker).size()==1);
 {ConnectionRequests::FortSiteChange change(&site);site.owner=0;site.land=2;}
 ConnectionRequests::publishForts(0);assert(ConnectionRequests::candidates(worker).size()==1);
 site.land=1;site.water=true;ConnectionRequests::fortSiteChanged(0,&site);
 ConnectionRequests::publishForts(0);assert(ConnectionRequests::candidates(worker).size()==1);
 start(cities,worker);
 {ConnectionRequests::FortSiteChange change(&site);site.acts=false;}
 assert(ConnectionRequests::candidates(worker).size()==1);
 ConnectionRequests::publishForts(0);
 {ConnectionRequests::FortSiteChange change(&site);site.acts=true;}
 assert(ConnectionRequests::candidates(worker).size()==1);
 ConnectionRequests::publishForts(0);assert(ConnectionRequests::candidates(worker).size()==2);
 // The fort can close and reopen the same request on a road change.
 GC.map.plots[9].road=GC.map.plots[18].road=site.road=1;
 RoadConnectivity::invalidate();ConnectionRequests::fortRoadChanged(&site);
 ConnectionRequests::publishForts(0);assert(ConnectionRequests::candidates(worker).size()==1);
 GC.map.plots[18].road=-1;
 RoadConnectivity::invalidate();ConnectionRequests::fortRoadChanged(&GC.map.plots[18]);
 assert(ConnectionRequests::candidates(worker).size()==1);
 ConnectionRequests::publishForts(0);assert(ConnectionRequests::candidates(worker).size()==2);
 // A new turn/map/reset is a fresh board; a non-road worker issues nothing.
 setup(cities,worker);ConnectionRequests::candidates(worker);scans=cityScans;++GC.game.turn;ConnectionRequests::candidates(worker);assert(cityScans>scans);
 scans=cityScans;GC.map.type=1;ConnectionRequests::candidates(worker);assert(cityScans>scans);
 worker.builds=false;assert(!worker.AI_routeCity()&&worker.group.orders.empty());
 printf("PASS actual city/site demand producers and worker consumption: 10000 warm queries without replanning or paths, nearest endpoint, two-leg route mission, reservations, automatic completion/pillage, parent/map/landmass/capture guards and order invalidation\n");
}
'''
road=re.sub(r'^#include[^\n]*\n','',(ROOT/'Sources/RoadConnectivity.cpp').read_text(),flags=re.M)
compile_and_run(prefix+'\n#include "RoadConnectivity.h"\n#include "ReadOnlyRouteConnectivity.h"\n'+road+'\n#include "NativeRoutePolicy.h"\n#include "ReadOnlyRouteConnectivity.h"\n'+actual+'\n'+worker+'\n'+body,'connection_requests')
