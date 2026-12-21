constexpr int CURRENT_MAP=0;
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <map>
#include <queue>
#include <random>
#include <vector>
#include "SmartPlots.h"
#define foreach_(item, items) for (item : items)
#define PROFILE(name)
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define AddDLLMessage(...) ((void)0)
#define logAiEvaluations(...) ((void)0)
typedef int PlayerTypes, TeamTypes, FeatureTypes, ImprovementTypes, IDInfo;
typedef char TCHAR;
typedef int TechTypes, BonusTypes;
struct Engine;
typedef Engine CvGame, CvTeam;
#define GET_TEAM(t) GC
enum { MAX_PLAYERS=51, MAX_TEAMS=51, NO_FEATURE=-1, NO_TEAM=-1, NO_PLAYER=-1,
       NO_IMPROVEMENT=-1, NO_BONUS=-1, GAMEOPTION_CULTURE_EQUILIBRIUM=1,
       CITY_PLOTS_RADIUS=2, W=23, H=15, N=W*H, F=70 };
struct CvCity {};
struct CvFeatureInfo {
    int id;
    bool isCanGrowAnywhere()const{return id%23==0;}
    bool isTerrain(int t)const{return (id+t)%3!=0;}
    int getGrowthProbability()const{return id%3?0:280;}
    int getSpreadProbability()const{return id%4?90:0;}
    int getDisappearanceProbability()const{return 800;}
    const char* getGrowthSound()const{return "";}
} features[F];
struct CvImprovementInfo {
    int id;
    int getImprovementBonusDiscoverRand(int bonus)const{return id==2 && bonus==4?100:0;}
    int getFeatureGrowthProbability()const{return 210;}
    bool isUpgradeRequiresFortify()const{return false;}
} improvements[3];
struct CvUnit {
    int id;
    CvPlot* target;
    int getIDInfo()const{return id;}
    CvPlot* getReconPlot()const{return target;}
};
struct Owner {
    int team;
    int getTeam()const{return team;}
    bool isAlive()const{return team!=4;}
    std::vector<CvUnit*> list;
    const std::vector<CvUnit*>& units()const{return list;}
} players[MAX_PLAYERS];
#define GET_PLAYER(i) players[i]
static unsigned int s_sightEpoch, featureReads, siteReads;
static bool mutate;
static std::vector<int> sight, rolls;
static std::map<int,int> cache;
static auto m_resultHashMap=&cache, g_bestDefenderCache=&cache;
struct CvPlot {
    int id, owner, area, terrain, feature, imp, bonus, value, troops, recon;
    bool water, seen[MAX_TEAMS], city;
    std::vector<CvPlot*> neighbors, cardinal;
    const std::vector<CvPlot*>& adjacent()const{return neighbors;}
    const std::vector<CvPlot*>& cardinalDirectionAdjacent()const{return cardinal;}
    int getX()const{return id%W;}
    int getY()const{return id/W;}
    int getArea()const{return area;}
    int getOwner()const{return owner;}
    int getTeam()const{return owner<0?-1:players[owner].team;}
    int getFeatureType()const{return feature;}
    int getTerrainType()const{return terrain;}
    int getImprovementType()const{return imp;}
    int getBonusType()const{return bonus;}
    bool isOwned()const{return owner>=0;}
    bool isWater()const{return water;}
    bool isRevealed(int team,bool)const{return seen[team];}
    bool isVisible(int,bool)const{return false;}
    bool isPlayerCityRadius(int)const{return false;}
    int getDangerCount(int)const{return 0;}
    bool isUnit()const{return troops>0;}
    int getNumUnits()const{return troops;}
    bool isBeingWorked()const{return id%5==0;}
    bool isRoute()const{return id%3==0;}
    bool isInViewport()const{return false;}
    bool canHaveFeature(int i,bool)const{return features[i].isTerrain(terrain) && (id+i)%5!=0;}
    void setFeatureType(int i){
        feature=i;
        if(SmartPlots::enabled || SmartPlots::regions()) SmartPlots::featureChanged(*this);
    }
    void doFeature();
    int duration=0,m_eClaimingOwner=-1;
    bool isCity(bool=false)const{return city;}
    int getOwnershipDuration()const{return duration;}
    void setOwnershipDuration(int v){duration=v;}
    int getDefenseDamage()const{return 0;}
    void changeDefenseDamage(int){}
    bool isBombarded()const{return false;}
    void setBombarded(bool){}
    bool isImprovementUpgradable()const{return false;}
    void doImprovementUpgrade(int){}
    void doBonusDepletion(){}
    void doTerritoryClaiming(){}
    void verifyUnitValidPlot(){}
    void doTurn();
    bool doBonusDiscovery();
    void setBonusType(int b){bonus=b;}
    bool canHaveBonus(int b)const{return (id+b)%3==0;}
    int getFoundValue(int)const{++siteReads;return value;}
    int getReconCount()const{return recon;}
    bool getPlotCity()const{return city;}
    void clearVisibilityCounts(bool batch){assert(batch);}
    static void rebuildSight();
    void updateSightInternal(bool,bool,const std::vector<int>* ids);
    void updateSight(bool,bool){sight.push_back(id);}
    std::vector<std::pair<int,int> > m_aiCulture,m_cultureRatesLastTurn,m_cultureRatesThisTurn;
    std::vector<int> m_influencedByCityByPlayerLastTurn,m_influencedByCityByPlayer;
    int getCulture(int p)const{for(auto a:m_aiCulture)if(a.first==p)return a.second;return 0;}
    int getCultureRateThisTurn(int p)const{return (p+id)%2;}
    int getCultureRateLastTurn(int p)const{return (p+id)%3;}
    bool isInCultureRangeOfCityByPlayer(int p)const{return (p+id)%2;}
    void setCulture(int p,int v,bool,bool,bool){for(auto& a:m_aiCulture)if(a.first==p)a.second=v;}
    void doImprovementCulture(int,const CvImprovementInfo&){}
    int findHighestCulturePlayer(bool,bool)const;
    int calculateCulturalOwner(bool last)const{return findHighestCulturePlayer(false,last);}
    void setOwner(int p,bool,bool){owner=p;}
    void checkCityRevolt(){}
    void checkFortRevolt(){}
    bool isActsAsCity()const{return false;}
    void doCulture();
} tiles[N];
void CvPlot::updateSightInternal(bool,bool,const std::vector<int>* ids){
    sight.push_back(id);
    if(id==7)assert(ids && *ids==std::vector<int>({14,15,2}));
    if(id==2 && mutate)++s_sightEpoch;
}
struct CvMap {
    int plotNum(int x,int y)const{return y*W+x;}
    int numPlots()const{return N;}
    int getWorldSize()const{return 1;}
    int getNumBonuses(int)const{return 2;}
    int getGridWidth()const{return W;}
    int getGridHeight()const{return H;}
    bool isWrapX()const{return true;}
    bool isWrapY()const{return false;}
    CvPlot* plotByIndex(int i){assert(i>=0&&i<N);return &tiles[i];}
    CvCity* findCity(int,int,int,int,bool){return NULL;}
} world;
struct Engine {
    std::mt19937 random;
    bool equilibrium;
    CvMap& getMap(){return world;}
    Engine& getGame(){return *this;}
    Engine& getGameSpeedInfo(int){return *this;}
    int getGameSpeedType()const{return 0;}
    int getSpeedPercent()const{return 100;}
    int getHammerCostPercent()const{return 100;}
    int getCITY_DEFENSE_DAMAGE_HEAL_RATE()const{return 1;}
    bool isHasTech(int)const{return true;}
    int getTechReveal()const{return 2;}
    int getNumFeatureInfos()const{return F;}
    int getNumMapBonuses()const{return 8;}
    int getMapBonus(int i)const{return i;}
    const CvFeatureInfo& getFeatureInfo(int i){++featureReads;return features[i];}
    const CvImprovementInfo& getImprovementInfo(int i){return improvements[i];}
    Engine& getBonusInfo(int){return *this;}
    bool isFeature(int i)const{return i%3==0;}
    bool isOption(int)const{return equilibrium;}
    int getFEATURE_GROWTH_MODIFIER()const{return 7;}
    int getROUTE_FEATURE_GROWTH_MODIFIER()const{return -25;}
    int getTILE_CULTURE_DECAY_PERCENT()const{return 3;}
    int getSorenRandNum(int n,const char* label){
        int v=random()%n;rolls.push_back(label[8]*100000+v);return v;
    }
} GC;
namespace TurnIndexes {
    bool units=false,sites=false;
    static bool valid(int i){return i>=0 && i<MAX_PLAYERS;}
    static int plotID(const CvPlot& p){return p.id;}
#include "SmartMap.inl"
}
#include "SmartPlots.inl"
static CvPlot* plotXY(int x,int y,int dx,int dy){
    y+=dy;
    return y<0||y>=H?NULL:tiles+y*W+(x+W+dx)%W;
}
struct CvPlayerAI {
    mutable std::vector<int> m_aiAICitySites[1];
    int getID()const{return 0;}
    int getTeam()const{return 0;}
    bool AI_isPlotCitySite(CvPlot* p)const{
        return std::find(m_aiAICitySites[CURRENT_MAP].begin(),m_aiAICitySites[CURRENT_MAP].end(),p->id)!=m_aiAICitySites[CURRENT_MAP].end();
    }
    int AI_getCitySitePriorityFactor(CvPlot* p)const{return 1+p->id%3;}
    void AI_recalculateFoundValues(int x,int y,int inner,int outer)const{
        for(int dx=-outer;dx<=outer;++dx)for(int dy=-outer;dy<=outer;++dy){
            CvPlot* p=plotXY(x,y,dx,dy);
            if(p&&!AI_isPlotCitySite(p))
                p->value=std::max(abs(dx),abs(dy))<=inner?0:(p->value*13+x+2*y)%19;
        }
    }
    void AI_updateCitySites(int,int)const;
};
#include "methods.inc"
static void init(){
    SmartPlots::reset();TurnIndexes::dropMap();
    for(int i=0;i<MAX_PLAYERS;++i)players[i].team=i==2?1:i;
    for(int i=0;i<F;++i)features[i].id=i;
    for(int i=0;i<3;++i)improvements[i].id=i;
    std::mt19937 rng(184);
    for(int i=0;i<N;++i){
        auto& p=tiles[i];
        p=CvPlot();p.id=i;p.area=i%4;p.water=p.area==0;
        p.terrain=rng()%6;p.feature=i%4?-1:rng()%F;p.imp=i%7?-1:1;
        p.troops=i%9==0;p.bonus=i%13?-1:0;p.owner=int(rng()%7)-1;
        for(bool& b:p.seen)b=rng()%3!=0;
        for(int dx=-1;dx<=1;++dx)for(int dy=-1;dy<=1;++dy){
            auto q=plotXY(p.getX(),p.getY(),dx,dy);
            if(q&&(dx||dy)){p.neighbors.push_back(q);if(!dx||!dy)p.cardinal.push_back(q);}
        }
    }
}
static void borders(){
    init();TurnIndexes::mapEnabled=true;
    for(int step=0;step<200;++step){
        auto& change=tiles[step*67%N];
        int old=change.owner;
        change.owner=step%7-1;
        SmartPlots::ownerChanged(change,old);
        if(step%9==0){change.water=!change.water;change.area=step%4;SmartPlots::topology();}
        if(step%5==0){change.seen[1]=!change.seen[1];SmartPlots::landscape(change,1);}
        if(step%17==0){players[3].team=step%3;TurnIndexes::teamsChanged();SmartPlots::borders();}
        change.setFeatureType(step%5);
        change.terrain=step%6;SmartPlots::landscape(change);
        int byPlayer[6][6]={},byTeam[6][6]={},coastal[4]={},feature[4][6]={},terrain[4][6]={};
        std::vector<int> outside[6],coast;
        for(auto& p:tiles){
            bool land[6]={},team[6]={},water=false;
            for(auto q:p.neighbors){
                if(q->water)water=true;
                else if(q->isOwned()){land[q->owner]=true;team[q->getTeam()]=true;}
            }
            for(int j=0;j<6;++j){
                if(!p.isOwned()&&land[j])outside[j].push_back(p.id);
                if(p.isOwned()&&!p.water){
                    byPlayer[p.owner][j]+=land[j];byTeam[p.getTeam()][j]+=team[j];
                }
            }
            if(!p.water&&water){++coastal[p.area];coast.push_back(p.id);}
            if(p.seen[1]){
                ++terrain[p.area][p.terrain];
                if(p.feature>=0&&p.feature<6)++feature[p.area][p.feature];
            }
        }
        assert(coast==SmartPlots::coast());
        for(int a=0;a<6;++a){
            assert(outside[a]==SmartPlots::frontier(a));
            for(int b=0;b<6;++b){
                assert(SmartPlots::sharedLand(a,b,false)==byPlayer[a][b]);
                assert(SmartPlots::sharedLand(a,b,true)==byTeam[a][b]);
                if(a<4){
                    assert(SmartPlots::coastalCount(a)==coastal[a]);
                    assert(SmartPlots::revealed(a,1,b,false)==feature[a][b]);
                    assert(SmartPlots::revealed(a,1,b,true)==terrain[a][b]);
                }
            }
        }
    }
}
int main(){
    borders();
    std::vector<int> trace,states,sites;
    unsigned int base=0;
    for(bool on:{false,true}){
        init();TurnIndexes::mapEnabled=on;SmartPlots::beginRound(on);
        assert(!SmartPlots::canDiscover(1)&&SmartPlots::canDiscover(2));
        rolls.clear();featureReads=0;GC.random.seed(42);
        std::vector<int> actual;
        for(int round=0;round<120;++round)for(auto& p:tiles){
            p.doFeature();actual.push_back(p.feature);
        }
        if(!on){trace=rolls;states=actual;base=featureReads;}
        else{
            assert(rolls==trace&&states==actual&&featureReads<base);
            printf("Feature lookups %u -> %u, %zu identical rolls across 120 rounds\n",base,featureReads,trace.size());
        }
    }
    std::vector<int> full;
    for(bool on:{false,true}){
        init();SmartPlots::beginRound(on);GC.random.seed(719);
        rolls.clear();
        std::vector<int> result;
        int visits=0;
        for(int round=0;round<120;++round){
            auto& p=tiles[(round*113)%N];
            p.owner=1;p.imp=1;p.bonus=-1;
            if(on)SmartPlots::wake(p);
            tiles[(round*81)%N].setFeatureType(round%F);
            TurnIndexes::Plots work(SmartPlots::turnMask(N),N);
            for(int i=work.next(0);i<N;i=work.next(i+1)){
                tiles[i].doTurn();++visits;
            }
            for(auto& q:tiles){
                result.insert(result.end(),{q.owner,q.duration,q.feature,q.bonus});
            }
        }
        if(!on){full=result;trace=rolls;}
        else{
            assert(rolls==trace&&full==result&&visits<N*120);
            printf("Plot turns %d -> %d with %zu matching draws and state after each round\n",N*120,visits,rolls.size());
        }
    }
    init();
    for(auto& p:tiles)for(int mask=0;mask<8;++mask){
        p.m_aiCulture={{5,90},{2,90},{1,90},{4,99},{0,0}};
        GC.equilibrium=mask&4;
        CvPlot other=p;
        SmartPlots::enabled=false;
        int expected=p.findHighestCulturePlayer(mask&1,mask&2);p.doCulture();
        SmartPlots::enabled=true;
        assert(expected==other.findHighestCulturePlayer(mask&1,mask&2));other.doCulture();
        assert(p.m_aiCulture==other.m_aiCulture&&p.owner==other.owner);
    }
    for(int seed=0;seed<200;++seed)for(int mode=0;mode<4;++mode){
        TurnIndexes::mapEnabled=mode&1;TurnIndexes::sites=mode&2;
        for(auto& p:tiles)p.value=(p.id*seed+7)%19;
        CvPlayerAI ai;ai.AI_updateCitySites(seed%12,4);
        if(!mode)sites=ai.m_aiAICitySites[CURRENT_MAP];
        else assert(sites==ai.m_aiAICitySites[CURRENT_MAP]);
    }
    for(auto& p:tiles){p.owner=-1;p.troops=0;}
    tiles[2].city=true;tiles[4].owner=1;tiles[5].troops=1;tiles[7].recon=3;
    CvUnit a={14,tiles+7},b={15,tiles+7},c={2,tiles+7};
    players[0].list={&a,&b};players[3].list={&c};
    CvPlot::rebuildSight();assert(sight==std::vector<int>({2,4,5,7}));
    mutate=true;sight.clear();CvPlot::rebuildSight();
    assert(sight.size()==N-2 && sight.front()==2 && sight.back()==N-1);
    SmartPlots::reset();SmartPlots::beginRound(true);
    TurnIndexes::Plots work(SmartPlots::turnMask(N),N);
    for(auto& p:tiles)SmartPlots::sleepPlot(p);
    assert(work.next(0)==N);
    tiles[31].setFeatureType(5);
    assert(work.next(31)==31 && work.next(32)==32 && work.next(33)==31+W);
    SmartPlots::landscape(tiles[34],1);assert(work.next(33)==31+W);
    SmartPlots::landscape(tiles[34]);assert(work.next(33)==34);
    SmartPlots::sleepPlot(tiles[34]);
    SmartPlots::ownerChanged(tiles[34],tiles[34].owner);assert(work.next(33)==34);
    SmartPlots::reset();assert(!SmartPlots::enabled&&SmartPlots::candidates.empty()&&work.next(33)==33);
    puts("PASS frontier, land, coasts, reveals, growth, culture ties, sites, recon and fallback");
}
