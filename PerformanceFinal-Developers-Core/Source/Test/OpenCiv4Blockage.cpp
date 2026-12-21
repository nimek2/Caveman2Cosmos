// Executes the production AI_solveBlockageProblem body, extracted by CMake.
// The fixture has owned source -> neutral blocker -> enemy destination;
// an unrelated search-list neighbor must never become a diplomatic target.
#include <cstdio>
#include <cstdlib>
#include <cstdarg>
#define PROFILE_FUNC() ((void)0)
#define FAssert(x) ((void)0)
enum WarPlanTypes { NO_WARPLAN=-1, WARPLAN_LIMITED, WARPLAN_TOTAL, WARPLAN_PREPARING_TOTAL };
enum { NO_TEAM=-1, MOVE_AVOID_ENEMY_WEIGHT_2=128, MOVE_DIRECT_ATTACK=16, MISSION_MOVE_TO=0 };
struct FAStarNode {
    int m_iX, m_iY, m_iData1;
    FAStarNode *m_pParent, *m_pPrev;
};
static FAStarNode nodes[4];
static bool borderOpen, enemyVisible, mayDeclare, searchSuccess, askedReuse;
class CvUnitAI;
struct CvPlot {
    int x, team;
    int getX() const { return x; }
    int getY() const { return 0; }
    int getTeam() const { return team; }
    bool isVisibleEnemyUnit(const CvUnitAI*) const { return x==2 && enemyVisible; }
};
static CvPlot plots[4];
struct CvTeamAI {
    WarPlanTypes plans[4];
    bool canDeclareWar(int) const { return mayDeclare; }
    WarPlanTypes AI_getWarPlan(int team) const { return plans[team]; }
    bool isAtWar(int) const { return false; }
    void AI_setWarPlan(int team, WarPlanTypes plan, bool =false) { plans[team]=plan; }
};
static CvTeamAI testTeam;
#define GET_TEAM(team) testTeam
struct Map {
    CvPlot* plotSorenINLINE(int x, int) { return &plots[x]; }
};
struct Game { int getGameTurn() const { return 0; } };
struct Globals {
    Map map; Game game; int finder;
    Map& getMap() { return map; }
    Game& getGame() { return game; }
    int& getStepFinder() { return finder; }
} GC;
struct Search {
    bool GeneratePath(int*,int,int,int,int,bool,int,bool reuse) { askedReuse=reuse; return searchSuccess; }
    const FAStarNode* GetLastNode(int*) { return &nodes[2]; }
};
struct DLL { Search search; Search* getFAStarIFace() { return &search; } } dll;
static DLL* gDLL=&dll;
namespace ComparisonTrace { static bool enabled() { return false; } }
namespace logging { static void logMsg(const char*,const char*,...) {} }
struct Group {
    int missionX, missionFlags;
    bool canEnterPlot(const CvPlot* plot, bool) const { return plot->team!=1 || borderOpen; }
    bool pushMissionInternal(int,int x,int,int flags) { missionX=x; missionFlags=flags; return true; }
};
class CvUnitAI {
public:
    Group group; CvPlot* lastPath; bool rerouted;
    int getOwner() const { return 0; }
    int getID() const { return 7; }
    int getTeam() const { return 0; }
    const CvPlot* plot() const { return &plots[0]; }
    Group* getGroup() { return &group; }
    bool canEnterOrAttackPlot(const CvPlot* p) const { return p->team!=1 || borderOpen; }
    bool generatePath(const CvPlot* p,int,bool,int* turns) {
        *turns=1; lastPath=const_cast<CvPlot*>(p); return p->x==0 || borderOpen;
    }
    bool isPotentialEnemy(int team,const CvPlot*) const { return team==2; }
    bool AI_goToTargetCity(int) { rerouted=true; return true; }
    bool canAttack() const { return true; }
    const CvPlot* getPathEndTurnPlot() const { return lastPath; }
    bool atPlot(const CvPlot* p) const { return p==plot(); }
    bool AI_solveBlockageProblem(const CvPlot*,bool);
};
#include "OpenCiv4BlockageBody.inc"

static void check(bool condition,const char* message) {
    if (!condition) { std::fprintf(stderr,"Blockage regression: %s\n",message); std::exit(1); }
}
static void reset(CvUnitAI& unit,bool poison) {
    for(int i=0;i<4;++i) {
        plots[i].x=i; plots[i].team=i;
        nodes[i].m_iX=i; nodes[i].m_iY=0; nodes[i].m_iData1=i;
        nodes[i].m_pParent=(i>0 && i<3)?&nodes[i-1]:NULL;
        nodes[i].m_pPrev=poison?&nodes[3]:NULL;
        testTeam.plans[i]=NO_WARPLAN;
    }
    testTeam.plans[2]=WARPLAN_TOTAL;
    borderOpen=false; enemyVisible=false; mayDeclare=true; searchSuccess=true; askedReuse=true;
    unit.rerouted=false; unit.lastPath=NULL; unit.group.missionX=-1; unit.group.missionFlags=-1;
}
int main() {
    CvUnitAI unit;
    for(int poison=0;poison<2;++poison) {
        reset(unit,poison!=0);
        check(unit.AI_solveBlockageProblem(&plots[2],true),"must reroute around neutral blocker beside source");
        check(!askedReuse,"logical step query must be fresh");
        check(unit.rerouted && testTeam.plans[1]==WARPLAN_TOTAL,"must transfer plan to actual blocked successor");
        check(testTeam.plans[2]==NO_WARPLAN && testTeam.plans[3]==NO_WARPLAN,"must not target unrelated search-list neighbor");
        reset(unit,poison!=0);
        check(!unit.AI_solveBlockageProblem(&plots[2],false),"declaration-disabled query must not create war plan");
        check(testTeam.plans[1]==NO_WARPLAN && testTeam.plans[2]==WARPLAN_TOTAL,"declaration gate must preserve plans");
        reset(unit,poison!=0); mayDeclare=false;
        check(!unit.AI_solveBlockageProblem(&plots[2],true),"diplomatically forbidden war must remain forbidden");
        reset(unit,poison!=0); borderOpen=true; enemyVisible=true;
        check(unit.AI_solveBlockageProblem(&plots[2],true),"reachable enemy must retain direct-attack mission");
        check(!unit.rerouted && unit.group.missionX==2 && unit.group.missionFlags==MOVE_DIRECT_ATTACK,"direct attack unchanged");
        reset(unit,poison!=0); searchSuccess=false;
        check(!unit.AI_solveBlockageProblem(&plots[2],true),"missing logical route must return false");
    }
    std::puts("Blockage production body: neutral successor, poisoned/null list links, diplomacy gates and direct attack passed");
}
