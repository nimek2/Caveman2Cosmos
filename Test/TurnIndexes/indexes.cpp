#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include <map>
#include <set>
#include <vector>
#include "TurnIndexes.h"
#define foreach_(item, seq) for (item : seq)
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define FASSERT_BOUNDS(lo,hi,x) assert((lo)<=(x) && (x)<(hi))
typedef int MissionAITypes, PlayerTypes, TeamTypes;
enum { MAX_PLAYERS=51, MAX_TEAMS=51, NO_BONUS=-1, MAX_PC_PLAYERS=40, NO_PLAYER=-1, NO_TEAM=-1, NO_MISSIONAI=-1,
       UNITAI_SETTLE=1, CITY_PLOTS_RADIUS=3, FLTA_INDEX_MASK=8191, MAX_INT=INT_MAX,
       W=144, H=96, N=W*H };
namespace SmartPath { bool enabled=true; }
static int turn;
static long long visits, sources, scores;
struct CvArea {
    int best=10000;
    bool hasBestFoundValue(int) const { return best>=0; }
    int getBestFoundValue(int) const { return best; }
    void setBestFoundValue(int,int v) {best=v;}
} land;
struct CvPlot {
    int id=0, troops=0, score=10;
    short* m_aiDangerCount=NULL;
    ~CvPlot(){delete[] m_aiDangerCount;}
    int getX() const {return id%W;}
    int getY() const {return id/W;}
    int getTeam() const {return id%5;}
    int getOwner() const {return id%5;}
    int getBonusType() const {return NO_BONUS;}
    bool isPlayerCityRadius(int) const {return false;}
    int getArea() const {return getY()<H/2;}
    CvArea* area() {return &land;}
    int getNumUnits() const {return troops;}
    bool isRevealed(int,bool) const {return true;}
    bool isVisible(int team,bool) const {++sources;return (team+id+turn)%5==0;}
    int getVisibleEnemyStrength(int owner) const {return troops*(10+owner%7);}
    int getVisibleNonAllyStrength(int) const {return troops*4;}
    int getDangerCount(int who) const {return m_aiDangerCount?m_aiDangerCount[who]:0;}
    void setDangerCount(int,int);
    int getFoundValue(int) const {return score;}
    void clearFoundValue(int) {score=-1;}
    void setFoundValue(int,int n) {score=n;}
};
static CvPlot world[N];
static CvPlot* plotXY(int x,int y,int dx,int dy){
    return y+dy<0 || y+dy>=H ? NULL : &world[(y+dy)*W+(x+dx+W)%W];
}
static int stepDistance(int x,int y,int a,int b){
    return std::max(std::min(abs(x-a),W-abs(x-a)),abs(y-b));
}
struct Engine {
    int getGridWidth() const {return 144;}
    int getGridHeight() const {return 96;}
    bool isWrapX() const {return true;}
    bool isWrapY() const {return false;}
    Engine& getGame(){return *this;}
    Engine& getMap(){return *this;}
    int getGameTurn() const {return turn;}
    int numPlots() const {return N;}
    int plotNum(int x,int y) const {return x+y*W;}
    CvPlot* plotByIndex(int i) const {return i>=0 && i<N ? world+i : NULL;}
} GC;
#include "TurnDanger.h"
struct CvUnit {
    int id=0, owner=0;
    int getID() const {return id;}
    int getOwner() const {return owner;}
    CvPlot* plot() const {return world+id%N;}
};
struct CvCity {
    CvPlot* plot() const {return world;}
    int getX() const {return 0;}
    int getY() const {return 0;}
};
struct CvSelectionGroup {
    int owner=0,id=0,type=0,size=1;
    CvPlot* target=NULL;
    CvUnit* unit=NULL;
    int getOwner() const {return owner;}
    int getID() const {return id;}
    int getNumUnits() const {return size;}
    int getNumUnitCargoVolumeTotal() const {return size*5+extra;}
    int xOffset=0,extra=0;
    int getX() const {return (id+xOffset)%W;}
    int getY() const {return 1;}
    CvPlot* plot() const {return &world[getX()];}
    CvPlot* AI_getMissionAIPlot() const {return target;}
    CvUnit* AI_getMissionAIUnit() const {return unit;}
    int AI_getMissionAIType() const {return type;}
    CvUnit* getHeadUnit() const {return NULL;}
    bool canAllMove() const {return id%3!=0;}
    bool generatePath(const CvPlot*,const CvPlot*,int,bool,int* n,int limit=MAX_INT) const {*n=id%4;if(*n<=limit)return true;*n=MAX_INT;return false;}
};
struct CvPlayer {
    int m_eID=1;
    std::vector<CvSelectionGroup*> list;
    int getID() const {return m_eID;}
    int getTeam() const {return m_eID%7;}
    int getNumSelectionGroups() const {return (int)list.size();}
    const std::vector<CvSelectionGroup*>& groups() const {return list;}
    CvSelectionGroup* getSelectionGroup(int id) const {
        ++visits;
        return list.at(id&FLTA_INDEX_MASK);
    }
    CvSelectionGroup* nextSelectionGroup(int* pos) const {
        if(*pos>=getNumSelectionGroups())return NULL;
        ++visits;
        return list[(*pos)++];
    }
    CvSelectionGroup* firstSelectionGroup(int* pos) const {*pos=0;return nextSelectionGroup(pos);}
    bool isTempUnit(const CvUnit*) const {return false;}
    void addPlotDangerSource(const CvPlot*,int);
    void refresh();
};
#define FASSERT_NOT_NEGATIVE(x) assert((x)>=0)
struct CvPlayerAI : CvPlayer {
    typedef std::map<const CvPlot*,int> PlotMissionTargetMap;
    typedef std::map<int,PlotMissionTargetMap> MissionPlotTargetMap;
    mutable MissionPlotTargetMap m_missionTargetCache;
    int AI_plotTargetMissionAIs(const CvPlot*,int,const CvSelectionGroup*,int,int*) const;
    int AI_plotTargetMissionAIsinCargoVolume(const CvPlot*,int,const CvSelectionGroup*,int,int*) const;
    void AI_noteMissionAITargetCountChange(int,const CvPlot*,int);
    int cities=3, settlers=0, training=0;
    bool managed=true;
    int getNumCities() const {return cities;}
    int AI_getNumAIUnits(int) const {return settlers;}
    int AI_getNumTrainAIUnits(int) const {return training;}
    int AI_foundValue(int x,int y) const {++scores;return 20+(x+y)%30;}
    int AI_plotTargetMissionAIsInternal(const CvPlot*,int,int,int*) const;
    int AI_plotTargetMissionAIsInternalinCargoVolume(const CvPlot*,int,int,int*) const;
    bool isHumanPlayer(bool) const {return false;}
    bool isNPC() const {return false;}
    int AI_cityTargetUnitsByPath(const CvCity*,const CvSelectionGroup*,int,int=MAX_INT) const;
    int AI_unitTargetMissionAIs(const CvUnit*,int*,int,const CvSelectionGroup*,int,bool) const;
};
namespace EmpireAI { bool plan(const CvPlayerAI& p){return p.managed;} }
struct TeamOwner {int id; int getTeam() const {return id;}};
#define GET_PLAYER(id) TeamOwner{id}
#include "TurnIndexes.inl"
#include "methods.inc"

