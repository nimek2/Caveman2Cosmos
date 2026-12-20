#include <algorithm>
#include <cstdlib>
#include <cassert>
#include <cstdio>
#include <vector>
#include "SmartTransport.h"
#define foreach_(decl, range) for(decl : range)
enum { ACTIVITY_AWAKE, ACTIVITY_HOLD, MAX_PC_PLAYERS=4, DOMAIN_LAND=1, DOMAIN_SEA, MISSION_SKIP, MISSION_MOVE_TO_UNIT,
       MISSIONAI_PICKUP, GAMEOPTION_COMBAT_SIZE_MATTERS, NO_UNITAI=-1, NO_MISSIONAI=-1 };
enum {UNITAI_SETTLER_SEA=31,UNITAI_ASSAULT_SEA,UNITAI_CITY_COUNTER,UNITAI_CITY_SPECIAL,UNITAI_CITY_DEFENSE};
typedef int PlayerTypes;
typedef int BuildTypes;
typedef int UnitAITypes;
struct CvPlot {
    std::vector<CvPlot*> links;
    int id=0;
    bool sea=false,enemy=false;
    int getX()const{return id;}
    bool isCity(bool)const{return false;}
    int getArea()const{return 0;}
    int getY()const{return 0;}
    bool isCoastalLand()const{return !sea && !links.empty();}
    bool isWater()const{return sea;}
    bool isVisibleEnemyUnit(const CvUnit*)const{return enemy;}
    const std::vector<CvPlot*>& adjacent()const{return links;}
} p[48];
struct CvSelectionGroup {
    int id,ships=0,skips=0,checks=0,space=3,size=1;
    const CvUnit* mission=NULL;
    bool refuse=false,stranded=true;
    int getOwner()const{return 1;}
    int getID()const{return id;}
    const CvUnit* getHeadUnit()const;
    bool busy=false,moved=false;
    bool isBusy()const{return busy;}
    bool isCargoBusy()const{return false;}
    bool hasCargo()const{return false;}
    bool hasMoved()const{return moved;}
    bool canAllMove()const{return true;}
    bool canMoveAllTerrain()const{return false;}
    int getActivityType()const{return id?ACTIVITY_AWAKE:ACTIVITY_HOLD;}
    int getNumUnits()const{return size;}
    int getNumUnitCargoVolumeTotal()const{return 100*size;}
    std::vector<CvUnit*> members;
    const std::vector<CvUnit*>& units()const{return members;}
    int getLengthMissionQueue()const{return mission!=NULL;}
    int AI_getMissionAIType()const{return mission?MISSIONAI_PICKUP:NO_MISSIONAI;}
    const CvUnit* AI_getMissionAIUnit()const{return mission;}
    void pushMission(int){++skips;}
    bool isStranded(){++checks;return stranded;}
    void invalidateIsStrandedCache(){}
    bool pushMissionInternal(int type,int,int,int,bool,bool,int ai,const void*,const CvUnit* u){
        assert(type==MISSION_MOVE_TO_UNIT && ai==MISSIONAI_PICKUP);
        if(refuse)return false;
        mission=u; ++ships;
        return true;
    }
} groups[5];
struct CvUnit {
    int id=0,role=1,tile=0;
    bool cargo=false,dead=false;
    int getOwner()const{return 1;}
    int getGroupID()const{return id;}
    int getID()const{return id;}
    bool land=false,reachable=true,build=true,defend=true;
    mutable int bids=0;
    int getDomainType()const{return tile && !land?DOMAIN_SEA:DOMAIN_LAND;}
    bool canBuildRoute()const{return build;}
    bool canBuild(const CvPlot*,int)const{return build;}
    bool canDefend()const{return defend;}
    int getArea()const{return 0;}
    bool atPlot(const CvPlot* q)const{return plot()==q;}
    bool generatePath(const CvPlot*,int,bool,int* t,int limit)const{
        ++bids;*t=1;return reachable && limit>=1;
    }
    int special=0;
    int getSpecialUnitType()const{return special;}
    int cargoSpaceAvailable(int type,int)const{return type==special?getGroup()->space:0;}
    int AI_getUnitAIType()const{return role;}
    int getX()const{return tile;}
    int getY()const{return 0;}
    CvPlot* plot()const{return p+tile;}
    CvSelectionGroup* getGroup()const{return groups+id;}
    bool isNPC()const{return false;}
    bool isAutomated()const{return false;}
    bool isCargo()const{return cargo;}
    bool isDelayedDeath()const{return dead;}
    bool isGroupHead()const{return true;}
} passenger;
const CvUnit* CvSelectionGroup::getHeadUnit()const{return members.empty()?NULL:members.front();}
struct Engine {
    Engine& getMap(){return *this;}
    int getGridWidth()const{return numPlots();}
    int getGridHeight()const{return 1;}
    bool isWrapX()const{return false;}
    bool isWrapY()const{return false;}
    int numPlots()const{return 48;}
    int plotNum(int x,int)const{return x;}
    CvPlot* plotByIndex(int i){return p+i;}
    bool danger=false,human=false,sm=false;
    int turn=0,dangerChecks=0;
    Engine& getGame(){return *this;}
    int getGameTurn()const{return turn;}
    bool isOption(int)const{return sm;}
    bool isHumanPlayer(bool)const{return human;}
    bool AI_getAnyPlotDanger(CvPlot*,int){++dangerChecks;return danger;}
    std::vector<CvSelectionGroup*> fleet;
    const std::vector<CvSelectionGroup*>& groups()const{return fleet;}
    CvUnit* getUnit(int id){return ::groups[id].members.empty()?NULL : ::groups[id].members.front();}
    CvSelectionGroup* getSelectionGroup(int id){return ::groups+id;}
} GC;
#define GET_PLAYER(x) GC
int stepDistance(int x,int,int a,int){return abs(x-a);}
#include "SmartSectors.inl"
namespace SmartPath {
    bool use(const CvUnit&){return true;}
    bool workArea(const CvUnit&,const CvPlot&,bool accepted){return accepted;}
    bool connected(const CvSelectionGroup&,const CvPlot& to){return to.id==1 || to.id==36;}
}
struct CvUnitAI: CvUnit {
    int paths=0;
    bool atPlot(CvPlot* q)const{return q==plot();}
    bool generatePath(CvPlot* q,int,bool,int* turns,int limit){
        assert(q->id==1 || q->id==36);
        ++paths;*turns=3;return limit>=3;
    }
    bool AI_answerRescue(int,int);
};
#include "SmartDispatch.inl"
#include "SmartTransport.inl"
int main(){
    using namespace Rescue;
    for(int i=0;i<5;i++)groups[i].id=i;
    for(int i=0;i<48;i++){p[i].id=i;p[i].sea=i>0;}
    p[0].links={p+2,p+1};
    CvUnitAI boat,other;
    boat.id=1;other.id=2;boat.tile=other.tile=3;
    groups[0].members={&passenger};
    groups[1].members={&boat};groups[2].members={&other};
    assert(!post(passenger));
    beginRound(true);GC.human=true;assert(!post(passenger));GC.human=false;
    assert(!boat.AI_answerRescue(-1,5) && !boat.paths);
    assert(post(passenger));
    for(int t=1;t<=3;t++){
        GC.turn=t;beginRound(true);assert(wait(passenger));
    }
    assert(groups[0].checks==1 && groups[0].skips==4);
    GC.turn=4;beginRound(true);assert(!wait(passenger));
    assert(post(passenger));
    assert(!boat.AI_answerRescue(4,5) && !boat.paths);
    groups[1].space=0;assert(!boat.AI_answerRescue(-1,5) && !boat.paths);
    groups[1].space=3;GC.sm=true;assert(!boat.AI_answerRescue(-1,5) && !boat.paths);
    groups[1].members.push_back(&other);
    groups[1].space=60;groups[2].space=60;
    assert(!carrier(groups[1],passenger));
    groups[2].space=100;assert(carrier(groups[1],passenger)==&other);
    other.special=1;assert(!carrier(groups[1],passenger));other.special=0;
    groups[1].members.pop_back();groups[1].space=groups[2].space=3;
    GC.sm=false;assert(!boat.AI_answerRescue(-1,1) && boat.paths==1);
    assert(boat.AI_answerRescue(-1,5) && pickupPlot(groups[1],passenger)==p+1);
    p[1].enemy=true;assert(!pickupPlot(groups[1],passenger));p[1].enemy=false;
    GC.dangerChecks=0;
    assert(!other.AI_answerRescue(-1,5) && !other.paths && !GC.dangerChecks);
    assert(wait(passenger));
    changed();changed();int checks=groups[0].checks;
    assert(wait(passenger) && wait(passenger) && groups[0].checks==checks+1);
    assert(pickupPlot(groups[1],passenger)==p+1);
    groups[1].mission=NULL;assert(!wait(passenger));
    assert(post(passenger));GC.danger=true;assert(!wait(passenger));GC.danger=false;
    assert(post(passenger));changed();groups[0].stranded=false;
    assert(!wait(passenger));groups[0].stranded=true;
    assert(post(passenger));passenger.dead=true;assert(!boat.AI_answerRescue(-1,5));
    passenger.dead=false;assert(requests[1].empty());
    assert(post(passenger));groups[0].size=2;assert(!wait(passenger));
    assert(post(passenger));groups[1].refuse=true;assert(!boat.AI_answerRescue(-1,5));
    assert(requests[1].empty());assert(post(passenger));
    reset();assert(requests[1].empty() && !enabled);
    // The farthest ship activates first. Only the nearest compatible
    // idle ship should get a pickup mission. A probe is not a reservation.
    CvUnitAI middle;
    middle.id=3;middle.tile=17;groups[3].members={&middle};
    boat.tile=38;other.tile=3;boat.paths=0;groups[1].refuse=false;
    boat.role=middle.role=UNITAI_ASSAULT_SEA;other.role=UNITAI_SETTLER_SEA;
    GC.fleet={groups+1,groups+3,groups+2};
    Dispatch::reset();beginRound(true);
    assert(post(passenger));
    assert(!boat.AI_answerRescue(-1,12) && !boat.paths && other.bids==1);
    assert(Dispatch::preferred(other,Dispatch::PICKUP)==passenger.id);
    assert(!middle.AI_answerRescue(-1,12) && !middle.paths && !middle.bids);
    assert(requests[1][0].ship==-1 && other.AI_answerRescue(-1,12));
    assert(requests[1][0].ship==2 && groups[2].mission==&passenger);
    groups[2].mission=NULL;
    assert(!wait(passenger) && locations[1].empty());
    Dispatch::reset();other.reachable=false;
    assert(post(passenger) && !boat.AI_answerRescue(-1,12) && middle.bids==1);
    assert(middle.AI_answerRescue(-1,12) && groups[3].mission==&passenger);
    groups[3].mission=NULL;other.reachable=true;
    // A closer request has a higher unit ID and a smaller group.
    CvUnit second;second.id=4;second.land=true;second.tile=35;
    p[35].sea=false;p[35].links={p+36};groups[4].members={&second};
    Dispatch::reset();assert(post(passenger) && post(second));
    assert(boat.AI_answerRescue(-1,12) && groups[1].mission==&second && boat.paths==1);
    reset();groups[1].mission=NULL;
    // Shared policy used by worker build, route and garrison callers.
    boat.land=other.land=middle.land=true;boat.role=other.role=1;
    GC.fleet={groups+1,groups+2};
    Dispatch::reset();
    assert(Dispatch::defer(boat,p[1],Dispatch::WORK,0,5,7));
    assert(!Dispatch::defer(other,p[1],Dispatch::WORK,0,5,7));
    assert(!Dispatch::defer(boat,p[2],Dispatch::WORK,0,5,7));
    Dispatch::beginRound();
    assert(!Dispatch::defer(boat,p[1],Dispatch::WORK,0,5,7));
    Dispatch::beginRound();other.build=false;
    assert(!Dispatch::defer(boat,p[1],Dispatch::WORK,0,5));
    other.build=true;other.defend=false;
    assert(!Dispatch::defer(boat,p[1],Dispatch::GUARD,0,5));
    other.defend=true;assert(Dispatch::defer(boat,p[1],Dispatch::GUARD,0,5));
    groups[2].busy=true;assert(!Dispatch::defer(boat,p[1],Dispatch::GUARD,0,5));
    groups[2].busy=false;other.reachable=false;
    assert(!Dispatch::defer(boat,p[1],Dispatch::WORK,0,5,7));
    other.reachable=true;other.role=4;
    assert(!Dispatch::defer(boat,p[1],Dispatch::WORK,0,5,7));
    Dispatch::changed(other);
    Dispatch::beginRound();
    Dispatch::census(Dispatch::rosters[1],1);
    assert(Dispatch::rosters[1].heads.at(other.id).role==Dispatch::role(other));
    other.tile=24;
    Dispatch::changed(other);
    Dispatch::census(Dispatch::rosters[1],1);
    assert(Dispatch::rosters[1].heads.at(other.id).x==24);
    Dispatch::forget(1);
    assert(!Dispatch::rosters[1].ready && Dispatch::rosters[1].heads.empty());
    puts("PASS two-way 38/17/3 ship dispatch, unreachable peer, nearby pickup, work, defense and unserved fallback");
    puts("PASS request lifetime, danger, stale groups, cancellation, capacity, pickup reservation and disconnected water");
}
