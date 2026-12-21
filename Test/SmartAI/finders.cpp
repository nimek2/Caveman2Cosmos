// Original FAStar callbacks with a portable graph adapter. Single-goal timing
// uses A*, reachability uses incremental BFS. The closed EXE is not timed.
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>
#include "SmartFinder.h"
#define foreach_(item,range) for(item:range)
#define PROFILE_FUNC()
#define PROFILE(x)
#define FAssert assert
#define FASSERT_NOT_NEGATIVE(x) assert((x)>=0)
#define FASSERT_BOUNDS(a,b,x) assert((x)>=(a) && (x)<(b))
typedef int PlayerTypes, TeamTypes;
enum { NO_TEAM=-1, NO_IMPROVEMENT=-1, NO_BONUS=-1, NO_WARPLAN=-1,
       TRUE=1, FALSE=0, PLOT_OCEAN=1, ASNL_ADDCLOSED=3, ASNC_INITIALADD=0, MAX_TEAMS=51 };
namespace SmartPath { bool enabled=false; }
static int w,h,expanded;
static bool deferred;
static std::vector<int> events;
namespace TurnBatch { bool enabled(){return true;} }
typedef int RouteTypes;
enum { BlockadedPlots_DIRTY_BIT=1 };
static bool wrapX,wrapY;
static int dist(int a,int b,int n,bool wrap){int d=abs(a-b);return wrap?std::min(d,n-d):d;}
int stepDistance(int x,int y,int a,int b){return std::max(dist(x,a,w,wrapX),dist(y,b,h,wrapY));}
struct plotGroupCheckInfo {
    struct {int allNodesHash=0, resourceNodesHash=0;} hashInfo;
    int groupGenerationNumber=0;
};
struct CvPlot {
    int id=0,team=-1,zone=0,route=0,group=0,m_groupGenerationNumber=0;
    bool water=false,city=false,fort=false,blocked=false,supply=false,wet=false,carrier=false,trade=true;
    typedef std::vector<CvPlot*> List;
    typedef const List& adjacent_range;
    List links,cardinal;
    int getX()const{return id%w;} int getY()const{return id/w;}
    adjacent_range adjacent()const{++expanded;return links;}
    List rect(int x,int y)const;
    int counts[2]={};
    int getBlockadedCount(int t)const{return counts[t];}
    void changeBlockadedCount(int t,int n){counts[t]+=n;events.push_back(2*id+t);}
    void updatePlotGroup(){events.push_back(-1);}
    static bool isDeferringPlotGroups(){return deferred;}
    static void setDeferredPlotGroupRecalculationMode(bool b){deferred=b;events.push_back(b?-2:-3);}
    adjacent_range cardinalDirectionAdjacent()const{return cardinal;}
    bool isWater()const{return water;}
    int getPlotType()const{return water;}
    const int* area()const{static const int areas[1024]={};return zone?areas+zone:NULL;}
    void setArea(int z){zone=z;}
    bool isImpassable()const{return blocked;}
    bool isCity()const{return city;}
    bool isActsAsCity()const{return fort||city;}
    bool isPotentialIrrigation()const{return carrier;}
    bool isIrrigationAvailable(bool)const{return supply;}
    bool isFreshWater()const{return supply;}
    bool isIrrigated()const{return wet;}
    void setIrrigated(bool b){wet=b;}
    bool isOwned()const{return team>=0;}
    int getTeam()const{return team;}
    int getRouteTypeForBuild(int)const{return route;}
    int getRouteType()const{return route;}
    int getPlotGroup(int)const{return group;}
    bool isTradeNetwork(int t)const{return trade && (t>=2 || !counts[t]);}
    bool isTradeNetworkConnected(const CvPlot* from,int)const{return (id+from->id*3)%23!=2;}
    int getImprovementType()const{return id%3-1;}
    int getBonusType()const{return id%5-1;}
    int getZobristContribution()const{return int(2654435761u*(id+1));}
    int countRegionPlots(const CvPlot*)const;
    int calculatePathDistanceToPlot(TeamTypes,CvPlot*)const;
    void updateIrrigated();
};
static std::vector<CvPlot> tiles;
struct CvTeamAI {
    int id=0;
    bool isFriendlyTerritory(int t)const{return t==id || t==4;}
    int AI_getWarPlan(int t)const{return t==3?1:NO_WARPLAN;}
    bool isOpenBorders(int t)const{return t==2;}
} teams[MAX_TEAMS];
#define GET_TEAM(i) teams[i]
struct Player {
    int getTeam()const{return 1;}
    int getBestRoute(const CvPlot* t)const{return t->id%19?1:2;}
} player;
#define GET_PLAYER(i) (static_cast<void>(i),::player)
struct CvMap {
    int numPlots()const{return w*h;}
    int getGridWidth()const{return w;} int getGridHeight()const{return h;}
    bool isWrapX()const{return wrapX;} bool isWrapY()const{return wrapY;}
    int plotNum(int x,int y)const{return y*w+x;}
    CvPlot* plotByIndex(int i)const{return i>=0 && i<numPlots()?&tiles.at(i):NULL;}
    CvPlot* plot(int x,int y)const{return plotByIndex(plotNum(x,y));}
    CvPlot* plotSorenINLINE(int x,int y)const{return plot(x,y);}
    void resetPathDistance();
    int calculatePathDistance(const CvPlot*,const CvPlot*,const CvPlot* = NULL)const;
} map;
CvPlot::List CvPlot::rect(int x,int y)const{
    List result;
    for(int dy=-y;dy<=y;dy++)for(int dx=-x;dx<=x;dx++){
        int a=getX()+dx,b=getY()+dy;
        if(wrapX)a=(a+w)%w;
        if(wrapY)b=(b+h)%h;
        if(a>=0 && a<w && b>=0 && b<h)result.push_back(map.plot(a,b));
    }
    return result;
}
struct CvUnit {
    CvUnit(CvPlot* p): location(p) {}
    std::vector<int> m_aiBlockadedPlots, m_aiBlockadedTeams;
    CvPlot* location;
    CvPlot* plot(){return location;}
    const int* area(){return plot()->area();}
    bool isEnemy(int t){return t==0 || t==1;}
    void updatePlunder(int,bool);
    void previousPlunder(int,bool);
};
struct FAStarNode {
    int m_iX=0,m_iY=0,m_iData1=-1;
    FAStarNode *m_pParent=NULL,*m_pPrev=NULL;
};
struct FAStar;
typedef int (*Callback)(FAStarNode*,FAStarNode*,int,const void*,FAStar*);
typedef int (*Destination)(int,int,const void*,FAStar*);
typedef int (*Heuristic)(int,int,int,int);
struct FAStar {
    int x=0,y=0,tx=0,ty=0,info=0;
    const void* data=NULL;
    Callback valid=NULL,visit=NULL;
    Destination dest=NULL;
    std::vector<FAStarNode> nodes;
    std::vector<int> queue;
    size_t head=0;
    FAStarNode* last=NULL;
    void reset(){
        for(int i:queue)nodes[i].m_iData1=-1;
        queue.clear();head=0;last=NULL;
    }
} steps,areas,groups;
struct Globals {
    int getDefineINT(const char*)const{return 3;}
    CvMap& getMap(){return map;}
    Globals& getGame(){return *this;}
    bool isFinalInitialized()const{return true;}
    FAStar& getStepFinder(){return steps;}
    FAStar& getAreaFinder(){return areas;}
    FAStar& getPlotGroupFinder(){return groups;}
} GC;
static int calls=0;
static bool timeAStar=false;
struct Adapter {
    Adapter* getInterfaceIFace(){return this;}
    void setDirty(int,bool){events.push_back(-4);}
    Adapter* getFAStarIFace(){return this;}
    FAStar* create(){return new FAStar;}
    void destroy(FAStar*& f){delete f;f=NULL;}
    int GetInfo(FAStar* f){return f->info;}
    int GetStartX(FAStar* f){return f->x;} int GetStartY(FAStar* f){return f->y;}
    int GetDestX(FAStar* f){return f->tx;} int GetDestY(FAStar* f){return f->ty;}
    void ForceReset(FAStar* f){f->reset();}
    void SetData(FAStar* f,const void* p){f->data=p;}
    FAStarNode* GetLastNode(FAStar* f){return f->last;}
    void Initialize(FAStar* f,int,int,bool,bool,Destination dest,Heuristic,Callback,Callback valid,
                    Callback,Callback visit,void* data){
        f->reset();f->valid=valid;f->visit=visit;f->data=data;f->dest=dest;
    }
    bool GeneratePath(FAStar* f,int x,int y,int tx,int ty,bool cardinal=false,int info=0,bool reuse=false);
} adapter,*gDLL=&adapter;
#include "callbacks.inc"
#include "SmartFinder.inl"
#include "methods.inc"

