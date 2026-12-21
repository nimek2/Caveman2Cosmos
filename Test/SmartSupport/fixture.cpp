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
typedef int InvisibleTypes, SpecialUnitTypes, ReligionTypes, CorporationTypes, PlayerTypes, UnitCombatTypes, PropertyTypes, UnitTypes, UnitAITypes, DomainTypes, MissionAITypes;
enum { NO_INVISIBLE=-1, NO_UNITAI=-1, MAX_INT=2147483647 };
enum { MISSION_AIRPATROL=500 };
static int boardingChecks;
enum { UNITAI_INVESTIGATOR=40, UNITAI_SEE_INVISIBLE, UNITAI_SEE_INVISIBLE_SEA, UNITAI_ESCORT,
    UNITAI_HUNTER_ESCORT, UNITAI_WORKER, MISSIONAI_GROUP, MISSIONAI_INVESTIGATOR_RESPONSE,
    MISSIONAI_INVESTIGATOR_MAINTAIN, MISSIONAI_SEE_INVISIBLE_MAINTAIN, MISSIONAI_LOAD_SPECIAL,
    MISSIONAI_SEE_INVISIBLE_SEA_MAINTAIN, MISSIONAI_PICKUP, GAMEOPTION_COMBAT_SIZE_MATTERS,
    GAMEOPTION_COMBAT_HIDE_SEEK };
enum { MAX_PC_PLAYERS=2, NO_DOMAIN=-1, NO_PROPERTY=-1, NO_UNITCOMBAT=-1, DOMAIN_LAND, DOMAIN_SEA,
    DOMAIN_AIR, UNITAI_HEALER, UNITAI_HEALER_SEA, UNITAI_PROPERTY_CONTROL, UNITAI_PROPERTY_CONTROL_SEA,
    MISSION_SKIP, MISSION_MOVE_TO, MISSIONAI_WAIT_FOR_ESCORT, MISSIONAI_HEAL_SUPPORT, NO_MISSIONAI,
    MISSIONAI_PROPERTY_CONTROL_RESPONSE, MISSIONAI_PROPERTY_CONTROL_MAINTAIN, MISSIONAI_CONTRACT,
    MISSIONAI_CONTRACT_UNIT, MOVE_WITH_CAUTION, ORDER_TRAIN, PROPERTYSOURCE_CONSTANT, GAMEOBJECT_CITY,
    PUF_isHealUnitCombatType, PUF_isInjuredUnitCombatType };
