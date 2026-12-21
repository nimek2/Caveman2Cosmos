#include "AttackSelectionStrengthCache.h"
// Rules, player state and the engine are synthetic. methods.inc contains
// the actual role evaluation, city selection, roster and upgrade functions.
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <map>
#include <string>
#include <vector>
#include "RuleIndex.h"
#include "UnitValuation.h"
#include "roles.inc"

typedef int DomainTypes, UnitTypes, UnitAITypes, UnitCombatTypes, PropertyTypes, PromotionTypes, AreaAITypes,
    ReligionTypes, CorporationTypes, SpecialUnitTypes, InvisibleTypes;
typedef std::string CvWString;
typedef std::vector<std::pair<int,int> > InvisibilityArray;
enum { NO_UNIT=-1, NO_UNITCOMBAT=-1, NO_PROPERTY=-1, NO_INVISIBLE=-1, NO_SPECIALUNIT=-1, NO_RELIGION=-1,
       DOMAIN_LAND=0, DOMAIN_AIR=1, PROPERTYSOURCE_CONSTANT=1, BARBARIAN_PLAYER=2,
       GAMEOPTION_COMBAT_FIGHT_OR_FLIGHT=1, GAMEOPTION_COMBAT_HEART_OF_WAR=2,
       GAMEOPTION_COMBAT_BATTLEWORN=4, GAMEOPTION_COMBAT_SIZE_MATTERS=8,
       GAMEOPTION_COMBAT_HIDE_SEEK=16, AI_STRATEGY_AIR_BLITZ, AI_STRATEGY_CRUSH,
       AI_STRATEGY_FASTMOVERS, AI_VICTORY_CULTURE2, MODDERGAMEOPTION_DEFENDER_WITHDRAW,
       AREAAI_ASSAULT, AREAAI_ASSAULT_MASSING };
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define FErrorMsg(x) assert(false)
#define FAssertMsg(x,y) assert(x);
#define FASSERT_BOUNDS(lo,hi,x) assert((lo)<=(x) && (x)<(hi));
#define STD_PAIR(a,b) std::pair<a,b>
#define foreach_(x,y) for(x : (y))
#define GET_TEAM(i) team
#define GET_PLAYER(i) player
#define MAX_INT 2147483647
#define EVAL_MERGE_FACTOR 2
#define logAiEvaluations(...)
int gPlayerLogLevel=0;
int getModifiedIntValue(int v,int m){return v*(100+m)/100;}
namespace SmartUnits {bool enabled;}
namespace Support {bool enabled;std::vector<int> classes;}
namespace EmpireAI {bool enabled;}
namespace SmartPath {bool enabled; template<class T> bool use(const T&){return enabled;}}
namespace UnitProgress {
    using RuleIndex::IDs;
    IDs chain;
    template<class T> const IDs& choices(const T&){return chain;}
    bool amphibious(int type){return type%7==0;}
}
struct Counters {long long classes=0,reverse=0,counts=0,values=0,upgrades=0,heal=0,property=0,checks=0,escort=0,dynamic=0,healsAs=0;} calls;
int turn, rules;
struct Team {
    void changeUnitCount(int,int){}
    int AI_getRivalAirPower()const{return turn%160;}
} team;
struct CvPropertySource {
    int prop, kind;
    int getProperty()const{return prop;}
    int getType()const{++calls.checks;return kind;}
};
class CvGameObject {public: int id;};
struct CvPropertySourceConstant : CvPropertySource {
    bool literal;
    const CvPropertySourceConstant* getAmountPerTurnExpr()const{return this;}
    bool isLiteral()const{return literal;}
    int getAmountPerTurn(int p)const{
        if(literal)return prop-1;
        ++calls.dynamic;
        return (p+turn+prop)%7-2;
    }
    int getAmountPerTurn(const CvGameObject* object)const{return getAmountPerTurn(object->id);}
} props[10];
struct CvPropertyManipulators {
    std::vector<CvPropertySource*> items;
    const std::vector<CvPropertySource*>& getSources()const{return items;}
};
struct Heal {int eUnitCombat,iHeal,iAdjacentHeal;};
struct CvUnitInfo {
    int id, combat;
    std::vector<int> against;
    std::vector<short> mod;
    std::vector<bool> target, defender;
    CvPropertyManipulators properties;
    Heal heals[3]={{1,3,5},{2,4,7},{1,1,2}};
    int getNumHealUnitCombatTypes()const{return id%13 ? 0 : 3;}
    const Heal& getHealUnitCombatType(int i)const{++calls.heal;return heals[i];}
    int getNumHealSupport()const{return 2;}
    const CvPropertyManipulators* getPropertyManipulators()const{return &properties;}
    int getUnitCombatModifier(int i)const{++calls.classes;return mod.at(i);}
    bool getTargetUnitCombat(int i)const{return target.at(i);}
    bool getDefenderUnitCombat(int i)const{return defender.at(i);}
    int getNumDefendAgainstUnits()const{return against.size();}
    int getDefendAgainstUnit(int i)const{return against.at(i);}
    bool isDefendAgainstUnit(int i)const{++calls.reverse;return std::find(against.begin(),against.end(),i)!=against.end();}
    bool getUnitCombatCollateralImmune(int i)const{assert(i>=0);return (i+id)%87==0;}
    int getUnitCombatType()const{return combat;}
    int getDomainType()const{return id%9==0?DOMAIN_AIR:DOMAIN_LAND;}
    int getDefaultUnitAIType()const{return UNITAI_ATTACK;}
    bool isFound()const{return id%29==0;}
    bool getNotUnitAIType(int r)const{return (id+r)%19==0;}
    bool getUnitAIType(int role)const{return (role+id)%4!=0;}
    bool isAnyUnitCombatModifierPercent()const{return true;}
    int getUnitCombatModifierPercent(int i)const{return mod.at(i);}
    int getBombardRate()const{return id%7?0:5;}
    int getBombRate()const{return id%23?0:3;}
    int getBreakdownChance()const{return id%11?0:13;}
    int getBreakdownDamage()const{return 4;}
    int getCollateralDamage()const{return id%8?0:7;}
    int getCollateralDamageMaxUnits()const{return 3;}
    int getCollateralDamageLimit()const{return 50;}
    int getCombatLimit()const{return 85;}
    bool isIgnoreBuildingDefense()const{return id%3==0;}
    bool isIgnoreNoEntryLevel()const{return id%2;}
    int getTerrainDefenseModifier(int i)const{++calls.escort;return i==id%19?-30:0;}
    int getFeatureDefenseModifier(int i)const{return i==id%13?50:0;}
    int getDefenseCombatModifier()const{return id%23;}
    int getMoves()const{return 1+id%4;}
    int getNumBuilds()const{return id%15;}
    int getWorkRate()const{return 200;}
    bool getFreePromotions(int i)const{return i==0 && id%7==0;}
    int getAIWeight()const{return id==2?-4:id%9;}
    int getCombat()const{return 1+id%80;}
    int getInterceptionProbability()const{return id%4?0:20;}
    int getCityDefenseModifier()const{return id%60;}
    int getNumTargetUnits()const{return id%11==0;}
    int getPursuit()const{return rules&1?13:0;}
    int getUnyielding()const{return rules&2?20:0;}
    int getStrAdjperDef()const{return rules&4?8:0;}
    bool canMergeSplit()const{return id%3!=0;}
    const InvisibilityArray& getUnitAttackModifiers()const{static InvisibilityArray a={{2,16}},empty;return id%2?a:empty;}
    const InvisibilityArray& getUnitDefenseModifiers()const{static InvisibilityArray a;return a;}
    const InvisibilityArray& getVisibilityIntensityTypes()const{return getUnitDefenseModifiers();}
    const char* getType()const{return "unit";}
    bool isAmphib()const{return true;}
    bool isCarrierUnitAIType(int)const{return true;}
#define STAT(name,expr) int name(int=0)const{return expr;}
    STAT(getAirCombat,7) STAT(getAirRange,3) STAT(getAnimalCombatModifier,0) STAT(getCargoSpace,1)
    STAT(getCityAttackModifier,22) STAT(getCorporationSpreads,0) STAT(getDropRange,1)
    STAT(getEarlyWithdraw,3) STAT(getEvasionProbability,5) STAT(getFortRepel,0)
    STAT(getInsidiousness,0) STAT(getInvestigation,0) STAT(getInvisibilityIntensityType,0)
    STAT(getInvisibleType,-1) STAT(getKnockback,0) STAT(getNukeRange,-1) STAT(getNumSeeInvisibleTypes,0)
    STAT(getNumVisibilityIntensityTypes,0) STAT(getOverrun,0) STAT(getPursuitVSUnitCombatType,0)
    STAT(getReligionSpreads,0) STAT(getRepel,0) STAT(getSeeInvisibleType,0) STAT(getSpecialCargo,-1)
    STAT(getStrAdjperAtt,0) STAT(getStrAdjperRnd,0) STAT(getVisibilityIntensityType,0)
    STAT(getWithdrawAdjperAtt,0) STAT(getWithdrawalProbability,13) STAT(hasUnitCombat,0)
    STAT(isAlwaysHostile,0) STAT(isBlendIntoCity,0) STAT(isFirstStrikeImmune,0)
    STAT(isHiddenNationality,0) STAT(isNoBadGoodies,0) STAT(isNoCapture,0) STAT(isNoDefensiveBonus,id%5==0)
    STAT(isNoRevealMap,0) STAT(isOnlyDefensive,id%10==0) STAT(isSuicide,0) STAT(isTargetUnit,0)
};
using CvPromotionInfo=CvUnitInfo;
struct CombatClass {
    bool heals;
    bool isHealsAs()const{++calls.healsAs;return heals;}
};
struct World {
    std::vector<CombatClass> combat;
    const CombatClass& getUnitCombatInfo(int i)const{return combat.at(i);}
    int n;
    std::vector<CvUnitInfo> units;
    int getNumUnitInfos()const{return units.size();}
    int getNumUnitCombatInfos()const{return n;}
    const CvUnitInfo& getUnitInfo(int i)const{return units.at(i);}
    const CvUnitInfo& getUnitAIInfo(int)const{return units[0];}
    const CvUnitInfo& getSpecialUnitInfo(int)const{return units[0];}
    const CvUnitInfo& getPromotionInfo(int i)const{return units.at(i);}
    const CvUnitInfo& getPropertyInfo(int i)const{++calls.property;return units.at(i+1);}
    const World& getGame()const{return *this;}
    int AI_combatValue(int i)const{++calls.values;return (i%64+30)/(turn%3+1);}
    bool isOption(int i)const{return rules&i;}
    bool isModderGameOption(int)const{return turn%2;}
    int getDefineINT(const char*)const{return 15;}
    STAT(getMAX_HIT_POINTS,100) STAT(getNumFeatureInfos,76) STAT(getNumTerrainInfos,41)
    STAT(getNumInvisibleInfos,4) STAT(getNumPromotionInfos,2) STAT(getNumReligionInfos,3)
    STAT(getNumCorporationInfos,2) STAT(getUNITCOMBAT_ANIMAL,1) STAT(getUNITCOMBAT_HUNTER,2)
} GC;
struct CvArea {
    STAT(getAreaAIType,turn%2?AREAAI_ASSAULT:0) STAT(getUnitsPerPlayer,2)
    STAT(isWater,0) int countHasCorporation(int,int)const{return 1;}
} area;
struct CvUnitSelectionCriteria {
    bool m_bIgnoreNotUnitAIs=false;
    int m_eVisibility=-1,m_eHealUnitCombat=-1,m_eProperty=-1;
    const char* getDescription()const{return "test";}
};
struct CvCity {
    int id;
    bool canTrain(int t)const{return (t+turn+id)%3!=0;}
    CvArea* area()const{return &::area;}
} cities[3];
struct CvPlayer {
    std::map<short,uint32_t> m_unitCount;
    mutable UnitValuation::Army m_siege;
    const UnitValuation::Army& siegeArmy()const;
    void changeUnitCount(int,int);
    int getUnitCount(int)const;
};
struct CvPlayerAI : CvPlayer {
    int id;
    int AI_calculateTotalBombard(int)const;
    int AI_unitValue(int,int,const CvArea*,const CvUnitSelectionCriteria* = nullptr)const;
    int AI_unitHealerValue(int,int=-1)const;
    int AI_unitPropertyValue(int,int=-1)const;
    int AI_bestCityUnitAIValue(int,const CvCity*,int*,const CvUnitSelectionCriteria*)const;
    bool canTrain(int t,bool=false,bool=false,bool=false,bool=false,int=-1)const{return (turn+t)%4!=0;}
    int AI_unitAIDomainType(int r)const{return r==UNITAI_ATTACK_AIR || r==UNITAI_DEFENSE_AIR || r==UNITAI_CARRIER_AIR || r==UNITAI_MISSILE_AIR;}
    int AI_getUnitCombatWeight(int c)const{return (c+turn*11+id*23)%83;}
    bool AI_isDoStrategy(int s)const{return (s+turn)%4==1;}
    int AI_totalUnitAIs(int c)const{return (turn+c)%12+4;}
    int AI_neededExecutives(const CvArea*,int)const{return 1;}
    int AI_neededMissionaries(const CvArea*,int)const{return 1;}
    int countCorporationSpreadUnits(const CvArea*,int)const{return 1;}
    int countReligionSpreadUnits(const CvArea*,int)const{return 1;}
    STAT(getGameObject,id) STAT(getID,id) STAT(isHumanPlayer,0) STAT(isNPC,0)
    STAT(AI_getUnitWeight,5) STAT(AI_unitImpassableCount,1) STAT(AI_isDoVictoryStrategy,0)
    STAT(getCurrentEra,4) STAT(getNumCities,7) STAT(getHasReligionCount,0) STAT(getStateReligion,-1)
    STAT(getTeam,0) STAT(hasHolyCity,0) STAT(hasHeadquarters,0) STAT(isAnimal,0)
} player;
struct UpgradeSearch {explicit UpgradeSearch(const CvCity*){}};
struct CvCityAI {
    CvGameObject object;
    const CvGameObject* getGameObject()const{return &object;}
    bool AI_isNegativePropertyUnit(int)const;
};
struct CvUnitAI {
    CvGameObject object;
    int type;
    int getUnitType()const{return type;}
    const CvGameObject* getGameObject()const{return &object;}
    bool AI_isNegativePropertyUnit()const;
};
struct CvPlot {};
struct UnitCombatKeyedInfo {int m_iExtraUnitCombatModifier;};
struct CvUnit {
    std::map<int,UnitCombatKeyedInfo> extras;
    CvUnit* commander=nullptr;
    CvUnit* commodore=nullptr;
    bool isCommander()const{return false;}
    bool isCommodore()const{return false;}
    const CvUnit* getCommander()const{return commander;}
    const CvUnit* getCommodore()const{return commodore;}
    const CvUnitInfo& getUnitInfo()const{return GC.getUnitInfo(m_eUnitType);}
    const std::map<int,UnitCombatKeyedInfo>& getUnitCombatKeyedInfo()const{return extras;}
    int getHP()const{return 100;}
    int maxCombatStr(const CvPlot*,const CvUnit*)const{return m_eUnitType%11;}
    int currEffectiveStrFromMax(int n)const{return n;}
    int currEffectiveStr(const CvPlot*,const CvUnit*)const{return m_eUnitType%11;}
    int getCombatFirstStrikes()const{return m_eUnitType%2;}
    int getHealUnitCombatTypeTotal(int c)const{return turn%4?(c+turn+m_eUnitType)%5:2;}
    int getBestHealingType();
    int getBestHealingTypeConst()const;
    int m_eUnitType=1,role;
    int getOwner()const{return 0;}
    int AI_getUnitAIType()const{return role;}
    int getUnitType()const{return m_eUnitType;}
    int getDomainType()const{return DOMAIN_LAND;}
    CvArea* area()const{return &::area;}
    bool upgradeAvailable(int,int)const{++calls.upgrades;return true;}
    CvCity* findUpgradeCity(int t,bool,int* value,UpgradeSearch*)const{*value=17+t%21;return cities+t%3;}
    CvCity* searchUpgrades(bool,const CvCity*)const;
};
#if !BEFORE || PRIOR
#include "valuation.inc"
namespace RuleIndex {typedef std::map<int,IDs> Rows;}
#endif
#include "methods.inc"

