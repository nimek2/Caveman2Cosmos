// Synthetic API for the production TurnRules implementation and DLL callers.
#include <cassert>
#include <climits>
#include <cstdio>
#include <string>
#include <map>
#include <vector>
#include "TurnRules.h"
typedef int PlayerTypes, TeamTypes, BuildTypes, BonusTypes, ProcessTypes, TechTypes, UnitTypes;
enum { MAX_PC_PLAYERS=40, MAX_PC_TEAMS=40, MAX_TEAMS=51, NO_TEAM=-1, NO_PLAYER=-1,
       NO_BONUS=-1, NO_TECH=-1, MODDERGAMEOPTION_GREATER_GREAT_FARMER=0, MIN_INT=INT_MIN };
#define GET_PLAYER(i) players[i]
#define GET_TEAM(i) teams[i]
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define PYGameModule "CvGameInterface"
#define foreach_(var,items) for (var : items)
namespace TurnBatch { bool on=true; bool enabled(){return on;} }
namespace WorkerJobs { bool enabled=true; }
namespace EmpireAI { bool enabled=true; }
namespace AdaptiveCities { struct {bool enabled;} option={true}; }
namespace SmartPath { bool enabled=true; }
namespace SmartPython { bool enabled=false; }
namespace Cy {
    int mask=15;
    bool call_optional(const char*,const char*,int& result){result=mask;return mask>=0;}
}
static int reads=0, scoreCalls=0, builderChecks=0;
bool getBugOptionBOOL(const char*,bool){++reads;return true;}
struct CvUnit {
    int id;bool builds;
    bool hasBuild(int)const{++builderChecks;return builds;}
    int getID()const{return id;}
};
struct CvPlayer {
    bool alive=true, human=false;
    int team=0, raw[4]={}, expected=0, stock=0;
    bool isAlive()const{return alive;}
    int getTeam()const{return team;}
    int getNumAvailableBonuses(int)const{return stock;}
    int getPopScore()const{return raw[0];}
    int getLandScore()const{return raw[1];}
    int getTechScore()const{return raw[2];}
    int getWondersScore()const{return raw[3];}
    int calculateScore(bool){++scoreCalls;return expected;}
    void updateScoreHistory(int,int s){assert(s==expected);}
    mutable std::map<int,int> m_canHaveBuilder;
    std::vector<CvUnit*> workers;
    const std::vector<CvUnit*>& units()const{return workers;}
    CvUnit* getUnit(int i)const{return i<(int)workers.size()?workers[i]:NULL;}
    bool isTempUnit(const CvUnit*)const{return false;}
    int getID()const{return 0;}
    bool isHumanPlayer(bool)const{return human;}
    bool canTrain(int)const{return false;}
    bool canHaveBuilder(int)const;
} players[40];
struct Team {
    int tech=0;
    bool isHasTech(int id)const{return tech&(1<<id);}
    int getNumMembers()const{return 1;}
} teams[51];
struct CvPlot {
    bool wet=false, allowed=false;
    int resource=-1;
    bool isWater()const{return wet;}
    int getBonusType(int)const{return resource;}
    bool canHaveBonus(int,bool)const{return allowed;}
} tile;
struct Info {
    const char* name; int tech;
    const char* getType()const{return name;}
    int getTechPrereq()const{return tech;}
    bool hasBuild(int)const{return false;}
};
Info builds[]={{"BUILD_ROAD",0},{"BUILD_BONUS_HORSE",0},{"BUILD_BONUS_MISSING",0}};
Info processes[]={{"PROCESS_WEALTH_MEAGER",0},{"PROCESS_WEALTH_LESSER",1},{"PROCESS_WEALTH",2},
                  {"PROCESS_SPY_MEAGER",0},{"PROCESS_SPY",-1},{"PROCESS_OTHER",0}};
