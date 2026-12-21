#define __int64 long long
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <vector>
#include "AdaptiveEmpireManagement.h"

#define MAX_PC_TEAMS MAX_PC_PLAYERS
#define GET_TEAM(x) teamData
#define GET_PLAYER(x) (*this)
#define FAssert(x) assert(x);
typedef int TechTypes, PlayerTypes;
const int AI_VICTORY_CULTURE3=2;
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define FAssertMsg(test, message) assert(test)
#define foreach_(item, seq) for (item : seq)
typedef int CivicTypes, CivicOptionTypes, VictoryTypes, ReligionTypes, TeamTypes, CommerceTypes;
enum { NO_TECH=-1, NO_RELIGION=-1, AI_DEFAULT_VICTORY_STRATEGY=1, RELIGION_CHANGE_DELAY=15,
       NUM_COMMERCE_TYPES=4, COMMERCE_ESPIONAGE=3, MPOPTION_SIMULTANEOUS_TURNS=5 };
namespace TurnBatch
{
	enum Phase { IDLE, ECONOMY, POLICY, DIPLOMACY };
	Phase current = IDLE;
	Phase phase() { return current; }
	bool due(int t, int id, int period) { return t%period == id%period; }
}
struct Engine;
extern Engine* gDLL;
struct Engine;
using CvCivicInfo = Engine;
struct Engine
{
	int turn=0, blocked=0;
	bool checked=false;
	Engine& getGame() { return *this; }
	int getGameTurn() { return turn; }
	int getNumCivicInfos() { return 1; }
	int getNumCivicOptionInfos() { return 1; }
	const Engine& getCivicInfo(int) { return *this; }
	int getCivicOptionType()const{return 0;}
	int getTechPrereq() const { return 7; }
	int getNumUnitInfos() { return 1; }
	int getNumDeals() { return 3; }
	int getNumVictoryInfos() { return 1; }
	int getDefineINT(const char*) { return 1; }
	bool isFinalInitialized() { return blocked!=1; }
	bool isGameMultiPlayer() { return blocked==2; }
	bool isMPOption(int) { return blocked==3; }
	bool isSimultaneousTeamTurns() { return blocked==4; }
	bool GetWorldBuilderMode() { return blocked==5; }
	bool isInAdvancedStart() { return blocked==6; }
	bool getBugOptionBOOL(const char* key, bool def)
	{
		assert(!def && !std::strcmp(key,"MainInterface__AdaptiveEmpireManagement"));
		return checked;
	}
	void start()
	{
#include "boundary.inc"
	}
} GC;
Engine* gDLL=&GC;
struct CvTeamAI
{
	bool war=false, preparing=false;
	bool isAtWar(bool=false) const { return war; }
	bool hasWarPlan(bool) const { return preparing; }
	int getHasMetCivCount(bool) const { return 2; }
} teamData;
struct CvPlayer
{
	int id=2;
	bool human=false, disabled=false, minor=false, npc=false, alive=true;
	int getID() const { return id; }
	bool isAlive() const { return alive; }
	bool isNPC() const { return npc; }
	bool isMinorCiv() const { return minor; }
	bool isHumanPlayer(bool includeDisabled=false) const { return human || (includeDisabled && disabled); }
};
#include "AdaptiveEmpireManagement.inl"
struct CvCity
{
	int id=0, danger=0, ranks=0, flips=0;
	bool army=false, navy=false;
	int x=0, areaID=0, teamID=1, enemy=0, neutral=0;
	bool visible=true;
	int getX() const { return x; }
	int getY() const { return 0; }
	int getArea() const { return areaID; }
	int getTeam() const { return teamID; }
	bool isVisible(int, bool) const { return visible; }
	int getVisibleEnemyStrength(int) const { return enemy; }
	int getVisibleNonAllyStrength(int) const { return neutral; }
	int getID() const { return id; }
	const CvCity* plot() const { return this; }
	int getDangerCount(int) const { return danger; }
	int AI_getMilitaryProductionRateRank() { ++ranks; return id+1; }
	int AI_getNavalMilitaryProductionRateRank() { ++ranks; return id%2 ? id : 0; }
	void AI_setMilitaryProductionCity(bool on) { flips += army!=on; army=on; }
	void AI_setNavalMilitaryProductionCity(bool on) { flips += navy!=on; navy=on; }
	struct fn
	{
		static int AI_setMilitaryProductionCity(bool) { return 0; }
		static int AI_setNavalMilitaryProductionCity(bool) { return 1; }
	};
};
typedef CvCity CvPlot;
static const CvPlot* nearby[5][5];
static const CvPlot* plotXY(int x, int, int dx, int dy)
{
	return x == 0 ? nearby[dx+2][dy+2] : NULL;
}
#include "TurnDanger.h"
namespace algo
{
	void for_each(const std::vector<CvCity*>& cities, int role)
	{
		for (auto city:cities)
		{
			if (role) city->AI_setNavalMilitaryProductionCity(false);
			else city->AI_setMilitaryProductionCity(false);
		}
	}
}
struct CvPlayerAI : CvPlayer
{
	CvCity core[12];
	std::vector<CvCity*> all;
	struct Scores { int clears=0; void clear() { ++clears; } } m_cachedTechValues;
	int m_eBestResearchTarget=1, m_iCivicSwitchMinDeltaThreshold=0, m_turnsSinceLastRevolution=0;
	int m_iMilitaryProductionCityCount=0, m_iNavalMilitaryProductionCityCount=0;
	mutable int m_iVictoryStrategyHash=0, m_iVictoryStrategyHashCacheTurn=-1, victories=0;
	int commerceSafety=0, budgets=0, espionageChecks=0, civicChecks=0, tech=4, techChoices=0;
	int scans=0, resources=0, religions=0, diplomacy=0, launches=0, military=0, faith=0;
	int religionTimer=0, civicTimer=0, losses=0, income=1;
	bool crisis=false, golden=false, turnActive=true;
	bool isTurnActive() const { return turnActive; }
	CvPlayerAI() { for(int i=0;i<12;++i) { core[i].id=i; all.push_back(&core[i]); } }
	const std::vector<CvCity*>& cities() { return all; }
	CvCity* getCapitalCity() const { return all.front(); }
	int getCurrentEra() const { return 3; }
	int getNumCities() const { return static_cast<int>(all.size()); }
	int getCitiesLost() const { return losses; }
	int getCurrentResearch() const { return tech; }
	bool badTarget=false, legal=true;
	void AI_chooseResearch();
	void clearResearchQueue() { tech=NO_TECH; }
	bool isAliveAndTeam(int) const { return false; }
	int getTeam() const { return 1; }
	bool AI_isDoVictoryStrategy(int) const { return false; }
	int AI_bestTech(int length) { ++techChoices; return length==1 ? 6 : (badTarget ? NO_TECH : 5); }
	bool canResearch(int) const { return legal; }
	void pushResearch(int next) { tech=next; }
	void AI_forceUpdateStrategies() {}
	bool isStrike() const { return false; }
	bool AI_isFinancialTrouble() const { return crisis; }
	bool isGoldenAge() const { return golden; }
	void AI_updateBonusValue() { ++resources; }
	void AI_doMilitary() { ++military; }
	void AI_doCheckFinancialTrouble() {}
	int getAnarchyTurns() const { return 0; }
	bool isCommerceFlexible(int) const { return true; }
	int getGold() const { return 20; }
	int calculateGoldRate() const { return income; }
	int getCommercePercent(int i) const { return i ? 0 : 100; }
	void verifyGoldCommercePercent() { ++commerceSafety; }
	int getEspionageSpendingWeightAgainstTeam(int) const { return 1; }
	int getCivics(int) const { return 3; }
	bool anarchy=false, alternatives=true;
	bool isAnarchy() const { return anarchy; }
	int getRevolutionTimer() const { return 0; }
	bool canRevolution(void*) const { return !anarchy && alternatives; }
	int AI_getCivicTimer() const { return civicTimer; }
	void AI_setCivicTimer(int n) { civicTimer=n; }
	void AI_changeCivicTimer(int n) { civicTimer+=n; }
	int AI_getReligionTimer() const { return religionTimer; }
	void AI_setReligionTimer(int n) { religionTimer=n; }
	void AI_changeReligionTimer(int n) { religionTimer+=n; }
	bool canChangeReligion() const { return true; }
	int AI_bestReligion() { ++religions; return 1; }
	int getStateReligion() const { return 1; }
	bool canConvert(int) const { return false; }
	void convert(int) {}
	int getMaxAnarchyTurns() const { return 1; }
	void AI_setPushReligiousVictory() { ++faith; }
	void AI_setConsiderReligiousVictory() {}
	void AI_setHasInquisitionTarget() {}
	bool isConsiderReligiousVictory() const { return false; }
	bool isPushReligiousVictory() const { return false; }
	void AI_doDiplo() { ++diplomacy; }
	void AI_launch(int) { ++launches; }
	void AI_doTurnPre();
	void AI_doTurnPost();
	void AI_doCommerce();
	void AI_reviewCommerce(bool);
	void AI_doMilitaryProductionCity();
	void AI_reviewTurnPolicy();
	void AI_doCivics();
	void AI_doReligion();
	void AI_doEnemyUnitData();
	void AI_startGoldenAge();
	void AI_requestCivicReview();
	void AI_noteCivicTech(TechTypes);
	bool isHasCivicOption(int)const{return false;}
	bool canDoCivics(int)const{return true;}
	int getGoldenAgeTurns()const{return 5;}
	void AI_noteWarStatusChange(TeamTypes, bool);
	int AI_getVictoryStrategyHash() const;
	void acquire(int eTech)
	{
		CvPlayerAI& player=*this;
#include "tech.inc"
	}
	void step(bool batch)
	{
		GC.start();
		TurnBatch::current=batch ? TurnBatch::ECONOMY : TurnBatch::IDLE;
		AI_doTurnPre();
		if (batch) { TurnBatch::current=TurnBatch::POLICY; AI_reviewTurnPolicy(); }
		TurnBatch::current=batch ? TurnBatch::DIPLOMACY : TurnBatch::IDLE;
		AI_doTurnPost();
		AI_getVictoryStrategyHash();
		AI_getVictoryStrategyHash();
		++GC.turn;
	}
};
#include "ai.inc"