void setup(){
    int size;
    std::cin>>size>>GC.n;
    GC.units.resize(size);
    GC.combat.resize(GC.n);
    for(int i=0;i<10;++i){props[i].prop=i%5%3;props[i].kind=i%5!=3;props[i].literal=i>=5;}
    for(int i=0;i<size;++i){
        auto& u=GC.units[i];
        u.id=i;
        u.mod.resize(GC.n);
        u.target.resize(GC.n);
        u.defender.resize(GC.n);
        if(i%17==0)for(int j=0;j<5;++j)u.properties.items.push_back(&props[j+(i%2)*5]);
        if(i%8==0)UnitProgress::chain.push_back(size-1-i);
    }
    int i,k,c,v;
    bool xml=false;
    while(std::cin>>i>>k>>c>>v){
        xml=true;
        auto& u=GC.units.at(i);
        if(k==0)u.mod.at(c)=v;
        if(k==1)u.target.at(c)=v;
        if(k==2)u.defender.at(c)=v;
        if(k==3)u.against.push_back(c);
        if(k==4)u.combat=c;
        if(k==5)GC.combat.at(c).heals=true;
    }
    if(!xml)for(auto& u:GC.units){
        const int i=u.id;
        u.combat=i%13?i%32:-1;
        if(i%4==1){u.mod[i%GC.n]=-23;u.mod[(i+7)%GC.n]=55;}
        if(i%6==0)u.target[(i+2)%GC.n]=true;
        if(i%5==0)u.defender[(i+1)%32]=true;
        if(i%9==0)u.against={1,2,1,i}; // Duplicated XML target and a matching class.
    }
    if(!xml)for(int i=0;i<9;++i)GC.combat[i*69].heals=true;
    for(int j=0;j<GC.n;++j)if(GC.combat[j].heals)Support::classes.push_back(j);
    assert(!Support::classes.empty());
    for(int j=0;j<3;++j)cities[j].id=j;
}

