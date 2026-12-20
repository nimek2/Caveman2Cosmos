// Synthetic engine adapters for the production plot filters.
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <vector>
#include "SmartMap.h"
typedef int PlayerTypes, TeamTypes;
enum { MAX_PLAYERS=51, MAX_TEAMS=51, NO_PLAYER=-1, NO_TEAM=-1, NO_BONUS=-1, N=13824 };
struct Owner {
    int team;
    int getTeam() const {return team;}
} factions[MAX_PLAYERS];
#define GET_PLAYER(id) factions[id]
static int active[42];
struct CvPlot {
    int getX() const {return id%144;}
    int getY() const {return id/144;}
    int id, owner, troops, resource;
    short direct[MAX_TEAMS], shared[MAX_TEAMS];
    bool explored[MAX_TEAMS], radius[MAX_PLAYERS];
    int getOwner() const {return owner;}
    int getTeam() const {return owner<0 ? -1 : factions[owner].team;}
    int getNumUnits() const {return troops;}
    int getBonusType() const {return resource;}
    bool isPlayerCityRadius(int who) const {return radius[who];}
    bool isRevealed(int t,bool) const {return explored[t];}
    bool isVisible(int t,bool) const {return direct[t]>0 || shared[t]>0;}
    int getDangerCount(int) const {return 0;}
};
static CvPlot tiles[N];
struct Engine {
    int numPlots() const {return N;}
    int getGridWidth() const {return 144;}
    int getGridHeight() const {return 96;}
    bool isWrapX() const {return true;}
    bool isWrapY() const {return false;}
    Engine& getMap() {return *this;}
    CvPlot* plotByIndex(int index){return tiles+index;}
} GC;
namespace TurnIndexes {
    bool units;
    static bool valid(int i){return i>=0 && i<MAX_PLAYERS;}
    static int plotID(const CvPlot& p){return p.id;}
#include "SmartMap.inl"
}
static long long visits;
static void setup(int mask, const char* path=NULL){
    TurnIndexes::dropMap();
    TurnIndexes::mapEnabled=(mask&64)!=0;
    TurnIndexes::units=(mask&32)!=0;
    visits=0;
    for(int i=0;i<51;++i)factions[i].team=i;
    for(int t=0;t<42;++t)active[t]=t;
    std::memset(tiles,0,sizeof(tiles));
    for(int i=0;i<N;++i){
        auto& p=tiles[i];p.id=i;
        p.owner=(i%4)?i%42:-1;
        p.resource=(i%3)?-1:1;
        p.troops=(i%5==0);
        p.direct[i%42]=1;
        p.direct[(i+1)%42]=2;
        p.explored[i%42]=true;
        p.radius[(i+1)%42]=true;
    }
    if(path){
        std::ifstream in(path,std::ios::binary);
        for(auto& p:tiles)in.read((char*)p.direct,sizeof(p.direct));
        for(auto& p:tiles)in.read((char*)&p.owner,4);
        for(auto& p:tiles)in.read((char*)&p.troops,4);
        in.read((char*)active,sizeof(active));
        for(auto& p:tiles)in.read((char*)&p.resource,4);
        assert(in && in.peek()==EOF);
    }
}
static bool match(const CvPlot& p,TurnIndexes::Filter f,int t){
    using namespace TurnIndexes;
    switch(f){
        case OCCUPIED:return p.troops;
        case TEAM_UNITS:return p.troops && p.getTeam()==t;
        case VISIBLE_UNITS:return p.troops && p.isVisible(t,false);
        case VISIBLE_TILES:return p.isVisible(t,false);
        case REVEALED_TILES:return p.explored[t];
        case OWNED_TILES:return p.owner==t;
        case OWNED_BONUSES:return p.owner==t && p.resource>=0;
        case TEAM_BONUSES:return p.getTeam()==t && p.resource>=0;
        case ACCESSIBLE_BONUSES:return (p.owner==t || p.owner==-1) && p.resource>=0;
        case ALL_BONUSES:return p.resource>=0;
        case FOREIGN_RADIUS:return p.owner==t && p.radius[(t+1)%42];
        default:return true;
    }
}
static uint64_t scan(TurnIndexes::Filter f,int t,bool full=false){
    TurnIndexes::Plots cursor(full?TurnIndexes::ALL_PLOTS:f,t,N,(t+1)%42);
    uint64_t hash=0;
    for(int i=cursor.next(0);i<N;i=cursor.next(i+1)){
        ++visits;
        if(match(tiles[i],f,t))hash=hash*131u+i+1;
    }
    return hash;
}
static uint64_t roundWork(int turn) {
    using namespace TurnIndexes;
    const int t=active[turn%42];
    auto& p=tiles[(turn*313+1)%N];
    p.troops=!p.troops;
    occupancy(p);
    const bool was=p.isVisible(t,false);
    p.direct[t]=!p.direct[t];
    if(p.isVisible(t,false)!=was)visibility(p,t,!was);
    int old=p.owner;p.owner=t;ownership(p,old);
    int prior=p.resource;p.resource=1;bonus(p,prior);
    return scan(VISIBLE_UNITS,t)*31+scan(OWNED_BONUSES,t);
}
int main(int argc,char** argv){
    using namespace TurnIndexes;
    uint64_t reference[120];
    for(int mode:{0,32,64,96}){
        setup(mode);
        for(int i=0;i<120;++i){
            auto result=roundWork(i);
            if(mode==0)reference[i]=result;else assert(result==reference[i]);
        }
    }
    setup(64);
    for(int batch=0;batch<120;++batch){
        for(int n=0;n<1000;++n){
            int i=(batch*211+n*29)%N,t=(batch+7*n)%42;
            auto& p=tiles[i];
            int old=p.owner;bool was=p.isVisible(t,false);
            switch((batch+n)%9){
                case 0:p.troops=!p.troops;occupancy(p);break;
                case 1:p.owner=t;ownership(p,old);break;
                case 2:{int prior=p.resource;p.resource=p.resource<0?1:-1;bonus(p,prior);break;}
                case 3:p.explored[t]=!p.explored[t];revealed(p,t,p.explored[t]);break;
                case 4:p.radius[t]=!p.radius[t];radius(p,t);break;
                case 5:p.direct[t]=(p.direct[t]+1)%3;break;
                case 6:p.shared[t]=!p.shared[t];break;
                case 7:p.owner=-1;ownership(p,old);break;
                case 8:p.shared[t]=p.direct[t]=0;break;
            }
            if(was!=p.isVisible(t,false))visibility(p,t,!was);
        }
        if(batch==37){factions[10].team=1;teamsChanged();}
        if(batch==62)dropMap();
        for(int f=OCCUPIED;f<=FOREIGN_RADIUS;++f){
            const auto filter=Filter(f);
            int t=batch%42;
            assert(scan(filter,t)==scan(filter,t,true));
        }
    }
    for(int t=0;t<42;++t){
        for(int f=OCCUPIED;f<=FOREIGN_RADIUS;++f)
            assert(scan(Filter(f),t)==scan(Filter(f),t,true));
    }
    for(int t=0;t<42;++t) for(auto f:{OWNED_TILES,OWNED_BONUSES,ALL_BONUSES,ACCESSIBLE_BONUSES}){
        Plots q(f,t,N);
        int i=q.previous(N-1);
        for(int j=N-1;j>=0;--j)if(match(tiles[j],f,t)){
            assert(i==j); i=q.previous(i-1);
        }
        assert(i==-1);
    }
    auto& p=tiles[31];
    p.shared[2]=p.direct[2]=1;visibility(p,2,true);
    p.direct[2]=0;assert(scan(VISIBLE_UNITS,2)==scan(VISIBLE_UNITS,2,true));
    std::memset(p.direct,0,sizeof(p.direct));std::memset(p.shared,0,sizeof(p.shared));
    clearSight(p);assert(scan(VISIBLE_TILES,2)==scan(VISIBLE_TILES,2,true));
    Plots partial(ALL_PLOTS,0,65);assert(partial.next(64)==64);
    Mask reachable;
    reachable.words.assign(3,0);
    for(int id:{64,32,0,31,63,32})reachable.mark(id,true);
    Plots byID(&reachable,65);
    int next=byID.next(0);
    for(int id:{0,31,32,63,64}){assert(next==id);next=byID.next(id+1);}
    assert(next==65);
    clearAllSight();
    for(int team=0;team<42;++team)assert(Plots(VISIBLE_TILES,team,N).next(0)==N);
    visibility(tiles[31],2,true);
    assert(Plots(VISIBLE_TILES,2,N).next(0)==31);
    Plots invalidated(OWNED_TILES,1,N);dropMap();assert(invalidated.next(5)==5);
    std::puts("PASS 120000 synthetic updates, shared sight, team change, reset and all filters");
    if(argc!=2)return 0;
    uint64_t expected[42]={};
    for(int mask:{0,32,64,96}){
        setup(mask,argv[1]);
        std::vector<double> times;
        for(int rep=0;rep<=120;++rep){
            visits=0;
            const auto start=std::chrono::steady_clock::now();
            for(int i=0;i<42;++i){
                auto h=scan(VISIBLE_UNITS,active[i]);
                if(mask==0 && rep==0)expected[i]=h;
                assert(expected[i]==h);
            }
            double ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count();
            if(rep)times.push_back(ms);
        }
        assert(visits==((mask&64)?10070:(mask&32)?121842:580608));
        std::sort(times.begin(),times.end());
        std::printf("Sunlight mask %d: %lld candidates, median %.4f ms P95 %.4f ms\n",
            mask,visits,(times[59]+times[60])/2,times[113]);
    }
}
