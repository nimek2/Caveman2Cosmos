namespace Diagnostics { void count(int,bool){} }
namespace WorldTurn { inline bool projectingCitizenInput() { return false; } }
// No game assets required. Keep scoring and the map fake, compile the actual
// city control flow in city.inc, including incremental citizen assignment.
#include <cassert>
#include <cstdio>
#include <cstring>
#include <vector>
#include "AdaptiveCityManagement.h"

#define PROFILE_FUNC()
#define FASSERT_BOUNDS(a,b,c) assert((a) <= (c) && (c) < (b))
#define FASSERT_NOT_NEGATIVE(n) assert((n) >= 0)
#define FErrorMsg(msg) assert(false)
#define FAssert(expr) assert(expr)
#define GET_PLAYER(x) ownerPlayer
#define GET_TEAM(x) team
enum { NO_PLAYER = -1, CITY_HOME_PLOT = 0, NUM_CITY_PLOTS = 16, NUM_CITY_PLOTS_4 = NUM_CITY_PLOTS, UNITAI_WORKER,
       InfoPane_DIRTY_BIT, CitizenButtons_DIRTY_BIT, MPOPTION_SIMULTANEOUS_TURNS };
typedef int SpecialistTypes, TechTypes, UnitTypes, BuildingTypes, ProjectTypes, ProcessTypes;
int indexedUnits;
#include "RuleIndex.h"
namespace RuleIndex
{
	const IDs& related(Relation kind, int tech)
	{
		static const IDs none, one(1,0);
		if (kind==TECH_UNITS) ++indexedUnits;
		return ((kind==TECH_UNITS && tech==6) || (kind==TECH_BUILDINGS && tech==7)
			|| (kind==TECH_PROJECTS && tech==8) || (kind==TECH_PROCESSES && tech==9)) ? one : none;
	}
}
namespace TurnBatch { enum { ECONOMY = 1 }; int phase() { return 0; } }
AdaptiveCities::Switch AdaptiveCities::option;
struct Engine
{
	int turn, blocked;
	bool checked;
	Engine& getGame() { return *this; }
	int getGameTurn() { return turn; }
	int getNumUnitInfos() { return 1; }
	int getNumBuildingInfos() { return 1; }
	int getNumProjectInfos() { return 1; }
	int getNumProcessInfos() { return 1; }
	Engine& getProcessInfo(int) { return *this; }
	int getTechPrereq() const { return 9; }
	int getNumSpecialistInfos() { return 1; }
	int getAI_SHOULDNT_MANAGE_PLOT_ASSIGNMENT() { return 0; }
	Engine* getInterfaceIFace() { return this; }
	void setDirty(int, bool) {}
	bool isFinalInitialized() { return blocked != 1; }
	bool isGameMultiPlayer() { return blocked == 2; }
	bool isMPOption(int) { return blocked == 3; }
	bool isSimultaneousTeamTurns() { return blocked == 4; }
	bool GetWorldBuilderMode() { return blocked == 5; }
	bool isInAdvancedStart() { return blocked == 6; }
	bool getBugOptionBOOL(const char* key, bool fallback)
	{
		assert(fallback && !std::strcmp(key, "MainInterface__AdaptiveCityManagement"));
		return checked;
	}
	void begin();
} GC;
Engine* gDLL = &GC;
void Engine::begin()
{
#include "boundary.inc"
}
struct CvPlayerAI
{
	bool human, disabled, trouble, inactive;
	bool isTurnActive() const { return !inactive; }
	bool isHumanPlayer(bool count) const { return human || (count && disabled); }
	bool AI_isFinancialTrouble() const { return trouble; }
	bool AI_hasCriticalGold() const { return false; }
	int getGold() const { return 1000; }
	bool isSpecialistValid(int) const { return false; }
} ownerPlayer;
struct Team { int wars; int getAtWarCount(bool) const { return wars; } } team;
struct CvPlot { bool legal; };
struct OrderData { int eOrderType, iData1; };
struct CvCity
{
	AdaptiveCities::State m_reviews;
	CvPlot plots[NUM_CITY_PLOTS];
	bool worked[NUM_CITY_PLOTS], npc, danger, disorder, dirty, m_bChooseProductionDirty;
	bool m_bestBuildValuesStale, m_routeToCityUpdated;
	int size, slots, specialists, capacity, food, owner, training, m_iWorkersNeeded;
	int choices, juggles, estimates, emergencies, checks, adds, losses, order, item;
	struct Cache { void clear() {} } m_buildValueCache;
	CvCity() : npc(false), danger(false), disorder(false), dirty(false), m_bChooseProductionDirty(false),
		m_bestBuildValuesStale(false), m_routeToCityUpdated(false), size(5), slots(0), specialists(1),
		capacity(1), food(1), owner(2), training(0), m_iWorkersNeeded(0), choices(0), juggles(0),
		estimates(0), emergencies(0), checks(0), adds(0), losses(0), order(1), item(3)
	{
		for (int i=0; i<NUM_CITY_PLOTS; ++i) { plots[i].legal = true; worked[i] = i < 5; }
	}
	bool canTrain(int) const { return size>=5; }
	bool canConstruct(int) const { return size>=5; }
	bool canCreate(int) const { return size>=5; }
	bool canMaintain(int) const { return size>=5; }
	int getOwner() const { return owner; }
	bool isHuman() const { return ownerPlayer.human; }
	bool isNPC() const { return npc; }
	bool AI_isDanger() const { return danger; }
	bool isDisorder() const { return disorder; }
	int foodDifference(bool) const { return food; }
	int getGameTurnFounded() const { return 0; }
	int getGameTurnAcquired() const { return 0; }
	int getPopulation() const { return size; }
	bool isProduction() const { return order != 0; }
	bool isProductionProcess() const { return order == 1; }
	bool isProductionUnit() const { return order == 3; }
	bool isProductionAutomated() const { return false; }
	bool AI_isChooseProductionDirty() const { return m_bChooseProductionDirty; }
	OrderData getOrderAt(int) const { OrderData result = {order, item}; return result; }
	void AI_chooseProduction() { ++choices; if (!order) order = 2; }
	void production()
	{
#include "production.inc"
	}
	int getNumCityPlots() const { return NUM_CITY_PLOTS; }
	bool isWorkingPlot(int i) const { return worked[i]; }
	CvPlot* getCityIndexPlot(int i) { return plots+i; }
	bool canWork(const CvPlot* p) const { return p->legal; }
	void setWorkingPlot(int i, bool active) { worked[i] = active; }
	bool isCitySelected() const { return false; }
	int getWorkingPopulation() const
	{
		int n = 0;
		for (int i=1; i<NUM_CITY_PLOTS; ++i) if (worked[i]) ++n;
		return n;
	}
	int getSpecialistPopulation() const { return specialists; }
	int totalFreeSpecialists() const { return slots; }
	int visiblePopulation() const { return size - getWorkingPopulation(); }
	int extraPopulation() const { return visiblePopulation() - (specialists > slots ? specialists - slots : 0); }
	int extraSpecialists() const { return visiblePopulation() + slots - specialists; }
	int getMaxSpecialistCount(int) const { return capacity; }
	int getSpecialistCount(int) const { return specialists; }
	int getForceSpecialistCount(int) const { return 0; }
	void setSpecialistCount(int, int n) { specialists = n; }
	void setForceSpecialistCount(int, int) {}
	bool isSpecialistValid(int) const { return specialists <= capacity; }
	bool isCitizensAutomated() const { return false; }
	void setCommerceDirty() {}
	void AI_setAssignWorkDirty(bool value) { dirty = value; }
	void verifyWorkingPlot(int);
	void verifyWorkingPlots() { ++checks; for (int i=0; i<NUM_CITY_PLOTS; ++i) verifyWorkingPlot(i); }
	bool useAdaptiveReviews();
	void reviewProduction();
	unsigned int assignmentSignature() const;
};
#include "CityTechUnlocks.h"
struct CvCityAI : CvCity
{
	void AI_assignWorkingPlots();
	void AI_setChooseProductionDirty(bool);
	void AI_markBestBuildValuesStale();
	void AI_noteTechChange(AdaptiveCities::TechUnlocks&, bool);
	void AI_doTurn();
	void AI_updateSpecialYieldMultiplier() {}
	void AI_stealPlots() {}
	void AI_updateBestBuild() { m_bestBuildValuesStale = false; }
	void AI_updateWorkersNeededHere() { ++estimates; m_reviews.developed = m_reviews.interior = true; }
	CvCityAI* area() { return this; }
	int getNumTrainAIUnits(int, int) { return training; }
	void AI_doPanic() { ++emergencies; }
	void AI_doDraft() {}
	void AI_doHurry() {}
	void AI_doEmphasize() {}
	void AI_doContractFloatingDefenders() {}
	void AI_juggleCitizens() { ++juggles; }
	bool AI_removeWorstCitizen()
	{
		++losses;
		for (int i=NUM_CITY_PLOTS-1; i>0; --i) if (worked[i]) { worked[i]=false; return true; }
		return false;
	}
	bool AI_addBestCitizen(bool workers, bool)
	{
		++adds;
		if (specialists < capacity) { ++specialists; return true; }
		if (workers) for (int i=1; i<NUM_CITY_PLOTS; ++i)
			if (!worked[i] && plots[i].legal) { worked[i]=true; return true; }
		return false;
	}
	void step() { AI_assignWorkingPlots(); AI_doTurn(); production(); ++GC.turn; }
};
#include "city.inc"

