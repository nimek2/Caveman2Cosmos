// Run the actual DLL index over deterministic rule records and optional base XML.
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <iostream>
#include <map>
#include <vector>
#include "AdaptiveCityManagement.h"
#include "RuleIndex.h"
AdaptiveCities::Switch AdaptiveCities::option;
using RuleIndex::IDs;
typedef int BuildingTypes, TechTypes, UnitTypes, TeamTypes, RouteTypes, FeatureTypes, BonusTypes,
    BuildTypes, ImprovementTypes, ProjectTypes, ProcessTypes, CivicTypes, ReligionTypes, PropertyTypes,
    CorporationTypes, PromotionTypes, SpecialBuildingTypes;
enum { MAX_TEAMS=3, NO_BUILDING=-1, NO_SPECIALBUILDING=-1, NO_ROUTE=-1, NO_COMMERCE=-1,
    NO_BONUS=-1, UNITAI_SETTLE=0, UNITAI_ICBM=1, NUM_YIELD_TYPES=3, PROPERTYSOURCE_CONSTANT=1,
    GAMEOPTION_COMBAT_HEART_OF_WAR, AISCALE_CITY=0, AISCALE_AREA, AISCALE_PLAYER, AISCALE_TEAM };
#define foreach_(x, y) for (x : (y))
#define map_keys 0
const IDs& operator|(const IDs& ids, int) { return ids; }
namespace algo {
    bool any_of_equal(const IDs& ids, int id) { return std::find(ids.begin(),ids.end(),id)!=ids.end(); }
}
enum {DOMAIN_SEA=1, DOMAIN_AIR=2, UNITAI_MISSIONARY=2, UNITAI_WORKER, UNITAI_WORKER_SEA,
      UNITAI_ASSAULT_SEA, UNITAI_SETTLER_SEA, UNITAI_ATTACK, UNITAI_ATTACK_CITY,
      UNITAI_CITY_DEFENSE, UNITAI_CITY_COUNTER, UNITAI_RESERVE, UNITAI_COLLATERAL};