static void transport(){
    int failures=0, checks=0;
    for(bool indexed : {false,true}) for(bool cargoFirst : {false,true}){
        TurnIndexes::beginRound(indexed,false);
        CvPlayerAI p;
        CvSelectionGroup groups[256];
        for(int i=0;i<256;++i){
            auto& g=groups[i];
            g.id=i;g.owner=p.getID();g.type=3;g.target=world+i;
            p.list.push_back(&g);
        }
        auto& g=groups[4];
        g.size=2;g.target=world;
        groups[0].xOffset=7;
        auto check=[&](int got,int expected){
            ++checks;
            if(got!=expected)++failures;
        };
        auto query=[&](bool cargo,int expected,int distance){
            int closest=-1;
            for(int* ptr : {static_cast<int*>(nullptr),&closest}){
                check(cargo ? p.AI_plotTargetMissionAIsinCargoVolume(world,3,NULL,0,ptr)
                            : p.AI_plotTargetMissionAIs(world,3,NULL,0,ptr),expected);
            }
            check(closest,distance);
        };
        query(cargoFirst,cargoFirst?15:3,4);
        query(!cargoFirst,cargoFirst?3:15,4);
        for(int i=0;i<40;++i) p.AI_plotTargetMissionAIsInternal(world,3,0,NULL);
        g.xOffset=8;
        g.extra=6;
        query(true,21,7);query(false,3,7);
        check(p.AI_plotTargetMissionAIsinCargoVolume(world,3,&g,0,NULL),5);
        check(p.AI_plotTargetMissionAIs(world,3,&g,0,NULL),1);
        --g.size;
        p.AI_noteMissionAITargetCountChange(3,world,-1);
        query(true,16,7);query(false,2,7);
        p.AI_noteMissionAITargetCountChange(3,world,-1);
        g.target=world+1;
        TurnIndexes::mission(g);
        p.AI_noteMissionAITargetCountChange(3,g.target,1);
        query(true,5,7);query(false,1,7);
        check(p.AI_plotTargetMissionAIsinCargoVolume(world+1,3,NULL,0,NULL),16);
        check(p.AI_plotTargetMissionAIs(world+1,3,NULL,0,NULL),2);
        check(p.AI_plotTargetMissionAIs(world,NO_MISSIONAI,NULL,0,NULL),1);
    }
    std::printf("transport failures=%d/%d\n",failures,checks);
    assert(!failures);
}

