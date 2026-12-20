#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>
#include "UnitWork.h"
#include "SmartPath.h"
#include "PersistentAIPlans.h"
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define OutputDebugString(x)
enum { NO_TEAM=-1, NO_UNIT=-1, MISSION_CLAIM_TERRITORY=13, MISSIONAI_CLAIM_TERRITORY, MISSION_HEAL };
#define FAssert(x) assert(x)
#define foreach_(decl,range) for(decl : range)
enum { DOMAIN_LAND,DOMAIN_SEA,UNITAI_GENERAL,UNITAI_SETTLER_SEA,UNITAI_SETTLE,UNITAI_HEALER,
       MOVE_IGNORE_DANGER,MOVE_AVOID_ENEMY_UNITS,MISSION_MOVE_TO,MISSION_SKIP,MISSIONAI_HEAL_SUPPORT,
       DANGER_RANGE=4 };
int paths, floods, checks, medics, saves, hits, lastLimit, epoch;
int stepDistance(int x,int,int a,int){return abs(x-a);}
struct CvCity;
struct CvPlot {
    int x=0,risk=0,heal=2,turns=0,region=0,owner=0,step=-1;
    bool enemy=false,connected=true,legal=true,escape=false,unsafe=false;
    CvCity* city=nullptr;
    int getX()const{return x;}
    int getY()const{return 0;}
    int getArea()const{return region;}
    int getOwner()const{return owner;}
    int getTotalTurnDamage(const CvSelectionGroup*)const{return 0;}
    int getNumVisibleAdjacentEnemyDefenders(const CvUnit*)const{return 0;}
    int getTeam()const{return owner;}
    bool isCity(bool=false)const{return city!=nullptr;}
    bool isNPC()const{return false;}
    int getNumDefenders(int)const{return 2;}
    bool isVisibleEnemyUnit(const CvUnit*)const{return enemy;}
    CvCity* getPlotCity()const{return city;}
    std::vector<CvPlot*> rect(int,int)const;
} tiles[64];
struct CvCity {
    int x=0,airlift=0;
    CvPlot* plot()const{return tiles+x;}
    int getID()const{return x;}
    int getOwner()const{return plot()->owner;}
    int getTeam()const{return getOwner();}
    int getMaxAirlift()const{return airlift;}
    int getPopulation()const{return 5;}
    int area()const{return plot()->region;}
} towns[64];
struct CvPlayerAI {
    typedef std::vector<CvCity*>::const_iterator city_iterator;
    std::vector<CvCity*> list;
    city_iterator beginCities()const{return list.begin();}
    city_iterator endCities()const{return list.end();}
    const std::vector<CvCity*>& cities()const{return list;}
    bool isAtWar(int)const{return false;}
    bool AI_isPrimaryArea(int a)const{return a==0;}
    int AI_totalAreaUnitAIs(int,int)const{return 0;}
    int AI_getPlotDanger(const CvPlot* p)const{if(p->city)++checks;return p->risk;}
    bool AI_getAnyPlotDanger(const CvPlot* p,int)const{return p->risk>0;}
    int AI_getAttitudeWeight(int)const{return 0;}
} player;
using CvPlayer=CvPlayerAI;
#define GET_PLAYER(x) player
#define GET_TEAM(x) player
std::vector<CvPlot*> CvPlot::rect(int r,int)const{
    std::vector<CvPlot*> found;
    for(auto* c:player.list)if(abs(c->x-x)<=r)found.push_back(c->plot());
    return found;
}
struct Map {
    Map& getMap(){return *this;}
    int getGridWidth()const{return 64;}
    int getGridHeight()const{return 1;}
    bool isWrapX()const{return false;}
    bool isWrapY()const{return false;}
    CvPlot* plotByIndex(int i){return tiles+i;}
} GC;
#include "SmartSectors.inl"
struct CvUnit {
    int speed=1;
    bool hurt=false;
    int maxMoves()const{return speed;}
    int getDamage()const{return hurt?20:0;}
    int getMaxHP()const{return 100;}
    bool hasMoved()const{return false;}
    bool isAlwaysHeal()const{return false;}
    CvPlot* plot()const{return tiles;}
    int healTurns(const CvPlot* p)const{return p->heal;}
    void joinGroup(void*){}
    CvSelectionGroup* getGroup(){return nullptr;}
};
struct CvSelectionGroup {
    int dest=-1,flags=-1,left=1;
    bool defender=true,invisible=false;
    std::vector<CvUnit*> members;
    const std::vector<CvUnit*>& units()const{return members;}
    int getNumUnits()const{return (int)members.size();}
    bool canDefend()const{return defender;}
    bool canMoveAllTerrain()const{return false;}
    bool alwaysInvisible()const{return invisible;}
    int movesLeft()const{return left;}
    CvPlot* getPathFirstPlot()const{return tiles+1;}
    void pushMission(int mission,int=-1,int=-1,int=0,bool=false,bool=false,int=0,CvPlot* =nullptr){
        dest=0;flags=mission;
    }
    bool pushMissionInternal(int,int x,int,int mode=0,bool=false,bool=false,int=0,const CvPlot* =nullptr){
        dest=x;flags=mode;return true;
    }
};
struct CvReachablePlotSet {
    CvReachablePlotSet(const CvSelectionGroup*,int,int r){if(r>=0)++floods;}
    void Populate(int){++floods;}
    int find(CvPlot* p)const{return p->connected?1:0;}
    int end()const{return 0;}
};
namespace SmartPath {
    bool enabled=true;
    Dispatch::Index index;
    bool use(const CvUnit&){return enabled;}
    const Dispatch::Index& citiesOf(int){return index;}
    bool connected(const CvSelectionGroup&,const CvPlot& p,bool){return p.connected;}
}
namespace TurnIndexes {
    bool mapEnabled=true;
    int stamp(int,int,int,int){return epoch;}
}
namespace Support {
    bool enabled=true;
    bool use(int){return enabled;}
    bool use(const CvUnit&){return false;}
    bool shelter(CvUnit&){return false;}
    bool requestTreatment(const CvUnit&){++medics;return true;}
}
namespace Rescue {
    bool stranded=false;
    bool post(CvUnit&){return stranded;}
}
namespace AIPlans {bool enabled=true;}
struct CvUnitAI : CvUnit {
    CvSelectionGroup group;
    CvPlot* end=nullptr;
    bool canHeal(CvPlot* p)const{return hurt && p->heal!=0;}
    bool isHuman()const{return false;}
    bool canClaimTerritory(CvPlot*)const{return false;}
    int getLeaderUnitType()const{return NO_UNIT;}
    int healRate(CvPlot*)const{return 0;}
    bool AI_safety(int){return false;}
    bool AI_heal(int=0,int=MAX_INT);
    AIPlans::Plan m_plan;
    int getX()const{return 0;}
    int getY()const{return 0;}
    int getOwner()const{return 0;}
    int getTeam()const{return 0;}
    int getArea()const{return 0;}
    int area()const{return 0;}
    int getDomainType()const{return DOMAIN_LAND;}
    int AI_getUnitAIType()const{return -1;}
    bool AI_isAwaitingContract()const{return false;}
    bool isHurt()const{return hurt;}
    bool isAutomated()const{return false;}
    bool isCargo()const{return false;}
    int healTurns(const CvPlot* p)const{return p->heal;}
    bool exposedToDanger(const CvPlot* p,int)const{return p->unsafe;}
    bool canMove()const{return true;}
    bool canEnterPlot(const CvPlot* p)const{return !p->enemy;}
    bool AI_plotValid(const CvPlot*)const{return true;}
    bool canDefend()const{return group.defender;}
    bool atPlot(const CvPlot* p)const{return p==plot();}
    CvPlot* plot()const{return tiles;}
    CvSelectionGroup* getGroup(){return &group;}
    void joinGroup(void*){}
    int AI_searchRange(int n)const{return n>=25?25:(n+1)*2;}
    bool generatePath(const CvPlot* p,int flags,bool,int* turns,int limit=MAX_INT){
        ++paths;lastLimit=limit;
        if(!p->legal || !p->connected || (p->escape && flags!=MOVE_IGNORE_DANGER))return false;
        end=tiles+(p->step<0?p->x:p->step);
        *turns=p->turns;
        return p->turns<=limit;
    }
    CvPlot* getPathEndTurnPlot()const{return end;}
    CvPlot* AI_planTarget(AIPlans::Kind,int){return tiles+m_plan.target;}
    void AI_recordPlan(AIPlans::Kind kind,const CvPlot* p,int id,int policy){
        ++saves;m_plan.kind=kind;m_plan.target=p->x;m_plan.object=id;m_plan.policy=policy;
    }
    void AI_acceptPlan(AIPlans::Kind){++hits;}
    bool AI_retreatToCity(bool=false,bool=false,int=MAX_INT);
    bool AI_moveIntoNearestOwnedCity();
    bool AI_moveIntoCity(int,bool=false);
    CvPlot* AI_findRefuge(bool,bool,int,int,bool,int&,const CvPlot*&);
} unit;
#ifndef BEFORE
#include "Retreat.inl"
#endif
#include "methods.inc"
long long clockTick(){static long long t;return ++t;}
void start(int count){
    unit=CvUnitAI();
    unit.group.members.push_back(&unit);
    SmartPath::index.clear();
    player.list.clear();
    paths=floods=checks=medics=saves=hits=0;
    Rescue::stranded=false;
    Support::enabled=SmartPath::enabled=AIPlans::enabled=TurnIndexes::mapEnabled=true;
    ++epoch;
    for(int i=0;i<64;++i){
        auto& p=tiles[i];p=CvPlot();p.x=i;p.turns=i-1;
        towns[i]=CvCity();towns[i].x=i;
        if(i>0 && i<=count){
            p.city=towns+i;player.list.push_back(p.city);SmartPath::index.add(i,i,0);
        }
    }
}
#ifndef BEFORE
// Exhaustive reference. No index, early stop, cache or shrinking path budget.
void compare(){
    std::mt19937 random(3927);
    for(int n=0;n<10000;++n){
        start(32);
        unit.hurt=random()%2;
        unit.group.defender=random()%2;
        unit.speed=(n%2?60:1);
        unit.group.left=random()%(unit.speed+1);
        tiles[0].risk=random()%2?0:5;
        const bool primary=random()%2,airlift=random()%2;
        const int limit=random()%2?MAX_INT:int(random()%7);
        const bool treat=unit.hurt && !tiles[0].risk;
        int rank=4,expected=-1;
        long long best=0;
        for(int i=1;i<=32;++i){
            CvPlot& p=tiles[i];
            p.legal=random()%4!=0;p.escape=random()%3==0;
            p.connected=random()%4!=0;p.enemy=random()%8==0;
            p.risk=random()%3==0?4:0;p.region=random()%2;
            p.turns=SmartPath::earliestTurn(i,unit.group.left,unit.speed)+random()%8;
            p.heal=random()%9;
            towns[i].airlift=random()%2;
            if(!p.legal || !p.connected || p.enemy || i>unit.AI_searchRange(limit)
               || p.turns>limit || (primary && p.region) || (airlift && !towns[i].airlift))continue;
            int r=p.escape ? (p.turns<=1?2:3) : int(p.risk && (!unit.group.defender || treat));
            long long value=(long long)p.turns+(treat?(p.heal?p.heal:MAX_INT):0);
            if(r<rank || (r==rank && value<best)){
                rank=r;best=value;expected=i;
            }
        }
        assert(unit.AI_retreatToCity(primary,airlift,limit)==(expected>=0));
        assert(unit.group.dest==expected);
    }
    puts("PASS 10000 exhaustive comparisons, one and sixty movement points");
}
#endif
int main(){
    start(20);
    for(int i=0;i<100;++i)assert(unit.AI_retreatToCity() && unit.group.dest==1);
    printf("100 retreats, 20 cities: paths=%d reachability requests=%d\n",paths,floods);
#ifdef BEFORE
    assert(paths==2000 && floods==100);
#else
    assert(paths==100 && !floods);
#endif
    start(40);
    for(int i=0;i<100;++i)assert(unit.AI_moveIntoNearestOwnedCity() && unit.group.dest==1);
    printf("100 nearest-city calls, 40 cities: paths=%d\n",paths);
#ifdef BEFORE
    assert(paths==4000);
#else
    assert(paths==100);
#endif
    start(10);
    for(int i=1;i<=10;++i)tiles[i].legal=false;
    UnitWork::Totals totals;
    {
        UnitWork::Frame frame(&totals,&unit,true,clockTick);
        assert(!unit.AI_retreatToCity(true));
        const int first=paths;
        assert(!unit.AI_retreatToCity());
        printf("unreachable primary then general: first=%d additional=%d floods=%d\n",first,paths-first,floods);
#ifndef BEFORE
        assert(first==20 && paths==first && !floods);
        frame.invalidate();tiles[1].legal=true;
        assert(unit.AI_retreatToCity() && paths==first+1);
#endif
    }
#ifndef BEFORE
    start(3);
    unit.hurt=true;tiles[1].heal=8;tiles[2].heal=2;
    assert(unit.AI_retreatToCity() && unit.group.dest==2);
    assert(unit.AI_moveIntoCity(1) && unit.group.dest==2);
    tiles[0].risk=5;
    assert(unit.AI_retreatToCity() && unit.group.dest==1);
    tiles[0].risk=0;tiles[2].heal=0;tiles[1].heal=MAX_INT;
    assert(unit.AI_retreatToCity() && unit.group.dest==3);
    start(3);
    tiles[1].turns=5;tiles[2].turns=2;tiles[3].turns=3;
    assert(unit.AI_retreatToCity() && unit.group.dest==2 && lastLimit==4 && paths==2);
    start(4);
    tiles[1].turns=3;tiles[2].turns=2;tiles[3].turns=2;
    assert(!unit.AI_retreatToCity(false,false,1) && lastLimit==1);
    start(3);
    unit.group.defender=false;tiles[1].risk=5;
    assert(unit.AI_retreatToCity() && unit.group.dest==2 && checks==2);
    assert(unit.AI_retreatToCity() && checks==2);
    ++epoch;tiles[1].risk=0;
    assert(unit.AI_retreatToCity() && unit.group.dest==1 && checks==3);
    Refuge::clear();assert(unit.AI_retreatToCity() && checks==4);
    start(3);
    tiles[1].connected=false;tiles[2].enemy=true;tiles[3].region=1;
    assert(!unit.AI_retreatToCity(true) && !paths);
    assert(unit.AI_retreatToCity() && unit.group.dest==3 && paths==1);
    towns[3].airlift=1;
    assert(unit.AI_retreatToCity(false,true) && unit.group.dest==3);
    start(2);
    tiles[1].escape=tiles[2].escape=true;
    unit.group.invisible=true;assert(!unit.AI_retreatToCity());
    unit.group.invisible=false;
    assert(unit.AI_retreatToCity() && unit.group.flags==MOVE_IGNORE_DANGER);
    start(3);
    tiles[1].step=10;tiles[10].unsafe=true;tiles[2].step=11;
    assert(unit.AI_retreatToCity() && unit.group.dest==11 && saves==1);
    assert(unit.AI_retreatToCity() && hits==1);
    tiles[2].owner=1;
    assert(unit.AI_retreatToCity() && unit.group.dest==3);
    start(0);
    unit.hurt=true;Rescue::stranded=true;
    assert(!unit.AI_retreatToCity(true));
    assert(unit.AI_retreatToCity() && !medics);
    Rescue::stranded=false;assert(!unit.AI_retreatToCity() && medics==1);
    tiles[0].risk=1;assert(!unit.AI_retreatToCity() && medics==1);
    start(20);SmartPath::enabled=false;
    assert(unit.AI_retreatToCity() && paths==20 && floods==1);
    start(3);Support::enabled=false;unit.hurt=true;tiles[1].heal=9;
    assert(unit.AI_retreatToCity() && unit.group.dest==1);
    start(2);
    TurnIndexes::mapEnabled=false;unit.group.defender=false;
    assert(unit.AI_retreatToCity() && unit.AI_retreatToCity() && checks==2);
    start(2);
    AIPlans::enabled=false;tiles[1].step=10;
    assert(unit.AI_retreatToCity() && saves==0);
    start(2);tiles[1].legal=false;tiles[2].region=1;
    {
        UnitWork::Frame frame(&totals,&unit,true,clockTick);
        assert(!unit.AI_retreatToCity(true));
        assert(unit.AI_retreatToCity() && unit.group.dest==2);
    }
    start(3);unit.hurt=true;tiles[0].heal=MAX_INT;
    tiles[1].heal=9;tiles[2].heal=1;tiles[3].heal=3;
    assert(unit.AI_heal() && unit.group.dest==2);
    start(0);unit.hurt=true;tiles[0].city=towns;tiles[0].heal=MAX_INT;
    assert(!unit.AI_heal() && medics==1 && unit.group.dest<0);
    tiles[0].risk=2;
    assert(!unit.AI_heal() && medics==1 && unit.group.dest<0);
    tiles[0].risk=0;
    tiles[0].heal=2;
    assert(unit.AI_heal() && unit.group.flags==MISSION_HEAL && !paths);
    start(3);unit.hurt=true;tiles[1].risk=2;
    assert(unit.AI_moveIntoNearestOwnedCity() && unit.group.dest==2);
    compare();
    puts("PASS route bounds, danger, treatment, transport, persistence and fallback");
#endif
}
