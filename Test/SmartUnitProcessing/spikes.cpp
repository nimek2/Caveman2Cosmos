#include <cassert>
#include <algorithm>
#include <climits>
#include <cstdio>
#include <vector>
#include <set>
#include <map>
#include <string>
#include "UnitWork.h"
#define PROFILE_EXTRA_FUNC()
#define foreach_(decl, range) for(decl : range)
#define MAX_INT INT_MAX
enum { NO_PLAYER=-1, DOMAIN_LAND, MOVE_NO_ENEMY_TERRITORY, ACTIVITY_ID_EXPLORE };
using UnitAITypes=int;
namespace SmartUnits { bool enabled=true; }
namespace TurnIndexes { bool mapEnabled=false; struct {unsigned long long clock;} sectors={1}; }
struct LARGE_INTEGER { long long QuadPart; };
long long ticks=0;
void QueryPerformanceCounter(LARGE_INTEGER* v){ v->QuadPart=++ticks; }
void QueryPerformanceFrequency(LARGE_INTEGER* v){ v->QuadPart=1000; }
struct Engine {
    std::vector<std::string> log;
    void logMsg(const char*,const char* s,bool,bool){log.push_back(s);}
    bool danger=false;
    bool AI_getAnyPlotDanger(const void*,int)const{return danger;}
    bool isHumanPlayer(bool)const{return false;}
    const Engine& getUnitAIInfo(int)const{return *this;}
    const char* getType()const{return "EXPLORER";}
} GC;
Engine* gDLL=&GC;
#define GET_PLAYER(x) GC
struct CvUnit;
struct CvPlot {
    int x=0;
    bool water=false, connected=true;
    std::vector<CvUnit*> stack;
    std::vector<CvPlot*> coast;
    using unit_iterator=std::vector<CvUnit*>::const_iterator;
    unit_iterator beginUnits()const{return stack.begin();}
    unit_iterator endUnits()const{return stack.end();}
    int getX()const{return x;}
    int getY()const{return 0;}
    int getOwner()const{return 2;}
    int getTeam()const{return 2;}
    bool revealed=true;
    bool isRevealed(int,bool)const{return revealed;}
    bool isAdjacentNonrevealed(int)const{return false;}
    int getNumUnrevealedTiles(int)const{return 1;}
    bool isOwned()const{return true;}
    bool isWater()const{return water;}
    bool isCoastalLand()const{return !water;}
    const CvPlot* area()const;
    int cities=1;
    int getCitiesPerPlayer(int)const{return cities;}
    const std::vector<CvPlot*>& adjacent()const{return coast;}
} tiles[500];
const CvPlot* CvPlot::area()const{return tiles;}
namespace SmartPath { bool connected(int,const CvPlot& p){return p.connected;} }
int checks=0, paths=0;
struct CvUnit {
    int id=1, distance=6;
    bool blocked=false, cutoff=false;
    mutable CvPlot* last=nullptr;
    int getOwner()const{return 1;}
    int getID()const{return id;}
    int getGroupID()const{return id;}
    int moves=0;
    int getMoves()const{return moves;}
    int getDamage()const{return 0;}
    int getCargo()const{return 0;}
    const int* getGroup()const{return &id;}
    bool isAutomated()const{return false;}
    int AI_getUnitAIType()const{return 1;}
    int getX()const{return 0;}
    int getY()const{return 0;}
    int getTeam()const{return 1;}
    bool canAttack()const{++checks;return true;}
    bool isAnimal()const{return false;}
    bool canAnimalIgnoresBorders()const{return false;}
    bool isNPC()const{return false;}
    bool isPotentialEnemy(int,const CvPlot*)const{return true;}
    const CvPlot* plot()const{return tiles;}
    int AI_attackOddsAtPlot(const CvPlot*,CvUnit*){return id;}
    bool generatePath(const CvPlot* p,int,bool,int* turns,int limit=MAX_INT)const{
        UnitWork::request();
        ++paths;
        last=const_cast<CvPlot*>(p);
        if (cutoff) UnitWork::cutoff();
        if (turns) *turns=distance;
        return !cutoff && !blocked && distance<=limit;
    }
    int getPathMovementRemaining()const{return 1;}
    CvPlot* getPathEndTurnPlot()const{return last;}
};
struct ThreatCursor;
struct CvUnitAI: CvUnit {
    bool isEnemy(int,const void*,CvUnit*)const{return true;}
    bool getThreateningUnit(const CvPlot*,CvUnit*&,const CvPlot*,ThreatCursor&,bool)const;
};
namespace Diagnostics { void event(const char*,int,int,int,int){} }
#include "UnitWork.inl"
#include "methods.inc"
namespace Rescue { bool enabled=true; bool use(const CvUnit&){return enabled;} }
struct CvReachablePlotSet {
    CvReachablePlotSet(const void* =nullptr,int=0,int=0){}
    struct const_iterator {
        bool found;
        void operator++(){found=false;}
        const CvPlot* plot()const{return tiles+1;}
        bool operator!=(const_iterator other)const{return found!=other.found;}
        void setOpaqueInfo(int,int){assert(found);}
    };
    const_iterator find(CvPlot*)const{return {true};}
    const_iterator begin()const{return {true};}
    const_iterator end()const{return {false};}
};
enum { NO_MISSIONAI, UNITAI_ATTACK, UNITAI_EXPLORE };
struct Group: CvUnit {
    bool contract=false, accessible=false;
    const std::vector<CvUnit*>& units()const{return tiles->stack;}
    bool AI_isAwaitingContract()const{return contract;}
    int getLengthMissionQueue()const{return 0;}
    bool isBusy()const{return false;}
    bool AI_isForceSeparate()const{return false;}
    int AI_getMissionAIType()const{return NO_MISSIONAI;}
    const void* AI_getMissionAIPlot()const{return nullptr;}
    const void* AI_getMissionAIUnit()const{return nullptr;}
    int getActivityType()const{return 0;}
    int getHeadUnitAI()const{return UNITAI_EXPLORE;}
    const CvPlot* area()const{return tiles;}
    bool canEnterPlot(const CvPlot*)const{return accessible;}
    bool checkIsland(){
        const CvUnit* headUnit=this;
        #include "island.inc"
        return true;
    }
    int retry(bool movement=false,bool change=false){
        std::vector<int> previous;
        unsigned long long revision=0;
        int unchanged=0, iTempHack=1;
        for(;iTempHack<10;++iTempHack){
            if(movement) ++units()[0]->moves;
            if(change) ++TurnIndexes::sectors.clock;
            #include "guard.inc"
        }
        return iTempHack;
    }
};
struct Candidate {CvPlot* plot; int value;};
int sorts=0;
namespace algo {
    template<class T,class P> void sort(T& list,P pred){
        ++sorts;
        std::sort(list.begin(),list.end(),pred);
    }
}
int stepDistance(int a,int,int b,int){return abs(a-b);}
int plotDistance(int a,int,int b,int){return abs(a-b);}
struct Explorer: CvUnitAI {
    bool exposedToDanger(CvPlot*,int)const{return true;}
    int getDomainType()const{return DOMAIN_LAND;}
    int scan(){
        sorts=0;
        std::vector<Candidate> plotValues;
        for (CvPlot& p:tiles) plotValues.push_back({&p,100+p.x});
        auto plotValueSortPredicate=[](Candidate a,Candidate b){return a.value<b.value;};
        bool candidatesRejectedForMoveSafety=false;
        CvPlot *pBestPlot=nullptr,*pBestExplorePlot=nullptr;
        CvReachablePlotSet plotSet;
        int iRange=8;
        #include "explore.inc"
        assert(!pBestPlot && !pBestExplorePlot && candidatesRejectedForMoveSafety==!blocked);
        return sorts;
    }
};
int main(){
    using namespace UnitWork;
    Explorer u;
    CvUnit enemies[100];
    for(int i=0;i<500;i++) tiles[i].x=i;
    for(auto& e:enemies) tiles[0].stack.push_back(&e);
    for(int mode=0;mode<=1;++mode){
        TurnIndexes::mapEnabled=mode;
        checks=0;
        for(int i=0;i<200;++i){
            ThreatCursor c(tiles);CvUnit* target;int n=0;
            while(u.getThreateningUnit(tiles,target,tiles,c,false)) assert(target==enemies+n++);
            assert(n==100);
        }
        assert(checks==(mode?20000:1030000));
        assert(u.scan()==(mode?1:500));
        printf("map=%d visits=%d sorts=%d\n",mode,checks,sorts);
    }
    u.blocked=true;
    assert(u.scan()>1); // recalculated scores
    Group group;
    assert(group.retry()==4 && group.retry(true)==10 && group.retry(false,true)==10);
    group.contract=true;
    assert(group.retry()==10);
    group.contract=false;
    GC.danger=true;
    assert(group.retry()==10);
    GC.danger=false;
    tiles->cities=0;
    tiles[1].revealed=false;
    assert(group.checkIsland());
    group.accessible=true;
    assert(!group.checkIsland());
    group.accessible=false;
    Rescue::enabled=false;
    assert(!group.checkIsland());
    tiles->cities=1;
    puts("PASS idle guard, movement, tactical changes, danger, contracts and island frontier");
    round(7);
    {
        Frame scope(account(u),&u,true,now);
        Section section("test");
        CityApproaches table;
        const CvPlot* step;
        int turns;
        paths=0;
        for(int cap:{5,8,12,MAX_INT}) for(int flags:{0,1}) for(int i=0;i<8;i++)
            assert(!table.find(u,tiles+i,flags,cap,turns,step));
        assert(paths==16 && totals()->hits==48);
        invalidate();
        u.blocked=false;
        assert(!table.find(u,tiles,0,5,turns,step));
        assert(table.find(u,tiles,0,8,turns,step) && turns==6 && step==tiles && paths==17);
        u.blocked=true;
        for(int i=0;i<3;i++) assert(!probe(u,tiles,0,&turns,7));
        assert(paths==18);
        assert(!probe(u,tiles,1,&turns,7) && !probe(u,tiles,1,&turns,8) && paths==20);
        invalidate();
        u.cutoff=true;
        assert(!probe(u,tiles,1,&turns,8));
        u.cutoff=u.blocked=false;
        assert(probe(u,tiles,1,&turns,8) && paths==22);
        CvUnit ship;
        tiles[0].coast={tiles+1};
        tiles[1].water=tiles[3].water=tiles[4].water=true;
        tiles[2].coast={tiles+3,tiles+4};
        tiles[3].connected=false;
        std::set<const CvPlot*> tested;
        assert(!canTransportReachPlot(tiles+2,&u,&ship,4,&tested));
        assert(ship.last==tiles+4 && paths==23);
        assert(!canTransportReachPlot(tiles+2,&u,&ship,4,&tested) && paths==23);
        tested.clear();
        assert(canTransportReachPlot(tiles+2,&u,&ship,7,&tested) && paths==24);
        ship.id=2;
        Totals* outer=totals();
        {
            Frame inner(account(ship),&ship,true,now);
            totals()->nodes=100000;
            assert(defer(&ship) && !defer(&u));
        }
        assert(outer==totals() && !defer(&u));
        u.scan();
        assert(totals()->calls==256 && totals()->deferred);
        assert(probe(u,tiles+2,0,&turns,8)); // urgent paths remain legal
    }
    assert(!current());
    for(int allowance:{2,4,8}){
        round(7+allowance);
        Frame scope(account(u),&u,true,now);
        assert(totals()->allowance==allowance);
        totals()->calls=256*allowance;
        assert(defer(&u)==(allowance<8));
    }
    assert(GC.log.size()==4 && GC.log.front().find("longest=test")!=std::string::npos);
    {
        Frame scope(account(u),&u,true,now);
        Section section("reset");
        clear(); // map reset during a mission
        assert(!account(u));
    }
    round(21);
    assert(records.empty() && retries.empty() && GC.log.size()==4);
    clear();
    SmartUnits::enabled=false;
    assert(!account(u) && !planning(0));
    SmartUnits::enabled=true;
    {
        Frame scope(planning(0),nullptr,false,now);
        Section section("ArmyPlanning");
    }
    round(22);
    assert(GC.log.back().find("role=ARMY")!=std::string::npos);
    assert(GC.log.back().find("longest=ArmyPlanning")!=std::string::npos);
    puts("PASS city approaches 64 -> 16, landing, cache, nested decisions, retry and diagnostics");
}