static void missions(){
    const int rows[][3]={
#include "groups.inc"
    };
    std::vector<CvSelectionGroup> all(10603);
    CvPlayerAI players[51];
    int n=0;
    CvUnit units[20];
    for(int i=0;i<20;++i){units[i].id=i%10;units[i].owner=i/10;}
    for(auto& row:rows){
        auto& p=players[row[0]];p.m_eID=row[0];
        for(int j=0;j<row[2];++j){
            auto& g=all[n++];
            g.owner=p.getID();g.id=p.list.size();g.size=row[1];
            p.list.push_back(&g);
        }
    }
    assert(n==10603);
    std::vector<int> reference;
    for(int mode=0;mode<2;++mode){
        SmartPath::enabled=mode!=0;
        TurnIndexes::beginRound(mode!=0,false);
        visits=0;
        std::vector<int> result;
        for(auto& p:players){
            int count=p.getNumSelectionGroups();
            if(!count)continue;
            for(auto g:p.list){
                g->type=g->id%9;
                g->target=g->id%7==0 ? NULL : &world[g->id%W];
                g->unit=&units[g->id%20];
            }
            for(int k=0;k<2*count;++k){
                auto g=p.list[(k*17+1)%count];
                if(k%5==0){
                    g->type=(g->type+2)%9;
                    g->target=&world[(k*31)%W];
                    g->unit=&units[(k+1)%20];
                    TurnIndexes::mission(*g);
                }
                if(k%29==0){
                    TurnIndexes::removed(g->owner,g->id);
                    g->id+=8192;g->type=-1;g->target=NULL;g->unit=NULL;
                }
                int closest,types[]={k%9,(k+1)%9};
                auto q=&world[k%W];
                int type=k%17==0?-1:types[0];
                result.push_back(p.AI_plotTargetMissionAIsInternal(q,type,3,&closest));
                result.push_back(closest);
                result.push_back(p.AI_plotTargetMissionAIsInternalinCargoVolume(q,type,4,&closest));
                result.push_back(closest);
                result.push_back(p.AI_unitTargetMissionAIs(&units[k%20],types,2,g,k%2?2:-1,k%3==0));
                CvCity city;
                result.push_back(p.AI_cityTargetUnitsByPath(&city,g,2));
            }
            for(auto g:p.list)g->id&=FLTA_INDEX_MASK;
        }
        if(!mode)reference=result;
        else {assert(result==reference);assert(TurnIndexes::indexes[17].ready);}
        std::printf("missions mode %d: %zu queries, %lld group visits excluding index construction\n",
            mode,result.size()/6*4,visits);
    }
    TurnIndexes::forget(17);assert(!TurnIndexes::indexes[17].ready);
}

