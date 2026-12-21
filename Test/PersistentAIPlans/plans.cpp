// Compiles the production adapter, not a copy of its eligibility rules.
// The game engine and the pathfinder are small fixtures.
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <algorithm>
#include "PersistentAIPlans.h"
typedef int DWORD;
typedef int BonusTypes;
typedef int BuildTypes;
typedef int MissionAITypes;
typedef int ImprovementTypes;
const int MAX_PATH=1024, MAX_INT=2147483647, MAX_PC_PLAYERS=40;
enum { NO_IMPROVEMENT=-1, NO_BONUS=-1, NO_BUILD=-1, UNITAI_CITY_DEFENSE=1,
	MISSIONAI_GUARD_CITY, MISSIONAI_GUARD_BONUS, MISSIONAI_FOUND, MISSIONAI_BUILD,
	MISSIONAI_REGROUP, MISSIONAI_EXPLORE, MISSIONAI_CONTRACT_UNIT, MISSION_SKIP,
	MISSION_MOVE_TO, PUF_isUnitAIType, DOMAIN_LAND, AREAAI_DEFENSIVE, MPOPTION_SIMULTANEOUS_TURNS };
enum {MOVE_NO_ENEMY_TERRITORY=1, MOVE_AVOID_ENEMY_UNITS=2, MOVE_HEAL_AS_NEEDED25=4, MOVE_WITH_CAUTION=8};
struct Fixture
{
	bool danger, enemy, unsafe, blocked, human, npc, cargo, automated, hurt, queued, pending,
		peace, lostEscort, busySite, settled, obsolete, spent, noJob, filled, learned, surplus,
		stack, split, waiting, disabled, multi, simultaneous, teamTurns, editor, advanced;
	int turn, mission, orders, owner, city, map, position, paths, workers, assignments;
} f;
static const char* logFile;
DWORD GetEnvironmentVariableA(const char* name,char* out,int n)
{
	assert(!std::strcmp(name,"C2C_AI_PLAN_LOG"));
	assert(int(std::strlen(logFile)) < n);
	std::strcpy(out, logFile);
	return std::strlen(out);
}
int stepDistance(int x,int,int a,int) {return std::abs(x-a);}
struct CvUnitAI;
struct CvCity;
struct CvSelectionGroup;
struct Area { int getAreaAIType(int) const {return 0;} } land;
struct CvPlot
{
	int index;
	int getX() const {return index;}
	int getY() const {return 0;}
	int getOwner() const {return f.owner;}
	Area* area() const {return &land;}
	bool isVisibleEnemyUnit(const CvUnitAI*) const {return f.enemy;}
	int getTotalTurnDamage(const CvSelectionGroup*) const {return 0;}
	int getFeatureTurnDamage() const {return 0;}
	bool isRevealed(int,bool) const {return true;}
	bool isRevealedGoody(int) const {return false;}
	bool isAdjacentRevealed(int) const {return true;}
	bool isAdjacentNonrevealed(int) const {return !f.learned;}
	bool isVisible(int,bool) const {return true;}
	int getNonObsoleteBonusType(int) const {return f.obsolete ? -1 : 2;}
	int getImprovementType() const {return 1;}
	int getPlotGroupConnectedBonus(int,int) const {return 1;}
	int getFoundValue(int) const {return 20;}
	CvCity* getPlotCity() const;
	CvCity* getWorkingCity() const;
	int plotCount(int,int,int,void*,int) const {return f.surplus ? 3 : 1;}
	int getNumVisiblePotentialEnemyDefenders(const CvUnitAI*) const {return 1;}
} tiles[20];
struct CvCity
{
	int getID() const {return f.city;}
	int getOwner() const {return f.owner;}
	int getTeam() const {return 4;}
	bool AI_isDanger() const {return f.danger;}
	int AI_minDefenders() const {return 1;}
	int AI_getWorkersNeeded() const {return 2;}
	int getNumWorkers() const {return f.filled?2:0;}
	bool isVisible(int,bool) const {return true;}
} city;
CvCity* CvPlot::getPlotCity() const {return &city;}
CvCity* CvPlot::getWorkingCity() const {return &city;}
struct CvPlayerAI
{
	bool isHumanPlayer(bool) const {return f.human;}
	bool AI_getAnyPlotDanger(const CvPlot*,int) const {return f.danger;}
	int AI_plotTargetMissionAIs(const CvPlot*,int,const CvSelectionGroup*,int=0) const {return f.busySite?1:0;}
	int AI_bonusVal(int) const {return 40;}
	int AI_getNumCitySites() const {return 1;}
	CvPlot* AI_getCitySite(int) const {return &tiles[15];}
	int AI_getEnemyPlotStrength(const CvPlot*,int,bool,bool) const {return 1;}
	int AI_cityTargetUnitsByPath(const CvCity*,const CvSelectionGroup*,int,int) const {return 0;}
} player;
struct Team
{
	bool isAtWar(int) const {return !f.peace;}
	int AI_getOurPlotStrength(const CvPlot*,int,bool,bool,bool) const {return 100;}
} team;
#define GET_PLAYER(x) player
#define GET_TEAM(x) team
struct Globals
{
	Globals& getMap() {return *this;}
	Globals& getGame() {return *this;}
	Globals& getImprovementInfo(int) {return *this;}
	bool isImprovementBonusTrade(int) const {return true;}
	Globals& getBonusInfo(int) {return *this;}
	int getAIObjective() const {return 1;}
	int getBBAI_SKIP_BOMBARD_BASE_STACK_RATIO() const {return 2;}
	int getCurrentMap() const {return f.map;}
	int getGameTurn() const {return f.turn;}
	int plotNum(int x,int) const {return x;}
	int numPlots() const {return 20;}
	CvPlot* plotByIndex(int n) const {assert(n>=0 && n<20);return &tiles[n];}
	bool isFinalInitialized() const {return true;}
	bool isGameMultiPlayer() const {return f.multi;}
	bool isMPOption(int) const {return f.simultaneous;}
	bool isSimultaneousTeamTurns() const {return f.teamTurns;}
	bool isInAdvancedStart() const {return f.advanced;}
	bool GetWorldBuilderMode() const {return f.editor;}
	bool getBugOptionBOOL(const char* key, bool fallback)
	{
		assert(fallback && !std::strcmp(key,"MainInterface__PersistentAIPlans"));
		return !f.disabled;
	}
	void boundary();
} GC, *gDLL=&GC;
void Globals::boundary()
{
#include "boundary.inc"
}
struct CvSelectionGroup
{
	CvUnitAI* getHeadUnit() const;
	bool isAutomated() const {return f.automated;}
	bool AI_isGroupAttack() const {return f.stack;}
	bool AI_isForceSeparate() const {return f.split;}
	int getArmyID() const {return -1;}
	bool headMissionQueueNode() const {return f.queued;}
	int AI_getMissionAIType() const {return f.mission;}
	CvPlot* AI_getMissionAIPlot() const {return &tiles[15];}
	int getID() const {return 7;}
	int getNumUnits() const {return 1;}
	bool canDefend() const {return !f.lostEscort;}
	int getStrength() const {return 5;}
	void AI_setAsGarrison(CvCity*) {++f.assignments;}
	void pushMission(int,int,int,int,bool,bool,int,const CvPlot*) {++f.orders;}
	bool pushMissionInternal(int,int,int,int,bool,bool,int,const CvPlot*) {++f.orders;return true;}
} group;
struct CvUnitAI
{
#include "declarations.inc"
	bool isHuman() const {return f.human;}
	bool isNPC() const {return f.npc;}
	bool isTempUnit() const {return false;}
	bool isDelayedDeath() const {return false;}
	bool isCargo() const {return f.cargo;}
	bool isHurt() const {return f.hurt;}
	bool isMadeAttack() const {return f.spent;}
	bool AI_isAwaitingContract() const {return f.pending;}
	bool isWaitingOnUnitAIAny() const {return f.waiting;}
	CvSelectionGroup* getGroup() const {return &group;}
	int getOwner() const {return 1;}
	int getTeam() const {return 1;}
	int AI_getUnitAIType() const {return UNITAI_CITY_DEFENSE;}
	int getX() const {return f.position;}
	int getY() const {return 0;}
	CvPlot* plot() const {return &tiles[f.position];}
	bool atPlot(const CvPlot* p) const {return plot()==p;}
	Area* area() const {return &land;}
	bool canEnterPlot(const CvPlot*) const {return true;}
	bool generatePath(const CvPlot*,int,bool,int* turns=NULL,int=MAX_INT) const
	{
		++f.paths;
		if(turns) *turns=4;
		return !f.blocked;
	}
	const CvPlot* getPathEndTurnPlot() const {return &tiles[f.position+1];}
	bool exposedToDanger(const CvPlot*,int) const {return f.unsafe;}
	int getDomainType() const {return DOMAIN_LAND;}
	bool AI_plotValid(const CvPlot*) const {return true;}
	bool canFound(const CvPlot*) const {return !f.settled;}
	int AI_minSettlerDefense() const {return 3;}
	bool generateSafePathforVulnerable(const CvPlot* p) const {return generatePath(p,0,false);}
	bool canDefend() const {return true;}
	bool AI_isCityGarrison(const CvCity*) const {return true;}
	bool AI_bestCityBuild(CvCity*,CvPlot** job,int* build,void*,CvUnitAI*)
	{
		++f.workers;*job=&tiles[16];*build=2;return !f.noJob;
	}
	bool canBuild(const CvPlot*,int) const {return true;}
	bool AI_potentialEnemy(int,const CvPlot*) {return !f.peace;}
} unit;
CvUnitAI* CvSelectionGroup::getHeadUnit() const {return &unit;}
namespace Diagnostics { void count(int,bool){} }
#include "PersistentAIPlans.inl"

