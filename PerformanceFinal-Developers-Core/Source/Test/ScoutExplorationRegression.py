"""Run the scout frontier, retained mission and A* limits from production."""
from NativeRegression import ROOT, compile_and_run, function

text = (ROOT / 'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
start = text.rindex('namespace\n{', 0, text.index('const int SCOUT_EXPLORE_TURNS'))
end = text.index('bool CvUnitAI::AI_seekDistantScoutFrontier()', start)
logic = text[start:end]
move = function(text, 'void CvUnitAI::AI_exploreMove()')
distant = function(text, 'bool CvUnitAI::AI_explore(')
local = function(text, 'bool CvUnitAI::AI_exploreRange(')
pillaging = function(text, 'bool CvUnitAI::AI_pillageRange(')
assert 'AI_continueScoutExploration()' in move
assert '!isHuman() && !usesBoundedScoutSearch(*this)' in move
assert '!usesBoundedScoutSearch(*this) && AI_refreshExploreRange(3)' in move
assert 'search.bounded() ? AI_searchRange(SCOUT_EXPLORE_TURNS) : MAX_INT' in distant
assert all('!isScoutFrontier(plotX, getTeam())' in part for part in (distant, local))
assert 'ScoutPathSearch search(*this, 3)' in pillaging

fixture = r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include "StagingPathSearch.h"
#define AI_PERF_SCOPE(name)
typedef int TeamTypes;
enum {DOMAIN_LAND, DOMAIN_SEA, UNITAI_EXPLORE, UNITAI_EXPLORE_SEA, UNITAI_HUNTER, MISSIONAI_EXPLORE,
      NO_MISSIONAI, MISSION_MOVE_TO, MOVE_NO_ENEMY_TERRITORY=16, MOVE_AVOID_ENEMY_UNITS=32,
      MOVE_HEAL_AS_NEEDED25=64, MAX_INT=2147483647};
struct CvPlot {
    int x, minTurns, pathTurns, nodes, edges;
    bool known, byKnown, byUnknown, hut, hostile, connected, dangerous;
    const CvPlot* end;
    int getX() const { return x; }
    int getY() const { return 0; }
    bool isRevealed(TeamTypes, bool) const { return known; }
    bool isAdjacentRevealed(TeamTypes) const { return byKnown; }
    bool isAdjacentNonrevealed(TeamTypes) const { return byUnknown; }
    bool isRevealedGoody(TeamTypes) const { return hut; }
    bool isVisibleEnemyUnit(const void*) const { return hostile; }
};
struct CvSelectionGroup {
    mutable int calls, lastLimit;
    int issued, mission;
    mutable const CvPlot* end;
    const CvPlot* target;
    CvSelectionGroup() : calls(0), lastLimit(0), issued(0), mission(NO_MISSIONAI), end(NULL), target(NULL) {}
    int AI_getMissionAIType() const { return mission; }
    const CvPlot* AI_getMissionAIPlot() const { return target; }
    void AI_setMissionAI(int type, const CvPlot* plot, const void*) { mission=type; target=plot; }
    bool generatePath(const CvPlot*, const CvPlot* plot, int, bool, int* turns, int limit, int, PathWorkBudget* work) const {
        ++calls; lastLimit=limit;
        if (work && work->stop(plot->nodes, plot->edges)) return false;
        if (work) work->consume(plot->nodes, plot->edges);
        if (turns) *turns=plot->pathTurns;
        end=plot->end;
        return plot->pathTurns<=limit;
    }
    bool pushMissionInternal(int type, int x, int, int flags, bool append, bool manual, int order, const CvPlot* plot) {
        assert(type==MISSION_MOVE_TO && end->x==x && !append && !manual);
        assert(flags==(MOVE_NO_ENEMY_TERRITORY|MOVE_AVOID_ENEMY_UNITS|MOVE_HEAL_AS_NEEDED25));
        ++issued; AI_setMissionAI(order, plot, NULL); return true;
    }
};
struct CvUnitAI {
    int domain, role;
    bool human;
    mutable CvSelectionGroup group;
    const CvPlot* origin;
    bool isHuman() const { return human; }
    int getDomainType() const { return domain; }
    int AI_getUnitAIType() const { return role; }
    TeamTypes getTeam() const { return 0; }
    CvSelectionGroup* getGroup() const { return &group; }
    const CvPlot* plot() const { return origin; }
    bool atPlot(const CvPlot* p) const { return origin==p; }
    const CvPlot* getPathEndTurnPlot() const { return group.end; }
    bool exposedToDanger(const CvPlot* p, int odds) const { assert(odds==60); return p->dangerous; }
    bool generatePath(const CvPlot* p, int flags, bool reuse, int* turns, int limit) const {
        return group.generatePath(origin, p, flags, reuse, turns, limit, -1, NULL);
    }
    bool AI_continueScoutExploration(bool temporaryScout=false);
};
namespace UnitTravelConnectivity {
    bool seaUnitCanReach(const CvUnitAI*, const CvPlot* p) { return p->connected; }
    bool landUnitCanReach(const CvUnitAI*, const CvPlot* p, bool potential) {
        assert(potential); return p->connected;
    }
}
namespace ContractTravel {
    bool mayArrive(const CvUnitAI*, const CvPlot* p, int limit) { return p->minTurns<=limit; }
}
PRODUCTION

int main() {
    CvPlot here={}, next={}, frontier={};
    here.x=10; next.x=11; frontier.x=12;
    frontier.known=frontier.byUnknown=frontier.connected=true;
    frontier.minTurns=2; frontier.pathTurns=3; frontier.nodes=15; frontier.edges=40; frontier.end=&next;
    CvUnitAI scout; scout.domain=DOMAIN_LAND; scout.role=UNITAI_EXPLORE; scout.human=false; scout.origin=&here;
    assert(isScoutFrontier(&frontier,0));
    frontier.byUnknown=false;
    assert(!isScoutFrontier(&frontier,0));
    frontier.hut=true;
    assert(isScoutFrontier(&frontier,0));
    frontier.hut=frontier.known=false;
    assert(!isScoutFrontier(&frontier,0));
    frontier.byKnown=true;
    assert(isScoutFrontier(&frontier,0));

    scout.group.AI_setMissionAI(MISSIONAI_EXPLORE,&frontier,NULL);
    assert(scout.AI_continueScoutExploration());
    assert(scout.group.calls==1 && scout.group.issued==1 && scout.group.target==&frontier && scout.group.lastLimit==6);
    frontier.hostile=true;
    assert(!scout.AI_continueScoutExploration() && scout.group.mission==NO_MISSIONAI && scout.group.calls==1);
    frontier.hostile=false;
    next.dangerous=true;
    scout.group.AI_setMissionAI(MISSIONAI_EXPLORE,&frontier,NULL);
    assert(!scout.AI_continueScoutExploration() && scout.group.target==NULL && scout.group.calls==2);
    next.dangerous=false;
    frontier.known=true;
    scout.group.AI_setMissionAI(MISSIONAI_EXPLORE,&frontier,NULL);
    assert(!scout.AI_continueScoutExploration() && scout.group.calls==2);
    frontier.byUnknown=true;
    scout.group.AI_setMissionAI(MISSIONAI_EXPLORE,&here,NULL);
    assert(!scout.AI_continueScoutExploration() && scout.group.calls==2);

    int turns=0;
    ScoutPathSearch search(scout);
    frontier.connected=false;
    assert(!search.path(&frontier,0,&turns,MAX_INT) && scout.group.calls==2);
    frontier.connected=true; frontier.minTurns=7;
    assert(!search.path(&frontier,0,&turns,MAX_INT) && scout.group.calls==2);
    frontier.minTurns=2;
    for (int i=0;i<2000;++i) assert(search.path(&frontier,0,&turns,MAX_INT)==(i<8));
    assert(scout.group.calls==10 && scout.group.lastLimit==6);

    ScoutPathSearch pillage(scout,3);
    frontier.end=&here;
    for (int i=0;i<1000;++i) assert(pillage.path(&frontier,0,&turns,3,true)==(i<3));
    assert(scout.group.calls==13 && scout.group.lastLimit==3);
    ScoutPathSearch budget(scout);
    frontier.edges=24000;
    assert(!budget.path(&frontier,0,&turns,6) && !budget.available() && scout.group.calls==14);

    scout.domain=DOMAIN_SEA;
    ScoutPathSearch sea(scout);
    assert(!sea.bounded() && sea.path(&frontier,0,&turns,MAX_INT) && scout.group.lastLimit==MAX_INT);
    scout.role=UNITAI_EXPLORE_SEA;
    frontier.edges=40; frontier.end=&next;
    ScoutPathSearch ocean(scout);
    assert(ocean.bounded());
    frontier.connected=false;
    assert(!ocean.path(&frontier,0,&turns,MAX_INT));
    frontier.connected=true;
    assert(ocean.path(&frontier,0,&turns,MAX_INT) && scout.group.lastLimit==6);
    scout.domain=DOMAIN_LAND; scout.human=true;
    ScoutPathSearch human(scout);
    assert(!human.bounded() && human.path(&frontier,0,&turns,MAX_INT));
    scout.human=false; scout.role=UNITAI_HUNTER;
    ScoutPathSearch hunter(scout);
    assert(!hunter.bounded() && hunter.path(&frontier,0,&turns,MAX_INT));
    ScoutPathSearch temporary(scout,8,true);
    assert(temporary.bounded() && temporary.path(&frontier,0,&turns,MAX_INT));
    puts("PASS scout frontier, retained waypoint and threat invalidation; 2000 probes bounded to 8; local pillage to 3; naval and temporary scouts bounded; ordinary hunters and human automation unchanged");
}
'''
compile_and_run(fixture.replace('PRODUCTION', logic), 'scout_exploration')
