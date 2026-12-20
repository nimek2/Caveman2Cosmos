#include <algorithm>
#include <cassert>
#include <functional>
#include <iostream>
#include <map>
#include <set>
#include <vector>
#include <deque>
using std::bind;
using std::placeholders::_1;
#define foreach_(decl, range) for (decl : range)
#define PROFILE_EXTRA_FUNC()
#define FAssert assert
#define GET_PLAYER(x) ((void)(x),::player)
typedef int PlayerTypes, UnitCombatTypes, PropertyTypes, UnitTypes, UnitAITypes, DomainTypes, MissionAITypes;
enum { MAX_PC_PLAYERS=2, NO_DOMAIN=-1, NO_PROPERTY=-1, NO_UNITCOMBAT=-1, DOMAIN_LAND, DOMAIN_SEA,
    DOMAIN_AIR, UNITAI_HEALER, UNITAI_HEALER_SEA, UNITAI_PROPERTY_CONTROL, UNITAI_PROPERTY_CONTROL_SEA,
    MISSION_SKIP, MISSION_MOVE_TO, MISSIONAI_WAIT_FOR_ESCORT, MISSIONAI_HEAL_SUPPORT, NO_MISSIONAI,
    MISSIONAI_PROPERTY_CONTROL_RESPONSE, MISSIONAI_PROPERTY_CONTROL_MAINTAIN, MISSIONAI_CONTRACT,
    MISSIONAI_CONTRACT_UNIT, MOVE_WITH_CAUTION, ORDER_TRAIN, PROPERTYSOURCE_CONSTANT, GAMEOBJECT_CITY,
    PUF_isHealUnitCombatType, PUF_isInjuredUnitCombatType };
