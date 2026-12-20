// Synthetic game adapters. Compare each production loop with its full scan.
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <map>
#include <vector>
#include "SmartMap.h"
#define PROFILE_EXTRA_FUNC()
#define FAssert assert
#define foreach_(item, seq) for (item : seq)
typedef int TeamTypes, PlayerTypes, TechTypes, BonusTypes;
enum { MAX_PLAYERS=6, MAX_PC_PLAYERS=6, MAX_TEAMS=3, NO_PLAYER=-1, NO_TEAM=-1,
       NO_BONUS=-1, N=13824, TYPES=96 };
static std::vector<int> events;
static int visits, valuations;
static unsigned digest;
struct CvBonusInfo {
    int id;
    int getTechReveal()const{return id==0?-1:id/2;}
    int getTechCityTrade()const{return id%3?id/2:id+2;}
    int getTechObsolete()const{return id%5?id+10:-1;}
    int getAIObjective()const{return id%7?0:id%4+1;}
} rules[TYPES];
struct Player {
    int team;
    int getTeam()const{return team;}
    bool isAliveAndTeam(int t)const{return t==team;}
    int AI_bonusVal(int b)const{++valuations;return b*2+11;}
} players[MAX_PLAYERS];
#define GET_PLAYER(i) players[i]
struct CvCity {int AI_playerCloseness(int i)const{return i;}} city;
static bool forceReveal[TYPES];
struct CvPlot {
    int id,owner,type;
    int getX()const{return id%144;}
    int getY()const{return id/144;}
    int getOwner()const{return owner;}
    int getTeam()const{return owner<0?-1:players[owner].team;}
    int getNumUnits()const{return 0;}
    int getDangerCount(int)const{return 0;}
    int getBonusType()const{return type;}
    int getBonusType(int)const{
        return type>=0 && (rules[type].getTechReveal()<12 || forceReveal[type]) ? type : -1;
    }
    int getNonObsoleteBonusType(int)const{return type%9 ? type : -1;}
    bool isVisible(int,bool)const{return id%5==0;}
    bool isRevealed(int,bool)const{return id%3!=0;}
    bool isWater()const{return id%11==0;}
    bool isPlayerCityRadius(int)const{return false;}
    bool isAdjacentTeam(int,bool)const{return id%7<2;}
    CvCity* getWorkingCity()const{return id%4?&city:NULL;}
    void updatePlotGroupBonus(bool add){events.push_back((1+add)*N+id);}
    void updateYield(){events.push_back(3*N+id);}
    void setLayoutDirty(bool){events.push_back(4*N+id);}
} tiles[N];
struct CvMap {
    int getGridWidth()const{return 144;}
    int getGridHeight()const{return 96;}
    bool isWrapX()const{return true;}
    bool isWrapY()const{return false;}
    int numPlots()const{return N;}
    CvPlot* plotByIndex(int i)const{++visits;assert(i>=0&&i<N);return tiles+i;}
    CvMap& getMap(){return *this;}
    int getNumBonusInfos()const{return TYPES;}
    const CvBonusInfo& getBonusInfo(int i)const{return rules[i];}
} GC;
namespace TurnIndexes {
    bool units=false,sites=true;
    static bool valid(int i){return i>=0 && i<MAX_PLAYERS;}
    static int plotID(const CvPlot& p){return p.id;}
    void landscape(const CvPlot& p,int){events.push_back(6*N+p.id);}
#include "SmartMap.inl"
}
namespace SmartPlots {
    bool regions(){return true;}
    int sharedLand(int,int,bool){return 7;}
}
struct CvTeam {
    std::vector<int> m_aeRevealedBonuses;
    int getID()const{return 1;}
    int getAliveCount()const{return 2;}
    bool isHasTech(int tech)const{return tech<12;}
    bool isForceRevealedBonus(int b)const{
        return std::find(m_aeRevealedBonuses.begin(),m_aeRevealedBonuses.end(),b)!=m_aeRevealedBonuses.end();
    }
    void setForceRevealedBonus(int,bool);
    void technology(int eTech);
};
struct CvTeamAI : CvTeam {
    int AI_calculatePlotWarValue(int)const;
    int AI_calculateBonusWarValue(int)const;
};
#ifndef BASELINE
#include "BonusQueries.h"
#endif
void CvTeam::technology(int eTech){
#include "tech.inc"
}
#include "team.inc"

