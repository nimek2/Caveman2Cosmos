#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdint>
#include <cstdio>
#include <map>
#include <random>
#include <vector>
#include "AdaptiveCityManagement.h"
#include "RuleIndex.h"
namespace RuleIndex {
    // The mock player below returns zero for every building requirement.
    const IDs& related(Relation kind, int) { assert(kind == AMOUNT_REQUIRED); static const IDs none; return none; }
}

#define PROFILE_EXTRA_FUNC()
#define PROFILE_FUNC()
#define FASSERT_BOUNDS(a,b,c)
#define SAFE_DELETE_ARRAY(p) delete[] p
#define foreach_(item,range) for(item : range)
#define GET_PLAYER(id) player
#define GET_TEAM(id) GC
typedef int BuildingTypes, CommerceTypes, BonusTypes, SpecialistTypes, CorporationTypes, ReligionTypes;
typedef std::pair<int,std::vector<int> > TechCommerceArray;
enum { NO_PLAYER=-1, NO_SPECIALIST=-1, NO_CORPORATION=-1, NO_RELIGION=-1,
       COMMERCE_GOLD, COMMERCE_RESEARCH, COMMERCE_CULTURE, COMMERCE_ESPIONAGE,
       NUM_COMMERCE_TYPES, YIELD_COMMERCE=2, NUM_YIELD_TYPES=3, NUM_CITY_PLOTS=37,
       AI_VICTORY_CULTURE1, AI_VICTORY_CULTURE3, AI_VICTORY_SPACE1, MAX_INT=INT_MAX };