void run(int mask,bool bench=false){
    calls=Counters();
    player=CvPlayerAI();
    std::vector<int> trace;
    trace.reserve(64000);
    const auto start=std::chrono::steady_clock::now();
    for(turn=0;turn<24;++turn){
        // Alternate option state around mutations and test all-on after reactivation.
        int active=turn==11?0:mask;
        EmpireAI::enabled=active&1;
        SmartUnits::enabled=active&2;
        Support::enabled=active&4;
        SmartPath::enabled=active&8;
        rules=turn%16;
        player.id=turn%2;
        if(turn==16){player.m_unitCount.clear();player.m_siege.ready=false;}
        for(int j=0;j<9;++j){
            int t=(j*41+turn*5)%GC.getNumUnitInfos();
            player.changeUnitCount(t,1+j%4);
        }
        player.changeUnitCount(21,turn%4==3?-3:1);
        // Repeated queries, two players and a change in combat rules with
        // unchanged strength. Compare exact raw army totals before weighting.
#if !BEFORE
        if(!bench && EmpireAI::enabled){
            const auto& a=player.siegeArmy();
            int bombard=0,siege=0,targets=0;
            std::vector<int> immune(GC.n);
            for(auto pair:player.m_unitCount){
                const auto& u=GC.units[pair.first];
                int n=pair.second;
                if(u.getDomainType()!=DOMAIN_LAND)continue;
                bombard+=u.getBombardRate()*n*(u.isIgnoreBuildingDefense()?3:2)/2;
                bombard+=u.getBreakdownChance()*u.getBreakdownDamage()/10*n*(u.isIgnoreNoEntryLevel()?4:2)/2;
                bombard+=u.getBombRate()*n;
                if(u.getCollateralDamageMaxUnits() && u.getCollateralDamage()){
                    siege+=n;targets+=u.getCollateralDamageMaxUnits()*n;
                }else for(int j=0;j<GC.n;++j)if(u.getUnitCombatCollateralImmune(j))immune[j]+=n;
            }
            assert(a.bombard==bombard && a.siege==siege && a.targets==targets && a.immune==immune);
        }
#endif
        for (int domain : {int(DOMAIN_LAND), int(DOMAIN_AIR), 2})
            trace.push_back(player.AI_calculateTotalBombard(domain));
        for(int i=0;i<64;++i){
            const int t=(i*17+turn%3)%GC.getNumUnitInfos();
            CvCityAI town={{1}};
            CvUnitAI specialist={{3},t};
            trace.push_back(town.AI_isNegativePropertyUnit(t));
            trace.push_back(specialist.AI_isNegativePropertyUnit());
            CvUnit a,b,leader;
            a.m_eUnitType=t;
            b.m_eUnitType=(t+turn*3)%GC.getNumUnitInfos();
            leader.extras[0]={turn-10};
            a.extras[2]={turn-i};
            b.extras[1]={i%7};
            if(i%2)a.commander=&leader;
            if(i%3)b.commodore=&leader;
#ifdef HAS_STRENGTH_CACHE
            AttackSelectionStrengthCache<CvUnit,CvPlot> strengths(nullptr,true);
            trace.push_back(isClearlySuperior(&a,&b,strengths));
#else
            trace.push_back(isClearlySuperior(&a,&b,nullptr));
#endif
            trace.push_back(a.getBestHealingType());
            trace.push_back(b.getBestHealingTypeConst());
            CvUnitSelectionCriteria crit;
            if(i%11==0)crit.m_eProperty=i%3;
            if(i%13==0)crit.m_eHealUnitCombat=i%4;
            crit.m_bIgnoreNotUnitAIs=i%7==0;
            trace.push_back(player.AI_unitHealerValue(t,i%3));
            trace.push_back(player.AI_unitPropertyValue(t,i%3));
            for(int r : {UNITAI_ATTACK,UNITAI_PILLAGE,UNITAI_COUNTER,UNITAI_CITY_COUNTER,UNITAI_CITY_DEFENSE,
                         UNITAI_ATTACK_CITY,UNITAI_RESERVE,UNITAI_ESCORT,UNITAI_PARADROP,
                         UNITAI_HEALER,UNITAI_PROPERTY_CONTROL,UNITAI_WORKER,UNITAI_SETTLE,
                         UNITAI_ATTACK_AIR,UNITAI_MISSILE_AIR,UNITAI_DEFENSE_AIR,UNITAI_CARRIER_AIR}){
                for(int j=0;j<2;++j)
                    trace.push_back(player.AI_unitValue(t,r,&area,i%2?nullptr:&crit));
            }
        }
        for(int r : {UNITAI_ATTACK_AIR,UNITAI_CITY_DEFENSE,UNITAI_WORKER,UNITAI_ICBM}){
            int best=-1;
            CvUnitSelectionCriteria crit;
            crit.m_bIgnoreNotUnitAIs=turn%6==0;
            trace.push_back(player.AI_bestCityUnitAIValue(r,turn%5?cities+turn%3:nullptr,&best,&crit));
            trace.push_back(best);
            CvUnit unit;
            unit.role=r;
            auto dest=unit.searchUpgrades(true,nullptr);
            trace.push_back(dest?dest->id:-1);
        }
    }
    if(bench){
        const auto elapsed=std::chrono::steady_clock::now()-start;
        // Consume every result outside the timed interval.
        long long sum=0;
        for(int i:trace)sum+=i;
        std::cout<<std::chrono::duration<double,std::milli>(elapsed).count()<<" "<<sum<<'\n';
        return;
    }
    const std::string name=BEFORE?"baseline":std::to_string(mask);
    std::ofstream out(name+".bin",std::ios::binary);
    out.write((const char*)trace.data(),sizeof(int)*trace.size());
    assert(out);
    std::cout<<name<<" results="<<trace.size()<<" class="<<calls.classes<<" reverse="<<calls.reverse
             <<" roster="<<calls.counts<<" values="<<calls.values<<" upgrades="<<calls.upgrades
             <<" heal="<<calls.heal<<" property="<<calls.property<<" healsAs="<<calls.healsAs<<" dynamic="<<calls.dynamic<<" checks="<<calls.checks<<" escort="<<calls.escort<<'\n';
}