bool Adapter::GeneratePath(FAStar* f,int x,int y,int tx,int ty,bool cardinal,int info,bool reuse){
    ++calls;
    if(!reuse || f->x!=x || f->y!=y || info!=f->info || f->nodes.size()!=tiles.size()
       || (f->valid==borderValid && map.plot(f->tx,f->ty)->water!=map.plot(tx,ty)->water))f->reset();
    f->x=x;f->y=y;f->tx=tx;f->ty=ty;f->info=info;f->last=NULL;
    if(f->dest && !f->dest(tx,ty,f->data,f))return false;
    if(f->queue.empty()){
        f->nodes.resize(tiles.size());
        int i=map.plotNum(x,y);
        f->queue.push_back(i);
        f->nodes[i]={x,y,0,NULL,NULL};
    }
    FAStarNode* goal=tx<0?NULL:&f->nodes[map.plotNum(tx,ty)];
    // For timed single-goal queries give the reference the same heap,
    // heuristic and tie order. The correctness oracle below remains BFS.
    if(timeAStar && goal && f->valid==stepValid){
        static std::vector<SmartPath::Candidate> heap;
        heap.clear();
        heap.push_back(SmartPath::Candidate(f->queue.front(),0,0));
        while(!heap.empty()){
            std::pop_heap(heap.begin(),heap.end());
            auto item=heap.back();heap.pop_back();
            FAStarNode* parent=&f->nodes[item.id];
            if(item.cost!=parent->m_iData1)continue;
            if(parent==goal){f->last=goal;return true;}
            for(auto q:tiles[item.id].links){
                auto& n=f->nodes[q->id];
                if(n.m_iData1>=0 && n.m_iData1<=item.cost+1)continue;
                n.m_iX=q->getX();n.m_iY=q->getY();
                if(!f->valid(parent,&n,0,f->data,f))continue;
                if(n.m_iData1<0)f->queue.push_back(q->id);
                n.m_iData1=item.cost+1;n.m_pParent=parent;
                heap.push_back(SmartPath::Candidate(q->id,n.m_iData1,stepHeuristic(n.m_iX,n.m_iY,tx,ty)));
                std::push_heap(heap.begin(),heap.end());
            }
        }
        return false;
    }
    while(f->head<f->queue.size() && (!goal || goal->m_iData1<0)){
        int i=f->queue[f->head++];
        FAStarNode* parent=&f->nodes[i];
        if(f->visit)f->visit(parent->m_pParent,parent,ASNL_ADDCLOSED,f->data,f);
        for(auto q:cardinal?tiles[i].cardinal:tiles[i].links){
            auto& n=f->nodes[q->id];
            if(n.m_iData1>=0)continue;
            n.m_iX=q->getX();n.m_iY=q->getY();
            if(!f->valid(parent,&n,0,f->data,f))continue;
            n.m_iData1=parent->m_iData1+1;n.m_pParent=parent;
            f->queue.push_back(q->id);
        }
    }
    if(goal && goal->m_iData1>=0)f->last=goal;
    return f->last!=NULL;
}
static void init(int width,int height,int wrap,int seed){
    SmartPath::clearStepDistances();
    w=width;h=height;wrapX=wrap&1;wrapY=wrap&2;
    tiles.assign(w*h,CvPlot());
    for(int i=0;i<MAX_TEAMS;i++)teams[i].id=i;
    std::mt19937 random(seed);
    for(int i=0;i<w*h;i++){
        CvPlot& p=tiles[i];p.id=i;p.team=int(random()%8)-1;p.water=random()%3==0;
        p.zone=1+p.water;p.blocked=random()%11==0;p.trade=random()%5!=0;p.group=random()%3;
        p.route=random()%2;p.fort=random()%11==0;p.city=random()%13==0;
        p.supply=random()%41==0;p.carrier=random()%3==0;p.wet=random()%2;
        for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++){
            if(!dx&&!dy)continue;
            int x=p.getX()+dx,y=p.getY()+dy;
            if(wrapX)x=(x+w)%w;
            if(wrapY)y=(y+h)%h;
            if(x<0||x>=w||y<0||y>=h)continue;
            p.links.push_back(map.plot(x,y));if(!dx||!dy)p.cardinal.push_back(map.plot(x,y));
        }
    }
    steps.reset();steps.valid=stepValid;steps.dest=stepDestValid;
    areas.valid=areaValid;areas.visit=joinArea;
    groups.valid=plotGroupValid;groups.visit=countPlotGroup;
}
static void checkQueries(){
    using namespace SmartPath;
    FAStar route,border;
    route.valid=routeValid;border.valid=borderValid;
    std::mt19937 rng(52);
    int pairs=0;
    for(int wrap=0;wrap<4;wrap++)for(int seed=0;seed<12;seed++){
        init(17,11,wrap,seed);
        for(int i=0;i<16;i++){
            CvPlot& a=tiles[rng()%tiles.size()];
            CvPlot* skip=i%2?&tiles[rng()%tiles.size()]:NULL;
            enabled=false;
            const int size=a.countRegionPlots(skip);
            enabled=true;assert(size==a.countRegionPlots(skip));
            Finder roads(Routes,&a,1),limits(Borders,&a,1);
            enabled=false;CityPaths original(a,1,5);
            enabled=true;CityPaths current(a,1,5);
            route.reset();border.reset();
            for(int k=0;k<24;k++){
                CvPlot& b=tiles[k==0?a.id:rng()%tiles.size()];
                enabled=false;
                const int d=map.calculatePathDistance(&a,&b,skip);
                const int t=a.calculatePathDistanceToPlot(1,&b);
                bool reach=original.reaches(b);
                bool r=adapter.GeneratePath(&route,a.getX(),a.getY(),b.getX(),b.getY(),false,1,true);
                bool l=adapter.GeneratePath(&border,a.getX(),a.getY(),b.getX(),b.getY(),false,1,true);
                int before=calls;
                enabled=true;
                assert(d==map.calculatePathDistance(&a,&b,skip));
                assert(t==a.calculatePathDistanceToPlot(1,&b));
                assert(reach==current.reaches(b));
                assert(r==roads.reaches(b) && l==limits.reaches(b));
                StepPath path(a,b,false);
                int n=0;
                const CvPlot* prev=NULL;
                while(auto p=path.current()){
                    assert(prev==path.towardGoal());
                    if(prev){
                        assert(std::find(p->links.begin(),p->links.end(),prev)!=p->links.end());
                        assert(!prev->blocked && p->area()==prev->area());
                    }else assert(p==&b);
                    prev=p;path.advance();++n;
                }
                assert(n==path.length()+1 && (!n || prev==&a));
                assert(before==calls);
                enabled=false;StepPath reference(a,b,true);
                assert(path.length()==reference.length());
                while(reference.current()){reference.advance();--n;}
                assert(n==0);++pairs;
            }
        }
    }
    std::printf("PASS %d step, team, route and border pairs, path reconstruction, excluded plots and wrapping\n",pairs);
}
static std::vector<int> effects(bool mode,int wrap,int seed){
    init(29,17,wrap,seed);
    SmartPath::enabled=mode;
    int before=calls;
    std::vector<int> out;
    for(auto& p:tiles)p.zone=0;
    int label=0;
    for(auto& p:tiles)if(!p.zone)assignArea(&map,&p,++label);
    for(auto& p:tiles)out.push_back(p.zone);
    // The irrigation fixture is independent of the area numbering.
    for(auto& p:tiles)p.zone=1;
    for(size_t i=0;i<tiles.size();i+=3){
        tiles[i].updateIrrigated();
        for(auto& p:tiles)out.push_back(p.wet);
    }
    for(size_t i=0;i<tiles.size();i+=7){
        plotGroupCheckInfo info;
        info.groupGenerationNumber=int(i+1);
        scanGroup(&tiles[i],1,info);
        out.push_back(info.hashInfo.allNodesHash);
        out.push_back(info.hashInfo.resourceNodesHash);
        for(auto& p:tiles)out.push_back(p.m_groupGenerationNumber);
    }
    assert(mode?calls==before:calls>before);
    return out;
}
static void targeted(){
    using namespace SmartPath;
    init(9,1,0,2);
    for(auto& p:tiles){
        p.team=1;p.zone=1;p.water=false;p.blocked=false;p.carrier=true;p.supply=false;p.wet=true;
    }
    enabled=true;
    auto& a=tiles[0];auto& b=tiles[8];auto& gate=tiles[4];
    for(int t:{-1,1,2,3,4,5,50}){
        gate.team=t;
        assert(CityPaths(a,1,NO_TEAM).reaches(b)==(t!=5 && t!=50));
        assert(CityPaths(a,1,t).reaches(b));
    }
    gate.team=1;gate.blocked=true;
    assert(!Finder(Steps,&a).reaches(b) && CityPaths(a,1,NO_TEAM).reaches(b));
    gate.blocked=false;
    assert(map.calculatePathDistance(&a,&b,&gate)==-1);
    assert(map.calculatePathDistance(&a,&b)==8);
    // A bridge is cut. Only the side with a source should remain wet.
    a.supply=true;gate.carrier=false;gate.updateIrrigated();
    for(auto& p:tiles)assert(p.wet==(p.id<4));
    gate.carrier=true;gate.supply=true;gate.updateIrrigated();
    for(auto& p:tiles)assert(p.wet);
    init(2,2,0,4);
    for(auto& p:tiles){p.zone=1;p.water=p.id==0||p.id==3;p.blocked=false;p.team=1;}
    assert(Finder(Areas,&tiles[0]).flood().size()==1);
    assert(Finder(Areas,&tiles[1]).flood().size()==2);
    tiles[1].zone=tiles[2].zone=2;
    assert(map.calculatePathDistance(&tiles[0],&tiles[3])==-1);
    assert(!CityPaths(tiles[0],1,NO_TEAM).reaches(tiles[3]));
    tiles[1].fort=true;
    assert(Finder(Borders,&tiles[0],1).reaches(tiles[3]));
    // Keep an outer flood alive while setArea-style nested work runs.
    Finder outer(Areas,&tiles[1]);
    const auto& ids=outer.flood();
    auto saved=ids;
    irrigate(tiles[0],true);
    assert(ids==saved);
    init(9,1,0,4);
    for(auto& p:tiles){p.zone=1;p.water=false;p.blocked=false;p.team=1;}
    StepPath path(tiles[0],tiles[8],false);
    for(int i=8;i>=0;i--){
        assert(path.current()==&tiles[i]);
        assert(path.towardGoal()==(i==8?NULL:&tiles[i+1]));
        path.advance();
    }
    assert(!path.current());
    puts("PASS NPC borders, war plans, transit exceptions, dry and wet regions, diagonal coastline and water areas");
}

