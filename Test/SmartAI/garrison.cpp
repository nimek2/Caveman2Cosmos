#include <algorithm>
#include <cstdlib>
#include <cassert>
#include <climits>
#include <cstdio>
#include <vector>
#include "SmartGarrison.h"
typedef int PlayerTypes;
typedef int MissionAITypes;
enum { NO_IMPROVEMENT=-1, MAX_PC_PLAYERS=4, DOMAIN_LAND=1, MISSIONAI_GUARD_CITY,
       MISSIONAI_GUARD_BONUS, MISSION_MOVE_TO, PUF_isUnitAIType, PUF_isCityAIType, UNITAI_CITY_DEFENSE };
struct CvCity {
    int need=1;
    int bonus=1, growth=0, surplus=0, military=0;
    int happyLevel()const{return 5+surplus;}
    int unhappyLevel(int extra=0)const{return (happy?5:6)+extra;}
    int getMilitaryHappinessUnits()const{return military;}
    int getFoodTurnsLeft()const{return growth;}
    int foodDifference()const{return growth>0;}
    bool isFoodProduction()const{return false;}
    bool AI_isEmphasizeAvoidGrowth()const{return false;}
    bool happy=true, urgent=false;
    bool AI_isDefended()const{return need==0;}
    bool AI_isAdequateHappinessMilitary()const{return happy;}
    bool AI_isDanger()const{return urgent;}
    int AI_minDefenders()const{return need;}
    int AI_neededDefenders()const{return need;}
} cities[2];
struct CvImprovementInfo {
    bool isMilitaryStructure()const{return true;}
    bool isUpgradeRequiresFortify()const{return false;}
};
struct CvPlot {
    CvCity* city=NULL;
    int id,owner=1,imp=-1,have=0,incoming=0,turns=1;
    int getX()const{return id;}
    int getY()const{return 0;}
    int getOwner()const{return owner;}
    int getImprovementType()const{return imp;}
    bool isCity(bool forts=false)const{return city!=NULL || (forts && imp>=0);}
    CvCity* getPlotCity()const{return city;}
    int plotCount(int,int,int,const void*,int)const{return have;}
    int getNumDefenders(int)const{return have;}
    bool isVisibleEnemyUnit(const void*)const{return false;}
    int area()const{return 0;}
} plots[6];
struct CvSelectionGroup {
    int getID()const{return 1;}
    int getNumUnits()const{return 1;}
    const CvPlot* plot()const{return plots;}
    const CvPlot* target=NULL;
    bool canDefend()const{return true;}
    bool canMoveAllTerrain()const{return false;}
    CvUnit* chosen=NULL;
    CvUnit* AI_ejectBestDefender(CvPlot*){return chosen;}
    bool pushMissionInternal(int,int,int,int,bool,bool,int,const CvPlot* p){target=p;return true;}
} group;
struct Engine {
    CvImprovementInfo imp;
    Engine& getMap(){return *this;}
    int getGridWidth()const{return numPlots();}
    int getGridHeight()const{return 1;}
    bool isWrapX()const{return false;}
    bool isWrapY()const{return false;}
    const CvImprovementInfo& getImprovementInfo(int){return imp;}
    int plotNum(int x,int)const{return x;}
    int numPlots()const{return 6;}
    CvPlot* plotByIndex(int i){return plots+i;}
    bool isHumanPlayer(bool)const{return false;}
    CvUnit* getUnit(int){return NULL;}
    CvSelectionGroup* getSelectionGroup(int){return &group;}
    int getHappyPerMilitaryUnit()const{return cities[0].bonus;}
    int AI_getPlotDanger(CvPlot*,int){return 0;}
    int AI_plotTargetMissionAIs(CvPlot* p,int,CvSelectionGroup*){return p->incoming;}
} GC;
#define GET_PLAYER(x) ((void)(x), GC)
int stepDistance(int x,int,int a,int){return abs(x-a);}
#include "SmartSectors.inl"
struct CvUnit {
    int getID()const{return 1;}
    bool isMilitaryHappiness()const{return true;}
    bool isDelayedDeath()const{return false;}
    bool atPlot(const CvPlot* p)const{return p==plots;}
    bool isNPC()const{return false;}
    bool isAutomated()const{return false;}
    bool isCargo()const{return false;}
    int getOwner()const{return 1;}
    int getDomainType()const{return DOMAIN_LAND;}
    CvSelectionGroup* getGroup()const{return &group;}
    void joinGroup(CvSelectionGroup*){}
};
namespace SmartPath {
    bool use(const CvUnit&){return false;}
    bool connected(const CvSelectionGroup&,const CvPlot&){return true;}
}
namespace Dispatch {
    int preferred(const CvUnit&,Duty){return -1;}
    bool defer(const CvUnit&,const CvPlot&,Duty,int,int,int,const CvUnit*){return false;}
}
struct CvUnitAI: CvUnit {
    int getX()const{return 0;}
    int getY()const{return 0;}
    int calls=0;
    CvPlot* step=NULL;
    bool AI_fillGarrison(bool,bool,int);
    int AI_getPlotDefendersNeeded(CvPlot*,int){return 2;}
    bool isMilitaryHappiness()const{return true;}
    bool AI_plotValid(CvPlot*)const{return true;}
    bool atPlot(const CvPlot* p)const{return p==plots;}
    int area()const{return 0;}
    bool generatePath(CvPlot* p,int,bool,int* turns,int limit){
        ++calls;*turns=p->turns;step=p;return p->turns<=limit;
    }
    CvPlot* getPathEndTurnPlot()const{return step;}
};
#include "SmartGarrison.inl"
int main(){
    using namespace Garrison;
    for(int i=0;i<6;i++) plots[i].id=i;
    CvUnitAI u;
    assert(!use(u));beginRound(true);assert(use(u));
    assert(!u.AI_fillGarrison(false,false,10) && !u.calls);
    plots[1].city=cities;plots[2].city=cities+1;cities[1].urgent=true;plots[2].turns=3;
    changed(plots[1]);changed(plots[2]);
    assert(!u.AI_fillGarrison(false,false,10) && !group.target);
    group.chosen=&u;
    assert(u.AI_fillGarrison(false,false,10) && group.target==plots+2);
    assert(u.AI_fillGarrison(false,false,1) && group.target==plots+1);
    plots[2].incoming=1;plots[1].incoming=1;u.calls=0;
    assert(!u.AI_fillGarrison(false,true,10) && !u.calls);
    plots[3].imp=1;changed(plots[3]);
    assert(u.AI_fillGarrison(true,true,10) && group.target==plots+3);
    plots[3].have=1;changed(plots[3]);
    assert(!u.AI_fillGarrison(true,true,10) && u.AI_fillGarrison(true,false,10));
    plots[3].owner=2;changed(plots[3]);
    assert(!u.AI_fillGarrison(true,false,10));
    plots[1].incoming=0;cities[0].need=0;changed(plots[1]);
    assert(!u.AI_fillGarrison(false,false,10));
    cities[0].happy=false;beginRound(true);
    assert(u.AI_fillGarrison(false,false,10) && group.target==plots+1);
    plots[5].city=cities+1;plots[2].city=NULL;changed(plots[2]);changed(plots[5]);cities[1].urgent=false;
    u.calls=0;beginRound(true);
    assert(bases.size()==3 && bases.count(5) && !bases.count(2));
    assert(u.AI_fillGarrison(false,false,10) && group.target==plots+1 && u.calls==1);
    cities[1].urgent=true;changed(plots[5]);
    assert(u.AI_fillGarrison(false,false,10) && group.target==plots+5);
    cities[1].urgent=false;cities[1].need=0;cities[0].happy=true;
    beginRound(true);
    assert(!u.AI_fillGarrison(false,false,10));
    assert(boards[1].jobs[0].empty());
    int errors=0;
    for(int urgent=0;urgent<2;++urgent) for(int turns=1;turns<=12;++turns){
        cities[0].urgent=urgent;
        cities[0].need=1;
        plots[1].turns=turns;
        beginRound(true);
        errors+=u.AI_fillGarrison(false,false,100)!=(urgent || turns<=8);
        cities[0].need=0;
        cities[0].happy=false;
        beginRound(true);
        errors+=u.AI_fillGarrison(false,false,100)!=(turns<=3);
    }
    printf("PF14 garrison limit errors %d/48\n",errors);
    assert(!errors);
    cities[0].urgent=false; cities[0].need=1; plots[1].turns=1;
    cities[1].urgent=true; cities[1].need=1; plots[5].turns=12;
    beginRound(true);
    assert(u.AI_fillGarrison(false,false,100) && group.target==plots+5);
    assert(u.AI_fillGarrison(false,false,4) && group.target==plots+1);
    int unhappyErrors=0;
    plots[5].city=NULL;plots[1].turns=2;cities[0].need=0;
    for(int mode=0;mode<6;++mode){
        cities[0].happy=mode!=0 && mode!=1 && mode!=5;
        cities[0].bonus=mode==1?0:1;
        cities[0].growth=mode==2?3:mode==3?4:2;
        cities[0].military=mode>=4?10:0;
        beginRound(true);
        unhappyErrors+=u.AI_fillGarrison(false,false,10)!=(mode==0 || mode==2 || mode==5);
    }
    printf("PF16 happiness mismatches %d/6\n",unhappyErrors);
    assert(!unhappyErrors);
    reset();assert(owners.empty()&&!enabled);
    puts("PASS vacant posts, incoming guards, priority, limits, ownership, happiness and no paths without demand");
}