int main()
{
	using namespace AdaptiveCities;
	const int caps[][3] = {{1,1,2},{2,3,3},{5,5,5},{10,10,15},{20,15,30}};
	for (int p=0; p<5; ++p) for (int i=0; i<3; ++i)
		assert(interval((Task)i, (Profile)p, 5) == caps[p][i]);
	Review review;
	const int times[] = {0,1,3,8,18,38,68};
	for (int i=0; i<7; ++i)
	{
		if (i) assert(!review.due(times[i]-1, WORKERS, MATURE));
		assert(review.due(times[i], WORKERS, MATURE));
		review.finish(times[i], true);
		review.finish(times[i], true);
	}
	State state;
	state.observe(100, 0, false, false);
	state.classify(80, 1, 5); assert(state.profile == EXPOSED);
	state.classify(1, 1, 5); assert(state.profile == GROWING);
	state.classify(25, 25, 5); assert(state.profile == NORMAL);
	state.developed = true;
	state.classify(25, 25, 5); assert(state.profile == DEVELOPED);
	GC.turn = 100;
	GC.begin();
	assert(!option.enabled);
	CvCityAI baseline;
	for (int i=0; i<120; ++i) baseline.step();
	assert(baseline.juggles == 120 && baseline.choices == 120 && baseline.estimates == 120);
	GC.checked = true;
	for (GC.blocked=1; GC.blocked<=6; ++GC.blocked) { GC.begin(); assert(!option.enabled); }
	GC.blocked = 0;
	GC.begin();
	assert(option.enabled);
	CvCityAI probe;
	probe.m_reviews.production.last = probe.m_reviews.workers.last = probe.m_reviews.citizens.last = GC.turn;
	TechUnlocks inert(4);
	probe.AI_noteTechChange(inert, false);
	assert(probe.m_bestBuildValuesStale && probe.m_reviews.production.last == GC.turn);
	assert(probe.m_reviews.citizens.last == GC.turn && probe.m_reviews.workers.last == GC.turn);
	probe.AI_noteTechChange(inert, true);
	assert(probe.m_reviews.citizens.last == -1 && probe.m_reviews.workers.last == GC.turn);
	assert(indexedUnits==1 && probe.m_reviews.production.last == GC.turn);
	for (int tech=6; tech<=9; ++tech)
	{
		TechUnlocks unlocks(tech);
		probe.m_reviews.production.last = GC.turn;
		probe.size = 4;
		probe.AI_noteTechChange(unlocks, false);
		assert(probe.m_reviews.production.last == GC.turn);
		probe.size = 5;
		probe.AI_noteTechChange(unlocks, false);
		assert(probe.m_reviews.production.last == -1 && probe.m_reviews.workers.last == GC.turn);
	}
	assert(indexedUnits==5);
	TechUnlocks due(7);
	probe.AI_noteTechChange(due, false);
	assert(indexedUnits==5);
	probe.m_reviews.compareBuild(-1, 2, -1, 3, -1);
	probe.m_reviews.compareBuild(1, 2, 1, 2, -1);
	assert(probe.m_reviews.workers.last == GC.turn);
	probe.m_reviews.compareBuild(1, 2, 1, 3, -1);
	assert(probe.m_reviews.workers.last == -1);
	probe.m_reviews.workers.last = GC.turn;
	probe.m_reviews.compareBuild(-1, 0, 2, 3, -1);
	assert(probe.m_reviews.workers.last == -1);
	probe.m_reviews.workers.last = GC.turn;
	probe.m_reviews.citizens.last = probe.m_reviews.production.last = GC.turn;
	probe.m_reviews.plotYieldChanged();
	assert(probe.m_reviews.citizens.last == -1 && probe.m_reviews.workers.last == -1);
	assert(probe.m_reviews.production.last == GC.turn);
	CvCityAI c;
	for (int i=0; i<120; ++i) c.step();
	assert(c.checks == 120 && c.emergencies == 120 && c.m_reviews.profile == MATURE);
	assert(c.juggles == 10 && c.choices == 11 && c.estimates == 8);
	std::printf("120 quiet city turns: full citizen/production/worker reviews %d/%d/%d, checks %d, panic calls %d\n",
		c.juggles, c.choices, c.estimates, c.checks, c.emergencies);
	int count = c.juggles, adds = c.adds, losses = c.losses;
	++c.size;
	c.step();
	assert(c.juggles == count && c.adds == adds+1 && c.extraPopulation() == 0);
	--c.size;
	c.step();
	assert(c.juggles == count && c.losses == losses+1 && c.extraPopulation() == 0);
	++c.size;
	c.step();
	assert(c.juggles == ++count && c.extraPopulation() == 0);
	c.plots[2].legal = false;
	c.step();
	assert(!c.worked[2] && c.juggles == ++count && c.extraPopulation() == 0);
	c.capacity = 0;
	c.AI_assignWorkingPlots();
	assert(c.specialists == 0 && c.juggles == ++count);
	c.food = -2;
	c.AI_assignWorkingPlots();
	assert(c.juggles == ++count);
	c.food = 1;
	c.order = 0;
	int choices = c.choices;
	c.production();
	assert(c.order == 2 && c.choices == ++choices);
	c.production();
	assert(c.choices == choices);
	c.AI_setChooseProductionDirty(true);
	c.production();
	assert(c.choices == ++choices);
	c.production();
	assert(c.choices == choices);
	c.order = 3;
	c.production();
	assert(c.choices == choices);
	c.order = 1;
	c.step();
	choices = c.choices;
	c.item++;
	c.production();
	assert(c.choices == ++choices);
	c.AI_markBestBuildValuesStale();
	int estimates = c.estimates;
	count = c.juggles;
	c.step();
	assert(c.estimates == ++estimates && c.juggles == ++count && c.choices == ++choices);
	c.step();
	c.training++;
	c.step();
	assert(c.estimates == estimates+2);
	ownerPlayer.inactive = true;
	c.AI_assignWorkingPlots();
	ownerPlayer.inactive = false;
	c.danger = true;
	c.step();
	assert(c.m_reviews.profile == EXPOSED);
	c.danger = false;
	c.step();
	c.step();
	team.wars++;
	c.step();
	assert(c.m_reviews.workers.stable == 0 && c.m_reviews.citizens.stable == 0);
	for (int n=0; n<3; ++n)
	{
		ownerPlayer.human = n == 0;
		ownerPlayer.disabled = n == 1;
		CvCityAI excluded;
		excluded.npc = n == 2;
		for (int i=0; i<10; ++i) excluded.step();
		assert(excluded.estimates == 10 && excluded.m_reviews.turn == -1);
	}
	GC.checked = false;
	GC.begin();
	assert(!option.enabled);
	GC.checked = true;
	GC.begin();
	c.step();
	assert(c.m_reviews.citizens.stable == 0);
	option.reset();
	assert(!option.enabled);
	std::puts("Adaptive City Management tests passed");
}