static unsigned sample(int kind,bool on,int seed){
    using namespace SmartPath;
    enabled=on;
    unsigned digest=0;
    FAStar old;old.valid=kind==Routes?routeValid:borderValid;
    if(kind==Areas){
        int label=0;
        for(auto& p:tiles)if(!p.zone)assignArea(&map,&p,++label);
        for(auto& p:tiles)digest=digest*31+p.zone;
        return digest;
    }
    for(int j=0;j<6;j++){
        const CvPlot& a=tiles[(seed*2971+j*1709)%tiles.size()];
        if(kind==Steps){
            for(int k=0;k<32;k++){
                steps.reset();
                auto& b=tiles[(j*193+seed+433*k)%tiles.size()];
                digest=digest*31+map.calculatePathDistance(&a,&b);
            }
        }else if(kind==Region){
            digest=digest*31+a.countRegionPlots(&tiles[(seed*47+j)%tiles.size()]);
        }else if(kind==TradeGroup){
            plotGroupCheckInfo info;
            info.groupGenerationNumber=j+1;
            scanGroup(&tiles[a.id],1,info);
            digest=digest*31+info.hashInfo.allNodesHash;
            digest=digest*31+info.hashInfo.resourceNodesHash;
        }else if(kind==Irrigation){
            if(on)irrigate(a,false);
            else{
                bool fresh=false,wet=false;
                adapter.Initialize(&old,w,h,true,false,NULL,NULL,NULL,potentialIrrigation,NULL,checkFreshWater,&fresh);
                adapter.GeneratePath(&old,a.getX(),a.getY(),-1,-1);
                if(!fresh){
                    adapter.Initialize(&old,w,h,true,false,NULL,NULL,NULL,potentialIrrigation,NULL,changeIrrigated,&wet);
                    adapter.GeneratePath(&old,a.getX(),a.getY(),-1,-1);
                }
            }
            digest=digest*31+a.wet;
        }else{
            old.reset();
            Finder f((Kind)kind,&a,1);
            // One context per origin, retained across all destinations.
            if(kind==TeamSteps){
                CityPaths cities(a,1,5);
                for(int k=0;k<32;k++)digest=digest*31+cities.reaches(tiles[(j*193+seed+433*k)%tiles.size()]);
            }else for(int k=0;k<32;k++){
                const CvPlot& b=tiles[(j*193+seed+433*k)%tiles.size()];
                bool ok=on?f.reaches(b):adapter.GeneratePath(&old,a.getX(),a.getY(),b.getX(),b.getY(),false,1,true);
                digest=digest*31+ok;
            }
        }
    }
    return digest;
}
static void bench(int kind,const char* name){
    using Clock=std::chrono::steady_clock;
    init(144,96,1,23);
    for(auto& p:tiles){
        p.city=false;p.zone=1;p.team=p.id%17?1:5;p.water=false;p.route=1;
        p.supply=false;p.carrier=(p.id%131)!=0;
    }
    if(kind==SmartPath::TradeGroup)for(auto& p:tiles)p.group=1;
    if(kind==SmartPath::Areas)for(auto& p:tiles)p.water=p.getY()<48;
    timeAStar=true;
    std::vector<double> ms[2];int count[2]={};
    for(int r=0;r<44;r++){
        unsigned ref=0;
        for(int order=0;order<2;order++){
            int on=(r+order)%2;
            for(auto& p:tiles){p.wet=true;if(kind==SmartPath::Areas)p.zone=0;}
            calls=0;
            auto start=Clock::now();
            unsigned code=sample(kind,on,r);
            double elapsed=std::chrono::duration<double,std::milli>(Clock::now()-start).count();
            if(order)assert(code==ref);else ref=code;
            if(r>=4){ms[on].push_back(elapsed);count[on]+=calls;}
        }
    }
    assert(count[0] && !count[1]);
    for(auto& v:ms)std::sort(v.begin(),v.end());
    std::printf("%s: simulated before %.3f ms, DLL %.3f ms, adapter calls %d -> %d (40 samples)\n",
        name,(ms[0][19]+ms[0][20])/2,(ms[1][19]+ms[1][20])/2,count[0],count[1]);
}
#include "steps.inc"
int main(){
    checkSteps();
    checkQueries();
    targeted();
    for(int wrap=0;wrap<4;wrap++)for(int seed=0;seed<10;seed++){
        auto expected=effects(false,wrap,seed);
        assert(expected==effects(true,wrap,seed));
    }
    puts("PASS 40 maps with matching area IDs, irrigation changes, trade group stamps and both hashes");
    if(std::getenv("C2C_FINDERS_SKIP_TIMING"))return 0;
    stepTiming();
    bench(SmartPath::Steps,"Step");
    bench(SmartPath::Region,"Region");
    bench(SmartPath::Areas,"Area");
    bench(SmartPath::TradeGroup,"PlotGroup");
    bench(SmartPath::TeamSteps,"Team");
    bench(SmartPath::Routes,"Routes");
    bench(SmartPath::Borders,"Borders");
    bench(SmartPath::Irrigation,"Irrigation");
}