namespace UnitValuation {bool literalProperties(int i) {return i%17!=0;}}
bool war;
int scale;
struct CvTeam {
    std::vector<bool> known, obsolete;
    bool isHasTech(int t) const { return t<0 || known.at(t); }
    bool isObsoleteBuilding(int b) const { return obsolete.at(b); }
    bool isForceRevealedBonus(int) const { return false; }
    int getNumCities() const { return scale+3; }
    int id=0;
    int getID() const { return id; }
} teams[MAX_TEAMS];
#define GET_TEAM(i) teams[i]
#define GET_PLAYER(i) (*this)
struct CvPropertySource {
    int type, prop;
    int getProperty() const { return prop; }
    int getType() const { return type; }
} sources[] = {{1,0},{1,1},{2,2}};
typedef std::pair<int,IDs> PlotArray;
struct Info {
    int id=0, tech=-1, special=-1, obsolete=-1, specialist=-1;
    IDs extra, changes, req, features, freeBonuses, choices, requiredBonuses;
    int mandatory=-1;
    bool condition=false;
    const Info* getTrainCondition() const {return condition ? this : nullptr;}
    const IDs& getFreeBonuses() const {return freeBonuses;}
    std::vector<const CvPropertySource*> props;
    int getPrereqAndTech() const { return tech; }
    const IDs& getPrereqAndTechs() const { return extra; }
    int getTechPrereq() const { return tech; }
    int getPrereqTech() const { return tech; }
    int getTechPrereqAnyone() const { return tech; }
    int getSpecialBuilding() const { return special; }
    int getObsoleteTech() const { return obsolete; }
    int getReligionType() const { return id%4; }
    const IDs& getTechYieldChanges100() const { return changes; }
    const IDs& getTechCommerceChanges100() const { return changes; }
    const IDs& getTechYieldModifiers() const { return changes; }
    const IDs& getTechCommerceModifiers() const { return changes; }
    bool isAnyTechSpecialistChanges() const { return specialist>=0; }
    bool getTechSpecialistChangeArray(int t) const { return t==specialist; }
    const IDs& getPrereqNumOfBuildings() const { return req; }
    bool EnablesOtherBuildings() const { return id%13==0; }
    int getFreeAreaBuilding() const { return id%17==0 ? 1 : -1; }
    const Info* getPropertyManipulators() const { return this; }
    const std::vector<const CvPropertySource*>& getSources() const { return props; }
    int getNumPrereqAndBuildings()const{return req.size();}
    int getPrereqAndBuilding(int i)const{return req.at(i);}
    int getAirCombat()const{return id%5;}
    int getAdvisorType()const{return id%3;}
    bool isInquisitor()const{return id%19==0;}
    int getReligionSpreads(int i)const{return id%13==i;}
    int getCorporationSpreads(int i)const{return id%23==i;}
    bool getUnitAIType(int i)const{return (id+i)%5==0;}
    int getDefaultUnitAIType() const { return id%7; }
    int getRoute() const { return id%2 ? -1 : 0; }
    int getPrereqBonus() const { return 1; }
    bool isPrereqOrCivics(int i) const { return id%2 && (i==2 || i==3); }
    bool isPrereqAndCivics(int i) const { return id%3 && (i==0 || i==4); }
    int getPrereqPopulation() const { return id%7; }
    int getNumPopulationEmployed() const { return id%4; }
    const IDs& getPrereqAndBonuses() const { return requiredBonuses; }
    int getPrereqAndBonus() const { return mandatory; }
    const IDs& getPrereqOrBonuses() const { return choices; }
    int getFeatureTech(int f) const { return features.at(f); }
    int getBonusProductionModifier(int k) const { return id%7==k ? 30 : 0; }
    int getTechYieldChanges(int t,int y) const { return tech==t && y==2 ? -2 : 0; }
    int getTechReveal() const { return tech; }
    int getTechCityTrade() const { return -1; }
    int getTechObsolete() const { return -1; }
    int getAIObjective() const { return 0; }
    int getDomainType() const { return id%3; }
    bool getNotUnitAIType(int ai) const { return (id+ai)%11==0; }
    bool isFound() const { return id%7==0; }
    int getUnitCombatRepelModifier(int i,bool raw=false) const { return raw||war ? id%5-i : 0; }
    int getUnitCombatRepelAgainstModifier(int i,bool raw=false) const { return raw||war ? i+3 : 0; }
    int getUnitCombatDefenseAgainstModifier(int i) const { return id%9-i; }
    bool isMayDamageAttackingUnitCombatType(int i) const { return i==id%5; }
    int getDamageAttackerChance() const { return id%3; }
    int getDamageToAttacker() const { return 5; }
    bool isDamageAllAttackers() const { return id%2; }
    int getBonusYieldModifier(int,int) const { return id%2; }
    int getBonusYieldChanges(int,int) const { return 0; }
    int getVicinityBonusYieldChanges(int,int) const { return 0; }
    std::vector<PlotArray> getPlotYieldChanges() const { return {{0,{0,0,-(id%3)}}}; }
    bool isAnySpecialistYieldChanges() const { return id%3!=0; }
    int getSpecialistYieldChange(int i,int y) const { return id%3 ? (id+i+y)%7-3 : 0; }
    int getOperationalRangeMin() const { return -10; }
    int getOperationalRangeMax() const { return id==4 ? -10 : 100; }
    int getAIWeight() const { return id%2 ? -4 : 2; }
    int getAIScaleType() const { return id%4; }
};
typedef Info CvBonusInfo, CvBuildingInfo, CvBuildInfo, CvUnitInfo, CvPropertyInfo;
struct Rules {
    int techs=13, features=8;
    std::vector<Info> buildings, units, builds, special, misc;
    int getNumTechInfos() const { return techs; }
    int getNumFeatureInfos() const { return features; }
    int getNumUnitCombatInfos() const { return 11; }
    int getNumSpecialistInfos() const { return 6; }
    int plots=0;
    int numPlots() const { return plots; }
    const Rules& getMap() const { return *this; }
    const Rules& getGame() const { return *this; }
    bool isOption(int) const { return war; }
#define INFO(name, rows) int getNum##name##Infos() const { return rows.size(); } \
    const Info& get##name##Info(int i) const { return rows.at(i); }
    INFO(Building, buildings) INFO(Unit, units) INFO(Build, builds) INFO(SpecialBuilding, special)
    INFO(Improvement, misc) INFO(Project, misc) INFO(Process, misc) INFO(Religion, misc)
    INFO(Corporation, misc) INFO(Promotion, misc) INFO(Civic, misc) INFO(Route, misc)
    INFO(Property, misc) INFO(Bonus, misc)
} GC;
struct CvCity {
    int turn;
    bool hasBuilding(int i) const { return (turn+i)%9==0; }
    bool hasBonus(int i) const { return (turn+i)%3!=0; }
    int getNumPopulationEmployed() const { return turn%3; }
    int getPopulation() const { return turn%12+1; }
};
namespace EmpireAI { bool enabled; }
#define PROFILE_EXTRA_FUNC()
#include "RuleIndex.inl"
int range(int v,int lo,int hi) { return std::min(hi,std::max(lo,v)); }
struct CvProperties {
    int current;
    bool isCivic(int i) const { return current & (1<<i); }
    int getValueByProperty(int) const { return current; }
    const CvProperties* getPropertiesConst() const { return this; }
    int getTeam() const { return 0; }
    int getOwner() const { return 0; }
    const CvProperties* area() const { return this; }
    int getCitiesPerPlayer(int) const { return scale+1; }
    int getNumCities() const { return scale+2; }
#include "methods.inc"
};

