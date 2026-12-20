#include "common.h"
#include <cstring>
using ReligionTypes=int;
using CorporationTypes=int;
using BuildingTypes=int;
using SpecialistTypes=int;
using BonusTypes=int;
using TechTypes=int;
using TeamTypes=int;
using PlayerTypes=int;
enum { NO_TECH=-1, MODDERGAMEOPTION_RELIGION_DECAY, MODDERGAMEOPTION_MULTIPLE_RELIGION_SPREAD,
       GAMEOPTION_ADVANCED_REALISTIC_CORPORATIONS, MAX_PLAYERS=51, MAX_TEAMS=51, MAX_PC_PLAYERS=50 };
#ifdef UPDATED
#include "CitySpread.h"
#endif
#define FASSERT_BOUNDS(a,b,c) assert((c)>=(a) && (c)<(b))
#define AddDLLMessage(...)
#define logBBAI(...)
#define GET_PLAYER(i) players[i]
#define GET_TEAM(i) teams[i]
long long links, distances, comparisons, techChecks, buildings, bonuses, draws, presence;
int phase, roundNo;
int getModifiedIntValue(int value,int change) {return value*(100+change)/100;}
int plotDistance(int x,int y,int u,int v) {
    ++distances;
    return std::max(std::abs(x-u),std::abs(y-v));
}
namespace algo {
bool any_of_equal(const std::vector<int>& a,int v) {return std::find(a.begin(),a.end(),v)!=a.end();}
}
struct CvCity;
struct Team {
    int id;
    bool known[256];
    bool isHasTech(int t) const {++techChecks;return known[t];}
    bool isAtWar(int t) const {return (t+id)%7==1;}
    int getCorporationRevenueModifier() const {return id%7-6;}
    bool isFreeTradeAgreement(int t) const {return (id+t)%3==1;}
} teams[MAX_TEAMS];
struct CvPlayer {
    int id;
    bool alive;
    std::vector<const CvCity*> list;
    const auto& cities() const {return list;}
    int getID() const {return id;}
    int getTeam() const {return id;}
    int getStateReligion() const {return id%29;}
    bool isAlive() const {return alive;}
    bool isNoNonStateReligionSpread() const {return id%9==2;}
    bool isNoCorporations() const {return id%13==1;}
    bool isNoForeignCorporations() const {return id%8==3;}
    int getReligionSpreadRate() const {return id-16;}
    int getCorporationSpreadModifier() const {return id%15-12;}
    int getEnvironmentalProtection() const {return id%3;}
    int getLaborFreedom() const {return id%5;}
    int getCorporationInfluence(int) const;
} players[MAX_PLAYERS];
struct Effect {
    int id=0;
    bool empty() const {return !id;}
};
struct Info {
    int id;
    Effect effect;
    std::vector<int> prereqs;
    int getPrereqReligion() const {return id%29;}
    int getSpreadFactor() const {return id*3-1;}
    int getSpread() const {return id%11==0?0:13+id;}
    int getObsoleteTech() const {return id%4?NO_TECH:id+1;}
    int getTechPrereq() const {return id%5?NO_TECH:id;}
    int getGlobalCorporationCommerce() const {return id>=390 && id<431?(id-390)%21:-1;}
    int getPrereqAndTech() const {return id%7==0?NO_TECH:id%256;}
    bool isCompetingCorporation(int v) const {++comparisons;return v==id+3;}
    const auto& getPrereqBonuses() const {return prereqs;}
    const Effect* getPropertyManipulators() const {return &effect;}
};
using CvBuildingInfo=Info;
struct CvGame {
    CvCity* hq[23]={}, *holy[29]={};
    unsigned rng=123456;
    int getGameSpeedType() const {return 0;}
    bool isOption(int) const {return true;}
    bool isModderGameOption(int k) const {return k==MODDERGAMEOPTION_RELIGION_DECAY || roundNo!=1;}
    int getSorenRandNum(int n,const char* name) {
        ++draws;
        rng=rng*1664525u+1013904223u;
        std::cout.write(name,std::strlen(name)+1);
        trace(n); trace((rng>>8)%n);
        return (rng>>8)%n;
    }
    bool isReligionFounded(int r) const {return r!=21;}
    CvCity* getHolyCity(int r) const {return holy[r];}
    CvCity* getHeadquarters(int c) const {return hq[c];}
    bool canEverSpread(int c) const {return c%9!=0;}
    int getTotalPopulation() const {return roundNo==1?0:4420;}
    int getNumCivCities() const {return 382;}
    bool isCompetingCorporation(int,int) const;
    int getAverageCorporationInfluence(const CvCity*,int
#ifdef UPDATED
        ,CitySpread::Network* = nullptr
#endif
    ) const;
};
struct Globals {
    CvGame game;
    Info corp[23], religion[29], building[512];
    CvGame& getGame() {return game;}
    const Info& getCorporationInfo(int i) {return corp[i];}
    const Info& getReligionInfo(int i) {return religion[i];}
    const Info& getBuildingInfo(int i) {++buildings;return building[i];}
    const Info& getSpecialistInfo(int i) {return building[i];}
    int getNumReligionInfos() {return 29;}
    int getNumCorporationInfos() {return 23;}
    int getNumBonusInfos() {return 30;}
    int getNumBuildingInfos() {return 512;}
    int getNumSpecialistInfos() {return 0;}
    int getNumTechInfos() {return 256;}
    Globals& getGameSpeedInfo(int) {return *this;}
    Globals& getMap() {return *this;}
    int maxPlotDistance() {return 144;}
    int getSpeedPercent() {return 100;}
    int getDefineINT(const char*) {return 25;}
    int getRELIGION_SPREAD_DISTANCE_DIVISOR() {return 19;}
    int getCORPORATION_SPREAD_DISTANCE_DIVISOR() {return 25;}
    int getCORPORATION_RESOURCE_BASE_INFLUENCE() {return 17;}
    int getFREE_TRADE_CORPORATION_SPREAD_MOD() {return 23;}
    int getRELIGION_SPREAD_RAND() {return roundNo?320:6000;}
    int getCORPORATION_SPREAD_RAND() {return roundNo?180:3600;}
} GC;
struct CvCity {
    int id,owner,resource=0;
    int m_paiNumBonuses[30]={};
    int m_deferringBonusProcessingCount=0;
    int* m_paiStartDeferredSectionNumBonuses=nullptr;
    struct { void remember(int,int*,int,int*) {} } m_deferredBonusChanges;
    void processNumBonusChange(int,int,int) {}
    void changeNumBonuses(int,int);
    bool faith[29]={}, corp[23]={};
    int m_paiReligionInfluence[29]={};
#ifdef UPDATED
    mutable CitySpread::Resources m_spreadResources;
    mutable std::vector<int> m_influentialReligions;
    mutable bool m_religionsIndexed=false;
    void collectReligionSpread(CitySpread::Network&,int,std::vector<int>&) const;
#endif
    int getOwner() const {return owner;}
    int getTeam() const {return owner;}
    int getX() const {return id*17%144;}
    int getY() const {return id*13%96;}
    int getPopulation() const {return (id+phase)%23+1;}
    bool isConnectedTo(const CvCity* dest) const {
        ++links;
        return id%43!=1 && ((id+phase)%7==dest->id%7 || owner==dest->owner);
    }
    bool isHasReligion(int r) const {++presence;return faith[r];}
    bool isHasCorporation(int c) const {++presence;return corp[c];}
    bool isActiveCorporation(int c) const {return corp[c] && (id+c+roundNo)%9!=3;}
    void setHasReligion(int r,bool v,bool,bool) {faith[r]=v;trace(1000+r);trace(v);}
    void setHasCorporation(int c,bool v,bool,bool) {corp[c]=v;trace(2000+c);trace(v);}
    std::vector<int> getHasBuildings() const {return {};}
    bool isReligiouslyLimitedBuilding(int) const {return false;}
    bool isDisabledBuilding(int) const {return false;}
    int getSpecialistCount(int) const {return 0;}
    int getFreeSpecialistCount(int) const {return 0;}
    void changeHasBuilding(int b,bool) {trace(b);}
    int getNumBonuses(int b) const {++bonuses;return (id+b*7+resource)%5+m_paiNumBonuses[b];}
    bool hasBonus(int b) const {return getNumBonuses(b)>0;}
    int getReligionCount() const {return std::count(faith,faith+29,true);}
    int getCorporationCount() const {return std::count(corp,corp+23,true);}
    uint32_t getReligionInfluence(int r) const {return std::max(0,m_paiReligionInfluence[r]);}
    void changeReligionInfluence(int,int);
    int getCorporationInfluence(int) const;
    void doReligion();
    void doCorporation();
} cities[382];
using ManipCallbackFn=void (*)(const Effect*);
struct CvGameObjectCity {
    CvCity* m_pCity;
    void foreachManipulator(ManipCallbackFn) const;
};