static int paths, visits, reads, surveys, wakeups;
static int stepDistance(int x,int y,int a,int b){return std::max(abs(x-a),abs(y-b));}
using PromotionTypes=int;
using PromotionLineTypes=int;
enum { NO_UNIT=-1, MOVE_SAFE_TERRITORY=1024, MOVE_AVOID_ENEMY_UNITS=2048 };
enum { NO_PROMOTIONLINE=-1 };
struct PromotionKeyedInfo {bool m_bHasPromotion;};
struct IntExprConstant {};
struct CvPropertySource {
    const IntExprConstant* getAmountPerTurnExpr()const{static IntExprConstant c;return &c;}
    bool isActive(const void*)const{return true;}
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
    int getNumPlayerUnitAI(int,int)const;
    int getNumCriminals()const{return criminals;}
    bool isOwned()const{return owner>=0;}
    int getTeam()const{return owner;}
    bool isCity()const{return city!=nullptr;}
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
struct CvProperties {
    int value[2]={-100,-100};
    int change[2]={0,0};
    int getValueByProperty(int i)const{return value[i];}
    int getChangeByProperty(int i)const{return change[i];}
};
struct CvCity {
    CvProperties trend;
    CvGameObject object;
    const CvGameObject* getGameObject()const{return &object;}
    const CvProperties* getPropertiesConst()const{return &trend;}
    int happy=1,trainTurns=2;
    int happyLevel()const{return happy;}
    int unhappyLevel()const{return 1;}
    int id;
    CvPlot* p;
    int need[2]={-1,-1};
    bool urgent=false;
    bool AI_isDanger()const{return urgent;}
    std::vector<OrderData> queue;
    int workers=0,air=0,production=-1,religion=-1,corp=-1;
    int getX()const{return p->x;}
    int getY()const{return p->y;}
    bool isHasReligion(int i)const{return i==religion;}
    bool isHasCorporation(int i)const{return i==corp;}
    int getProductionUnitAI()const{return production;}
    int getProductionUnit()const{return 0;}
    bool isProduction()const{return production>=0;}
    int getProductionTurnsLeft()const{return trainTurns;}
    int AI_getWorkersNeeded()const{return workers;}
    int AI_neededAirDefenders()const{return air;}
    int getOwner()const{return p->owner;}
    int getID()const{return id;}
    CvPlot* plot()const{return p;}
    int getPropertyNeed(int i)const{++reads;return need[i];}
    int getOrderQueueLength()const{return queue.size();}
    OrderData getOrderAt(int i)const{return queue[i];}
};
struct CvSelectionGroup {
    int strength=10,size=1,moves=2,volume=100,room=0;
    bool merged=false;
    const CvUnit* target=nullptr;
    std::vector<CvUnit*> members;
    const std::vector<CvUnit*>& units()const{return members;}
    int getStrength()const{return strength;}
    int getNumUnits()const{return size;}
    int baseMoves()const{return moves;}
    int getNumUnitCargoVolumeTotal()const{return volume;}
    int getCargoSpace()const{return room;}
    const CvUnit* AI_getMissionAIUnit()const{return target;}
    void mergeIntoGroup(CvSelectionGroup*){merged=true;}
    int mission=NO_MISSIONAI;
    const CvPlot* dest=nullptr;
    bool fail=false;
    int AI_getMissionAIType()const{return mission;}
    const CvPlot* AI_getMissionAIPlot()const{return dest;}
    int getLengthMissionQueue()const{return dest!=nullptr || mission!=NO_MISSIONAI;}
    bool pushMissionInternal(int,int,int,int=0,bool=false,bool=false,int ai=NO_MISSIONAI,const CvPlot* p=nullptr,const CvUnit* t=nullptr){
        if(fail)return false;
        mission=ai;dest=p;target=t;return true;
    }
    void pushMission(int,int=-1,int=-1,int=0,bool=false,bool=false,int=NO_MISSIONAI){}
};
struct CvUnit {
    int id=0,role=-1,domain=DOMAIN_LAND,combat=-1,hpLost=0,heals=-1,slots=0,group=0;
    CvPlot* p=nullptr;
    bool dead=false,cargo=false,idle=true,blocked=false,disconnected=false;
    mutable CvPlot* step=nullptr;
    CvGameObject object;
    CvSelectionGroup g;
    int getOwner()const{return 0;} int getID()const{return id;}
    int detection=-1,intensity=-1,type=0,workers=0;
    int getUnitType()const{return type;}
    const CvUnit& getUnitInfo()const{return *this;}
    int getAirRange()const{return 3;}
    bool isCarrier()const{return g.room>0;}
    int cargoSpaceAvailable(int,int)const{return g.room;}
    int getUnitAICargo(int role)const{return role==UNITAI_WORKER?workers:0;}
    int getGameTurnCreated()const{return -5;}
    int getSpecialUnitType()const{return -1;}
    int SMCargoVolume()const{return g.volume;}
    int getNumSeeInvisibleTypes()const{return detection<0?0:1;}
    int getSeeInvisibleType(int)const{return detection;}
    int visibilityIntensityTotal(int i)const{return i==intensity;}
    bool canDefend()const{return g.strength>0;}
    bool canJoinGroup(const CvPlot*,const CvSelectionGroup*)const{return true;}
    int getInvisibleType()const{return -1;}
    int getCargo()const{return 0;}
    int SMgetCargo()const{return 0;}
    bool isEnemy(int,const CvPlot*)const{return false;}
    bool canAirDefend(const CvPlot* = nullptr)const{return true;}
    bool canEnterPlot(const CvPlot*)const{return true;}
    bool hasCargo()const{return workers>0;}
    bool canCargoAllMove()const{return true;}
    bool canSpread(const CvPlot*,int)const{return true;}
    bool canSpreadCorporation(const CvPlot*,int)const{return true;}
    bool canHurry(const CvPlot*)const{return true;}
    bool canLoadOntoUnit(const CvUnit* ship,const CvPlot*)const{++boardingChecks;return ship->g.room>0;}
    CvUnit* loaded=nullptr;
    void setTransportUnit(CvUnit* u){cargo=true;loaded=u;}
    int AI_beneficialPropertyValueToCity(const CvCity*,int)const{return 0;}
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
    bool military=false;
    bool isMilitaryHappiness()const{return military;}
    std::map<int,PromotionKeyedInfo> promotions;
    const std::map<int,PromotionKeyedInfo>& getPromotionKeyedInfo()const{return promotions;}
    const CvPropertyManipulators* getPropertyManipulators()const{return &object;}
    int travel=0;
    bool generatePath(const CvPlot* t,int flags,bool,int* turns=nullptr,int limit=MAX_INT)const{
        if(turns)*turns=travel;
        if(travel>limit)return false;
        assert(flags==MOVE_WITH_CAUTION || flags==(MOVE_SAFE_TERRITORY|MOVE_AVOID_ENEMY_UNITS));++paths;step=const_cast<CvPlot*>(t);return !blocked;
    }
    CvPlot* getPathEndTurnPlot()const{return step;}
};
int CvPlot::getNumPlayerUnitAI(int role,int owner)const{
    int n=0;for(auto u:people)if(u->role==role&&u->getOwner()==owner)++n;return n;
}
struct CvUnitAI : CvUnit {
    int getBestHealingType()const{return heals;}
    bool generateIgnoreDangerPath(const CvPlot*,int*)const{return false;}
    bool generateSafePathforVulnerable(const CvPlot*)const{return false;}
    bool AI_airCarrier();
    bool AI_missileLoad(int,int,bool);
    bool AI_fulfillHealerNeed(const CvPlot*);
    bool AI_fulfillImmediateHealerNeed(const CvPlot*);
};
struct CvUnitSelectionCriteria { int m_eHealUnitCombat=-1,m_eProperty=-1,m_eVisibility=-1;
    int m_eUnitAI=-1,m_eIgnoreAdvisor=-1;
    bool m_bIgnoreNotUnitAIs=false,m_bIgnoreGrowth=false;
    bool m_bIsCommander=false,m_bIsCommodore=false,m_bIsHealer=false,m_bPropertyBeneficial=true,m_bNoNegativeProperties=false;
};
struct workRequest { int iUnitId,eAIType,eUnitFlags; CvUnitSelectionCriteria criteria; };
struct Request { bool bFulfilled; int eAIType,iAtX,iAtY; CvUnitSelectionCriteria criteria; };
struct CvContractBroker {
    int m_eOwner=0;
    std::vector<Request> m_workRequests;
    void removeUnit(const CvUnit*){}
    int numRequestsOutstanding(int,bool,const CvPlot*,const CvUnitSelectionCriteria* = nullptr)const;
};
struct CvPlayerAI {
    int getCurrentEra()const{return 1;}
    int getHappyPerMilitaryUnit()const{return 1;}
    bool human=false;
    CvUnit* firstUnit(int* i)const{*i=0;return getUnit(0);}
    CvUnit* nextUnit(int* i)const{return getUnit(++*i);}
    CvCity* firstCity(int* i)const{*i=-1;return nextCity(i);}
    CvCity* nextCity(int* i)const{return ++*i<int(towns.size())?towns[*i]:nullptr;}
    CvSelectionGroup* firstSelectionGroup(int* i)const{*i=-1;return nextSelectionGroup(i);}
    CvSelectionGroup* nextSelectionGroup(int* i)const{return nextUnit(i)?roster[*i]->getGroup():nullptr;}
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
struct CvPromotionInfo {
    CvPropertyManipulators effects;
    int getPromotionLine()const{return 0;}
    const CvPropertyManipulators* getPropertyManipulators()const{return &effects;}
};
static CvPropertyManipulators trainingEffects;
struct CvUnitInfo {
    const CvPropertyManipulators* getPropertyManipulators()const{return &trainingEffects;}
    int type;
    int getDomainType()const{return type==3?DOMAIN_SEA:DOMAIN_LAND;}
    int getSpecialUnitType()const{return -1;}
    int getSMCargoVolume()const{return 100;}
    int getAirRange()const{return 3;}
};
using CvPropertyInfo=struct Game;
struct Game {
    bool sm=false,hide=false;
    bool isOption(int i)const{return i==GAMEOPTION_COMBAT_SIZE_MATTERS?sm:hide;}
    int getNumInvisibleInfos()const{return 2;}
    CvPlot cells[4096];
    int turn=0;
    Game& getMap(){return *this;} Game& getGame(){return *this;}
    int getGridWidth()const{return 64;} int getGridHeight()const{return 64;}
    bool isWrapX()const{return false;} bool isWrapY()const{return false;}
    int plotNum(int x,int y)const{return y*64+x;}
    CvPlot* plotByIndex(int n){assert(n>=0&&n<4096);return &cells[n];}
    CvPlot* plot(int x,int y){return plotByIndex(plotNum(x,y));}
    int getInfoTypeForString(const char*,bool)const{return 0;}
    int getBaseAirUnitIncrementsbyCargoVolume()const{return 100;}
    int getBaseMissileUnitIncrementsbyCargoVolume()const{return 100;}
    int getSorenRandNum(int,const char*)const{return 0;}
    int getGameTurn()const{return turn;}
    int getNumPropertyInfos()const{return 2;}
    int getNumUnitCombatInfos()const{return 2;}
    int getC2C_MIN_PROP_CONTROL()const{return 1;}
    const Game& getPropertyInfo(int)const{return *this;}
    const Game& getUnitCombatInfo(int)const{return *this;}
    bool isHealsAs()const{return true;}
    int getAIWeight()const{return -50;}
    CvPromotionInfo promotion;
    const CvPromotionInfo& getPromotionInfo(int)const{return promotion;}
    const Game& getPromotionLineInfo(int)const{return *this;}
    bool isBuildUp()const{return true;}
    bool isTargetLevelbyEraType(int)const{return false;}
    int getTargetLevelbyEraType(int)const{return 0;}
    int getTargetLevel()const{return 0;}
    int getOperationalRangeMin()const{return 0;}
    int getOperationalRangeMax()const{return 1000;}
    CvUnitInfo getUnitInfo(int t)const{return {t};}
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
    bool connected(const CvSelectionGroup& g,const CvPlot&,bool){return !g.members.size() || !g.members[0]->disconnected;}
}
namespace AIPlans {bool enabled=true;}
namespace Dispatch {bool idle(const CvUnit& u){return u.idle && u.g.mission==NO_MISSIONAI;}}
namespace scoring {int applyDistanceScoringFactor(int v,const CvPlot*,const CvPlot*,int){return v;}}
#include "SmartSectors.inl"
#include "SmartSupport.inl"
#include "SmartRequest.inl"
#include "SmartAssignments.inl"
#include "legacy.inc"
#include "cases.inc"