static int paths, visits, reads, surveys, wakeups;
static int stepDistance(int x,int y,int a,int b){return std::max(abs(x-a),abs(y-b));}
struct CvPropertySource {
    int key,amount;
    int getType()const{return PROPERTYSOURCE_CONSTANT;}
    int getObjectType()const{return GAMEOBJECT_CITY;}
    int getProperty()const{return key;}
    int getAmountPerTurn(const void*)const{return amount;}
};
using CvPropertySourceConstant=CvPropertySource;
struct CvPropertyManipulators {
    std::vector<CvPropertySource> effects;
    std::vector<const CvPropertySource*> getSources()const{
        std::vector<const CvPropertySource*> result;
        for(auto& s:effects)result.push_back(&s);
        return result;
    }
    template<typename F> void foreachManipulator(F f)const{f(this);}
};
using CvGameObject=CvPropertyManipulators;
struct CvUnit;
struct CvCity;
struct CvPlot {
    int x,y,owner=0,criminals=0;
    bool hostile=false,water=false;
    CvCity* city=nullptr;
    std::vector<CvUnit*> people;
    const std::vector<CvUnit*>& units()const{++surveys;return people;}
    int getX()const{return x;} int getY()const{return y;}
    int getOwner()const{return owner;}
    int getNumCriminals()const{return criminals;}
    bool isWater()const{return water;}
    CvCity* getPlotCity()const{return city;}
    bool isVisibleEnemyUnit(const CvUnit*)const{return hostile;}
    std::vector<CvPlot*> rect(int,int)const;
    int getUnitCombatsUnsupportedByHealer(int,int,int)const{++visits;return 0;}
    int getInjuredUnitCombatsUnsupportedByHealer(int,int,int)const{++visits;return 0;}
    int plotCount(int,int,int,void*,int)const{return 0;}
};
struct OrderData {
    int eOrderType,role,type;
    struct {int plotIndex;} unit;
    int getUnitAIType()const{return role;}
    int getUnitPlotIndex()const{return unit.plotIndex;}
    int getUnitContractedAIType()const{return -1;}
    int getUnitType()const{return type;}
};
struct CvCity {
    int id;
    CvPlot* p;
    int need[2]={-1,-1};
    std::vector<OrderData> queue;
    int getOwner()const{return p->owner;}
    int getID()const{return id;}
    CvPlot* plot()const{return p;}
    int getPropertyNeed(int i)const{++reads;return need[i];}
    int getOrderQueueLength()const{return queue.size();}
    OrderData getOrderAt(int i)const{return queue[i];}
};
struct CvSelectionGroup {
    int mission=NO_MISSIONAI;
    const CvPlot* dest=nullptr;
    bool fail=false;
    int AI_getMissionAIType()const{return mission;}
    const CvPlot* AI_getMissionAIPlot()const{return dest;}
    int getLengthMissionQueue()const{return 0;}
    bool pushMissionInternal(int,int,int,int,bool,bool,int ai,const CvPlot* p=nullptr){
        if(fail)return false;
        mission=ai;dest=p;return true;
    }
    void pushMission(int,int,int,int,bool,bool,int){}
};
struct CvUnit {
    int id=0,role=-1,domain=DOMAIN_LAND,combat=-1,hpLost=0,heals=-1,slots=0,group=0;
    CvPlot* p=nullptr;
    bool dead=false,cargo=false,idle=true,blocked=false,disconnected=false;
    mutable CvPlot* step=nullptr;
    CvGameObject object;
    CvSelectionGroup g;
    int getOwner()const{return 0;} int getID()const{return id;}
    int getGroupID()const{return group;}
    bool isAutomated()const{return false;} bool isNPC()const{return false;}
    bool isCargo()const{return cargo;} bool isDelayedDeath()const{return dead;}
    bool isGroupHead()const{return true;}
    bool waiting=false;
    bool AI_isAwaitingContract()const{return waiting;}
    int getX()const{return p->x;} int getY()const{return p->y;}
    CvPlot* plot()const{return p;}
    bool atPlot(const CvPlot* goal)const{return p==goal;}
    CvSelectionGroup* getGroup()const{return const_cast<CvSelectionGroup*>(&g);}
    int AI_getUnitAIType()const{return role;}
    int getDomainType()const{return domain;}
    bool isHasUnitCombat(int c)const{return combat==c;}
    int getDamage()const{return hpLost;}
    int getHealUnitCombatTypeTotal(int c)const{return c==heals;}
    int getNumHealSupportTotal()const{return slots;}
    const CvGameObject* getGameObject()const{return &object;}
    bool generatePath(const CvPlot* t,int flags,bool)const{
        assert(flags==MOVE_WITH_CAUTION);++paths;step=const_cast<CvPlot*>(t);return !blocked;
    }
    CvPlot* getPathEndTurnPlot()const{return step;}
};
struct CvUnitAI : CvUnit {
    int getBestHealingType()const{return heals;}
    bool generateIgnoreDangerPath(const CvPlot*,int*)const{return false;}
    bool generateSafePathforVulnerable(const CvPlot*)const{return false;}
    bool AI_fulfillHealerNeed(const CvPlot*);
    bool AI_fulfillImmediateHealerNeed(const CvPlot*);
};
struct CvUnitSelectionCriteria { int m_eHealUnitCombat=-1,m_eProperty=-1; };
struct Request { bool bFulfilled; int eAIType,iAtX,iAtY; CvUnitSelectionCriteria criteria; };
struct CvContractBroker {
    int m_eOwner=0;
    std::vector<Request> m_workRequests;
    void removeUnit(const CvUnit*){}
    int numRequestsOutstanding(int,bool,const CvPlot*,const CvUnitSelectionCriteria* = nullptr)const;
};
struct CvPlayerAI {
    bool human=false;
    CvContractBroker broker;
    std::vector<CvUnit*> roster;
    std::vector<CvCity*> towns;
    bool isHumanPlayer(bool)const{return human;}
    CvContractBroker& getContractBroker(){return broker;}
    const std::vector<CvCity*>& cities()const{return towns;}
    const std::vector<CvUnit*>& units()const{return roster;}
    CvUnit* getUnit(int id)const{return id>=0 && id<int(roster.size())?roster[id]:nullptr;}
    int AI_plotTargetMissionAIs(const CvPlot*,int,void*,int)const{return 0;}
    int AI_unitHealerValue(int t,int c)const{return t==c+2;}
    int AI_unitPropertyValue(int t,int c)const{return t==c;}
} player;
using CvPlayer=CvPlayerAI;
struct Game {
    CvPlot cells[4096];
    int turn=0;
    Game& getMap(){return *this;} Game& getGame(){return *this;}
    int getGridWidth()const{return 64;} int getGridHeight()const{return 64;}
    bool isWrapX()const{return false;} bool isWrapY()const{return false;}
    int plotNum(int x,int y)const{return y*64+x;}
    CvPlot* plotByIndex(int n){assert(n>=0&&n<4096);return &cells[n];}
    CvPlot* plot(int x,int y){return plotByIndex(plotNum(x,y));}
    int getInfoTypeForString(const char*,bool)const{return 0;}
    int getGameTurn()const{return turn;}
    int getNumPropertyInfos()const{return 2;}
    int getNumUnitCombatInfos()const{return 2;}
    int getC2C_MIN_PROP_CONTROL()const{return 1;}
    const Game& getPropertyInfo(int)const{return *this;}
    const Game& getUnitCombatInfo(int)const{return *this;}
    bool isHealsAs()const{return true;}
    int getAIWeight()const{return -50;}
    struct Info {int type;int getDomainType()const{return type==3?DOMAIN_SEA:DOMAIN_LAND;}};
    Info getUnitInfo(int t)const{return {t};}
} GC;
std::vector<CvPlot*> CvPlot::rect(int w,int h)const{
    std::vector<CvPlot*> result;
    for(int i=x-w;i<=x+w;++i)for(int j=y-h;j<=y+h;++j)result.push_back(GC.plot(i,j));
    return result;
}
namespace SmartUnits {void wake(int,int){++wakeups;}}
namespace SmartPath {
    bool enabled=true;
    bool use(const CvUnit&){return enabled;}
    bool connected(const CvSelectionGroup&,const CvPlot&,bool){return true;}
}
namespace AIPlans {bool enabled=true;}
namespace Dispatch {bool idle(const CvUnit& u){return u.idle && u.g.mission==NO_MISSIONAI;}}
namespace scoring {int applyDistanceScoringFactor(int v,const CvPlot*,const CvPlot*,int){return v;}}
#include "SmartSectors.inl"
#include "SmartSupport.inl"
#include "legacy.inc"
#include "cases.inc"