static void mutate(int id,int value){
    CvPlot& p=tiles[id];
    const int old=p.type;
    if (old==value)return;
    p.type=value;
#ifdef BASELINE
    TurnIndexes::bonus(p);
#else
    TurnIndexes::bonus(p,old);
#endif
}
static void compare(const std::vector<int>& expected){
    assert(events==expected);
    for(int x:events)digest=131u*digest+x;
    events.clear();
}
int main(){
    using namespace TurnIndexes;
    for(int i=0;i<TYPES;++i)rules[i].id=i;
    for(int i=0;i<MAX_PLAYERS;++i)players[i].team=i%3;
    for(int i=0;i<N;++i)tiles[i]={i,i%13?i%6:-1,i%7==1?(i/7)%95:-1};
    mapEnabled=true;
    mutate(10,23); // before initial seed
    Plots seed(ALL_BONUSES,-1,N);
    assert(seed.next(0)==1);
    CvTeamAI ref,actual;
    int tech=0,forced=0,war=0,calls=0;
    for(int step=0;step<120;++step){
        int id=(step*251+1)%N;
        mutate(id,step%3==0?-1:step%TYPES);
        int owner=tiles[id].owner;
        tiles[id].owner=(step+2)%6;
        ownership(tiles[id],owner);
        if(step==40){players[4].team=2;teamsChanged();}
        if(step==80)dropMap();
        int b=(step/2*7)%TYPES;
        for(int pass=0;pass<2;++pass){
            mapEnabled=pass;
            CvTeamAI& t=pass?actual:ref;
            visits=0;
            t.technology(step);
            if(pass)tech+=visits;
            visits=0;
            t.setForceRevealedBonus(b,step%2==0);
            if(pass)forced+=visits;
            forceReveal[b]=step%2==0;
            visits=valuations=0;
            events.push_back(t.AI_calculatePlotWarValue(2));
            events.push_back(t.AI_calculateBonusWarValue(2));
            if(pass){war+=visits;calls+=valuations;}
            static std::vector<int> expected;
            if(!pass)expected.swap(events);
            else {compare(expected);expected.clear();}
        }
    }
    std::printf("%u %d %d %d %d\n",digest,tech,forced,war,calls);
#ifndef BASELINE
    // New type, depletion and direct replacement during an ordered query.
    dropMap();
    for(auto& p:tiles)p.type=-1;
    mutate(20,2);mutate(33,3);mutate(55,42);
    BonusPlots merged(TECH_REVEALS,1,NO_TEAM,N);
    assert(merged.next(0)==20);
    const int* same=&byBonus.at(42).front();
    visits=0;
    mutate(33,-1);mutate(30,95);mutate(30,3);mutate(25,2);mutate(25,2);
    assert(visits<=4 && &byBonus.at(42).front()==same);
    assert(merged.next(21)==25 && merged.next(26)==30 && merged.next(31)==N);
    assert(byBonus.at(95).empty() && byBonus.at(2)==std::vector<int>({20,25}));
    auto snapshot=byBonus;
    actual.technology(1);
    actual.setForceRevealedBonus(2,true);
    assert(snapshot==byBonus && &byBonus.at(42).front()==same);
    dropMap();
    tiles[30].type=-1;
    assert(merged.next(26)==N);
    visits=0;
    actual.technology(500);
    assert(!visits);
    mutate(15,92);mutate(49,92);mutate(50,92);
    CvTeam observer;
    for(bool indexed:{false,true}){
        mapEnabled=indexed;
        std::vector<int> ids(1,77);
        visits=0;
        assert(!knownDeposits(observer,92,NO_TEAM,VISIBLE_DEPOSITS,&ids));
        assert(ids.empty() && visits==0);
        observer.m_aeRevealedBonuses.push_back(92);
        assert(knownDeposits(observer,92,NO_TEAM,DISCOVERED_DEPOSITS,&ids)==2);
        assert(ids==std::vector<int>({49,50}));
        assert(knownDeposits(observer,92,NO_TEAM,VISIBLE_DEPOSITS,&ids)==2);
        assert(ids==std::vector<int>({15,50}));
        assert(knownDeposits(observer,92,NO_TEAM,TECH_ONLY)==3);
        observer.m_aeRevealedBonuses.clear();
    }
#endif
}