#include "prerequisites.inc"
using namespace RuleIndex;
void loadIDs(IDs& ids) {
    int n;
    std::cin >> n;
    ids.resize(n);
    for (int& id : ids) std::cin >> id;
}

void initialize(bool xml) {
    int buildings=97, units=83, builds=15, special=3;
    if (xml) std::cin >> GC.features >> special >> buildings >> units >> builds;
    GC.special.resize(special);
    GC.buildings.resize(buildings);
    GC.units.resize(units);
    GC.builds.resize(builds);
    GC.misc.resize(5);
    for (auto rows : {&GC.special,&GC.buildings,&GC.units,&GC.builds,&GC.misc}) {
        int id=0;
        for (Info& b : *rows) {
            b.id=id++;
            b.tech=b.id%GC.techs;
            if (rows==&GC.special) {
                if (xml) std::cin >> b.tech;
                else b.obsolete=b.id+4;
            } else if (rows==&GC.builds) {
                b.features.assign(GC.features,-1);
                if (xml) {
                    int n,f,t;
                    std::cin >> n;
                    while (n--) { std::cin >> f >> t; b.features.at(f)=t; }
                } else b.features[b.id%4]=b.id%2;
            } else if (rows!=&GC.misc) {
                if (xml) {
                    std::cin >> b.tech >> b.special;
                    loadIDs(b.extra);
                    loadIDs(b.changes);
                    loadIDs(b.freeBonuses);
                    loadIDs(b.req);
                    loadIDs(b.choices);
                    loadIDs(b.requiredBonuses);
                    std::cin >> b.mandatory >> b.condition;
                } else {
                    if (b.id%2) b.tech=-1;
                    if (b.id%3==0) b.extra={1,2,1};
                    if (b.id%5==0 && rows==&GC.buildings) b.special=b.id%3;
                    if (b.id%7==0) { b.req={6,2,6}; b.changes={0,1,0}; b.specialist=11; }
                    if (b.id%9==0) b.obsolete=9;
                    b.mandatory=b.id%5;
                    b.requiredBonuses={b.id%7, (b.id+2)%7};
                    b.choices=b.extra;
                    b.condition=b.id%11==0;
                    if(b.id%3==0) b.freeBonuses={1,3,1};
                }
                if (b.id%3) b.props={sources+1,sources,sources+1};
                else b.props={sources+2};
            } else { b.extra=b.choices={1,2}; b.obsolete=b.id; }
        }
    }
    assert(std::cin);
    for (auto& team : teams) {
        team.known.assign(GC.techs,false);
        team.obsolete.assign(buildings,false);
    }
}

