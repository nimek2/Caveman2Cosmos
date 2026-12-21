"""Compare the production path decisions to the version before path reuse."""
import subprocess

from NativeRegression import ROOT, compile_and_run, function


before = subprocess.check_output(
    ['git', 'show', 'cd03cc6a9:Sources/CvUnitAI.cpp'],
    cwd=ROOT,
).decode('latin1')
after = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')


def grouping_score(source, marker):
    method = function(source, 'bool CvUnitAI::AI_group(')
    start = method.index(marker)
    return method[start:method.index('\n\t\t}\n\t}', start)]


grouping = r'''
#include <map>
#include <vector>
#include <cassert>
#include <climits>
#include <cstdio>

enum { MAX_INT=INT_MAX, MOVE_OUR_TERRITORY=1 };
struct CvPlot { int turns; bool reachable; };
struct CvSelectionGroup {
    int count, cargo;
    int getNumUnits() const { return count; }
    int getCargo() const { return cargo; }
};
struct CvUnit {
    CvPlot* tile;
    CvSelectionGroup group;
    CvPlot* plot() const { return tile; }
};
struct Params { int iMaxPath; };
struct Selector {
    const CvPlot* home;
    int queries;
    bool atPlot(const CvPlot* target) const { return target==home; }
    bool generatePath(const CvPlot* target,int flags,bool reuse,int* turns,int limit) {
        assert(reuse && (flags==0 || flags==MOVE_OUR_TERRITORY));
        ++queries;
        *turns=target->turns;
        return target->reachable && target->turns<=limit;
    }
    CvUnit* oldChoice(std::vector<CvUnit>&,const Params&,bool);
    CvUnit* newChoice(std::vector<CvUnit>&,const Params&,bool);
};
METHODS

unsigned seed=4298;
unsigned draw(unsigned n) {
    seed=seed*1664525u+1013904223u;
    return (seed>>8)%n;
}
int main() {
    int beforeCalls=0,afterCalls=0;
    for(int trial=0;trial<10000;++trial) {
        std::vector<CvPlot> plots(1+draw(16));
        for(size_t i=0;i<plots.size();++i) {
            plots[i].turns=i ? draw(18) : 0;
            plots[i].reachable=i==0 || draw(4)!=0;
        }
        std::vector<CvUnit> units(2+draw(72));
        for(size_t i=0;i<units.size();++i) {
            units[i].tile=&plots[draw(plots.size())];
            units[i].group.count=1+draw(30);
            units[i].group.cargo=draw(8);
        }
        const bool defend=draw(2)!=0;
        Params params={trial%7 ? (int)draw(9) : MAX_INT};
        Selector oldRun={&plots[0],0},newRun={&plots[0],0};
        assert(oldRun.oldChoice(units,params,defend)==newRun.newChoice(units,params,defend));
        assert(newRun.queries<=oldRun.queries && newRun.queries<=(int)plots.size());
        beforeCalls+=oldRun.queries;
        afterCalls+=newRun.queries;
    }
    assert(afterCalls<beforeCalls);
    printf("PASS 10000 grouping choices; successful and failed paths shared by destination, %d -> %d path requests\n",
        beforeCalls,afterCalls);
}
'''

selector = r'''
CvUnit* Selector::NAME(std::vector<CvUnit>& units,const Params& params,bool bCanDefend) {
    int iBestValue=MAX_INT;
    CvUnit* pBestUnit=NULL;
    CACHE
    const int maxPath=params.iMaxPath;
    for(size_t i=0;i<units.size();++i) {
        CvUnit* unit=&units[i];
        CvSelectionGroup* group=&unit->group;
        SCORE
    }
    return pBestUnit;
}
'''
old = grouping_score(before, 'int iPathTurns;')
new = grouping_score(after, 'const CvPlot* target = unit->plot();')
cache = 'std::map<const CvPlot*, int> pathTurns;'
assert cache in function(after, 'bool CvUnitAI::AI_group(')
methods = selector.replace('NAME','oldChoice').replace('CACHE','').replace('SCORE',old)
methods += selector.replace('NAME','newChoice').replace('CACHE',cache).replace('SCORE',new)
compile_and_run(grouping.replace('METHODS',methods),'group_path_reuse')

