#include <algorithm>
#include <cassert>
#include <cstdio>
#include <vector>
#include "SmartTransport.h"
#define foreach_(decl, range) for(decl : range)
enum { ACTIVITY_AWAKE, ACTIVITY_HOLD, MAX_PC_PLAYERS=4, DOMAIN_LAND=1, DOMAIN_SEA, MISSION_SKIP, MISSION_MOVE_TO_UNIT,
       MISSIONAI_PICKUP, GAMEOPTION_COMBAT_SIZE_MATTERS, NO_UNITAI=-1, NO_MISSIONAI=-1 };
typedef int PlayerTypes;
typedef int UnitAITypes;
struct CvPlot {
    std::vector<CvPlot*> links;
    int id=0;
    bool sea=false,enemy=false;
    int getX()const{return id;}
    int getY()const{return 0;}
    bool isCoastalLand()const{return !sea && !links.empty();}
    bool isWater()const{return sea;}
    bool isVisibleEnemyUnit(const CvUnit*)const{return enemy;}
    const std::vector<CvPlot*>& adjacent()const{return links;}
} p[4];
struct CvSelectionGroup {
    int id,ships=0,skips=0,checks=0,space=3,size=1;
    const CvUnit* mission=NULL;
    bool refuse=false,stranded=true;
    int getOwner()const{return 1;}
    int getID()const{return id;}
    const CvUnit* getHeadUnit()const;
    int getActivityType()const{return ACTIVITY_HOLD;}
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
} groups[4];
struct CvUnit {
    int id=0,role=1,tile=0;
    bool cargo=false,dead=false;
    int getOwner()const{return 1;}
    int getGroupID()const{return id;}
    int getID()const{return id;}
    int getDomainType()const{return tile?DOMAIN_SEA:DOMAIN_LAND;}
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
const CvUnit* CvSelectionGroup::getHeadUnit()const{return &passenger;}
struct Engine {
    Engine& getMap(){return *this;}
    int numPlots()const{return 4;}
    int plotNum(int x,int)const{return x;}
    CvPlot* plotByIndex(int i){return p+i;}
    bool danger=false,human=false,sm=false;
    int turn=0,dangerChecks=0;
    Engine& getGame(){return *this;}
    int getGameTurn()const{return turn;}
    bool isOption(int)const{return sm;}
    bool isHumanPlayer(bool)const{return human;}
    bool AI_getAnyPlotDanger(CvPlot*,int){++dangerChecks;return danger;}
    CvUnit* getUnit(int id){return id==passenger.id?&passenger:NULL;}
    CvSelectionGroup* getSelectionGroup(int id){return groups+id;}
} GC;
#define GET_PLAYER(x) GC
namespace SmartPath {
    bool use(const CvUnit&){return true;}
    bool connected(const CvSelectionGroup&,const CvPlot& to){return to.id==1;}
}
struct CvUnitAI: CvUnit {
    int paths=0;
    bool atPlot(CvPlot* q)const{return q==plot();}
    bool generatePath(CvPlot* q,int,bool,int* turns,int limit){
        assert(q->id==1);
        ++paths;*turns=3;return limit>=3;
    }
    bool AI_answerRescue(int,int);
};
#include "SmartTransport.inl"
int main(){
    using namespace Rescue;
    for(int i=0;i<4;i++){p[i].id=groups[i].id=i;p[i].sea=i>0;}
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
    puts("PASS request lifetime, danger, stale groups, cancellation, capacity, pickup reservation and disconnected water");
}
