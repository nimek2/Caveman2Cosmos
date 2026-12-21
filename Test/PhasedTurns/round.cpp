// Test the production scheduler and adapter with an instrumented world.
#include <cassert>
#include <cstdio>
#include <cstring>
#include <string>
#include "TurnBatch.h"
#include "TurnPhaseTiming.h"
namespace TurnPhaseTiming { inline void phase(Phase) {} }
namespace WorldTurn { inline void checkpoint() {} }
typedef int PlayerTypes;
typedef unsigned int DWORD;
struct LARGE_INTEGER { double QuadPart; };
enum { MAX_PLAYERS=51, MAX_PATH=260, MAP_EARTH=0, MPOPTION_SIMULTANEOUS_TURNS=1 };
static bool bugOption,mp,sim,teams,editor,advanced,init=true;
static char overrideFlag;
static int optionReads;
bool getBugOptionBOOL(const char* key, bool fallback)
{
	assert(std::strcmp(key,"MainInterface__SmartTurnProcessing")==0 && fallback);
	++optionReads;
	return bugOption;
}
static int mapId,control,scans,deals=1200,removals;
static int broker[51],routes[51],calls[5][51];
static int lastPhase;
static bool killOne;
DWORD GetEnvironmentVariableA(const char* name, char* out, DWORD n)
{
	if(!overrideFlag || std::strcmp(name,"C2C_PHASED_TURNS") || n<2) return 0;
	out[0]=overrideFlag; out[1]=0; return 1;
}
int QueryPerformanceCounter(LARGE_INTEGER* t) { t->QuadPart=1; return 1; }
int QueryPerformanceFrequency(LARGE_INTEGER* t) { t->QuadPart=1000; return 1; }
struct Engine { bool GetWorldBuilderMode() { return editor; } } engine,*gDLL=&engine;
struct CvGame
{
	bool isFinalInitialized() const {return init;}
	bool isGameMultiPlayer() const {return mp;}
	bool isMPOption(int) const {return sim;}
	bool isSimultaneousTeamTurns() const {return teams;}
	bool isInAdvancedStart() const {return advanced;}
	int getCurrentMap() const {return mapId;}
	int getActivePlayer() const {return control;}
	int getNumDeals() const {return deals;}
	void verifyDeals() { ++scans; if(removals>0) { --removals; --deals; } }
} game;
struct Globals { CvGame& getGame(){ return game; } } GC;
struct CvPlayerAI
{
	int id;
	bool alive;
	bool isAlive() const {return alive;}
	int getAdvancedStartPoints() const {return -1;}
	CvPlayerAI& getContractBroker(){return *this;}
	void cleanup(){++broker[id];}
	void updateTradeRoutes(){++routes[id];}
	void mark(int phase)
	{
		assert(TurnBatch::pending() && phase==TurnBatch::phase() && phase>=lastPhase);
		lastPhase=phase;
		++calls[phase][id];
	}
	void doTurn();
	void AI_reviewTurnPolicy(){mark(TurnBatch::POLICY);}
	void AI_doTurnPost(){mark(TurnBatch::DIPLOMACY);}
	void finishEconomicTurn(){mark(TurnBatch::FINALIZE);}
} players[MAX_PLAYERS];
#define GET_PLAYER(id) players[id]
namespace Diagnostics { void count(int,bool){} }
#include "TurnBatch.inl"
void CvPlayerAI::doTurn()
{
	mark(TurnBatch::ECONOMY);
	if(id==0)
	{
		TurnBatch::activate(0);
		if(killOne) { players[5].alive=false; TurnBatch::forget(5); }
	}
}
int main()
{
	using namespace TurnBatch;
	for(int i=0;i<MAX_PLAYERS;++i){players[i].id=i;players[i].alive=true;}
	reset();
	// Plain launch, live checkbox changes, and explicit benchmark overrides.
	arm(game);
	assert(!enabled() && optionReads==1);
	bugOption=true;
	assert(!enabled());
	arm(game);
	assert(enabled() && optionReads==2);
	bugOption=false;
	assert(enabled() && optionReads==2);
	arm(game);
	assert(!enabled() && optionReads==3);
	overrideFlag='1';
	assert(eligibleGame(game));
	bugOption=true;
	overrideFlag='0';
	assert(!eligibleGame(game) && optionReads==3);
	overrideFlag='x';
	assert(eligibleGame(game) && optionReads==4);
	overrideFlag=0;
	bool* exclusions[]={&mp,&sim,&teams,&editor,&advanced};
	for(int i=0;i<5;++i)
	{
		*exclusions[i]=true; arm(game); activate(0); assert(!consume(0) && !enabled());
		*exclusions[i]=false;
	}
	mapId=2;assert(!eligibleGame(game));mapId=0;
	init=false;assert(!eligibleGame(game));init=true;
	players[2].alive=false;
	killOne=true;
	arm(game);assert(pending());activate(0);assert(!pending());
	assert(scans==3 && phase()==IDLE);
	bugOption=false;
	assert(enabled()); // The player still has to consume the existing batch.
	assert(consume(0) && !consume(0));
	for(int i=0;i<MAX_PLAYERS;++i)
	{
		assert(broker[i]==int(players[i].alive));
		for(int j=1;j<5;++j) assert(calls[j][i]==int(players[i].alive));
	}
	activate(1);assert(consume(1));
	assert(queueNetworkRoutes(3) && queueNetworkRoutes(3));
	assert(queueNetworkRoutes(4));refreshRoutesNow(4);
	assert(queueNetworkRoutes(6));forget(6);
	assert(!queueNetworkRoutes(-1));
	reconcileRoutes();reconcileRoutes();
	assert(routes[3]==1 && !routes[4] && !routes[6]);
	assert(!queueNetworkRoutes(3));
	int persisted[MAX_PLAYERS];
	std::copy(roundState.ready,roundState.ready+MAX_PLAYERS,persisted);
	reset();bugOption=false;
	std::copy(persisted,persisted+MAX_PLAYERS,roundState.ready);
	assert(!consume(0) && !consume(1) && !consume(2) && consume(49) && !consume(49));
	reset();bugOption=true;removals=3;scans=0;settleDeals();assert(scans==4 && deals==1197);
	for(int i=0;i<MAX_PLAYERS;++i)
	{
		int n=0;
		for(int t=3622;t<3742;++t) if(due(t,i,3)) ++n;
		assert(n==40);
	}
	for(int t=0;t<120;++t)
	{
		control=t%2 ? 49 : 0;
		lastPhase=0;
		arm(game);activate(0);
		for(int i=0;i<MAX_PLAYERS;++i)
		{
			activate(i);
			assert(consume(i)==players[i].alive);
			assert(!consume(i));
		}
	}
	for(int i=0;i<MAX_PLAYERS;++i)
		for(int j=1;j<5;++j) assert(calls[j][i]==(players[i].alive ? 121 : 0));
	std::puts("PASS scheduler: BUG option, overrides, round boundary, activation, exclusion, re-entry, elimination, reload markers, route batching, deal cascades, 120 rounds");
}