void checkRows() {
    long direct=0, value=0, units=0, features=0, probes=0;
    for (int t=0; t<GC.techs; ++t) {
        IDs required, changed, effects, trains, removes;
        for (const auto& b : GC.buildings) {
            bool tech=b.tech==t || algo::any_of_equal(b.extra,t)
                || (b.special>=0 && GC.special[b.special].tech==t);
#ifdef HAVE_BASELINE
            assert(tech==isTechRequiredForBuilding(t,b.id));
#endif
            if (tech) required.push_back(b.id);
            if (tech || algo::any_of_equal(b.changes,t) || b.specialist==t) changed.push_back(b.id);
            if (b.obsolete==t || (b.special>=0 && GC.special[b.special].obsolete==t) || b.specialist==t)
                effects.push_back(b.id);
        }
        for (const auto& u : GC.units) {
            bool tech=u.tech==t || algo::any_of_equal(u.extra,t);
#ifdef HAVE_BASELINE
            assert(tech==isTechRequiredForUnit(t,u.id));
#endif
            if (tech) trains.push_back(u.id);
        }
        for (int f=0; f<GC.features; ++f)
            for (const auto& b : GC.builds) {
                ++probes;
                if (b.features[f]==t) { removes.push_back(f); break; }
            }
        assert(related(TECH_BUILDINGS,t)==required && related(TECH_BUILDING_VALUE,t)==changed);
        assert(related(TECH_BUILDING_EFFECTS,t)==effects && related(TECH_FEATURES,t)==removes);
        assert(related(TECH_UNITS,t)==trains);
        direct+=required.size(); value+=changed.size(); units+=trains.size(); features+=removes.size();
    }
    printf("PASS %d techs, buildings %d -> %ld direct / %ld with effects, units %d -> %ld, "
           "feature checks %ld -> %ld matches (+%d one-time probes)\n", GC.techs,
           GC.techs*GC.getNumBuildingInfos(),direct,value,GC.techs*GC.getNumUnitInfos(),units,
           probes,features,GC.features*GC.getNumBuildInfos());
    for (int k=0; k<5; ++k) {
        for (auto kind : {TECH_PROJECTS,TECH_PROCESSES,TECH_IMPROVEMENTS,TECH_IMPROVEMENT_YIELDS,
                          TECH_CIVICS,TECH_RELIGIONS,TECH_CORPORATIONS,TECH_OBSOLETE_CORPORATIONS,
                          TECH_OBSOLETE_PROMOTIONS,BONUS_PROJECTS})
            assert(related(kind,k)==IDs(1,k));
        assert(revealed(k)==IDs(1,k));
        IDs expected, routes;
        for (auto& u : GC.units)
            if (u.mandatory==k || algo::any_of_equal(u.requiredBonuses,k) || u.id%7==k || algo::any_of_equal(u.choices,k)) expected.push_back(u.id);
        for (auto& b : GC.builds)
            if (b.id%2==0 && (k==1 || k==2)) routes.push_back(b.id);
        assert(related(BONUS_UNITS,k)==expected && related(BONUS_ROUTES,k)==routes);
    }
    for (int ai=0;ai<=UNITAI_COLLATERAL+1;++ai) {
        Scan scan(&role(ai,ai%3),0,true);
        for (int i=GC.getNumUnitInfos()-1;i>=0;--i)
            if ((ai==1 || i%3==ai%3) && (i+ai)%11 && (ai==0 || i%7)
                && (ai==1 || ai==2 || ai>UNITAI_COLLATERAL || i%17==0
                    || ((ai!=0 || i%7==0) && (i+ai)%5==0))) assert(scan.next()==i);
        assert(scan.next()==-1);
    }
    int full=0, basic=0, bulk=0;
    for(const auto& b:GC.buildings){
        if(related(BUILDING_UNITS,b.id).empty() && b.freeBonuses.empty()) continue;
        IDs direct, withConditions;
        for(const auto& u:GC.units){
            bool match=algo::any_of_equal(u.req,b.id);
            for(int k:b.freeBonuses)
                match |= u.mandatory==k || algo::any_of_equal(u.requiredBonuses,k) || algo::any_of_equal(u.choices,k);
            if(match) direct.push_back(u.id);
            if(match || u.condition) withConditions.push_back(u.id);
        }
        assert(related(CONDITIONALLY_ENABLED_UNITS,b.id)==withConditions);
        assert(related(ENABLED_UNITS,b.id)==direct);
        full+=GC.getNumUnitInfos(); basic+=direct.size(); bulk+=withConditions.size();
    }
    printf("PASS unit candidates per building sweep %d -> %d basic / %d bulk\n",full,basic,bulk);
    for(int key=0;key<24;++key){
        for(auto k:{BUILDING_UNITS,SEA_UNITS,AIR_POWER,INQUISITORS,MISSIONARIES,RELIGION_UNITS,CORPORATION_UNITS}){
            IDs slow;
            for(int i=0;i<GC.getNumUnitInfos();++i){
                const auto& u=GC.getUnitInfo(i);
                if((k==BUILDING_UNITS && algo::any_of_equal(u.req,key))
                || (k==SEA_UNITS && key==0 && u.getDomainType()==DOMAIN_SEA)
                || (k==AIR_POWER && key==0 && u.getDomainType()==DOMAIN_AIR && u.getAirCombat()>0)
                || (k==INQUISITORS && key==0 && u.isInquisitor())
                || (k==MISSIONARIES && key==0 && u.getDefaultUnitAIType()==UNITAI_MISSIONARY && u.getAdvisorType()==1)
                || (k==RELIGION_UNITS && u.getReligionSpreads(key))
                || (k==CORPORATION_UNITS && u.getCorporationSpreads(key))) slow.push_back(i);
            }
            assert(related(k,key)==slow);
        }
    }
    for (auto scan : {candidates(false,TECH_UNITS,0,7,true),candidates(true,TECH_UNITS,-1,7,true)}) {
        for (int i=6;i>=0;--i) assert(scan.next()==i);
        assert(scan.next()==-1);
    }
}

