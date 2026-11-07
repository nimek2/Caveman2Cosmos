"""Exercise production road job publication and its bounded confirmer."""
from NativeRegression import ROOT, compile_and_run, function

fixture = r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <map>
#include <vector>
#include "StagingPathSearch.h"
#define AI_PERF_SCOPE(scope)
#define foreach_(decl,seq) for(size_t ix=0;ix<(seq).size();++ix) for(bool once=true;once;once=false) for(decl=(seq)[ix];once;once=false)
typedef int RouteTypes;
typedef int BuildTypes;
typedef int ImprovementTypes;
enum {NO_ROUTE=-1, NO_IMPROVEMENT=-1, NO_TECH=-1, NUM_YIELD_TYPES=3,
      MOVE_WITH_CAUTION=1, MOVE_NO_ENEMY_TERRITORY=2, MISSIONAI_BUILD=3, MISSION_ROUTE_TO=4};
struct CvPlot {
 int id,owner,route,cost;
 bool enemy,connected,reachable,reserved;
 int getX()const{return id;} int getY()const{return 0;} int getOwner()const{return owner;}
 int getImprovementType()const{return 0;} int getRouteType()const{return route;}
 int getRouteTypeForBuild(int)const{return route;} bool isBeingWorked()const{return true;}
 bool isVisibleEnemyUnit(const void*)const{return enemy;}
};
struct CvMap {
 CvPlot plots[32];
 CvPlot* plot(int x,int y){return x>=0&&x<32&&y==0?&plots[x]:NULL;}
 CvPlot* plotByIndex(int i){return &plots[i];}
 int numPlots()const{return 32;} int plotNum(int x,int)const{return x;} int getType()const{return 0;}
};
struct CvTeam{bool isHasTech(int)const{return true;}} team;
#define GET_TEAM(x) ::team
struct CvBuildInfo {
 bool isDisabled()const{return false;}int getTime()const{return 5;}int getRoute()const{return 1;}
 int getTechPrereq()const{return NO_TECH;}int getObsoleteTech()const{return NO_TECH;}
};
struct CvImprovementInfo{int getRouteYieldChanges(int route,int y)const{return y==0?route:0;}};
struct CvRouteInfo{int value;int getValue()const{return value;}bool isRailInfrastructure()const{return false;}};
struct Game{int turn;int getGameTurn()const{return turn;}} game;
struct Globals {
 CvMap map;CvBuildInfo build;CvRouteInfo routes[2];CvImprovementInfo improvement;
 CvMap&getMap(){return map;}Game&getGame(){return game;}
 const CvBuildInfo&getBuildInfo(int){return build;}
 const CvRouteInfo&getRouteInfo(int i){return routes[i];}
 const CvImprovementInfo&getImprovementInfo(int){return improvement;}
} GC;
namespace RailRoadRevolution {
 bool enabled(){return false;}bool usefulRailPlot(const CvPlot&,int){return false;}
 const std::vector<int>& routeBuilds(){static std::vector<int> builds(1,0);return builds;}
}
struct CvSelectionGroup {
 int searches,target;CvSelectionGroup():searches(0),target(-1){}
 int baseMoves()const{return 1;}
 bool generatePath(const CvPlot*,const CvPlot* p,int flags,bool,int*,int limit,int,PathWorkBudget* budget){
  assert(flags==(MOVE_WITH_CAUTION|MOVE_NO_ENEMY_TERRITORY)&&limit==4&&budget->available());
  ++searches;return p->reachable;
 }
 bool pushMissionInternal(int mission,int x,int,int,bool,bool,int ai,const CvPlot* p){
  assert(mission==MISSION_ROUTE_TO&&ai==MISSIONAI_BUILD&&p->id==x);target=x;return true;
 }
};
namespace CivilianDecision{enum{WORKER_ROUTE};}
struct CvUnitAI {
 int remembered;mutable CvSelectionGroup group;CvUnitAI():remembered(-1){}
 int getOwner()const{return 0;}int getTeam()const{return 0;}
 int getX()const{return 0;}int getY()const{return 0;}
 const CvPlot* plot()const{return GC.map.plotByIndex(0);}
 bool atPlot(const CvPlot*p)const{return p->id==0;}
 CvSelectionGroup*getGroup()const{return &group;}
 bool AI_plotValid(const CvPlot*)const{return true;}
 void AI_rememberCivilianDecision(int,const CvPlot*p,int){remembered=p->id;}
 bool AI_routeUpgradeJob(bool);
};
struct CvPlayerAI {
 std::vector<int> plots;mutable int scans;
 int getTeam()const{return 0;}int getID()const{return 0;}
 const std::vector<int>&getOwnedPlotIndices()const{++scans;return plots;}
 int AI_plotTargetMissionAIs(const CvPlot*p,int,const CvSelectionGroup*,int)const{return p->reserved;}
 int getBestRoute(const CvPlot*,bool,const CvUnitAI*)const{return 1;}
} player;
#define GET_PLAYER(x) ::player
namespace UnitTravelConnectivity {bool landUnitCanReach(const CvUnitAI*,const CvPlot*p){return p->connected;}}
namespace ContractTravel {bool mayArrive(const CvUnitAI*,const CvPlot*p,int){return p->id!=6;}}
struct TenderRoadGeometry;
struct TenderLandHops{void build(const TenderRoadGeometry&,int,int){}};
struct TenderRoadGeometry {
 TenderRoadGeometry(int,int){}int id(const CvPlot*p)const{return p->id;}
 const TenderLandHops& workerHops(int)const{static TenderLandHops hops;return hops;}
 int estimate(const CvPlot*p,int,const TenderLandHops*,int,int&)const{return p->cost;}
};
struct CvWorkerService {static void GetRoadUpgradeJobs(const CvUnitAI&,bool,std::vector<int>&);};
'''
fixture += (ROOT / 'Sources/CvRoadUpgradeJobs.inl').read_text() + '\n'
fixture += function((ROOT / 'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),
                    'bool CvUnitAI::AI_routeUpgradeJob(') + '\n'
fixture += r'''
int main(){
 game.turn=5;GC.routes[0].value=1;GC.routes[1].value=2;
 for(int i=0;i<32;++i){
  CvPlot plot={i,0,i==0?1:0,20+i,false,true,true,false};
  GC.map.plots[i]=plot;player.plots.push_back(i);
 }
 GC.map.plots[5].cost=1;
 CvUnitAI first,second;
 assert(first.AI_routeUpgradeJob(true)&&first.group.target==5&&first.remembered==5);
 GC.map.plots[5].reserved=true;
 GC.map.plots[1].enemy=true;GC.map.plots[2].connected=false;
 GC.map.plots[3].reachable=false;GC.map.plots[4].reachable=false;GC.map.plots[7].reachable=false;
 const bool selected=second.AI_routeUpgradeJob(false);
 if(selected||second.group.searches!=3||player.scans!=1)
  std::fprintf(stderr,"unexpected assignment: selected=%d target=%d searches=%d scans=%d\n",selected,second.group.target,second.group.searches,player.scans);
 assert(!selected&&second.group.searches==3&&player.scans==1);
 GC.map.plots[3].reachable=true;
 assert(second.AI_routeUpgradeJob(false)&&second.group.target==3&&player.scans==1);
 GC.map.plots[3].route=1;GC.map.plots[8].owner=1;
 assert(!first.AI_routeUpgradeJob(false));
 ++game.turn;GC.map.plots[0].route=0;GC.map.plots[0].cost=0;
 const int previous=first.group.searches;
 assert(first.AI_routeUpgradeJob(false)&&first.group.target==0&&first.group.searches==previous);
 assert(player.scans==2);
 puts("PASS road jobs: shared publication, tier ordering, land and distance filters, reservation, in-place work and three bounded path probes");
}
'''
compile_and_run(fixture, 'road_upgrade_jobs')
