"""Actual worker routing: useful local work, existing corridors, legacy modes."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
prefix=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#define MAX_INT INT_MAX
#define MIN_INT INT_MIN
typedef int PlayerTypes;typedef int RouteTypes;typedef int BuildTypes;typedef int BonusTypes;typedef int ImprovementTypes;typedef int TechTypes;
enum{NO_ROUTE=-1,NO_IMPROVEMENT=-1,NO_TECH=-1,NUM_YIELD_TYPES=3,MOVE_IGNORE_DANGER=1,MOVE_WITH_CAUTION=2,MISSION_ROUTE_TO=1,MISSION_SKIP=2,MISSIONAI_BUILD=3,MISSIONAI_WAIT_FOR_ESCORT=4};
#define PROFILE_FUNC()
#define FAssert(x)
#define AI_PERF_SCOPE(x)
#define AI_PERF_COUNT(x,y)
#define foreach_(decl,values) for(size_t i=0;i<(values).size();++i) for(bool once=true;once;) for(decl=(values)[i];once;once=false)
RESOURCE
BOUND
struct CvArea{}areas[2];
struct CvBuildInfo{int route,tech,obsolete,time;bool disabled;int getRoute()const{return route;}int getTechPrereq()const{return tech;}int getObsoleteTech()const{return obsolete;}int getTime()const{return time;}bool isDisabled()const{return disabled;}};
struct CvImprovementInfo{int yields[10][3];int getRouteYieldChanges(int r,int y)const{return yields[r][y];}};
struct Bonus{bool abstract;int required;bool isAbstractResource()const{return abstract;}int getTransportTier()const{return required;}};
struct CvPlot{int id,owner,areaId,route,improvement,best,turns,output;bool valid,worked,reachable,occupied,trade,cottage,outpost;std::vector<int> resources;std::vector<int> additions;
 int getOwner()const{return owner;}const CvArea* area()const{return &areas[areaId];}bool isBeingWorked()const{return worked;}
 const std::vector<int>& getMapResources(int,bool)const{return resources;}bool isImprovementBonusTrade(int)const{return trade;}
 int getNumAdditionalImprovements()const{return (int)additions.size();}int getAdditionalImprovementType(int i)const{return additions[i];}
 int getImprovementType()const{return improvement;}int getRouteType()const{return route;}int getResourceLocalOutput(int)const{return output;}
 int getX()const{return id%20;}int getY()const{return id/20;}bool isSuperCottage()const{return cottage;}bool isResourceOutpost()const{return outpost;}
 const std::vector<const CvPlot*>& rect(int,int)const;
};
struct CvMap{std::vector<CvPlot> plots;CvPlot* plotByIndex(int p){return &plots[p];}int plotNum(int x,int y)const{return y*20+x;}int numPlots()const{return(int)plots.size();}}map;
const std::vector<const CvPlot*>& CvPlot::rect(int xRange,int yRange)const{
 static std::vector<const CvPlot*> neighbours;neighbours.clear();
 for(int x=std::max(0,getX()-xRange);x<=std::min(19,getX()+xRange);++x)
  for(int y=std::max(0,getY()-yRange);y<=std::min(map.numPlots()/20-1,getY()+yRange);++y)
   neighbours.push_back(map.plotByIndex(map.plotNum(x,y)));
 return neighbours;
}
struct Globals{std::vector<CvBuildInfo> builds;std::vector<CvImprovementInfo> improvements;Bonus bonuses[3];
 const CvMap& getMap()const{return map;}int getNumBuildInfos()const{return(int)builds.size();}int getNumImprovementInfos()const{return(int)improvements.size();}
 const CvBuildInfo& getBuildInfo(int b)const{return builds[b];}const CvImprovementInfo& getImprovementInfo(int i)const{return improvements[i];}const Bonus& getBonusInfo(int b)const{return bonuses[b];}
}GC;
// The real map getter is mutable even when held by a const reference.
struct Team{bool techs[3];bool isHasTech(int t)const{return t<0||techs[t];}}team;
#define GET_TEAM(x) team
struct Player{std::vector<int> owned;long queries;const std::vector<int>& getOwnedPlotIndices()const{return owned;}
 template<class U>int getBestRoute(const CvPlot* p,bool,const U*){++queries;return p->best;}
 template<class G>int AI_plotTargetMissionAIs(const CvPlot* p,int,const G*,int)const{return p->occupied?1:0;}
}player;
#define GET_PLAYER(x) player
struct CvPlotGroup{static int getRouteTransportTier(int r,int){return r<0?0:r+1;}static int getTransportCapacity(int t){return t*2;}};
int stepDistance(int a,int b,int c,int d){return std::max(abs(a-c),abs(b-d));}
struct Group{int chosen;Group():chosen(-1){}bool pushMissionInternal(int,int x,int y,int,bool,bool,int,const CvPlot*){chosen=y*20+x;return true;}void pushMission(int,int,int,int,bool,bool,int){}};
struct BaseUnit{std::vector<int> builds;int position;mutable Group group;mutable long paths;
 int getOwner()const{return 0;}int getTeam()const{return 0;}bool canBuildRoute()const{return true;}bool hasBuild(int b)const{return builds[b]!=0;}
 const CvArea* area()const{return &areas[0];}bool AI_plotValid(const CvPlot* p)const{return p->valid;}
 Group* getGroup()const{return &group;}bool atPlot(const CvPlot* p)const{return p->id==position;}
 bool generatePath(const CvPlot* p,int,bool,int* turns,int bound)const{++paths;*turns=p->turns;return p->reachable&&p->turns<=bound;}
 bool generateSafePathforVulnerable(const CvPlot*)const{return true;}bool isHuman()const{return false;}bool IsAbroad()const{return false;}
 int getX()const{return position%20;}int getY()const{return position/20;}
 const CvPlot* plot()const{return map.plotByIndex(position);}
};
struct OldUnit:BaseUnit{bool AI_routeTerritory(bool);};struct CvUnitAI:BaseUnit{bool AI_routeTerritory(bool);};'''
prefix=prefix.replace('RESOURCE','').replace('BOUND','#include "WorkerRoutePathLimit.h"')
prefix=prefix.replace('NO_ROUTE=-1,','DOMAIN_LAND=0,DOMAIN_SEA=1,MOVE_NO_ENEMY_TERRITORY=32,NO_ROUTE=-1,')
prefix=prefix.replace('bool valid,worked,reachable,occupied,trade,cottage,outpost;', 'bool safe,valid,worked,reachable,occupied,trade,cottage,outpost;')
prefix=prefix.replace('int getRouteType()const{return route;}', 'int getRouteType()const{return route;}int getRouteTypeForBuild(int)const{return route;}')
prefix=prefix.replace('CvPlot* plotByIndex(int p){return &plots[p];}', 'CvPlot* plotByIndex(int p)const{return const_cast<CvPlot*>(&plots[p]);}')
prefix=prefix.replace('void pushMission(int,int,int,int,bool,bool,int){}', 'void pushMission(int,int,int,int,bool,bool,int,const CvPlot*p){chosen=p->id;}')
prefix=prefix.replace('struct BaseUnit{', 'namespace CivilianDecision{enum{WORKER_ROUTE=1};}\nstruct BaseUnit{bool human;int domain;mutable int lastPath;BaseUnit():human(false),domain(DOMAIN_LAND),lastPath(-1){}')
prefix=prefix.replace('bool isHuman()const{return false;}', 'bool isHuman()const{return human;}int getDomainType()const{return domain;}void AI_rememberCivilianDecision(int,const CvPlot*,int)const{}')
prefix=prefix.replace('bool generatePath(const CvPlot* p,int,bool,int* turns,int bound)const{++paths;*turns=p->turns;return p->reachable&&p->turns<=bound;}',
 'bool generatePath(const CvPlot*p,int flags,bool,int*turns,int bound)const{++paths;assert(flags&MOVE_NO_ENEMY_TERRITORY);*turns=p->turns;lastPath=-1;if(!p->reachable||p->turns>bound||((flags&MOVE_WITH_CAUTION)&&!p->safe))return false;lastPath=p->id;return true;}\n bool generatePath(const CvPlot*p,int flags,bool)const{int t;return generatePath(p,flags,true,&t,MAX_INT);}')
prefix+='\nnamespace UnitTravelConnectivity{template<class U>bool landUnitCanReach(const U*,const CvPlot*p){return p->areaId==0;}}\n'
prefix+='\nnamespace RailRoadRevolution{const std::vector<BuildTypes>& routeBuilds(){static std::vector<BuildTypes> result;result.clear();for(int i=0;i<GC.getNumBuildInfos();++i)if(GC.getBuildInfo(i).getRoute()!=NO_ROUTE)result.push_back(i);return result;}}\n'
source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
old=subprocess.check_output(['git','show','b260d5d8e:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
signature='bool CvUnitAI::AI_routeTerritory('
actual=function(old,signature).replace('CvUnitAI::','OldUnit::')+'\n'+function(source,'static void collectLocalWorkerRoutePlots(')+'\n'+function(source,signature)
body=r'''
void setup(BaseUnit&u){map.plots.resize(1000);player.owned.clear();GC.builds.resize(3);GC.improvements.resize(1);
 u.position=0;u.builds.assign(3,1);u.paths=0;u.group.chosen=-1;u.lastPath=-1;player.queries=0;
 for(int t=0;t<3;++t)team.techs[t]=true;
 for(int b=0;b<3;++b){CvBuildInfo&i=GC.builds[b];i.route=b;i.tech=i.obsolete=NO_TECH;i.disabled=false;i.time=100;}
 for(int r=0;r<10;++r)for(int y=0;y<3;++y)GC.improvements[0].yields[r][y]=y==0?r:0;
 for(int i=0;i<1000;++i){CvPlot&p=map.plots[i];p.id=i;p.owner=p.areaId=0;p.route=0;p.improvement=0;p.best=NO_ROUTE;p.turns=1;
  p.valid=p.worked=p.reachable=p.safe=true;p.occupied=p.trade=p.cottage=p.outpost=false;p.resources.clear();p.additions.clear();player.owned.push_back(i);}
}
int main(){CvUnitAI u;OldUnit old;
 setup(u);map.plots[1].best=1;map.plots[1].turns=2;map.plots[999].best=1;map.plots[999].turns=1;
 old.position=0;old.builds=u.builds;old.paths=0;player.queries=0;assert(old.AI_routeTerritory(false)&&old.group.chosen==999);long before=player.queries;
 player.queries=0;assert(u.AI_routeTerritory(false)&&u.group.chosen==1&&u.lastPath==1);long after=player.queries;assert(after<=25&&before>900);
 setup(u);map.plots[1].best=1;map.plots[1].safe=false;map.plots[999].best=1;
 assert(u.AI_routeTerritory(false)&&u.group.chosen==999&&u.lastPath==999);
 setup(u);map.plots[999].best=1;assert(u.AI_routeTerritory(false)&&u.group.chosen==999);
 setup(u);for(int i=0;i<1000;++i){map.plots[i].route=NO_ROUTE;map.plots[i].best=1;}
 assert(!u.AI_routeTerritory(false)&&u.group.chosen<0&&player.queries==0);
 // Productive new routes on worked improvements remain legitimate.
 assert(u.AI_routeTerritory(true)&&u.group.chosen>=0);
 // Human automation and maritime infrastructure keep their old scope/ranking.
 for(int mode=0;mode<2;++mode){setup(u);u.human=mode==0;u.domain=mode==1?DOMAIN_SEA:DOMAIN_LAND;
  map.plots[1].route=NO_ROUTE;map.plots[1].best=1;map.plots[1].turns=2;map.plots[999].route=NO_ROUTE;map.plots[999].best=1;
  old.human=u.human;old.domain=u.domain;old.position=0;old.builds=u.builds;old.paths=0;old.group.chosen=-1;
  assert(old.AI_routeTerritory(false));assert(u.AI_routeTerritory(false));assert(u.group.chosen==old.group.chosen&&u.group.chosen==999);
 }
 // Reservation, physical land and legal path checks still reject work.
 setup(u);map.plots[1].best=1;map.plots[1].occupied=true;assert(!u.AI_routeTerritory(false));
 map.plots[1].occupied=false;map.plots[1].areaId=1;assert(!u.AI_routeTerritory(false));
 map.plots[1].areaId=0;map.plots[1].reachable=false;assert(!u.AI_routeTerritory(false));
 printf("PASS actual worker route policy: safe nearby job before empire scan, remote fallback, no unrequested bare-land painting, productive routes retained, reservation/reachability and legacy human/sea behavior; expensive route queries %ld -> %ld in 1000-tile local-work fixture\n",before,after);
}
'''
compile_and_run(prefix+actual+body,'worker_local_route_policy')