static void threat(){
    std::vector<int> reference;
    for(int mode=0;mode<4;++mode){
        TurnIndexes::reset();
        for(auto& q:world){
            q.troops=(q.id%5==0);
            for(int i=0;i<42;++i)q.setDangerCount(i,(q.id+i)%233==0?49:0);
        }
        sources=0;size_t at=0;
        for(turn=0;turn<12;++turn){
            if(turn==6)TurnIndexes::reset();
            TurnIndexes::beginRound((mode&1)!=0,false,(mode&2)!=0);
            if(mode&2)for(int t=0;t<7;++t)for(auto& q:world)
                if((q.id+t+turn)%5<=1) TurnIndexes::visibility(q,t,(q.id+t+turn)%5==0);
            CvPlayer p;
            for(int i=0;i<42;++i){
                p.m_eID=i;
                auto& tile=world[(i*73+turn*133)%N];
                tile.troops=tile.troops?0:2;
                TurnIndexes::occupancy(tile);
                p.refresh();
                for(auto& q:world){
                    if(!mode)reference.push_back(q.getDangerCount(i));
                    else assert(q.getDangerCount(i)==reference.at(at++));
                }
            }
        }
        if(mode)assert(at==reference.size());
        std::printf("threat mode %d: %lld source checks, %zu grid values\n",mode,sources,reference.size());
    }
}

static void settlement(){
    using namespace TurnIndexes;
    reset();beginRound(false,true);
    CvPlayerAI p;
    bool pending=false;
    std::vector<int> selected(1,0);
    int full=0;
    for(turn=0;turn<120;++turn){
        beginRound(false,true);
        if(fullReview(p,pending,selected))++full;
    }
    assert(full==5);
    std::printf("quiet settlement: %d full invalidations / 120 rounds\n",full);
    landscape(world[1000],2);assert(!fullReview(p,pending,selected)&&!pending);
    landscape(world[1000],1);assert(!fullReview(p,pending,selected)&&pending);
    assert(world[1000].score>=20 && world[W-1].score>=20 && scores<N/10);
    land.best=90;world[1000].score=90;landscape(world[1000],1);
    assert(!fullReview(p,pending,selected) && !land.hasBestFoundValue(p.getID()));
    land.best=10000;
    p.training=1;
    assert(fullReview(p,pending,selected));
    turn+=3;assert(!fullReview(p,pending,selected));
    ++turn;assert(fullReview(p,pending,selected));
    p.training=0;p.settlers=1;
    for(int i=0;i<12;++i){++turn;assert(fullReview(p,pending,selected));}
    p.settlers=0;
    p.cities=0;assert(fullReview(p,pending,selected));
    ++p.cities;assert(fullReview(p,pending,selected));
    for(int i=0;i<128;++i)landscape(world[i],NO_TEAM);
    assert(fullReview(p,pending,selected));
    p.managed=false;assert(fullReview(p,pending,selected));
    p.managed=true;beginRound(true,false);assert(fullReview(p,pending,selected));
    beginRound(false,true);assert(fullReview(p,pending,selected));
    reset();
}
int main(){
    for(int i=0;i<N;++i)world[i].id=i;
    transport();missions();threat();settlement();
    std::puts("PASS mission parity, threat parity, local settlement updates and resets");
}