namespace AdaptiveCities { Switch option; }
static int calls, visits, freeQueries;
struct CvBuildingInfo {
    int flags=0, culture=0;
    bool trade=false;
    bool isAnyBonusYieldModifiers()const{return flags&1;}
    bool isAnyBonusYieldChanges()const{return flags&2;}
    bool isAnyVicinityBonusYieldChanges()const{return flags&4;}
    bool isAnyBonusCommerceModifiers()const{return flags&8;}
    bool isAnyBonusCommercePercentChanges()const{return flags&16;}
    int getBonusYieldModifier(int b,int)const{return (flags&1)&&b==901?11:0;}
    int getBonusYieldChanges(int b,int)const{return (flags&2)&&b==0?-7:0;}
    int getVicinityBonusYieldChanges(int b,int)const{return (flags&4)&&b==15?9:0;}
    int getBonusCommerceModifier(int b,int c)const{++visits;return (flags&8)&&b==17?10+c:0;}
    int getBonusCommercePercentChanges(int b,int c)const{return (flags&16)&&b==15?30+c:0;}
    int getCommerceChange(int c)const{return c==COMMERCE_CULTURE?culture:c-1;}
    bool isForceAllTradeRoutes()const{return trade;}
    int getCommerceModifier(int)const{return 2;}
    int getCommercePerPopChange(int)const{return 0;}
    int getYieldModifier(int)const{return 5;}
    int getSpecialistCommerceChange(int,int c)const{return c-1;}
    int getFreeSpecialistCount(int)const{return 0;}
    int getFreeSpecialist()const{return 0;}
    int getNumPopulationEmployed()const{return 0;}
    int getCommerceChangeDoubleTime(int)const{return 0;}
    int getGlobalCommerceModifier(int)const{return 0;}
    int getSpecialistExtraCommerce(int)const{return 0;}
    int getStateReligionCommerce(int)const{return 0;}
    int getReligionType()const{return -1;}
    int getGlobalReligionCommerce()const{return -1;}
    int getGlobalCorporationCommerce()const{return -1;}
    int getFoundsCorporation()const{return -1;}
    bool isCommerceFlexible(int)const{return false;}
    std::vector<TechCommerceArray> getTechCommerceChanges100()const{return {};}
} buildings[64];
struct Engine {
    int getNumBonusInfos()const{return 902;}
    int getNumBuildingInfos()const{return 64;}
    int getNumSpecialistInfos()const{return 1;}
    int getNumCorporationInfos()const{return 0;}
    bool getTREAT_NEGATIVE_GOLD_AS_MAINTENANCE()const{return false;}
    const CvBuildingInfo& getBuildingInfo(int i)const{return buildings[i];}
    const Engine& getGame()const{return *this;}
    const Engine& getReligionInfo(int)const{return *this;}
    const Engine& getCorporationInfo(int)const{return *this;}
    int getGlobalReligionCommerce(int)const{return 0;}
    int getHeadquarterCommerce(int)const{return 0;}
    int countReligionLevels(int)const{return 0;}
    int countCorporationLevels(int)const{return 0;}
    int culturalVictoryNumCultureCities()const{return 3;}
    int getBuildingCommerceTechModifier(int,int)const{return 0;}
    int getBuildingYieldTechModifier(int,int)const{return 0;}
    bool isCompetingCorporation(int,int)const{return false;}
    bool isHasTech(int)const{return true;}
} GC;
struct CvPlayer {
    std::map<short,uint16_t> m_freeBuildingCount;
    bool hasFreeCultureBuilding()const;
    bool isBuildingFree(int b)const{
        ++freeQueries;
        auto it=m_freeBuildingCount.find(b);
        return it!=m_freeBuildingCount.end()&&it->second;
    }
    bool human=false, npc=false, dirty=false;
    int forced=0, rebuilds=0, base=20, extra=5;
    bool isHumanPlayer(bool)const{return human;}
    int calculateTotalExports(int)const{return base+(forced?extra:0);}
    void changeForceAllTradeRoutes(int change){
        forced+=change;
        ++rebuilds;
        if(dirty&&change<0){base+=3;dirty=false;}
    }
    int getCommercePercent(int c)const{return 10*(c+1);}
    int specialistCommerce(int,int)const{return 0;}
    int getStateReligion()const{return -1;}
    int getStateReligionBuildingCommerce(int)const{return 0;}
};
struct Result {
    std::vector<int> weights;
    int total,unique;
    bool culture;
};
namespace EmpireAI {
    bool on=false;
    const CvPlayer* plan(const CvPlayer& p){return on?&p:NULL;}
}
struct CvPlayerAI: CvPlayer {
    int getBuildingCommerceChange(int,int)const{++calls;return 0;}
    int AI_bonusVal(int b)const{return b+1;}
    int getNumTradeableBonuses(int b)const{return b%3==1;}
    Result site(const std::vector<int>& eligible,bool bStartingLoc,bool bEasyCulture)const{
        std::vector<int> weights;
        int iTempValue;
        #include "site.inc"
    }
    bool AI_isDoVictoryStrategy(int)const{return false;}
    bool AI_isFinancialTrouble()const{return false;}
    int AI_commerceWeight(int c,const void*)const{return 80+10*c;}
    int getTotalPopulation()const{return 10;}
    int getCommerceRate(int)const{return 20;}
    int getBuildingCountPlusMaking(int)const{return 1;}
    int getBuildingCount(int)const{return 1;}
    int getBuildingPrereqBuilding(int,int,int)const{return 0;}
    int getHasReligionCount(int)const{return 0;}
    int AI_corporationValue(int,const void*)const{return 0;}
    bool hasHeadquarters(int)const{return false;}
    bool isNoCorporations()const{return true;}
    bool isCommerceFlexible(int)const{return false;}
    int getNumCities()const{return 3;}
} player;
struct CvCity {
    #include "fields.inc"
    bool useAdaptiveValuation()const;
    int getBaseCommerceRateFromBuilding100(int,int,BuildingEvaluation*)const;
    int getOwner()const{return 0;}
    bool isNPC()const{return player.npc;}
    int getBuildingCommerceChange(int,int)const{return 0;}
    int getAdditionalBaseCommerceRateBySpecialist(int,int,int)const{return 0;}
    int getBestSpecialist(int)const{return -1;}
    void removeWorstCitizenActualEffects(int,int&,int&,int&,int*,int*)const{assert(false);}
    int getPopulation()const{return 10;}
    bool hasBonus(int b)const{++visits;return b==0||b==15||b==901;}
};
struct CvCityAI : CvCity {
    int getBuildingCommerceValue(int,int,int*,int*,int*,int*,BuildingEvaluation*)const;
    int AI_getBuildingCommerceValue(int,const CvBuildingInfo&,bool,bool,bool,int*,int*,int*,int*,int*,int,int,BuildingEvaluation*)const;
    int limitedWonderLimit(int)const{return -1;}
    int calculateCulturePercent(int)const{return 90;}
    int getTotalCommerceRateModifier(int)const{return 100;}
    int getPlotYield(int)const{return 3;}
    int findCommerceRateRank(int)const{return 2;}
    int getBaseYieldRateFromBuilding100(int,int)const{return 80;}
    int getBaseYieldRate(int)const{return 12;}
    bool hasVicinityBonus(int b)const{return b==15;}
    int getBaseCommerceRate(int c)const{return 10+c;}
    bool isHasCorporation(int)const{return false;}
    int getBuildingCommerce(int)const{return 0;}
    int AI_calculateTargetCulturePerTurn()const{return 1;}
} city;
#include "methods.inc"

