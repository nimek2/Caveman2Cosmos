"""Run the production city-route chooser; disconnected jobs never query paths."""
from NativeRegression import ROOT, function, compile_and_run
source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
body=function(source,'bool CvUnitAI::AI_routeCity()')
fixture=r'''
#include <cassert>
#include <cstdio>
#include <vector>
unsigned long GetCurrentThreadId(){return 1;}
#include "WorkerRouteQueryMemo.h"
#include "CivilianRefinement.h"
#include "ConnectionRequests.h"
struct CvPlot;struct MemoMap {CvPlot*plotByIndex(int);int getType()const{return 0;}int numPlots()const{return 64;}int plotNum(int x,int)const{return x;}};
struct MemoGlobals {MemoMap map;MemoMap&getMap(){return map;}}GC;
#include <boost155/foreach.hpp>
#define foreach_ BOOST_155_FOREACH
#define ROAD_MOVEMENT_CALLER(x)
#define PATH_OPP_ELEMENT(x)
#define AI_PERF_SCOPE(x)
#define PROFILE_FUNC()
#define FAssert(x) assert(x)
enum {MOVE_SAFE_TERRITORY=1,MOVE_AVOID_ENEMY_UNITS=2,MOVE_OUR_TERRITORY=4,
 MOVE_RECONSIDER_ON_LEAVING_OWNED=8,MOVE_NO_ENEMY_TERRITORY=16,MOVE_WITH_CAUTION=32,
 NO_ROUTE=-1,MISSION_ROUTE_TO=40,MISSIONAI_BUILD=41};
struct CvPlot {int id;bool connected,enemy,valid,path;
 int getX()const{return id;}int getY()const{return 0;}
 bool isVisibleEnemyUnit(const void*)const{return enemy;}};
struct CvCity {CvPlot p;CvCity*destination;CvCity():destination(NULL){}
 CvPlot*plot()const{return const_cast<CvPlot*>(&p);}CvCity*AI_getRouteToCity()const{return destination;}
 int getX()const{return p.id;}int getY()const{return 0;}};
struct Group {int orders,flags,queue;Group():orders(0),flags(0),queue(0){}
 bool pushMissionInternal(int m,int,int,int f,bool,bool,int ai,CvPlot*){
  assert(m==MISSION_ROUTE_TO&&ai==MISSIONAI_BUILD);assert(f&MOVE_NO_ENEMY_TERRITORY);
  ++orders;flags=f;++queue;return true;}
 void pushMission(int m,int,int,int f,bool,bool,int ai,CvPlot* p){pushMissionInternal(m,0,0,f,false,false,ai,p);}
 void clearMissionQueue(){queue=0;}
 int getBestBuildRoute(const CvPlot*)const{return NO_ROUTE;}bool startMission(){assert(queue==2);return true;}
 int getLengthMissionQueue()const{return queue;}};
typedef Group CvSelectionGroup;
struct CvPlayerAI {std::vector<CvCity*>towns;const std::vector<CvCity*>&cities()const{return towns;}
 int AI_plotTargetMissionAIs(CvPlot*,int,Group*)const{return 0;}}thePlayer;
#define GET_PLAYER(x) thePlayer
struct CvUnitAI {Group group;int queries;bool allTerrain;CvUnitAI():queries(0),allTerrain(false){}
 int getID()const{return 0;}
 int getOwner()const{return 0;}Group*getGroup(){return &group;}bool canBuildRoute(){return true;}
 bool AI_plotValid(CvPlot*p){return p->valid;}
 bool generatePath(const CvPlot*p,int flags,bool){assert(flags&MOVE_NO_ENEMY_TERRITORY);++queries;return p->path;}
 bool atPlot(const CvPlot*)const{return false;}bool AI_routeCity();};
namespace UnitTravelConnectivity {bool landUnitCanReach(const CvUnitAI*u,const CvPlot*p){return u->allTerrain||p->connected;}}

CvPlot*MemoMap::plotByIndex(int id){return id==1?&thePlayer.towns[0]->p:&thePlayer.towns[0]->destination->p;}
namespace ConnectionRequests {
 std::vector<Request>candidates(const CvUnitAI&){std::vector<Request>r;if(!thePlayer.towns.empty()&&thePlayer.towns[0]->destination)r.push_back(Request(1,2));return r;}
 bool active(int,const CvPlot*,const CvPlot*){return true;}bool needed(int,const CvPlot*,const CvPlot*){return true;}
 bool canWork(CvUnitAI&,const CvPlot*,const CvPlot*,int){return true;}void trace(const char*,int,int,const Request&){}
 void claim(CvUnitAI& worker,const CvPlot*,const CvPlot*){assert(worker.getGroup()->queue==0);}
}
'''+body+r'''
int main(){int cases=0;
 for(int mask=0;mask<128;++mask){CvCity a,b;
  a.p.id=1;b.p.id=2;a.destination=&b;
  a.p.connected=(mask&1)!=0;b.p.connected=(mask&2)!=0;
  a.p.enemy=(mask&4)!=0;b.p.enemy=(mask&8)!=0;
  a.p.valid=(mask&16)!=0;b.p.valid=true;
  a.p.path=(mask&32)!=0;b.p.path=true;
  thePlayer.towns.clear();thePlayer.towns.push_back(&a);CvUnitAI unit;unit.allTerrain=(mask&64)!=0;
  const bool connected=(a.p.connected||unit.allTerrain)&&(b.p.connected||unit.allTerrain);
  const bool queried=connected&&!a.p.enemy&&!b.p.enemy&&a.p.valid;
  const bool selected=queried&&a.p.path;
  assert(unit.AI_routeCity()==selected);
  assert(unit.queries==(queried?1:0));
  assert(unit.group.orders==(selected?2:0));++cases;
 }
 printf("PASS %d actual worker route city cases: connected land, separated land, special units, enemies, NO_ENEMY path and execution flags\n",cases);
}
'''
compile_and_run(fixture,'worker_route_travel_policy')
# The territory selector and retained-job executor must use the same policy.
territory=function(source,'bool CvUnitAI::AI_routeTerritory(')
assert territory.index('UnitTravelConnectivity::landUnitCanReach(this, plotX)') < territory.index('getBestRoute(plotX')
for line in territory.splitlines():
 if 'generatePath(' in line or 'pushMissionInternal(MISSION_ROUTE_TO' in line:
  assert 'MOVE_NO_ENEMY_TERRITORY' in line,line
