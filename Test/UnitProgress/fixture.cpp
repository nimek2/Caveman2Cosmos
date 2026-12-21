#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include <cstring>
#include <map>
#include <set>
#include <vector>
#include "UnitProgress.h"
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define FAssertMsg(x,y) assert(x)
#define FErrorMsg(x) assert(false)
#define LOG_BBAI_UNIT(...)
#define logBBAI(...)
#define logAiEvaluations(...)
#define GET_PLAYER(n) players[n]
#define GET_TEAM(n) teams[n]
#define foreach_(decl,seq) for(decl : seq)
using UnitTypes=int;
using PlayerTypes=int;
using TeamTypes=int;
using PromotionLineTypes=int;
using PromotionTypes=int;
using UnitCombatTypes=int;
using UnitAITypes=int;
using TechTypes=int;
struct PromotionRequirements {using flags=int; enum {Promote=1,ForLeader=2};};
enum { DOMAIN_SEA=1, MAX_PC_PLAYERS=2, MAX_PLAYERS=2, MAX_TEAMS=2, N=256, P=512,
    UNITAI_WORKER=7, UNITAI_SUBDUED_ANIMAL, UNITAI_ESCORT_SEA, GAMEOPTION_COMBAT_SIZE_MATTERS,
    NO_UNIT=-1, NO_UNITAI=-1, NO_TEAM=-1, NO_TECH=-1, NO_RELIGION=-1, NO_PLAYER=-1,
    NO_PROMOTION=-1, NO_PROMOTIONLINE=-1, NO_SPECIALUNIT=-1 };