int main(int argc,char**){
    setup();
    if(argc>1){
        run(BEFORE && !PRIOR?0:15,true);
        return 0;
    }
    // All-on first, so the measurements include the cold index builds.
    if(BEFORE)run(PRIOR?15:0);
    else for(int mask=15;mask>=0;--mask)run(mask);
#if !BEFORE
    for(int i=0;i<GC.getNumUnitInfos();++i){
        const auto& u=GC.units[i];
        int sum=0;
        for(int v:u.mod)sum+=v;
        assert(UnitValuation::modifierTotal(i)==sum);
        const auto& modifiers=UnitValuation::promotionClasses(i);
        RuleIndex::IDs actual;
        for(int j=0;j<GC.n;++j)if(u.mod[j])actual.push_back(j);
        assert(modifiers==actual);
        int matches=0;
        for(const auto& other:GC.units){
            if(other.isDefendAgainstUnit(i))++matches;
            if(u.combat!=-1 && other.getDefenderUnitCombat(u.combat))++matches;
        }
        assert(UnitValuation::defenders(i)==matches);
        auto ids=UnitValuation::classes(i,true);
        for(int j=0;j<GC.n;++j)
            if(u.mod[j] || u.target[j] || u.defender[j])assert(ids.next()==j);
        assert(ids.next()==-1);
    }
#endif
}