void run(CvPlayerAI& player, bool enabled, bool batch)
{
	GC.turn=0;
	GC.checked=enabled;
	EmpireAI::reset();
	for (int i=0;i<120;++i) player.step(batch);
	assert(player.launches==120 && player.commerceSafety==120 && player.military==120);
	assert(player.m_turnsSinceLastRevolution==120);
	for (int i=0;i<12;++i)
	{
		assert(player.core[i].army==(i<3));
		assert(player.core[i].navy==(i==1 || i==3));
	}
}
int main()
{
	CvPlot center, source;
	center.danger=9;
	source.enemy=60;
	source.neutral=30;
	nearby[2][2]=&source;
	assert(TurnDanger::preview(&center,2,1)==46);
	source.teamID=0;
	assert(TurnDanger::preview(&center,2,1)==56);
	nearby[2][2]=NULL;
	nearby[1][3]=&source;
	assert(TurnDanger::preview(&center,2,1)==31);
	nearby[1][3]=NULL;
	nearby[0][4]=&source;
	assert(TurnDanger::preview(&center,2,1)==18);
	source.visible=false;
	assert(TurnDanger::preview(&center,2,1)==6);
	source.visible=true; source.areaID=1;
	assert(TurnDanger::preview(&center,2,1)==6 && center.danger==9);
	nearby[0][4]=NULL;
	using namespace EmpireAI;
	GC.checked=true;
	for(GC.blocked=1;GC.blocked<=6;++GC.blocked) { GC.start(); assert(!enabled); }
	GC.blocked=0;
	GC.start();
	CvPlayerAI eligible;
	eligible.id=MAX_PC_PLAYERS-1;
	assert(plan(eligible));
	eligible.human=true; assert(!plan(eligible)); eligible.human=false;
	eligible.disabled=true; assert(!plan(eligible)); eligible.disabled=false;
	eligible.npc=true; assert(!plan(eligible)); eligible.npc=false;
	eligible.minor=true; assert(!plan(eligible)); eligible.minor=false;
	eligible.id=MAX_PC_PLAYERS; assert(!plan(eligible));
	eligible.id=-1; assert(!plan(eligible));

	Review review;
	int previous=0;
	const int steps[] = {1,3,5,10,15,20,25};
	for (int i=0;i<7;++i)
	{
		assert(review.due(previous));
		review.finish(previous,4,25,9);
		assert(review.next>previous && review.next-previous<=steps[i]);
		assert(review.next%steps[i]==4%steps[i]);
		assert(!review.due(review.next-1));
		review.finish(previous,4,25,9);
		assert(review.stable==i);
		previous=review.next;
	}
	review.finish(previous,4,25,10);
	assert(review.next==previous+1 && !review.stable);
	review.wake(); assert(review.due(previous));

	CvPlayerAI base, smart, single, batch;
	run(base,false,false);
	assert(base.scans==120 && base.budgets==120 && base.espionageChecks==120);
	assert(base.religions==120 && base.diplomacy==120 && base.victories==120);
	assert(base.civicChecks==5 && base.core[0].ranks==720);
	run(smart,false,true);
	assert(smart.religions==24 && smart.diplomacy==40);
	run(single,true,false);
	run(batch,true,true);
	assert(single.scans==batch.scans && single.religions==batch.religions);
	assert(single.diplomacy==batch.diplomacy && single.civicChecks==batch.civicChecks);
	assert(batch.civicChecks==base.civicChecks);
	assert(batch.scans<40 && batch.diplomacy<40 && batch.religions<20);
	assert(batch.victories<20 && batch.resources<25 && batch.m_cachedTechValues.clears<25);
	assert(batch.espionageChecks<25 && batch.budgets<50 && batch.core[0].ranks<50);
	assert(batch.core[0].flips==1 && base.core[0].flips==239);
	std::printf("%d slots, 120 quiet turns: scans %d, budgets %d, espionage %d, outgoing diplomacy %d, religion %d, civics %d, victories %d, rank calls/city %d, research resets %d, resource resets %d\n",
		MAX_PC_PLAYERS,batch.scans,batch.budgets,batch.espionageChecks,batch.diplomacy,
		batch.religions,batch.civicChecks,batch.victories,batch.core[0].ranks,
		batch.m_cachedTechValues.clears,batch.resources);

	Plan& state=*plan(batch);
	int count=batch.civicChecks;
	batch.acquire(4);
	assert(!state.civics.urgent());
	batch.acquire(7);
	assert(state.civics.urgent() && batch.civicTimer==0);
	batch.tech=NO_TECH;
	batch.step(true);
	assert(batch.techChoices==1 && batch.civicChecks==count+1);
	batch.badTarget=true; batch.AI_chooseResearch();
	assert(batch.tech==6 && batch.techChoices==3);
	batch.legal=false; batch.AI_chooseResearch();
	assert(batch.tech==NO_TECH);
	batch.badTarget=false; batch.legal=true;
	batch.golden=true;
	batch.AI_startGoldenAge();
	batch.step(true);
	assert(batch.civicChecks==count+2);
	batch.anarchy=true; batch.acquire(7); batch.step(true);
	assert(batch.civicChecks==count+2 && state.civics.urgent());
	batch.anarchy=false; batch.step(true); assert(batch.civicChecks==count+3);
	batch.alternatives=false; batch.acquire(7); batch.step(true);
	assert(!state.civics.urgent() && !state.civics.due(turn+1));
	batch.alternatives=true;
	int trade=batch.diplomacy, scan=batch.scans;
	teamData.war=true;
	batch.AI_noteWarStatusChange(1,true);
	batch.step(true); batch.step(true);
	assert(batch.scans==scan+2 && batch.diplomacy==trade+2);
	teamData.war=false;
	batch.AI_noteWarStatusChange(1,false);
	batch.step(true);
	assert(batch.diplomacy==trade+3);
	scan=batch.scans;
	batch.core[1].danger=50;
	batch.step(true); assert(batch.scans==scan+1);
	int ranks=batch.core[0].ranks;
	++batch.losses;
	batch.step(true); assert(batch.core[0].ranks==ranks+2);
	state.resourceChanged();
	assert(state.resources.urgent() && state.trade.urgent() && state.research.urgent());
	batch.step(true);
	int budgets=batch.budgets;
	batch.crisis=true;
	batch.step(true); batch.step(true);
	assert(batch.budgets==budgets+2);
	batch.crisis=false;
	batch.income=-15;
	batch.step(true); batch.step(true);
	assert(batch.budgets==budgets+4);
	batch.income=1;
	batch.AI_doCommerce();
	assert(batch.budgets==budgets+5);
	Target& score=target(0,1);
	score.cities=7; score.revision=3; score.assessment.finish(turn,1,10,40,5);
	assert(score.reusable(turn,7,3) && !score.reusable(turn,6,3) && !score.reusable(turn,7,4));
	assert(!score.reusable(turn+10,7,3));
	forget(batch.id);
	assert(plan(batch)->trade.last==-1);
	GC.checked=false; GC.start(); assert(!plan(batch));
	GC.checked=true; GC.start(); assert(plan(batch)->victory.last==-1);
	assert(!target(0,1).reusable(turn,7,3));

	// Repeat the actual tech notification with discoveries that do not
	// unlock a civic. Only count civic reviews in this stress case.
	for (int on=0; on<2; ++on)
	{
		reset();
		CvPlayerAI researcher;
		GC.checked=on!=0;
		GC.turn=0;
		for (int i=0; i<120; ++i)
		{
			GC.start();
			researcher.acquire(4);
			researcher.step(true);
		}
		assert(researcher.civicChecks==5);
	}
	// At steady state, a ten-turn task spreads evenly across empires.
	std::vector<Review> slots(MAX_PC_PLAYERS);
	for (int t=0;t<120;++t)
	{
		int hits=0;
		for (int i=0;i<MAX_PC_PLAYERS;++i)
		{
			if (!slots[i].due(t)) continue;
			++hits;
			slots[i].finish(t,i,10,1,5);
		}
		if (t>50) assert(hits>=MAX_PC_PLAYERS/10 && hits<=(MAX_PC_PLAYERS+9)/10);
	}
	std::puts("PASS boundaries, exclusions, batching, urgent decisions, slot distribution and military roles");
}