worker = r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include <vector>
#include "CivilianRefinement.h"

#define PROFILE_FUNC()
#define PROFILE(name)
#define AI_PERF_SCOPE(name)
#define FAssert(condition) assert(condition)
#define FAssertMsg(condition,message) assert(condition)
#define foreach_(item, list) for(size_t i=0;i<(list).size();++i) for(bool once=true;once;once=false) for(item=(list)[i];once;once=false)
enum {
    MAX_INT=INT_MAX, DOMAIN_LAND=1,
    MOVE_SAFE_TERRITORY=1, MOVE_AVOID_ENEMY_UNITS=2, MOVE_IGNORE_DANGER=4,
    MOVE_RECONSIDER_ON_LEAVING_OWNED=8, MOVE_NO_ENEMY_TERRITORY=16, MOVE_WITH_CAUTION=32,
    MISSION_ROUTE_TO=1, MISSION_SKIP=2, MISSIONAI_BUILD=3, MISSIONAI_WAIT_FOR_ESCORT=4
};
namespace CivilianDecision { enum { WORKER_CONNECTION=1 }; }
struct CvCity;
struct CvPlot {
    int x, network;
    bool connected, visibleEnemy, canReach, rough, cautious, permissive;
    int getX() const { return x; }
    int getY() const { return 0; }
    bool isConnectedTo(const CvCity*) const;
    bool isVisibleEnemyUnit(const void*) const { return visibleEnemy; }
    int getPlotGroup(int) const { return network; }
    CvCity* getPlotCity() const { return NULL; }
};
struct CvCity {
    CvPlot tile;
    CvPlot* plot() const { return const_cast<CvPlot*>(&tile); }
};
bool CvPlot::isConnectedTo(const CvCity* city) const { return city->tile.connected; }
struct Map { int plotNum(int x,int) const { return x; } };
struct Globals { Map map; Map& getMap() { return map; } } GC;
struct CvSelectionGroup {
    bool allTerrain, accepts;
    int mission, flags, missionAI;
    const CvPlot* target;
    bool canMoveAllTerrain() const { return allTerrain; }
    void pushMission(int type,int,int,int movement,bool,bool,int ai,const CvPlot* goal) {
        mission=type;flags=movement;missionAI=ai;target=goal;
    }
    bool pushMissionInternal(int type,int x,int y,int movement,bool a,bool b,int ai,const CvPlot* goal) {
        pushMission(type,x,y,movement,a,b,ai,goal);
        return accepts;
    }
};
struct Player {
    bool reserved;
    std::vector<const CvCity*> towns;
    const std::vector<const CvCity*>& cities() const { return towns; }
    int AI_plotTargetMissionAIs(CvPlot*,int,CvSelectionGroup*,int) const { return reserved; }
} player;
#define GET_PLAYER(owner) player
struct CvReachablePlotSet {
    static int fullFloods, targetFloods;
    bool targeted;
    std::vector<CvPlot*> targets;
    CvReachablePlotSet(CvSelectionGroup*,int) : targeted(false) {}
    void Populate(int) { ++fullFloods; }
    void PopulateForTargets(const std::vector<CvPlot*>& plots) {
        assert(!plots.empty());
        ++targetFloods;
        targeted=true;
        targets=plots;
    }
    const CvPlot* find(const CvPlot* plot) const {
        assert(!targeted || std::find(targets.begin(), targets.end(), plot) != targets.end());
        return plot->rough ? plot : NULL;
    }
    const CvPlot* end() const { return NULL; }
};
int CvReachablePlotSet::fullFloods=0;
int CvReachablePlotSet::targetFloods=0;
struct CvUnitAI {
    CvPlot* origin;
    CvSelectionGroup group;
    bool human,abroad;
    const CvPlot* remembered;
    int rememberedRange, queries;
    bool canBuildRoute() const { return true; }
    int getDomainType() const { return DOMAIN_LAND; }
    CvSelectionGroup* getGroup() { return &group; }
    int getOwner() const { return 0; }
    bool atPlot(const CvPlot* p) const { return p==origin; }
    CvPlot* plot() const { return origin; }
    bool generatePath(const CvPlot* p,int flags,bool reuse) {
        assert(reuse && (flags&MOVE_NO_ENEMY_TERRITORY));
        ++queries;
        return flags&MOVE_WITH_CAUTION ? p->cautious : p->permissive;
    }
    bool isHuman() const { return human; }
    bool IsAbroad() const { return abroad; }
    void AI_rememberCivilianDecision(int,const CvPlot* target,int range) {
        remembered=target; rememberedRange=range;
    }
    bool oldConnect(CvPlot*,int);
    bool newConnect(CvPlot*,int);
};
namespace UnitTravelConnectivity {
    bool landUnitCanReach(const CvUnitAI*,const CvPlot* p) { return p->canReach; }
}
METHODS
unsigned seed=5701;
unsigned draw(unsigned n) {
    seed=seed*1664525u+1013904223u;
    return (seed>>8)%n;
}
int main() {
    int beforeCalls=0,afterCalls=0;
    for(int trial=0;trial<10000;++trial) {
        CvPlot start={0,1,false,false,true,true,true,true};
        CvPlot remote={1,1,false,draw(9)==0,draw(8)!=0,true,draw(3)==0,draw(5)!=0};
        std::vector<CvCity> cities(1+draw(20));
        player.towns.clear();
        for(size_t i=0;i<cities.size();++i) {
            CvPlot tile={(int)i+2,(int)draw(3),draw(4)==0,draw(8)==0,true,
                draw(5)!=0,draw(5)==0,true};
            cities[i].tile=tile;
            player.towns.push_back(&cities[i]);
        }
        player.reserved=draw(10)==0;
        CvUnitAI oldRun;
        oldRun.origin=&start;
        oldRun.group.mission=oldRun.group.flags=oldRun.group.missionAI=0;
        oldRun.group.target=NULL;
        oldRun.remembered=NULL;
        oldRun.rememberedRange=0;
        oldRun.queries=0;
        oldRun.human=draw(5)==0;
        oldRun.abroad=draw(5)==0;
        oldRun.group.accepts=draw(10)!=0;
        oldRun.group.allTerrain=draw(2)!=0;
        CvUnitAI newRun=oldRun;
        CvPlot* destination=draw(3) ? &start : &remote;
        int range=draw(4);
        const bool expected=oldRun.oldConnect(destination,range);
        const int fullFloods=CvReachablePlotSet::fullFloods;
        assert(expected==newRun.newConnect(destination,range));
        assert(fullFloods==CvReachablePlotSet::fullFloods);
        assert(oldRun.group.mission==newRun.group.mission && oldRun.group.flags==newRun.group.flags);
        assert(oldRun.group.missionAI==newRun.group.missionAI && oldRun.group.target==newRun.group.target);
        assert(oldRun.remembered==newRun.remembered && oldRun.rememberedRange==newRun.rememberedRange);
        assert(newRun.queries<=oldRun.queries);
        beforeCalls+=oldRun.queries;
        afterCalls+=newRun.queries;
    }
    assert(afterCalls<beforeCalls);
    assert(CvReachablePlotSet::fullFloods>0 && CvReachablePlotSet::targetFloods>0);
    printf("PASS 10000 worker decisions; same destination, mission flags and escort behavior, %d -> %d path requests\n",
        beforeCalls,afterCalls);
    printf("PASS complete worker floods %d -> 0; targeted floods %d\n",
        CvReachablePlotSet::fullFloods,CvReachablePlotSet::targetFloods);
}
'''
sig = 'bool CvUnitAI::AI_connectPlot('
worker_baseline = subprocess.check_output(
    ['git', 'show', 'a7405d37724b8f0981cbdbce97c961d59a82003b:Sources/CvUnitAI.cpp'],
    cwd=ROOT,
).decode('latin1')
methods = function(worker_baseline,sig).replace('::AI_connectPlot(', '::oldConnect(')
methods += '\n' + function(after,sig).replace('::AI_connectPlot(', '::newConnect(')
compile_and_run(worker.replace('METHODS',methods),'worker_connect_path_reuse')
