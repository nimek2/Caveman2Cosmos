#include <algorithm>
#include <cassert>
#include <cstdio>
#include <fstream>
#include <vector>
#include <windows.h>
#include <cstdlib>
#undef assert
#define assert(test) do{if(!(test)){printf("FAIL line %d: %s\n",__LINE__,#test);fflush(stdout);std::exit(1);}}while(0)
typedef int PlayerTypes;typedef int TeamTypes;typedef int BonusTypes;
const int MAX_PLAYERS=12,MAX_TEAMS=6,NO_PLAYER=-1,NO_TEAM=-1,NO_BONUS=-1;
#define PROFILE_FUNC()
#define FASSERT_NOT_NEGATIVE(x) assert((x)>=0)
#define foreach_(item,seq) for(size_t ix=0;ix<(seq).size();++ix) for(bool once=true;once;once=false) for(item=(seq)[ix];once;once=false)
#include "OwnedResourcePlotCache.h"
struct CvArea {int id;};struct CvPlot;struct CvUnit;
bool collectStats=true;
unsigned long long plotReads=0,areaReads=0,plotCounts=0,unitVisits=0;
#define RECORD(x) do{if(collectStats)++(x);}while(0)
struct CvPlayer {int team;int getTeam()const{return team;}}players[MAX_PLAYERS];
#define GET_PLAYER(p) players[(p)]
bool wars[MAX_TEAMS][MAX_TEAMS];
bool atWar(int a,int b){return wars[a][b];}
struct CvUnit {
    int owner,combatOwner;bool dead,animal,defends;
    unsigned invisible,coexist;CvPlot* position;
    bool isDead()const{RECORD(unitVisits);return dead;}bool isAnimal()const{return animal;}
    bool canDefend()const{return defends;}
    bool isInvisible(int team,bool)const{return (invisible&(1u<<team))!=0;}
    bool canCoexistWithTeam(int team)const{return (coexist&(1u<<team))!=0;}
    int getCombatOwner(int,const CvPlot*)const{return combatOwner<0?owner:combatOwner;}
    int getOwner()const{return owner;}int getTeam()const{return GET_PLAYER(owner).getTeam();}
    CvPlot* plot()const{return position;}
};
typedef bool (*ConstPlotUnitFunc)(const CvUnit*,int,int,const CvUnit*);
bool PUF_isVisible(const CvUnit*,int,int,const CvUnit* = NULL);
bool PUF_canDefend(const CvUnit*,int=0,int=0,const CvUnit* = NULL);
bool PUF_isEnemy(const CvUnit*,int,int,const CvUnit* = NULL);
bool PUF_canDefendEnemyNoAnimal(const CvUnit*,int,int,const CvUnit* = NULL);
struct CvPlot {
    int id,owner;CvArea* region;bool water;
    std::vector<const CvUnit*> occupants;
    int getOwner()const{return owner;}int getTeam()const{return owner<0?NO_TEAM:GET_PLAYER(owner).getTeam();}
    int getX()const{return id;}int getY()const{return 0;}bool isWater()const{return water;}
    CvArea* area()const{RECORD(areaReads);return region;}
    const CvPlot* headUnitNode()const{return occupants.empty()?NULL:this;}
    const std::vector<const CvUnit*>&units()const{return occupants;}
    std::vector<const CvPlot*>rect(int,int)const{assert(false);return std::vector<const CvPlot*>();}
    int plotCount(ConstPlotUnitFunc,int,int,const CvUnit*,int,int,ConstPlotUnitFunc,int,int=0,int=0)const;
};
struct CvMap {
    int id;std::vector<CvPlot> tiles;std::vector<CvArea> regions;
    OwnedResourcePlotCache m_ownedResourcePlots;
    int getType()const{return id;}int numPlots()const{return (int)tiles.size();}
    CvPlot* plotByIndex(int index)const{RECORD(plotReads);return const_cast<CvPlot*>(&tiles[index]);}
    int plotNum(int x,int y)const{assert(y==0);return x;}
    void invalidateAdjacentLandPlots(int){}
    void rebuildOwnedResourcePlotCache();
    const std::vector<int>&getOwnedPlotIndices(int)const;
    void updateOwnedResourcePlot(const CvPlot&,int);
}maps[2];
int currentMap=0;
struct Globals {CvMap&getMap(){return maps[currentMap];}}GC;
void forgetAdjacencyMap(const CvMap*){}
int guardableResourceBonus(const CvPlot&){return NO_BONUS;}
struct CvTeam {
    int id;
    int getID()const{return id;}
    int getLeaderID()const{for(int i=0;i<MAX_PLAYERS;++i)if(players[i].team==id)return i;return 0;}
    __declspec(noinline) int oldDangerByArea(const CvArea*,int)const;
    __declspec(noinline) int indexedDangerByArea(const CvArea*,int)const;
    __declspec(noinline) int indexedDangerAllAreas(int)const;
}teams[MAX_TEAMS];
// EXTRACTED_PRODUCTION_AND_CANDIDATES
unsigned seed=0x183681;unsigned rnd(unsigned n){seed=1664525u*seed+1013904223u;return (seed>>8)%n;}
std::vector<CvUnit> units[2];
void assign(CvMap& map,int i,int owner){CvPlot&p=map.tiles[i];int old=p.owner;p.owner=owner;map.updateOwnedResourcePlot(p,old);}
void moveUnit(int mapId,int i,int destination){
    CvUnit&u=units[mapId][i];std::vector<const CvUnit*>&previous=u.position->occupants;
    previous.erase(std::find(previous.begin(),previous.end(),&u));
    u.position=&maps[mapId].tiles[destination];u.position->occupants.push_back(&u);
}
void setup(int which,int plots,int areas,int unitCount,int ownPercent){
    CvMap&map=maps[which];map.m_ownedResourcePlots.clear();map.id=which;
    map.tiles.clear();map.tiles.resize(plots);map.regions.resize(areas);
    for(int a=0;a<areas;++a)map.regions[a].id=a;
    for(int i=0;i<plots;++i){CvPlot&p=map.tiles[i];p.id=i;p.owner=rnd(100)<(unsigned)ownPercent?rnd(2):2+rnd(MAX_PLAYERS-2);
        p.region=&map.regions[rnd(areas)];p.water=rnd(4)==0;}
    units[which].clear();units[which].resize(unitCount);
    for(int i=0;i<unitCount;++i){CvUnit&u=units[which][i];u.owner=rnd(MAX_PLAYERS);u.combatOwner=rnd(7)==0?(int)rnd(MAX_PLAYERS):-1;
        u.dead=rnd(19)==0;u.animal=rnd(4)==0;u.defends=rnd(5)!=0;u.invisible=rnd(64);u.coexist=rnd(64)&rnd(64);
        u.position=&map.tiles[rnd(plots)];u.position->occupants.push_back(&u);}
}
void ownershipOracle(CvMap& map){
    for(int p=0;p<MAX_PLAYERS;++p){std::vector<int> expected;
        for(size_t i=0;i<map.tiles.size();++i)if(map.tiles[i].owner==p)expected.push_back((int)i);
        assert(map.getOwnedPlotIndices(p)==expected);}
}
__declspec(noinline) int calculate(int mode,int team,int enemy){
    int total=0;CvMap&map=GC.getMap();
    if(mode==2)return teams[team].indexedDangerAllAreas(enemy);
    for(size_t a=0;a<map.regions.size();++a)
        total+=mode==0?teams[team].oldDangerByArea(&map.regions[a],enemy):teams[team].indexedDangerByArea(&map.regions[a],enemy);
    return total;
}
unsigned checks=0;
void check(){
    CvMap&map=GC.getMap();ownershipOracle(map);
    for(int t=0;t<MAX_TEAMS;++t)for(int enemy=-1;enemy<MAX_TEAMS;++enemy){
        int old=0,indexed=0;
        for(size_t a=0;a<map.regions.size();++a){
            int x=teams[t].oldDangerByArea(&map.regions[a],enemy),y=teams[t].indexedDangerByArea(&map.regions[a],enemy);
            assert(x==y);++checks;old+=x;indexed+=y;}
        assert(old==indexed&&old==teams[t].indexedDangerAllAreas(enemy));++checks;
    }
}
volatile unsigned long long sink=0;
double clockSeconds(){static double frequency=0;LARGE_INTEGER ticks;if(!frequency){QueryPerformanceFrequency(&ticks);frequency=(double)ticks.QuadPart;}QueryPerformanceCounter(&ticks);return (double)ticks.QuadPart/frequency;}
double timing(int mode){
    std::vector<double> rounds;
    for(int round=0;round<5;++round){unsigned iterations=1;double elapsed;
        do{double start=clockSeconds();for(unsigned i=0;i<iterations;++i)sink+=calculate(mode,0,1+(i%5));
            elapsed=clockSeconds()-start;if(elapsed<0.055)iterations*=2;else break;}while(iterations<(1u<<25));
        rounds.push_back(elapsed*1000/iterations);}
    std::sort(rounds.begin(),rounds.end());return rounds[2];
}
void benchmark(std::ofstream& report,int areas,int percent){
    for(int p=0;p<MAX_PLAYERS;++p)players[p].team=p/2;
    setup(0,46400,areas,15927,percent);currentMap=0;collectStats=false;
    double coldStart=clockSeconds();maps[0].getOwnedPlotIndices(0);double cold=(clockSeconds()-coldStart)*1000;
    size_t own=maps[0].getOwnedPlotIndices(0).size()+maps[0].getOwnedPlotIndices(1).size();
    unsigned long long reads[3],counts[3],visits[3];int values[3];
    for(int mode=0;mode<3;++mode){collectStats=true;plotReads=areaReads=plotCounts=unitVisits=0;
        values[mode]=calculate(mode,0,1);reads[mode]=plotReads;counts[mode]=plotCounts;visits[mode]=unitVisits;}
    assert(values[0]==values[1]&&values[0]==values[2]);
    assert(reads[0]==46400ull*areas&&reads[1]==own*areas&&reads[2]==own);
    assert(counts[0]==counts[1]&&counts[0]==counts[2]);
    assert(visits[0]==visits[1]&&visits[0]==visits[2]&&counts[0]==own);
    collectStats=false;double old=timing(0),indexed=timing(1),once=timing(2);
    report<<areas<<','<<percent<<','<<own<<','<<cold<<','<<old<<','<<indexed<<','<<once<<','<<reads[0]<<','<<reads[1]<<','<<reads[2]<<','<<counts[0]<<','<<visits[0]<<'\n';report.flush();
    printf("BENCH areas=%d owned=%u/46400 cold=%.3f ms; old %.4f ms, indexed-per-area %.4f ms, indexed-once %.4f ms; plot reads %I64u -> %I64u -> %I64u; same plotCount calls %I64u, same unit candidates %I64u\n",areas,(unsigned)own,cold,old,indexed,once,reads[0],reads[1],reads[2],counts[0],visits[0]);fflush(stdout);
}
int main(){
    SetProcessAffinityMask(GetCurrentProcess(),1);
    for(int t=0;t<MAX_TEAMS;++t){teams[t].id=t;for(int b=0;b<MAX_TEAMS;++b)wars[t][b]=t!=b;}
    for(int p=0;p<MAX_PLAYERS;++p)players[p].team=p/2;
    setup(0,256,8,220,20);setup(1,192,11,200,30);
    assert(maps[0].tiles.size()==256&&maps[1].tiles.size()==192&&maps[0].regions.size()==8&&maps[1].regions.size()==11);
    printf("SETUP plots %u/%u areas %u/%u\n",(unsigned)maps[0].tiles.size(),(unsigned)maps[1].tiles.size(),(unsigned)maps[0].regions.size(),(unsigned)maps[1].regions.size());fflush(stdout);
    // Cold reads build a shared cache once for all players.
    currentMap=0;plotReads=0;maps[0].getOwnedPlotIndices(0);assert(plotReads==256);
    plotReads=0;for(int p=0;p<MAX_PLAYERS;++p)maps[0].getOwnedPlotIndices(p);assert(plotReads==0);
    check();
    for(int i=0;i<1000;++i){currentMap=i%2;CvMap&map=GC.getMap();int event=i%8;
        if(event==0){int tile=rnd(map.tiles.size());assign(map,tile,(int)rnd(MAX_PLAYERS+1)-1);}
        else if(event==1)moveUnit(currentMap,rnd(units[currentMap].size()),rnd(map.tiles.size()));
        else if(event==2){CvUnit&u=units[currentMap][rnd(units[currentMap].size())];u.invisible^=1u<<rnd(MAX_TEAMS);u.dead=!u.dead;}
        else if(event==3){CvUnit&u=units[currentMap][rnd(units[currentMap].size())];u.animal=!u.animal;u.defends=!u.defends;u.coexist^=1u<<rnd(MAX_TEAMS);}
        else if(event==4){int a=rnd(MAX_TEAMS),b=rnd(MAX_TEAMS);wars[a][b]=wars[b][a]=a!=b&&!wars[a][b];}
        else if(event==5){players[rnd(MAX_PLAYERS)].team=rnd(MAX_TEAMS);}
        else if(event==6){map.m_ownedResourcePlots.clear();}
        else {int tile=rnd(map.tiles.size());int owner=map.tiles[tile].owner;
            for(int n=0;n<100;++n)assign(map,tile,rnd(MAX_PLAYERS));assign(map,tile,owner);}
        check();
    }
    // Zero-owned and fully-owned teams, including water, keep exact totals.
    for(int p=0;p<MAX_PLAYERS;++p)players[p].team=p/2;
    currentMap=0;for(size_t i=0;i<maps[0].tiles.size();++i)assign(maps[0],(int)i,NO_PLAYER);check();
    for(size_t i=0;i<maps[0].tiles.size();++i)assign(maps[0],(int)i,i%2);check();
    assert(checks>400000);
    printf("PASS %u exact area/all-area comparisons; original plotCount and PUF filters; real ownership cache/getter/notification; moves, capture, peace/war, visibility, animal/defense/coexist flags, team changes, resets, two maps and cold/shared builds\n",checks);fflush(stdout);
    std::ofstream report("peace-owned-microbench.csv");
    report<<"areas,requestedOwnedPercent,ownedPlots,coldBuildMs,oldMs,indexedPerAreaMs,indexedOnceMs,oldPlotReads,indexedPerAreaPlotReads,indexedOncePlotReads,samePlotCountCalls,sameUnitCandidates\n";
    benchmark(report,256,2);benchmark(report,256,20);benchmark(report,256,100);benchmark(report,16,20);benchmark(report,1,20);
    printf("PASS internal benchmark; synthetic geometry and controlled unit properties, no in-game turn estimate\n");
}
