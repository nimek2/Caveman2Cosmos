#include <cassert>
#include <cstdio>
#include <vector>
#include "SmartPath.h"
#define foreach_(decl,range) for(decl : range)
enum { DOMAIN_SEA, DOMAIN_LAND, MAX_PC_PLAYERS=40 };
typedef int TeamTypes;
bool war=false;
bool atWar(int a,int b){return war && a!=b;}
struct CvPlot {
    int id=0,team=-1;
    bool water=false,city=false,tunnel=false,canal=false;
    std::vector<CvPlot*> links;
    int getX()const{return id;}
    int getY()const{return 0;}
    bool isWater()const{return water;}
    bool isSeaTunnel()const{return tunnel;}
    bool isCity(bool=false)const{return city;}
    bool isCanMoveSeaUnits()const{return canal;}
    bool isOwned()const{return team>=0;}
    int getTeam()const{return team;}
    const std::vector<CvPlot*>& adjacent()const{return links;}
} p[9];
struct Map {
    Map& getMap(){return *this;}
    int numPlots()const{return 9;}
    int plotNum(int x,int)const{return x;}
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
    int getTeam()const{return 1;}
} g;
struct CvUnit {
    int getOwner()const{return 1;}
    bool isNPC()const{return false;}
    bool isAutomated()const{return false;}
    bool isCargo()const{return false;}
    CvSelectionGroup* getGroup()const{return &g;}
} u;
#include "SmartPath.inl"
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
    p[3].city=true;topologyChanged();
    assert(connected(g,p[5]) && !connected(g,p[8]));
    p[6].canal=true;topologyChanged();assert(connected(g,p[8]));
    g.start=3;assert(connected(g,p[0]) && connected(g,p[8]));
    g.start=0;p[3].team=2;war=true;bordersChanged();
    assert(!workArea(u,p[8],true) && connected(g,p[8]));
    war=false;bordersChanged();assert(workArea(u,p[8],false));
    p[3].city=false;topologyChanged();assert(!connected(g,p[8]));
    g.all=true;assert(connected(g,p[8]));g.all=false;
    g.domain=DOMAIN_LAND;
    for(int i=0;i<9;i++){p[i].water=(i==3||i==4);p[i].tunnel=p[i].water;}
    topologyChanged();assert(connected(g,p[8]));
    p[4].tunnel=false;topologyChanged();assert(!connected(g,p[8]));
    p[8].links.push_back(p);p[0].links.push_back(p+8);
    topologyChanged();assert(connected(g,p[8]));
    for(int best=0;best<=10000;++best) {
        int t=winningTurns(best);
        if(t>=0)assert(10000/(t+1)>best);
        assert(10000/(t+2)<=best);
    }
    reset();assert(!enabled && workArea(u,p[8],true));
    puts("PASS tunnels, canal cities, sea improvements, islands, war, wrap and 10001 score bounds");
}