struct CvGame {
    bool farmer=false, dirty=true, paused=false;
    int maximum[4], end=500, turn=1, active=0;
    int scores[40],total[40],rank[40],order[40];
    int getModderGameOption(int)const{return farmer;}
    int getMaxPopulation()const{return maximum[0];}
    int getMaxLand()const{return maximum[1];}
    int getMaxTech()const{return maximum[2];}
    int getMaxWonders()const{return maximum[3];}
    int getEstimateEndTurn()const{return end;}
    bool isScoreDirty()const{return dirty;}
    void setScoreDirty(bool value){dirty=value;}
    void setRankPlayer(int i,int p){rank[i]=p;}
    void setRankTeam(int i,int t){order[i]=t;}
    void setTeamRank(int t,int i){assert(order[i]==t);}
    void setPlayerRank(int p,int i){assert(rank[i]==p);}
    void setTeamScore(int t,int s){total[t]=s;}
    void setPlayerScore(int p,int s){scores[p]=s;}
    int getPlayerScore(int p)const{return scores[p];}
    int getGameTurn()const{return turn;}
    int getActivePlayer()const{return active;}
    bool isPaused()const{return paused;}
    bool isInAdvancedStart()const{return false;}
    int deals=1;
    int getNumDeals()const{return deals;}
    void updateScore(bool);
    void burst();
} game;
struct Globals {
    CvGame& getGame(){return game;}
    int getNumBuildInfos(){return 3;}
    int getNumUnitInfos(){return 0;}
    int getNumProcessInfos(){return 6;}
    int getNumBonusInfos(){return 1;}
    Info getUnitInfo(int i){return builds[i];}
    Info getBuildInfo(int i){return builds[i];}
    Info getProcessInfo(int i){return processes[i];}
    int getInfoTypeForString(std::string name,bool){
        if(name=="BONUS_HORSE")return 0;
        for(int i=0;i<6;i++)if(processes[i].name==name)return i;
        return -1;
    }
    int getSCORE_FREE_PERCENT(){return 10;}
    int getSCORE_POPULATION_FACTOR(){return 5000;}
    int getSCORE_LAND_FACTOR(){return 2000;}
    int getSCORE_TECH_FACTOR(){return 2000;}
    int getSCORE_WONDER_FACTOR(){return 1000;}
    int finder;
    int& getPathFinder(){return finder;}
} GC;
struct Engine {
    int resets=0;
    Engine* getFAStarIFace(){return this;}
    void ForceReset(int*){++resets;}
    bool GetWorldBuilderMode(){return false;}
} engine,*gDLL=&engine;
struct CvSelectionGroup {
    bool human=false;
    bool isHuman()const{return human;}
    void resetPath();
} group;
struct CvEventReporter {
    int events=0;
    static CvEventReporter& getInstance(){static CvEventReporter reporter;return reporter;}
    void genericEvent(const char*,int){++events;}
};
struct CyArgsList {int makeFunctionArgs(){return 0;}};
struct Viewer {bool active=false;bool isTurnActive(){return active;}} playerAct;
#include "TurnRules.inl"
#include "methods.inc"

int main(){
    using namespace TurnRules;
    for(int i=-1;i<=15;i++){Cy::mask=i;beginRound();assert(flags==(i<0?0:i));}
    for(int i=0;i<100;++i)assert(minimizeSlices());
    assert(reads==1);
    game.burst();
    assert(CvEventReporter::getInstance().events==3);
    game.deals=3;game.burst();
    assert(CvEventReporter::getInstance().events==7); // one extra update on cancellation
    invalidate(UPDATE);
    game.burst();
    assert(CvEventReporter::getInstance().events==24);
    beginRound();playerAct.active=true;game.burst();
    assert(CvEventReporter::getInstance().events==41);
    group.resetPath();
#ifdef USE_OLD_PATH_GENERATOR
    assert(engine.resets==1);
#else
    assert(engine.resets==0);
#endif
    engine.resets=0;group.human=true;group.resetPath();
    group.human=false;SmartPath::enabled=false;group.resetPath();assert(engine.resets==2);

    CvPlayer& p=players[0];
    std::vector<CvUnit> units(500);
    for(int i=0;i<500;i++){units[i]={i,i==499};p.workers.push_back(&units[i]);}
    for(int i=0;i<1000;i++)assert(p.canHaveBuilder(0));
    assert(builderChecks==1499);
    p.workers.pop_back();assert(!p.canHaveBuilder(0));
    p.m_canHaveBuilder.erase(0);units[25].builds=true;assert(p.canHaveBuilder(0));
    units[25].builds=false;assert(!p.canHaveBuilder(0));

    int wanted;
    for(int i=0;i<96;i++){
        int bits=i/3;
        tile.wet=bits&1;tile.resource=(bits&2)?0:-1;
        tile.allowed=bits&4;p.stock=(bits&8)?2:0;game.farmer=bits&16;
        assert(scanf("%d",&wanted)==1 && build(tile,i%3,0)==wanted);
    }
    for(int t=0;t<8;++t){
        teams[1].tech=t;techChanged(1);
        for(int id=0;id<6;id++){
            assert(scanf("%d",&wanted)==1 && superseded(1,id)==wanted);
            assert(superseded(1,id)==wanted);
        }
        assert(!superseded(2,0));
    }
    for(int round=0;round<250;round++){
        for(int& m:game.maximum)assert(scanf("%d",&m)==1);
        for(auto& pl:players){
            int live;
            assert(scanf("%d%d",&live,&pl.team)==2);
            pl.alive=live;
            for(int& value:pl.raw)assert(scanf("%d",&value)==1);
            assert(scanf("%d",&pl.expected)==1 && score(pl)==pl.expected);
        }
        flags=0;scoreCalls=0;game.updateScore(true);assert(scoreCalls==820);
        CvGame reference=game;
        flags=SCORE;scoreCalls=0;game.updateScore(true);
        assert(scoreCalls==0);
        for(int i=0;i<40;++i){
            assert(game.rank[i]==reference.rank[i] && game.order[i]==reference.order[i]);
            assert(game.total[i]==reference.total[i] && game.scores[i]==reference.scores[i]);
        }
    }
    reset();assert(!flags);
    puts("PASS 10000 scores, 250 player/team rankings, 96 builds, 48 processes, worker ID checks, FAStar and update bursts");
}