void checkCities(int rounds) {
    AdaptiveCities::option.beginRound(true);
    long full=0, actual=0;
    for (int turn=0; turn<rounds; ++turn) {
        int owner=turn%3;
        CvTeam& team=teams[owner];
        if (turn==7 || turn==11) AdaptiveCities::option.beginRound(turn==11);
        if (turn==19) {
            resetTeam(owner);
            std::fill(team.known.begin(),team.known.end(),false);
        }
        for (int j=0; j<1+GC.techs/32; ++j) {
            int t=(turn*137+j*17)%GC.techs;
            team.known[t]=!team.known[t];
            techChanged(owner,t);
        }
        int id=turn*31%GC.getNumBuildingInfos();
        team.obsolete[id]=!team.obsolete[id];
        obsoleteChanged(owner,id);
        for (int p=-1; p<3; ++p) {
            Buildings choices(owner,GC.getNumBuildingInfos(),p);
            IDs ref, got;
            for (const auto& b : GC.buildings) {
                if (!team.isHasTech(b.tech) || team.obsolete[b.id]
                    || (b.special>=0 && !team.isHasTech(GC.special[b.special].tech))) continue;
                bool valid=true;
                for (int t : b.extra) if (!team.isHasTech(t)) valid=false;
                if (valid && (p<0 || !(b.id%13) || !(b.id%17) || (b.id%3 && p<2))) ref.push_back(b.id);
            }
            for (int i=choices.next(0); i<GC.getNumBuildingInfos(); i=choices.next(i+1)) got.push_back(i);
            if (AdaptiveCities::option.enabled) {
                assert(got==ref);
                if (p<0) { full+=GC.buildings.size(); actual+=got.size(); }
            } else assert(got.size()==GC.buildings.size());
        }
    }
    printf("PASS ordered construction candidates, three teams, %d rounds, normal scans %ld -> %ld\n",
           rounds,full,actual);
}

void checkScores() {
    CvProperties city;
    for (bool active : {false,true}) {
        AdaptiveCities::option.beginRound(active);
        EmpireAI::enabled=active;
        for (city.current=0; city.current<32; ++city.current)
            for (auto& b : GC.buildings) {
                int i=b.id, turn=city.current;
                CvCity town={turn};
                bool expected=(turn+i)%9 && turn%12+1>=std::max(i%7,1+turn%3+i%4)
                    && (turn+i%5)%3 && (b.extra.empty() || town.hasBonus(1) || town.hasBonus(2));
                for(int bonus:b.requiredBonuses) expected &= town.hasBonus(bonus);
                assert(localRequirements(town,i)==(!active || expected));
#ifdef HAVE_BASELINE
                assert(city.valid(i)==city.validBefore(i));
#else
                assert(city.valid(i)==((i%2==0 || (turn&12)) && (i%3==0 || (turn&17)==17)));
#endif
            }
        for (bool option : {true,false,true}) {
            war=option;
            for (const auto& b : GC.buildings) {
                assert(hasGenericYields(b.id)==bool(b.id%2 || b.id%3));
#ifdef HAVE_BASELINE
                assert(defense(b.id)==city.combat(b));
#else
                assert(defense(b.id)==defenseValue(b,war));
#endif
                for (int population : {1,6,6,262,6,53}) for (int y=0; y<3; ++y) {
                    int sum=0;
                    for (int s=5; s>=0; --s) sum+=b.getSpecialistYieldChange(s,y)*population/5;
                    assert(specialistYield(b.id,y,population)==sum);
                }
            }
        }
        for (int p=0; p<5; ++p) for (city.current=-51; city.current<305; ++city.current)
            for (int delta=-20; delta<=20; ++delta) for (scale=1;scale<=3;++scale) {
#ifdef HAVE_BASELINE
                assert(city.score(p,delta)==city.baseline(p,delta));
#else
                int actual=city.score(p,delta);
                AdaptiveCities::option.enabled=false;
                assert(actual==city.score(p,delta));
                AdaptiveCities::option.enabled=active;
#endif
            }
    }
    puts("PASS civics, population, bonuses, defense, yield rounding, collisions, property scale and level changes");
}

int main() {
    int techs;
    std::cin >> techs;
    if (techs) GC.techs=techs;
    initialize(techs!=0);
    checkRows();
    checkCities(techs ? 96 : 256);
    if (!techs) {
        assert(related(AMOUNT_REQUIRED,7)==IDs({2,6}));
        assert(related(AMOUNT_DEPENDENTS,2)==related(AMOUNT_DEPENDENTS,6));
        assert(related(TECH_SPECIAL_BUILDINGS,2)==IDs(1,2));
        checkScores();
    }
}