// The uncached route asks for focus values first. The batch route uses
// the opposite order. Include the same separate large-culture adjustment.
static std::vector<int> score(bool enabled, bool focusFirst, int trade, int flags, int extra, int initial){
    AdaptiveCities::option.beginRound(enabled);
    buildings[0].flags=flags;
    buildings[0].trade=trade!=0;
    buildings[0].culture=2;
    player.dirty=trade==2;
    player.extra=extra;
    player.forced=initial;
    player.base=20;
    calls=visits=player.rebuilds=0;
    int yields[3]={0,0,2}, specialists[4]={0,-2,1,1};
    int base[4], ranks[4], total[4]={51,52,53,54};
    std::fill_n(base,4,MAX_INT);
    std::fill_n(ranks,4,MAX_INT);
    CvCity::BuildingEvaluation local;
    auto evaluation=city.useAdaptiveValuation()?&local:NULL;
    std::vector<int> scores;
    for(bool focus:{focusFirst,!focusFirst}){
        if(focus){
            const int channels[]={0,1,2,2,3};
            for(int i=0;i<5;++i){
                int value=city.getBuildingCommerceValue(0,channels[i],yields,specialists,base,total,evaluation);
                scores.push_back(i==3?value/5:value);
            }
        } else {
            scores.push_back(city.AI_getBuildingCommerceValue(0,buildings[0],false,true,false,
                yields,specialists,base,total,ranks,-1,18,evaluation));
        }
    }
    const bool reuse=evaluation&&trade!=2;
    assert(calls==(reuse?4:9));
    assert(player.rebuilds==(!trade?0:reuse?2:18));
    assert(player.forced==initial && player.base==(trade==2?23:20));
    if(!flags)assert(visits==(evaluation?0:24354));
    return scores;
}

int main(){
    int cases=0;
    for(int flags=0;flags<32;++flags)for(int trade=0;trade<3;++trade)
    for(int extra:{-7,0,5})for(int initial:{0,1})for(bool focus:{false,true}){
        auto ref=score(false,focus,trade,flags,extra,initial);
        assert(score(true,focus,trade,flags,extra,initial)==ref);
        ++cases;
    }
    player.human=true;
    score(true,false,1,0,5,0);
    player.human=false;player.npc=true;
    score(true,true,1,0,-7,0);
    player.npc=false;
    std::printf("PASS %d valuation pairs, 32 effect masks, stable trade 18 -> 2, stale exports fallback, human and NPC exclusions\n",cases);
    std::printf("Empty effects: 24354 -> 0 resource iterations, raw calls 9 -> 4, %zu bytes local\n",sizeof(CvCity::BuildingEvaluation));

    std::mt19937 rng(128);
    buildings[17].culture=2;buildings[63].culture=-1;
    for(int n=0;n<1000;++n){
        std::vector<int> eligible;
        int count=n%38;
        for(int j=0;j<count;++j)eligible.push_back(n==37?j:(n%3==0?901:rng()%902));
        player.m_freeBuildingCount={{17,uint16_t(n%2)},{63,1},{11,2}};
        const bool start=n%5==0, easy=n%7==0;
        EmpireAI::on=false;
        auto ref=player.site(eligible,start,easy);
        EmpireAI::on=true;freeQueries=0;
        auto current=player.site(eligible,start,easy);
        assert(!freeQueries && current.total==count && current.total==ref.total);
        assert(ref.weights==current.weights && ref.unique==current.unique);
        assert(ref.culture==current.culture && current.culture==(easy||n%2==1));
        if(n==37)assert(current.unique==37);
    }
    std::puts("PASS 1000 site pairs, duplicates, starting locations, free culture and 37 distinct bonuses");
}