static void prepare(AIPlans::Kind k)
{
	f=Fixture();
	f.turn=100;
	f.owner=k==AIPlans::SIEGE ? 4 : 1;
	f.city=2;
	f.position=k==AIPlans::GARRISON ? 15 : 0;
	const int missions[]={0,MISSIONAI_GUARD_CITY,MISSIONAI_GUARD_BONUS,MISSIONAI_FOUND,MISSIONAI_EXPLORE,MISSIONAI_BUILD,0,0,0};
	f.mission=missions[k];
	GC.boundary();
	unit.AI_recordPlan(k,&tiles[15],2,k==AIPlans::EXPLORE ? 3 : 0);
	assert(unit.m_plan.kind==k);
	++f.turn;
	if(k!=AIPlans::GARRISON) ++f.position;
	GC.boundary();
}
static bool use(AIPlans::Kind k)
{
	const CvCity* c=NULL;
	const CvPlot* p=NULL;
	BuildTypes b=NO_BUILD;
	switch(k)
	{
		case AIPlans::GARRISON:return unit.AI_planGarrison();
		case AIPlans::RESOURCE:return unit.AI_planResource(0);
		case AIPlans::SETTLE:return unit.AI_planFound();
		case AIPlans::EXPLORE:return unit.AI_planExplore(&tiles[15],3);
		case AIPlans::WORK_CITY:return unit.AI_planWorker(NULL,0,c,p,b) && c==&city && p==&tiles[16] && b==2;
		case AIPlans::SIEGE:return unit.AI_planSiege(0,false)==&city;
		default:return false;
	}
}
int main(int argc,char** argv)
{
	assert(argc==2);logFile=argv[1];
	for(int i=0;i<20;++i) tiles[i].index=i;
	using namespace AIPlans;
	reset();
	bool* exclusions[]={&f.multi,&f.simultaneous,&f.teamTurns,&f.editor,&f.advanced,&f.disabled};
	for(size_t i=0;i<sizeof(exclusions)/sizeof(*exclusions);++i)
	{
		*exclusions[i]=true; GC.boundary();assert(!enabled); *exclusions[i]=false;
	}
	// Context identity and gaps are validated before consulting map data.
	const Context base = {1, 2, 3, 4, 5, 6, 7};
	for(int i=0;i<10;++i)
	{
		Plan plan;
		plan.remember(SETTLE,base,100,42,15,1,2,3);
		Context next=base;
		next.origin=8;
		int turn=101, generation=42, policy=3;
		switch(i)
		{
		case 0: ++next.owner; break;
		case 1: ++next.team; break;
		case 2: ++next.group; break;
		case 3: ++next.size; break;
		case 4: ++next.role; break;
		case 5: ++next.map; break;
		case 6: ++turn; break;
		case 7: ++generation; break;
		case 8: ++policy; break;
		case 9: turn=98; break;
		}
		assert(!plan.take(SETTLE,next,turn,generation,policy) && plan.kind==EMPTY);
	}
	prepare(UPGRADE);
	assert(unit.AI_planTarget(UPGRADE)==&tiles[15]);
	unit.AI_acceptPlan(UPGRADE);
	prepare(UPGRADE); f.danger=true; assert(!unit.AI_planTarget(UPGRADE));
	prepare(RETREAT);
	f.hurt=true;
	assert(unit.AI_planTarget(RETREAT)==&tiles[15]);
	unit.AI_acceptPlan(RETREAT);
	++f.turn; ++f.position; GC.boundary();
	assert(unit.AI_planTarget(RETREAT)==&tiles[15]);
	unit.AI_acceptPlan(RETREAT);
	++f.turn; ++f.position; GC.boundary();
	assert(!unit.AI_planTarget(RETREAT));
	prepare(RETREAT); f.danger=true; assert(!unit.AI_planTarget(RETREAT));
	prepare(RETREAT); f.enemy=true; assert(!unit.AI_planTarget(RETREAT));
	prepare(RETREAT); f.position=0; assert(!unit.AI_planTarget(RETREAT));
	for(int i=1;i<RETREAT;++i)
	{
		const Kind kind=static_cast<Kind>(i);
		prepare(kind);assert(use(kind));assert(!use(kind));
		assert(f.orders==(kind==SIEGE || kind==WORK_CITY ? 0 : 1));
		const int period=kind==SIEGE || kind==EXPLORE ? 3 : 5;
		for(int age=2;age<=period;++age)
		{
			++f.turn;if(kind!=GARRISON) ++f.position;
			GC.boundary();
			assert(use(kind)==(age<period));
		}
		bool* invalid[]={&f.danger,&f.human,&f.npc,&f.cargo,&f.hurt,&f.queued,&f.automated,
			&f.pending,&f.stack,&f.split,&f.spent,&f.waiting};
		for(size_t j=0;j<sizeof(invalid)/sizeof(*invalid);++j)
		{
			prepare(kind);*invalid[j]=true;assert(!use(kind) && !f.orders);
		}
		prepare(kind);++f.owner;assert(!use(kind));
		if (kind!=SIEGE) { prepare(kind);f.enemy=true;assert(!use(kind)); }
		prepare(kind);unit.m_plan.target=20;assert(!use(kind));
		prepare(kind);++f.map;assert(!use(kind));
		prepare(kind);reset();GC.boundary();assert(!use(kind));
		if(kind!=GARRISON)
		{
			prepare(kind);f.blocked=true;assert(!use(kind));
			prepare(kind);f.position=0;assert(!use(kind));
		}
	}
	prepare(EXPLORE);f.learned=true;assert(!use(EXPLORE));
	prepare(GARRISON);f.surplus=true;assert(!use(GARRISON));
	prepare(SETTLE);f.lostEscort=true;assert(!use(SETTLE));
	prepare(SETTLE);f.settled=true;assert(!use(SETTLE));
	prepare(RESOURCE);f.obsolete=true;assert(!use(RESOURCE));
	prepare(RESOURCE);f.busySite=true;assert(!use(RESOURCE));
	prepare(SIEGE);f.peace=true;assert(!use(SIEGE));
	prepare(SIEGE);++f.city;assert(!use(SIEGE));
	prepare(WORK_CITY);f.filled=true;assert(!use(WORK_CITY));
	prepare(WORK_CITY);f.noJob=true;assert(!use(WORK_CITY));
	prepare(WORK_CITY);f.unsafe=true;assert(!use(WORK_CITY));
	prepare(SETTLE);f.disabled=true;GC.boundary();assert(!use(SETTLE));
	f.disabled=false;GC.boundary();assert(!use(SETTLE));
	std::printf("PASS eight objective types, expiry, interrupts, legal fallback and SP exclusions. Plan bytes %lu\n",
		static_cast<unsigned long>(sizeof(Plan)));
}