int classTests=0;
int gUnitLogLevel=0, turn=0, probes=0, legality=0, upgradeChecks=0, distances=0, valuations=0, draws=0;
bool sizeMatters=false;
namespace SmartUnits {bool enabled=true;}
namespace TurnIndexes {bool mapEnabled=true;}
struct Team {
    bool tech[32]={};
    bool isHasTech(int id)const{return id<0 || tech[id];}
} teams[2];
struct CvPromotionLineInfo {
    std::vector<int> ids;
    int tech=-1;
    bool isBuildUp()const{return !ids.empty();}
    int getPrereqTech()const{return tech;}
    bool isNotOnDomainType(int)const{return false;}
    int getNumPromotions()const{return ids.size();}
    int getPromotion(int i)const{return ids[i];}
} lines[4];
struct CvPromotionInfo {
    int getNumFreetoUnitCombats()const{return 0;}
    int getFreetoUnitCombat(int)const{return -1;}
    int line=-1,need=-1,obsolete=-1,combat=0,level=0,religion=-1,prereq=-1,domain=-1;
    bool status=false,leader=false,amphib=false;
    int getPromotionLine()const{return line;}
    int getStackSupportKind()const{return 0;}
    bool isStatus()const{return status;}
    bool isEquipment()const{return false;}
    bool isForOffset()const{return false;}
    bool isLeader()const{return leader;}
    bool isNotOnDomainType(int d)const{return d==domain;}
    int getObsoleteTech()const{return obsolete;}
    int getTechPrereq()const{return need;}
    int getStateReligionPrereq()const{return religion;}
    int getLevelPrereq()const{return level;}
    int getPrereqPromotion()const{return prereq;}
    int getPrereqOrPromotion1()const{return -1;}
    int getPrereqOrPromotion2()const{return -1;}
    bool isZeroesXP()const{return false;}
    int getNumQualifiedUnitCombatTypes()const{return 1;}
    int getQualifiedUnitCombatType(int)const{return combat;}
    bool isAmphib()const{return amphib;}
    int getQualityChange()const{return 0;}
    int getGroupChange()const{return 0;}
} promos[P];
struct CvUnitInfo {
    std::vector<int> chain, techs;
    int tech=-1,obsolete=-1,excluded=-1,free=-1;
    const std::vector<int>& getUnitUpgradeChain()const{return chain;}
    const std::vector<int>& getPrereqAndTechs()const{return techs;}
    int getPrereqAndTech()const{return tech;}
    int getObsoleteTech()const{return obsolete;}
    bool getNotUnitAIType(int r)const{return r==excluded;}
    bool getFreePromotions(int i)const{return i==free;}
} infos[32];
struct CvArea {} areas[2];
struct CvPlot {
    int x=0,areaID=0,team=0;
    CvCity* city=nullptr;
    int getX()const{return x;}
    int getY()const{return 0;}
    int getTeam()const{return team;}
    int getArea()const{return areaID;}
    CvArea* area()const{return areas+areaID;}
    CvCity* getPlotCity()const{return city;}
    bool isCity()const{return city!=nullptr;}
    CvUnit* getBestDefender(int)const{return nullptr;}
} plots[N];
struct CvCity {
    int owner=0,id=0;
    bool port=false,train=true;
    CvPlot* p=nullptr;
    int getOwner()const{return owner;}
    CvPlot* plot()const{return p;}
    int getIndex()const{return id;}
    CvArea* area()const{return p->area();}
    CvArea* waterArea()const{return port?areas+1:nullptr;}
    bool isCoastal(int)const{return port;}
} cities[64];
int stepDistance(int x,int,int a,int){return std::min(abs(x-a),N-abs(x-a));}
int plotDistance(int x,int y,int a,int b){++distances;return stepDistance(x,y,a,b);}
struct Engine {
    Engine& getMap(){return *this;}
    Engine& getGame(){return *this;}
    Engine& getWorldInfo(int){return *this;}
    int getWorldSize()const{return 0;}
    int getOceanMinAreaSize()const{return 1;}
    bool isWrapX()const{return true;}
    bool isWrapY()const{return false;}
    int getGridWidth()const{return N;}
    int getGridHeight()const{return 1;}
    int getGameTurn()const{return turn;}
    int getUPGRADE_ROUND_LIMIT()const{return 6;}
    bool isOption(int)const{return sizeMatters;}
    int getNumUnitInfos()const{return 32;}
    int getNumPromotionInfos()const{return P;}
    int getInfoTypeForString(const char* s,bool=false)const{return strstr(s,"TEACH")?0:strstr(s,"DISEASE")?1:2;}
    int getSorenRandNum(int n,const char*){return (++draws*37)%n;}
    int plotNum(int x,int)const{return x;}
    CvPlot* plotByIndex(int i){return plots+i;}
    CvPromotionLineInfo& getPromotionLineInfo(int i){return lines[i];}
    CvPromotionInfo& getPromotionInfo(int i){return promos[i];}
    CvUnitInfo& getUnitInfo(int i){return infos[i];}
    CvCity* findCity(int,int,int,int,bool,bool);
} GC;
#include "SmartSectors.inl"
namespace SmartPath {
    bool enabled=true;
    bool use(const CvUnit&){return enabled;}
    Dispatch::Index index[2];
    const Dispatch::Index& citiesOf(int p){return index[p];}
}
struct UnitCombatKeyedInfo {bool m_bHasUnitCombat=false;};
struct PromotionKeyedInfo {bool m_bHasPromotion=false;};
namespace StackPromotions {
    enum { UPGRADE, PROMOTE };
    bool enabled(){return false;}
    struct EvaluationScope { EvaluationScope(bool,int){} };
}
struct CvUnit {
    bool isHuman()const{return false;}
    bool isGuardianManuallyUnlocked()const{return false;}
    int id=0,type=0,x=0,role=1,level=1,xp=0,retrain=0,combat=1,domain=0,discount=0,size=0;
    int selected=-1;
    bool movable=true,cargo=false,loaded=false,dead=false,ready=false,local=true;
    mutable std::map<int,UnitCombatKeyedInfo> classes;
    const std::map<int,UnitCombatKeyedInfo>& getUnitCombatKeyedInfo()const{
        classes.clear();classes[combat].m_bHasUnitCombat=true;return classes;
    }
    std::map<int,PromotionKeyedInfo> held;
    const std::map<int,PromotionKeyedInfo>& getPromotionKeyedInfo()const{return held;}
    int getOwner()const{return 0;}
    int getTeam()const{return 0;}
    int getID()const{return id;}
    int getX()const{return x;}
    int getY()const{return 0;}
    int getDomainType()const{return domain;}
    int getUnitType()const{return type;}
    int AI_getUnitAIType()const{return role;}
    bool isNPC()const{return false;}
    bool isTempUnit()const{return false;}
    bool isDead()const{return dead;}
    bool isDelayedDeath()const{return dead;}
    CvPlot* plot()const{return plots+x;}
    CvArea* area()const{return plot()->area();}
    const CvUnitInfo& getUnitInfo()const{return infos[type];}
    int getLevel()const{return level;}
    int getExperience()const{return xp/100;}
    int experienceNeeded()const{return level*2;}
    int getRetrainsAvailable()const{return retrain;}
    void changeExperience100(int n){xp+=n;}
    bool isHasUnitCombat(int i)const{++classTests;return i==combat;}
    bool isHasPromotion(int i)const{++probes;auto it=held.find(i);return it!=held.end()&&it->second.m_bHasPromotion;}
    bool isPromotionFree(int)const{return false;}
    void setHasPromotion(int i,bool on,bool=false,bool=false){held[i].m_bHasPromotion=on;UnitProgress::unitChanged(*this);}
    bool isPromotionReady()const{return ready;}
    void setPromotionReady(bool v){ready=v;}
    bool canAcquirePromotion(int i,int flags)const;
    bool canPromote(int i,int)const{return ready&&canAcquirePromotion(i,1);}
    int AI_promotionValue(int i)const{return i+1;}
    bool promote(int i,int){selected=i;setHasPromotion(i,true);ready=false;return true;}
    bool isReadyForUpgrade()const{return movable;}
    bool isCargo()const{return cargo;}
    bool hasCargo()const{return loaded;}
    int cargoSpace()const{return 0;}
    int getSpecialCargo()const{return -1;}
    int getUpgradeDiscount()const{return discount;}
    int getSizeMattersOffsetValue()const{return size;}
    int upgradePrice(int)const{return 100-discount+size;}
    bool upgrade(int i){selected=i;return true;}
    void doCityPassiveExperience();
    void testPromotionReady();
    bool canAcquirePromotionAny()const;
    bool canUpgrade(int,bool=false)const;
    bool hasUpgrade(int)const;
    CvCity* nearest(bool)const;
    void transfer(CvUnit*);
    void setFortifyTurns(int){}
    static bool normalizeUnitPromotions(CvUnit*,int,int,int){return true;}
    virtual bool AI_promote()=0;
    virtual bool AI_upgrade()=0;
};
struct CvUnitAI : CvUnit {
    bool AI_promote();
    bool AI_upgrade();
};
namespace UnitValuation {bool literalProperties(int){return true;}}
namespace RuleIndex {
    using IDs=std::vector<int>;
    const IDs& role(int,int){
        static IDs ids;
        if(ids.empty())for(int i=0;i<GC.getNumUnitInfos();++i)ids.push_back(i);
        return ids;
    }
}
struct CvPlayerAI {
    int AI_unitAIDomainType(int)const{return 0;}
    int gold=200,used=0,religion=-1,free=-1;
    bool human=false;
    mutable int m_iUpgradeUnitsCacheTurn=-1,m_iUpgradeUnitsCachedExpThreshold=0,m_iUpgradeUnitsCachedGold=0;
    std::vector<CvUnit*> army;
    int getID()const{return 0;}
    int getGold()const{return gold;}
    int getUpgradeRoundCount()const{return used;}
    bool isAliveAndTeam(int)const{return true;}
    bool isNPC()const{return false;}
    bool isHumanPlayer(bool)const{return human;}
    int getStateReligion()const{return religion;}
    bool isFreePromotion(int,int p)const{return p==free;}
    int AI_unitImpassableCount(int t)const{return t==1;}
    const std::vector<CvUnit*>& units()const{return army;}
    CvUnit* getUnit(int i)const{return army.at(i);}
    CvUnit* firstUnit(int* i)const{*i=0;return nextUnit(i);}
    CvUnit* nextUnit(int* i)const{return *i<(int)army.size()?army[(*i)++]:nullptr;}
    int AI_unitValue(int type,int,const CvArea*)const{++valuations;return type;}
    int AI_goldToUpgradeAllUnits(int)const;
    bool AI_getAnyPlotDanger(CvPlot*,int,bool)const{return true;}
    int priorityPasses(int& visits)const;
} players[MAX_PLAYERS];
using CvPlayer=CvPlayerAI;
#include "UnitProgress.inl"
#include "UpgradeQueues.inl"
#define bind(...) 0
struct CvWString {CvWString(int){} ~CvWString(){} int length()const{return 1;} int GetCString(){return 0;}};
#define getUnitAIInfo(...) getGame()
#define getType() getGameTurn()
#define getName(...) CvWString(0)
#define m_szName 0
#define getUnitAIString(...) ((void)StrunitAIType,(void)StrUnitName)
#include "methods.inc"
int CvPlayerAI::priorityPasses(int& visits)const{
    int chosen=0,iTargetGold=0,iStartingGold=gold,iUpgradeBudget=gold;
    bool bAnyWar=false;
#if !BEFORE
    UnitProgress::Queues progress(*this);
    progress.prepare();
#endif
#include "passes.inc"
    return chosen;
}
void CvUnit::transfer(CvUnit* pUnit){
#include "transfer.inc"
}
CvCity* CvUnit::nearest(bool bCoastalOnly)const{
#include "nearest.inc"
    return pClosestCity;
}
CvCity* Engine::findCity(int x,int y,int,int,bool,bool coastal){
    CvCity* best=nullptr;int score=MAX_INT;
    for(int i=0;i<2;++i)for(auto& c:cities){
        if(c.owner!=i || (c.area()!=plots[x].area() && !(coastal && c.waterArea()==plots[x].area()))
            || (coastal && !c.port))continue;
        int d=plotDistance(x,y,c.p->x,0);
        if(d<score){best=&c;score=d;}
    }
    return best;
}
bool CvUnit::canAcquirePromotion(int i,int flags)const{
    ++legality;
    const auto& p=promos[i];
    return !isHasPromotion(i) && !p.status && p.line<0 && !p.isNotOnDomainType(domain)
        && (p.combat==combat || players[0].free==i || infos[type].free==i)
        && (p.religion<0 || p.religion==players[0].religion) && p.level<=level
        && (p.prereq<0 || isHasPromotion(p.prereq)) && (p.need<0 || teams[0].tech[p.need])
        && (p.obsolete<0 || !teams[0].tech[p.obsolete]) && (!p.leader || (flags&2)) && local;
}
bool CvUnit::hasUpgrade(int t)const{
    ++upgradeChecks;
    const auto& info=infos[t];
    if(!teams[0].isHasTech(info.tech)||(info.obsolete>=0&&teams[0].tech[info.obsolete]))return false;
    for(auto tech:info.techs)if(!teams[0].tech[tech])return false;
    CvCity* c=nearest(domain==1);
    return c && c->train && !loaded;
}
void report(const char* key,int result,int work){std::printf("%s %d %d\n",key,result,work);}
int main(){
    for(int i=0;i<N;++i)plots[i].x=i;
    for(int i=0;i<64;++i){
        auto& c=cities[i];
        c.p=plots+4*i;c.id=i;c.owner=i%2;c.port=i%5==0;c.p->city=&c;
        SmartPath::index[c.owner].add(4*i,4*i,0);
    }
    for(int i=0;i<9;++i){
        promos[P-i-1].line=i%3;
        lines[i%3].ids.push_back(P-i-1);
    }
    for(int i=1;i<25;++i){
        infos[0].chain.push_back(i);
        infos[i].tech=i;
    }
    teams[0].tech[1]=true;
    CvUnitAI u;
    for(int i=0;i<1000;++i)u.doCityPassiveExperience();
    assert(!u.xp);
    report("passive.lookup",u.xp,probes);
    u.setHasPromotion(P-1,true);u.setHasPromotion(P-2,true);
    u.doCityPassiveExperience();assert(u.xp==5);
    u.x=4;u.doCityPassiveExperience();assert(u.xp==5);
    u.x=1;u.doCityPassiveExperience();assert(u.xp==5);
    u.x=0;
    int sum=0;distances=0;
    for(int i=0;i<1000;++i){u.x=i%10;sum+=u.nearest(i%2)->id;}
    report("nearest.distances",sum,distances);
    for(int i=0;i<N;++i){
        u.x=i;
        for(int c=0;c<=1;++c)assert(u.nearest(c)==GC.findCity(i,0,-1,0,true,c));
    }
    u.x=1;plots[1].areaID=1;UnitProgress::citiesChanged();
    assert(!u.nearest(false)&&u.nearest(true)==cities);
    plots[1].areaID=0;UnitProgress::citiesChanged();
    assert(u.nearest(false)==cities);
    u.x=0;
    upgradeChecks=0;draws=0;
    for(int i=0;i<100;++i)assert(u.AI_upgrade()&&u.selected==1);
    assert(draws==100);
    report("chain.train-checks",draws,upgradeChecks);
    teams[0].tech[1]=false;UnitProgress::techChanged(0);
    assert(!u.AI_upgrade());
    infos[2].techs={29};infos[2].obsolete=30;
    teams[0].tech[2]=true;UnitProgress::techChanged(0);assert(!u.AI_upgrade());
    teams[0].tech[29]=true;UnitProgress::techChanged(0);assert(u.AI_upgrade()&&u.selected==2);
    teams[0].tech[30]=true;UnitProgress::techChanged(0);assert(!u.AI_upgrade());
    teams[0].tech[1]=true;UnitProgress::techChanged(0);
    promos[10].combat=1;promos[20].combat=1;promos[20].prereq=10;
    UnitProgress::reset();
    legality=0;u.ready=true;
    assert(u.AI_promote()&&u.selected==10);
    u.ready=true;assert(u.AI_promote()&&u.selected==20);
    report("promotion.canPromote",u.selected,legality);
    // Include cold profile construction and all eligibility lookups.
    UnitProgress::reset();probes=0;classTests=0;
    for(int i=0;i<100;++i){
        CvUnitAI fresh;fresh.id=i+10;fresh.ready=true;
        assert(fresh.AI_promote() && fresh.selected==10);
    }
    std::fprintf(stderr,"100 promotions including cold start: %d ownership checks, %d class tests\n",probes,classTests);
    std::vector<CvUnitAI> army(1000);
    auto& player=players[0];
    for(int i=0;i<1000;++i){
        auto& a=army[i];a.id=i;a.x=i%N;
        a.movable=i%5==0;a.role=i%3?1:UNITAI_ESCORT_SEA;
        player.army.push_back(&a);
    }
    // Measure visits to the priority passes alone, excluding queue setup.
    int visits=0;
    int chosen=player.priorityPasses(visits);
    assert(chosen==317);
    report("queues.pass-visits",chosen,visits);
    SmartUnits::enabled=true;
    valuations=0;
    for(int i=0;i<100;++i){
        u.cargo=i%3==0;
        player.used=i%3==1?6:0;
        player.gold=i%3==2?0:200;
        assert(!u.AI_upgrade());
    }
    u.cargo=false;player.used=0;player.gold=200;
    assert(u.AI_upgrade());
    report("retry.unit-values",u.selected,valuations);
    CvUnitAI target;target.id=1400;
    probes=0;
    target.transfer(&u);
    assert(target.held.size()==4);
    report("convert.lookups",target.held.size(),probes);
    sizeMatters=true;
    CvUnitAI large;large.id=1401;large.transfer(&u);
    assert(large.held.size()==2);
    sizeMatters=false;
    u.xp=500;u.retrain=1;legality=0;
    for(int i=0;i<100;++i){++turn;u.testPromotionReady();assert(!u.ready);}
    report("ready.legality",u.ready,legality);
    // XML-derived amphibious flag is shared by type.
    infos[12].free=1;promos[1].amphib=true;
    assert(UnitProgress::amphibious(12) && !UnitProgress::amphibious(11));
    // A new technology, plot eligibility, religion, and combat class can
    // each independently open a promotion without changing XP.
    promos[30].combat=1;promos[30].need=31;promos[30].religion=2;
    UnitProgress::reset();u.testPromotionReady();assert(!u.ready);
    teams[0].tech[31]=true;UnitProgress::techChanged(0);
    u.testPromotionReady();assert(!u.ready);
    player.religion=2;u.local=false;u.testPromotionReady();assert(!u.ready);
    u.local=true;u.testPromotionReady();assert(u.ready);
    u.combat=9;UnitProgress::unitChanged(u);u.testPromotionReady();assert(!u.ready);
    player.free=30;UnitProgress::freeChanged(0);u.testPromotionReady();assert(u.ready);
    player.free=-1;UnitProgress::freeChanged(0);u.testPromotionReady();assert(!u.ready);
    u.setHasPromotion(10,false);u.combat=1;UnitProgress::unitChanged(u);
    assert(u.canAcquirePromotionAny());
    // A failed training check is shared across priority passes only
    // until a mutation. A fresh queue can retry in the same turn.
    if (!BEFORE){
        UnitProgress::Queues trial(player);
        cities[0].train=false;upgradeChecks=0;
        trial.attempt(u,0);trial.attempt(u,1);
        assert(upgradeChecks==1);
        cities[0].train=true;trial.changed();trial.attempt(u,2);
        assert(upgradeChecks==2);
    }
    // Same type, different readiness, discount and cargo.
    player.army.resize(4);
    for(auto a:player.army){a->x=0;a->movable=true;a->role=1;}
    army[0].movable=false;army[2].discount=40;army[3].loaded=true;
    assert(player.AI_goldToUpgradeAllUnits(0)==(BEFORE?0:160));
    ++turn;army[0].movable=true;
    assert(player.AI_goldToUpgradeAllUnits(0)==(BEFORE?400:260));
    if(!BEFORE){
        ++turn;upgradeChecks=0;
        army[1].x=1;army[2].x=8;cities[2].train=false;army[3].movable=false;
        assert(player.AI_goldToUpgradeAllUnits(0)==200 && upgradeChecks==2);
        cities[2].train=true;army[3].movable=true;
        for(auto a:player.army)a->x=0;
    }
    // Even a garrison without a successor needs disband review on every pass.
    teams[0].tech[1]=false;UnitProgress::techChanged(0);
    for(int i=0;i<4;++i)army[i].id=i;
    UnitProgress::Queues garrison(player);garrison.prepare();
    for(int pass=0;pass<3;++pass){
        garrison.start();int count=0;
        while(garrison.next(pass))++count;
        assert(count==4);
    }
    SmartUnits::enabled=false;
    u.ready=true;assert(u.AI_promote());
    assert(!UnitProgress::use(u));
    SmartUnits::enabled=true;player.human=true;assert(!UnitProgress::use(u));
    if(BEFORE)return 0;

    // Compare with the full pass. Alternate colliding IDs, including
    // a combat class with more than the per-unit shortlist capacity.
    player.human=false;
    for(int i=0;i<P;++i){
        auto& p=promos[i];
        p.need=i%7==0?1:-1;p.obsolete=i%9==0?2:-1;
        p.domain=i%23==0?1:-1;p.religion=i%3==0?2:-1;
        p.combat=i%3==0?1:0;p.level=i%6;p.status=i%29==0;
        p.prereq=i%5==0?2:-1;p.leader=i%43==0;
    }
    UnitProgress::reset();
    for(int mode=0;mode<8;++mode){
        SmartPath::enabled=(mode&4)!=0;
        TurnIndexes::mapEnabled=(mode&2)!=0;
        for(int n=0;n<256;++n){
            CvUnitAI a,b;
            a.id=n%2?55:1079;a.combat=n%3;a.level=1+n%6;
            a.x=n;a.domain=(n/2)%2;a.local=n%13!=0;
            player.religion=(n/7)%3;
            if(n%11==0){teams[0].tech[1]=!teams[0].tech[1];UnitProgress::techChanged(0);}
            if(n%19==0){teams[0].tech[2]=!teams[0].tech[2];UnitProgress::techChanged(0);}
            if(n%31==0){player.free=n%P;UnitProgress::freeChanged(0);}
            a.setHasPromotion(2,n%4==0);
            a.ready=true;b=a;
            SmartUnits::enabled=false;
            const bool eligible=b.canAcquirePromotionAny();
            const bool promoted=b.AI_promote();
            SmartUnits::enabled=(mode&1)!=0;
            assert(eligible==a.canAcquirePromotionAny());
            assert(promoted==a.AI_promote() && a.selected==b.selected);
            assert(a.nearest(a.domain==1)==GC.findCity(a.x,0,-1,0,true,a.domain==1));
        }
    }
    std::fprintf(stderr,"PASS 2048 exhaustive comparisons for options 5, 6 and 8\n");
}
