#include <cassert>
#include <cstdio>
#include <vector>
#include "SmartPath.h"
#define foreach_(decl,range) for(decl : range)
enum { DOMAIN_SEA, DOMAIN_LAND, MAX_PC_PLAYERS=40, MAX_TEAMS=51 };
typedef int TeamTypes;
int width=9,count=9,visits=0;
bool war=false;
int relations=0, checks=0;
struct Team {
    bool enemy[MAX_TEAMS]={}, open[MAX_TEAMS]={}, limited[MAX_TEAMS]={};
    bool vassal[MAX_TEAMS]={}, sneak[MAX_TEAMS]={};
    bool isOpenBorders(int t)const{return open[t];}
    bool isFriendlyTerritory(int t)const;
    bool AI_isSneakAttackReady(int t)const{return sneak[t];}
} teams[MAX_TEAMS];
bool Team::isFriendlyTerritory(int t)const{return this==teams+t || vassal[t];}
#define GET_TEAM(t) teams[t]
bool atWar(int a,int b){++relations;return (war && a!=b) || teams[a].enemy[b];}
struct CvPlot {
    int id=0,team=-1;
    bool water=false,city=false,tunnel=false,canal=false;
    std::vector<CvPlot*> links;
    int getX()const{return id%width;}
    int getY()const{return id/width;}
    bool isWater()const{return water;}
    bool isSeaTunnel()const{return tunnel;}
    bool isCity(bool=false)const{return city;}
    bool isCanMoveSeaUnits()const{return canal;}
    bool isOwned()const{return team>=0;}
    int getTeam()const{return team;}
    const std::vector<CvPlot*>& adjacent()const{++visits;return links;}
} p[144*96];
struct Map {
    Map& getMap(){return *this;}
    int numPlots()const{return count;}
    int plotNum(int x,int y)const{return x+width*y;}
    CvPlot* plot(int x,int y){return &p[plotNum(x,y)];}
    CvPlot* plotByIndex(int i){return &p[i];}
    bool isHumanPlayer(bool)const{return false;}
} GC;
#define GET_PLAYER(i) GC
struct CvSelectionGroup {
    int domain=DOMAIN_SEA,start=0;
    bool all=false;
    const CvPlot* plot()const{return p+start;}
    int getDomainType()const{return domain;}
    bool canMoveAllTerrain()const{return all;}
    int team=1;
    bool special=false, civilian=true;
    bool canEnterTerritory(int t)const{
        ++checks;
        return special || (civilian && teams[team].limited[t]);
    }
    int getTeam()const{return team;}
} g;
struct CvUnit {
    int getOwner()const{return 1;}
    bool isNPC()const{return false;}
    bool isAutomated()const{return false;}
    bool isCargo()const{return false;}
    CvSelectionGroup* getGroup()const{return &g;}
} u;
namespace SmartPath { int clears=0; void clearCities(){} void clearStepDistances(){++clears;} }
namespace TravelCache { void reset() {} void diplomacy() {} }
#include "SmartPath.inl"
// Three equal seas separated by one-tile land strips. Every worker has
// 120 prospective targets in each sea. Count filter passes, not A* calls.
static void oceanTest(){
    using namespace SmartPath;
    width=144;count=width*96;war=false;diplomacyChanged();
    for(int i=0;i<count;i++){
        p[i]=CvPlot();p[i].id=i;
        int x=i%width,y=i/width;
        p[i].water=x%48!=47;
        for(int dx=-1;dx<=1;++dx)for(int dy=-1;dy<=1;++dy)
            if((dx||dy) && x+dx>=0 && x+dx<width && y+dy>=0 && y+dy<96)
                p[i].links.push_back(GC.plot(x+dx,y+dy));
    }
    const int expected[]={30240,50400,90720,50400};
    for(int phase=0;phase<4;phase++){
        GC.plot(47,40)->city=phase==1||phase==2;
        GC.plot(95,20)->canal=phase>=2;
        topologyChanged();visits=0;
        int accepted=0;
        for(int i=0;i<252;i++){
            g.team=1+i%35;
            g.start=GC.plotNum((i%3)*48,i/3);
            for(int k=0;k<360;k++){
                int n=k/3;
                if(workArea(u,*GC.plot((k%3)*48+1+n%40,90+n/40),true))++accepted;
            }
        }
        assert(accepted==expected[phase] && visits==47*3*96+(phase==2?2:phase!=0));
        std::printf("Ocean fixture %d: %d/90720 candidates, %d adjacency lists visited\n",phase,accepted,visits);
    }
}
static void passageTest(){
    using namespace SmartPath;
    width=count=9;war=false;g=CvSelectionGroup();
    for(int i=0;i<count;i++){
        p[i]=CvPlot();p[i].id=i;
        if(i){p[i].links.push_back(p+i-1);p[i-1].links.push_back(p+i);}
    }
    g.domain=DOMAIN_LAND;
    reset();beginRound(true);visits=relations=checks=0;
    for(int repeat=0;repeat<2;repeat++)for(g.team=1;g.team<=35;g.team++)
        assert(workArea(u,p[8],false));
    assert(visits==9 && relations==35*MAX_TEAMS);
    g.team=1;
    assert(connected(g,p[8]) && visits==9);
    p[8].team=3;bordersChanged();
    assert(!workArea(u,p[8],true) && checks==1);
    teams[1].open[3]=true;diplomacyChanged();
    assert(workArea(u,p[8],false) && checks==1 && visits==9);
    teams[1].open[3]=false;teams[1].limited[3]=true;diplomacyChanged();
    assert(workArea(u,p[8],false));
    g.civilian=false;assert(!workArea(u,p[8],true));
    g.special=true;assert(workArea(u,p[8],false));
    g.special=false;teams[1].limited[3]=false;diplomacyChanged();
    teams[1].sneak[3]=true;assert(workArea(u,p[8],false));
    teams[1].sneak[3]=false;assert(!workArea(u,p[8],true));
    teams[1].vassal[3]=true;diplomacyChanged();assert(workArea(u,p[8],false));
    teams[1].vassal[3]=false;diplomacyChanged();
    // Two workers share a common NPC enemy. A third is at peace.
    p[8].team=-1;p[4].team=50;bordersChanged();
    teams[1].enemy[50]=teams[2].enemy[50]=true;diplomacyChanged();
    assert(!workArea(u,p[8],true) && visits==13);
    g.team=2;assert(!workArea(u,p[8],true) && visits==13);
    assert(!workArea(u,p[4],true));
    g.start=4;assert(workArea(u,p[8],false));g.start=0;
    g.team=3;assert(workArea(u,p[8],false) && visits==13);
    teams[3].enemy[49]=true;diplomacyChanged();
    assert(workArea(u,p[8],false) && visits==22);
    g.team=1;assert(!workArea(u,p[8],true));
    p[4].team=1;bordersChanged();assert(workArea(u,p[8],false));
    p[4].team=50;bordersChanged();assert(!workArea(u,p[8],true));
    teams[1].enemy[50]=false;diplomacyChanged();assert(workArea(u,p[8],false));
    teams[1].enemy[50]=true;diplomacyChanged();assert(!workArea(u,p[8],true));
    const int before=clears;
    beginRound(true);assert(clears==before);
    beginRound(false);assert(clears==before+1 && workArea(u,p[8],true));
    for(auto& t:teams)t=Team();
    beginRound(true);assert(workArea(u,p[8],false));
    g=CvSelectionGroup();
    puts("PASS shared physical map, NPC enemies, passage rights, transfer, war, peace and reset");
}
int main(){
    using namespace SmartPath;
    for(int i=0;i<9;i++){
        p[i].id=i;p[i].water=true;
        if(i){p[i].links.push_back(&p[i-1]);p[i-1].links.push_back(&p[i]);}
    }
    assert(!workArea(u,p[8],false));
    beginRound(true);
    p[3].water=p[6].water=false;
    assert(!connected(g,p[8]));
    assert(!canApproachCoast(g,p[6]) && canApproachCoast(g,p[3]));
    p[3].city=true;topologyChanged();
    assert(component(p[0],true)!=component(p[8],true));
    assert(connected(g,p[5]) && !connected(g,p[8]));
    assert(canApproachCoast(g,p[6]));
    p[6].canal=true;topologyChanged();assert(connected(g,p[8]));
    assert(component(p[0],true)==component(p[8],true));
    g.start=3;assert(connected(g,p[0]) && connected(g,p[8]));
    g.start=0;p[3].team=2;war=true;diplomacyChanged();bordersChanged();
    assert(!workArea(u,p[8],true) && connected(g,p[8]));
    war=false;diplomacyChanged();assert(workArea(u,p[8],false));
    p[3].city=false;topologyChanged();assert(!connected(g,p[8]));
    g.all=true;assert(connected(g,p[8]));g.all=false;
    g.domain=DOMAIN_LAND;
    for(int i=0;i<9;i++){p[i].water=(i==3||i==4);p[i].tunnel=p[i].water;}
    topologyChanged();assert(connected(g,p[8]));
    assert(component(p[0],false)==component(p[8],false));
    p[4].tunnel=false;topologyChanged();assert(!connected(g,p[8]));
    assert(component(p[0],false)!=component(p[8],false));
    p[8].links.push_back(p);p[0].links.push_back(p+8);
    topologyChanged();assert(connected(g,p[8]));
    width=3;g.domain=DOMAIN_SEA;
    for(int i=0;i<9;i++){p[i]=CvPlot();p[i].id=i;}
    p[0].water=p[4].water=true;
    p[0].links={p+1,p+3,p+4};p[4].links={p,p+1,p+3};
    p[1].links=p[3].links={p,p+4};
    topologyChanged();assert(!connected(g,p[4]));
    p[1].city=true;topologyChanged();assert(connected(g,p[4]));
    p[1].team=2;war=true;diplomacyChanged();bordersChanged();assert(!workArea(u,p[4],true));
    g.all=true;assert(!workArea(u,p[1],true));g.all=false;
    p[3].water=true;topologyChanged();assert(workArea(u,p[4],false));
    for(int best=0;best<=10000;++best) {
        int t=winningTurns(best);
        if(t>=0)assert(10000/(t+1)>best);
        assert(10000/(t+2)<=best);
    }
    for(int d=0;d<200;++d)for(int left=0;left<=20;++left)for(int speed=1;speed<=20;++speed){
        int t=earliestTurn(d,left,speed);
        assert(left+t*speed>=d && (!t || left+(t-1)*speed<d));
    }
    passageTest();
    oceanTest();
    reset();assert(!enabled && workArea(u,p[8],true));
    puts("PASS diagonal coastlines, tunnels, canal cities, sea improvements, islands, war, wrap and 10001 score bounds");
}
