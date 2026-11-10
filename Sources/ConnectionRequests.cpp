#include "CvGameCoreDLL.h"
#include "ConnectionRequests.h"
#include "CvCityAI.h"
#include "CvPlotGroup.h"
#include "CvGameAI.h"
#include "CvGlobals.h"
#include "CvMap.h"
#include "CvPlot.h"
#include "CvPlayerAI.h"
#include "CvUnitAI.h"
#include "CvSelectionGroup.h"
#include "CvPathGenerator.h"
#include "CvGameCoreUtils.h"
#include "CvDLLFAStarIFaceBase.h"
#include "UnitTravelConnectivity.h"
#include "WorkerRouteQueryMemo.h"
#include "NativeRoutePolicy.h"
#include "ReadOnlyRouteConnectivity.h"
#include "RoadConnectivity.h"
#include "ContractTravel.h"
#include "CvWorkerService.h"
#include "TenderRoadGeometry.h"
#include "StagingPathSearch.h"
#include "AIPerf.h"
#include <map>
#include <set>
#include <algorithm>
#include <cstdlib>
#ifdef C2C_PERFORMANCE_PORT_TEST
#include "PerformancePortTest.h"
#include <float.h>
#include <cstdio>
#include <cstring>
#endif

namespace ConnectionRequests {
namespace {
typedef std::pair<int,int> PairKey;
PairKey pairKey(int a,int b){return PairKey(std::min(a,b),std::max(a,b));}
struct Producer {
    int identity,source,target,targetCity,lastEmptyTurn;
    unsigned __int64 emptyRevision;
    Producer():identity(-1),source(-1),target(-1),targetCity(-1),lastEmptyTurn(-1),emptyRevision(0){}
};
struct Pending {
    bool probe;
    int from,to,checkedTurn,checkingGroup,assignedGroup;
    unsigned __int64 checkedRevision;
    Pending():probe(false),from(-1),to(-1),checkedTurn(-1),checkingGroup(-1),assignedGroup(-1),checkedRevision(0){}
};
struct Claim {
    PairKey pair;int target,source;
    Claim():pair(-1,-1),target(-1),source(-1){}
    Claim(const PairKey& p,int t,int s):pair(p),target(t),source(s){}
};
struct WorkerProbeKey {
    int context[8];
    bool operator<(const WorkerProbeKey& other) const
    {
        return std::lexicographical_compare(context, context + 8, other.context, other.context + 8);
    }
};
struct Board {
    int probeTurn;
    unsigned __int64 probeRevision;
    std::set<WorkerProbeKey> failedWorkerProbes;
    int turn;unsigned __int64 revision;std::vector<Request> requests;
    std::map<int,Producer> producers;
    std::map<PairKey,Pending> pending;
    std::map<int,Claim> claims;
    Board():probeTurn(-1),probeRevision(0),turn(-1),revision(0){}
};
struct State {
    unsigned __int64 revision,emptyRevision;std::map<std::pair<int,int>,Board> boards;
    State():revision(1),emptyRevision(1){}
};
State& state(){static State s;return s;}
int index(const CvPlot* tile){return GC.getMap().plotNum(tile->getX(),tile->getY());}
const CvCity* parent(const CvPlot* site){return site->getWorkingCity();}
Board& board(int owner){return state().boards[std::make_pair((int)GC.getMap().getType(),owner)];}
bool landConnected(int owner,Board& b,const CvPlot* from,const CvPlot* to){
    const CvPlotGroup* group=from->getPlotGroup((PlayerTypes)owner);
    // Reuse the trade threshold component cache, land-only at its lowest
    // threshold. Do not build another city-specific connectivity graph.
    return group && group->hasLandConnectionAtTier(*from,*to,1);
}
bool roadComplete(int owner,const CvPlot* from,const CvPlot* to){
    return from->getPlotCity() && to->getPlotCity()
        ?landConnected(owner,board(owner),from,to):RoadConnectivity::connected(owner,from,to);
}
#ifdef C2C_PERFORMANCE_PORT_TEST
bool independentLandConnection(int owner,const CvPlot* from,const CvPlot* to){
    const CvPlotGroup* group=from->getPlotGroup((PlayerTypes)owner);
    if(!group || to->getPlotGroup((PlayerTypes)owner)!=group || from->isWater() || to->isWater())return false;
    std::set<const CvPlot*> seen;std::vector<const CvPlot*> queue(1,from);seen.insert(from);
    for(size_t i=0;i<queue.size();++i){
        if(queue[i]==to)return true;
        foreach_(const CvPlot* next,queue[i]->adjacent())
            if(!seen.count(next) && next->getPlotGroup((PlayerTypes)owner)==group
                && queue[i]->isTradeNetwork(GET_PLAYER((PlayerTypes)owner).getTeam()) && next->isTradeNetwork(GET_PLAYER((PlayerTypes)owner).getTeam())
                && queue[i]->isLandTradeNetworkConnected(next,GET_PLAYER((PlayerTypes)owner).getTeam())
                && next->isLandTradeNetworkConnected(queue[i],GET_PLAYER((PlayerTypes)owner).getTeam())){seen.insert(next);queue.push_back(next);}
    }
    return false;
}
void audit(const char* event,int owner,const Pending& p,bool verify=false,int worker=-1,int group=-1,int routeFrom=-1,int routeTo=-1){
    static const char* setting=std::getenv("C2C_ROAD_JOB_AUDIT");
    if(!PerformancePortTest::active() || !setting || (setting[0]!='1' && setting[0]!='2'))return;
    const bool light=setting[0]=='2';
    // Timing campaigns observe real jobs only, never rescan every already
    // attached city or invoke the preferred-route oracle for city requests.
    if(light && (std::strcmp(event,"CONNECTED_CITY")==0 || std::strcmp(event,"RETAIN")==0))return;
    const unsigned int control=_controlfp(0,0);
    const CvPlot* from=GC.getMap().plotByIndex(p.from);
    const CvPlot* to=GC.getMap().plotByIndex(p.to);
    int connected=-1,physical=-1,attachment=-1,attachedCity=-1;
    if(verify){
        physical=independentLandConnection(owner,from,to)?1:0;
        const CvPlotGroup* trade=from->getPlotGroup((PlayerTypes)owner);
        const CvPlot* attached=from->getPlotCity() && trade?trade->getLandConnectionCity(*from,1):NULL;
        if(attached){attachedCity=attached->getPlotCity()->getID();attachment=physical==1?1:(independentLandConnection(owner,from,attached)?1:0);}
        // Independent EXE route finder: deliberately bypass both connectivity
        // caches and the read-only planning graph for the game-test oracle.
        if(!light || !from->getPlotCity() || !to->getPlotCity()){
        WorkerRouteQueryMemo::Scope queries(owner,GC.getMap().getType(),GC.getMap().numPlots());
        gDLL->getFAStarIFace()->ForceReset(&GC.getRouteFinder());
        connected=gDLL->getFAStarIFace()->GeneratePath(&GC.getRouteFinder(),from->getX(),from->getY(),to->getX(),to->getY(),false,owner,true)?1:0;
        }
    }
    const CvString line=CvString::format(
        "ROAD_JOB turn=%d map=%d player=%d event=%s source=%d target=%d sourceX=%d sourceY=%d targetX=%d targetY=%d sourceCity=%d targetCity=%d nativeConnected=%d physicalConnected=%d worker=%d group=%d routeFrom=%d routeTo=%d physicalAttachment=%d attachedCity=%d",
        GC.getGame().getGameTurn(),GC.getMap().getType(),owner,event,p.from,p.to,
        from->getX(),from->getY(),to->getX(),to->getY(),
        from->getPlotCity()?from->getPlotCity()->getID():-1,to->getPlotCity()?to->getPlotCity()->getID():-1,
        connected,physical,worker,group,routeFrom,routeTo,attachment,attachedCity);
    const CvString path=CvString::format("%s/road-jobs.log",std::getenv("C2C_AI_BENCH_OUTPUT"));
    FILE* file=std::fopen(path.c_str(),"ab");
    if(file){std::fputs(line.c_str(),file);std::fputc('\n',file);std::fclose(file);}
    _controlfp(control,_MCW_PC|_MCW_RC|_MCW_EM|_MCW_IC);
}
#endif
void fulfilled(Board& b,const PairKey& key,int owner,bool completed=true){
    std::map<PairKey,Pending>::iterator p=b.pending.find(key);
    if(p==b.pending.end())return;
    const CvPlot* from=GC.getMap().plotByIndex(p->second.from);
    const CvPlot* to=GC.getMap().plotByIndex(p->second.to);
    if(completed && from->getPlotCity() && to->getPlotCity() && !landConnected(owner,b,from,to))completed=false;
#ifdef C2C_PERFORMANCE_PORT_TEST
    audit(completed?"COMPLETE":"INVALID",owner,p->second,completed);
#endif
    b.pending.erase(p);++state().revision;
}
struct Planning {
    int owner;bool available;ReadOnlyRouteConnectivity graph;
    explicit Planning(int player):owner(player),available(GET_PLAYER((PlayerTypes)player).getBestRoute(NULL)!=NO_ROUTE),graph(GC.getMap().numPlots()){}
    bool accepts(int node){return NativeRoutePolicy::accepts(GET_PLAYER((PlayerTypes)owner),GC.getMap().plotByIndex(node));}
    void adjacent(int node,std::vector<int>& result){
        foreach_(const CvPlot* next,GC.getMap().plotByIndex(node)->adjacent())result.push_back(index(next));
    }
    bool needsConnection(const CvPlot* from,const CvPlot* to){
        return available && from!=to && !roadComplete(owner,from,to)
            && ((from->getPlotCity() && to->getPlotCity()) || !graph.connected(*this,index(from),index(to)));
    }
};
void post(int owner,const CvPlot* from,const CvPlot* to,std::vector<Request>& requests,std::set<std::pair<int,int> >& known){
    if(!from||!to||from==to||from->getOwner()!=owner||to->getTeam()!=GET_PLAYER((PlayerTypes)owner).getTeam()
        ||!UnitTravelConnectivity::land(owner,from,to,true)||from->isWater()||to->isWater())return;
    const int a=index(from),b=index(to);
    const std::pair<int,int> key(std::min(a,b),std::max(a,b));
    if(known.count(key))return;
    known.insert(key);requests.push_back(Request(a,b));trace("POST",owner,-1,requests.back());
}
Producer& producer(int owner,Board& b,int key,int identity,int source){
    Producer& p=b.producers[key];
    if(p.identity!=identity || p.source!=source){
        if(p.target>=0)fulfilled(b,pairKey(p.source,p.target),owner,false);
        p=Producer();p.identity=identity;p.source=source;
    }
    return p;
}
bool cached(int owner,Board& b,Producer& p,bool cityTarget,Planning& plan){
    if(p.target<0)return false;
    CvPlot* from=GC.getMap().plotByIndex(p.source);
    CvPlot* to=GC.getMap().plotByIndex(p.target);
    const PairKey key=pairKey(p.source,p.target);
    std::map<PairKey,Pending>::iterator found=b.pending.find(key);
    if(!active(owner,from,to) || (cityTarget && (!to->getPlotCity() || to->getPlotCity()->getID()!=p.targetCity))){
        fulfilled(b,key,owner,false);p.target=-1;return false;
    }
    if(found==b.pending.end()){p.target=-1;return false;}
    if(!active(owner,GC.getMap().plotByIndex(found->second.from),GC.getMap().plotByIndex(found->second.to))){
        fulfilled(b,key,owner,false);p.target=-1;return false;
    }
    if(found->second.probe){
        if(!plan.needsConnection(GC.getMap().plotByIndex(found->second.from),GC.getMap().plotByIndex(found->second.to))){fulfilled(b,key,owner);p.target=-1;return false;}
#ifdef C2C_PERFORMANCE_PORT_TEST
        audit("RETAIN",owner,found->second,true);
#endif
        found->second.probe=false;found->second.checkedTurn=GC.getGame().getGameTurn();
        found->second.checkedRevision=state().revision;
    }
    return true;
}
bool alreadyEmpty(const Producer& p){return p.lastEmptyTurn==GC.getGame().getGameTurn() && p.emptyRevision==state().emptyRevision;}
void empty(Producer& p){p.lastEmptyTurn=GC.getGame().getGameTurn();p.emptyRevision=state().emptyRevision;}
void remember(int owner,Board& b,Producer& p,const CvPlot* target){
    p.target=index(target);p.targetCity=target->getPlotCity()?target->getPlotCity()->getID():-1;
    p.lastEmptyTurn=-1;
    Pending& pending=b.pending[pairKey(p.source,p.target)];
    if(pending.from<0){
        pending.from=p.source;pending.to=p.target;
#ifdef C2C_PERFORMANCE_PORT_TEST
        audit("CREATE",owner,pending,true);
#endif
    }
    pending.checkedTurn=GC.getGame().getGameTurn();pending.checkedRevision=state().revision;
}
bool pendingInDirection(const Board& b,int from,int to){
    std::map<PairKey,Pending>::const_iterator p=b.pending.find(pairKey(from,to));
    return p!=b.pending.end() && p->second.from==from && p->second.to==to;
}
void postCity(const CvCity* city,const std::vector<const CvCity*>& towns,Board& b,std::vector<Request>& requests,std::set<std::pair<int,int> >& known,Planning& plan){
    Producer& p=producer(city->getOwner(),b,index(city->plot()),city->getID(),index(city->plot()));
    const CvPlotGroup* trade=city->plot()->getPlotGroup(city->getOwner());
    const CvPlot* attached;
    {
        AI_PERF_SCOPE(ROAD_BOARD_CITY_ATTACHMENT);
        attached=trade?trade->getLandConnectionCity(*city->plot(),1):NULL;
    }
    if(attached){
        AI_PERF_COUNT(ROAD_BOARD_ATTACHED_CITIES, 1);
        // One working land attachment is sufficient, including for a city
        // already trading by sea. Do not request a mesh of extra city links.
        if(p.target>=0){
            if(landConnected(city->getOwner(),b,city->plot(),GC.getMap().plotByIndex(p.target)))fulfilled(b,pairKey(p.source,p.target),city->getOwner());
            p.target=-1;
        }
#ifdef C2C_PERFORMANCE_PORT_TEST
        if(p.lastEmptyTurn!=GC.getGame().getGameTurn()){
            Pending connection;connection.from=index(city->plot());connection.to=index(attached);
            audit("CONNECTED_CITY",city->getOwner(),connection,true);
        }
#endif
        empty(p);return;
    }
    if(cached(city->getOwner(),b,p,true,plan)){
        post(city->getOwner(),city->plot(),GC.getMap().plotByIndex(p.target),requests,known);return;
    }
    if(alreadyEmpty(p)){
        AI_PERF_COUNT(ROAD_BOARD_EMPTY_CITY_REUSED, 1);
        return;
    }
    AI_PERF_SCOPE(ROAD_BOARD_CITY_TARGETS);
    // The city chooses its nearest unmet same-landmass city connection.
    // Preserve native distance and iteration tie order; no worker pathfinding.
    std::vector<const CvCity*> cities;
    std::vector<std::pair<int,int> > order;
    for(size_t town=0;town<towns.size();++town){const CvCity* other=towns[town];
            if(other!=city&&UnitTravelConnectivity::land(city->getOwner(),city->plot(),other->plot(),true)){
                order.push_back(std::make_pair(plotDistance(city->getX(),city->getY(),other->getX(),other->getY()),(int)cities.size()));
                cities.push_back(other);
            }
    }
    std::partial_sort(order.begin(),order.begin()+std::min(order.size(),(size_t)3),order.end());
    // Expensive route planning is bounded to the three closest same-land
    // partners. Never search farther merely to manufacture another request.
    for(size_t i=0;i<std::min(order.size(),(size_t)3);++i){
        const CvCity* other=cities[order[i].second];
        if(!pendingInDirection(b,index(city->plot()),index(other->plot())) && !plan.needsConnection(city->plot(),other->plot()))continue;
        remember(city->getOwner(),b,p,other->plot());
        post(city->getOwner(),city->plot(),other->plot(),requests,known);return;
    }
    empty(p);
}
void postSite(int owner,const CvPlot* site,Board& b,std::vector<Request>& requests,std::set<std::pair<int,int> >& known,Planning& plan){
    if(!site||site->getOwner()!=owner||site->getPlotCity()||!site->isActsAsCity())return;
    // A cut road must not erase a fort's identity. Ask through the actual
    // parent, including dormant links; never attach it to a guessed city.
    const CvCity* city=parent(site);
    if(city&&city->getOwner()==owner&&city->plot()->getPlotCity()==city){
        Producer& p=producer(owner,b,-index(site)-1,city->getID(),index(city->plot()));
        if(cached(owner,b,p,false,plan)){post(owner,city->plot(),site,requests,known);return;}
        if(!alreadyEmpty(p) && (pendingInDirection(b,index(city->plot()),index(site)) || plan.needsConnection(city->plot(),site))){
            remember(owner,b,p,site);post(owner,city->plot(),site,requests,known);
        }else empty(p);
    }
}
const std::vector<Request>& prepare(int owner){
    State& s=state();Board& b=board(owner);
    const int turn=GC.getGame().getGameTurn();
    if(b.turn==turn&&b.revision==s.revision){
        AI_PERF_COUNT(ROAD_BOARD_HITS, 1);
        AI_PERF_COUNT(ROAD_BOARD_EMPTY_HITS, b.requests.empty());
        return b.requests;
    }
    AI_PERF_SCOPE(ROAD_BOARD_REBUILD);
    AI_PERF_COUNT(ROAD_BOARD_SAME_TURN_REBUILDS, b.turn==turn);
    std::vector<Request> requests;std::set<std::pair<int,int> > known;
    // No orders or world changes occur while publishing this board. Discard
    // the snapshot before returning to workers; needed() still uses the real
    // native finder when a worker validates a job against the current world.
    Planning plan(owner);
    std::vector<const CvCity*> towns;
    for(int playerIndex=0;playerIndex<MAX_PLAYERS;++playerIndex)if(GET_PLAYER((PlayerTypes)playerIndex).getTeam()==GET_PLAYER((PlayerTypes)owner).getTeam())
        foreach_(const CvCity* city,GET_PLAYER((PlayerTypes)playerIndex).cities())towns.push_back(city);
    std::set<int> live;
    {
        AI_PERF_SCOPE(ROAD_BOARD_CITIES);
        foreach_(const CvCity* city,GET_PLAYER((PlayerTypes)owner).cities()){
            live.insert(index(city->plot()));postCity(city,towns,b,requests,known,plan);
        }
    }
    {
        AI_PERF_SCOPE(ROAD_BOARD_SITES);
        const std::vector<int>& sites=GET_PLAYER((PlayerTypes)owner).getDefensivePostPlotIndices();
        for(size_t i=0;i<sites.size();++i){live.insert(-sites[i]-1);postSite(owner,GC.getMap().plotByIndex(sites[i]),b,requests,known,plan);}
    }
    for(std::map<int,Producer>::iterator p=b.producers.begin();p!=b.producers.end();){
        if(!live.count(p->first))b.producers.erase(p++);else ++p;
    }
    for(std::map<PairKey,Pending>::iterator p=b.pending.begin();p!=b.pending.end();){
        if(!known.count(p->first)){
#ifdef C2C_PERFORMANCE_PORT_TEST
            audit("INVALID",owner,p->second);
#endif
            b.pending.erase(p++);
        }else ++p;
    }
    for(std::map<int,Claim>::iterator c=b.claims.begin();c!=b.claims.end();){
        if(!GET_PLAYER((PlayerTypes)owner).getSelectionGroup(c->first))b.claims.erase(c++);else ++c;
    }
    AI_PERF_COUNT(ROAD_BOARD_PUBLISHED_REQUESTS, requests.size());
    b.turn=GC.getGame().getGameTurn();b.revision=s.revision;
    b.requests.swap(requests);trace("PLAN",owner,-1,Request(-1,(int)b.requests.size()));return b.requests;
}
struct Nearer {
    const CvUnitAI& worker;
    explicit Nearer(const CvUnitAI& unit):worker(unit){}
    int distance(const Request& r)const{
        const CvPlot* tile=GC.getMap().plotByIndex(r.source);
        return stepDistance(worker.getX(),worker.getY(),tile->getX(),tile->getY());
    }
    bool operator()(const Request& a,const Request& b)const{return distance(a)<distance(b);}
};

struct WorkerRoadRequest {
    Request request;
    int cost;
    WorkerRoadRequest(const Request& job, int travel) : request(job), cost(travel) {}
    bool operator<(const WorkerRoadRequest& other) const { return cost < other.cost; }
};

std::vector<Request> workerRoadRequests(const CvUnitAI& worker, const std::vector<Request>& requests)
{
    const CvPlayerAI& player = GET_PLAYER(worker.getOwner());
    const CvSelectionGroup* group = worker.getGroup();
    const TenderRoadGeometry geometry(worker.getTeam(), std::max(1, group->baseMoves()));
    const int origin = geometry.id(worker.plot());
    const TenderLandHops* hops = NULL;
    std::vector<WorkerRoadRequest> ranked;
    for (size_t i = 0; i < requests.size(); ++i)
    {
        Request job = requests[i];
        const CvPlot* a = GC.getMap().plotByIndex(job.source);
        const CvPlot* b = GC.getMap().plotByIndex(job.target);
        if (!active(worker.getOwner(), a, b)
            || !UnitTravelConnectivity::landUnitCanReach(&worker, a) || !UnitTravelConnectivity::landUnitCanReach(&worker, b)
            || a->isVisibleEnemyUnit(&worker) || b->isVisibleEnemyUnit(&worker)
            || player.AI_plotTargetMissionAIs(a, MISSIONAI_BUILD, group) != 0
            || player.AI_plotTargetMissionAIs(b, MISSIONAI_BUILD, group) != 0) continue;
        const bool approachA = ContractTravel::mayArrive(&worker, a, 6);
        const bool approachB = b->getOwner() == worker.getOwner() && ContractTravel::mayArrive(&worker, b, 6);
        if (!approachA && !approachB) continue;
        if (!hops)
        {
            AI_PERF_SCOPE(ROAD_WORKER_HOPS);
            hops = &geometry.workerHops(origin);
        }
        int anchor;
        const int costA = approachA ? geometry.estimate(a, origin, hops, MAX_INT, anchor) : MAX_INT;
        const int costB = approachB ? geometry.estimate(b, origin, hops, MAX_INT, anchor) : MAX_INT;
        if (costB < costA) std::swap(job.source, job.target);
        ranked.push_back(WorkerRoadRequest(job, std::min(costA, costB)));
    }
    std::stable_sort(ranked.begin(), ranked.end());
    std::vector<Request> result;
    for (size_t i = 0; i < ranked.size() && i < 4; ++i) result.push_back(ranked[i].request);
    return result;
}
}
void reset(){state().boards.clear();++state().revision;++state().emptyRevision;}
void invalidate()
{
#ifdef C2C_AI_PERF_ENABLE
    if (GC.getGamePointer()) { AI_PERF_COUNT(ROAD_BOARD_INVALIDATIONS, 1); }
#endif
    ++state().revision;
    ++state().emptyRevision;
}
void trace(const char* event,int owner,int unit,const Request& r){
#ifdef C2C_RECALCULATED_BENCHMARK
    static const char* flag=std::getenv("C2C_CIVILIAN_DECISION_TRACE");
    if(flag&&flag[0]=='1')gDLL->logMsg("CivilianDecision.log",CvString::format(
        "CONNECTION_REQUEST turn=%d map=%d player=%d unit=%d source=%d target=%d event=%s",
        GC.getGame().getGameTurn(),GC.getMap().getType(),owner,unit,r.source,r.target,event).c_str());
#endif
}
bool nativeNeeded(int owner,const CvPlot* source,const CvPlot* target){
    if(!source || !target || source==target || GET_PLAYER((PlayerTypes)owner).getBestRoute(NULL)==NO_ROUTE)return false;
    if(source->getPlotCity() && target->getPlotCity())return !landConnected(owner,board(owner),source,target);
    if(roadComplete(owner,source,target))return false;
    WorkerRouteQueryMemo::Scope queries(owner,GC.getMap().getType(),GC.getMap().numPlots());
    // Keep performance's routeValid predicate: no logistics tiers or free roads.
    gDLL->getFAStarIFace()->ForceReset(&GC.getRouteFinder());
    return !gDLL->getFAStarIFace()->GeneratePath(&GC.getRouteFinder(),source->getX(),source->getY(),
        target->getX(),target->getY(),false,owner,true);
}
bool confirmNeeded(int owner,const CvPlot* source,const CvPlot* target,bool force){
    Board& b=board(owner);const PairKey key=pairKey(index(source),index(target));
    std::map<PairKey,Pending>::iterator found=b.pending.find(key);
    const bool original=found==b.pending.end() || (found->second.from==index(source) && found->second.to==index(target));
    if(roadComplete(owner,source,target)){
        if(original || roadComplete(owner,GC.getMap().plotByIndex(found->second.from),GC.getMap().plotByIndex(found->second.to)))fulfilled(b,key,owner);
        return false;
    }
    if(source->getPlotCity() && target->getPlotCity()){
        if(found!=b.pending.end()){
            const CvPlot* producer=GC.getMap().plotByIndex(found->second.from);
            const CvPlotGroup* trade=producer->getPlotGroup((PlayerTypes)owner);
            if(trade && trade->getLandConnectionCity(*producer,1)){fulfilled(b,key,owner);return false;}
            found->second.probe=false;found->second.checkedTurn=GC.getGame().getGameTurn();
            found->second.checkedRevision=state().revision;
        }
        // City attachment is answered by the trade cache. Native construction
        // paths and builder permissions are checked separately in canWork.
        return true;
    }
    if(!force && !original)return true;
    if(!force && found!=b.pending.end() && !found->second.probe
        && found->second.checkedTurn==GC.getGame().getGameTurn() && found->second.checkedRevision==state().revision)return true;
    const bool result=nativeNeeded(owner,source,target);
    if(!result){if(original)fulfilled(b,key,owner);}
    else if(found!=b.pending.end() && original){
        found->second.probe=false;found->second.checkedTurn=GC.getGame().getGameTurn();
        found->second.checkedRevision=state().revision;
    }
    return result;
}
bool needed(int owner,const CvPlot* source,const CvPlot* target){
    if(!source || !target || source==target || GET_PLAYER((PlayerTypes)owner).getBestRoute(NULL)==NO_ROUTE)return false;
    Board& b=board(owner);const PairKey key=pairKey(index(source),index(target));
    std::map<PairKey,Pending>::iterator found=b.pending.find(key);
    if(roadComplete(owner,source,target)){
        if(found==b.pending.end() || (found->second.from==index(source) && found->second.to==index(target))
            || roadComplete(owner,GC.getMap().plotByIndex(found->second.from),GC.getMap().plotByIndex(found->second.to)))fulfilled(b,key,owner);
        return false;
    }
    // The producer already validated this request. Ordinary road construction
    // does not choose a different target or repeat the native finder here.
    if(found!=b.pending.end() && !found->second.probe
        && found->second.from==index(source) && found->second.to==index(target))return true;
    // Native roots are exempt from routeValid. Reversing an incomplete job
    // can therefore change its answer; retain that exact native decision.
    return confirmNeeded(owner,source,target,true);
}
bool active(int owner,const CvPlot* source,const CvPlot* target){
    if(!source||!target||source==target||source->getOwner()!=owner
        ||target->getTeam()!=GET_PLAYER((PlayerTypes)owner).getTeam()
        ||!UnitTravelConnectivity::land(owner,source,target,true)||source->isWater()||target->isWater())return false;
    if(source->getPlotCity()&&target->getPlotCity())return true;
    const CvPlot* site=source->getPlotCity()?target:source;
    const CvPlot* city=site==source?target:source;
    const CvCity* assigned=parent(site);
    return city->getPlotCity()&&site->getOwner()==owner&&site->isActsAsCity()&&assigned
        &&assigned->getOwner()==owner&&assigned->plot()->getPlotCity()==assigned&&assigned->plot()==city;
}
bool canWork(CvUnitAI& worker,const CvPlot* source,const CvPlot* target,int flags,PathWorkBudget* budget){
    CvSelectionGroup* group=worker.getGroup();
    if(!group->generatePath(source,target,flags,true,NULL,MAX_INT,-1,budget))return false;
    // A global available tier is not proof that this builder has its action,
    // resources or terrain permission. Accept only a concrete corridor on
    // which the group can actually build something. Another worker may still
    // take the same request; this negative never poisons the shared tier cache.
    const CvPath& path=group->getPath();
    for(CvPath::const_iterator i=path.begin();i!=path.end();++i)
        if(group->getBestBuildRoute(i.plot())!=NO_ROUTE)
            // Confirm once before publishing an actual order. Another job may
            // have completed this connection without using our tracked mission.
            return confirmNeeded(worker.getOwner(),source,target,true);
    confirmNeeded(worker.getOwner(),source,target,false);
    trace("NO_BUILD",worker.getOwner(),worker.getID(),Request(index(source),index(target)));
    return false;
}
bool probeWorker(CvUnitAI& worker, const CvPlot* source, const CvPlot* target, int flags, PathWorkBudget& budget)
{
    if (!budget.available()) return false;
    Board& b = board(worker.getOwner());
    const PairKey pair = pairKey(index(source), index(target));
    std::map<PairKey,Pending>::iterator pending = b.pending.find(pair);
    if (pending == b.pending.end() || pending->second.checkingGroup != -1) return false;

    const CvPlayerAI& player = GET_PLAYER(worker.getOwner());
    if (pending->second.assignedGroup != -1 && player.getSelectionGroup(pending->second.assignedGroup))
        return false;

    CvSelectionGroup* group = worker.getGroup();
    const int turn = GC.getGame().getGameTurn();
    if (b.probeTurn != turn || b.probeRevision != state().emptyRevision)
    {
        b.failedWorkerProbes.clear();
        b.probeTurn = turn;
        b.probeRevision = state().emptyRevision;
    }
    const WorkerProbeKey key = {{group->getID(), worker.getID(), index(worker.plot()), index(source),
        index(target), group->getNumUnits(), group->movesLeft(), group->baseMoves()}};
    if (b.failedWorkerProbes.count(key))
    {
        AI_PERF_COUNT(ROAD_JOB_PROBE_SKIPS, 1);
        return false;
    }

    // Reserve the pair in both directions while checking its two legs.
    // Confirming connectivity can remove a completed pending request.
    pending->second.checkingGroup = group->getID();
    AI_PERF_SCOPE(ROAD_JOB_PROBE);
    const bool reachable = needed(worker.getOwner(), source, target)
        && (worker.atPlot(source) || group->generatePath(worker.plot(), source, flags, true, NULL, 6, -1, &budget));
    const bool accepted = reachable && budget.available() && canWork(worker, source, target, flags, &budget);
    pending = b.pending.find(pair);
    if (pending != b.pending.end()) pending->second.checkingGroup = -1;
    if (!accepted) b.failedWorkerProbes.insert(key);
    return accepted;
}
void claim(CvUnitAI& worker,const CvPlot* source,const CvPlot* target){
    Board& b=board(worker.getOwner());const PairKey key=pairKey(index(source),index(target));
    std::map<PairKey,Pending>::iterator p=b.pending.find(key);
    if(p!=b.pending.end()){
        const int group = worker.getGroup()->getID();
        p->second.assignedGroup = group;
        b.claims[group]=Claim(key,index(target),p->second.from);
#ifdef C2C_PERFORMANCE_PORT_TEST
        audit("CLAIM",worker.getOwner(),p->second,false,worker.getID(),worker.getGroup()->getID(),index(source),index(target));
#endif
    }
}
bool cityJobFinished(int owner,int map,int group,int x,int y){
    std::map<std::pair<int,int>,Board>::iterator found=state().boards.find(std::make_pair(map,owner));
    if(found==state().boards.end() || (int)GC.getMap().getType()!=map)return false;
    Board& b=found->second;std::map<int,Claim>::iterator c=b.claims.find(group);
    if(c==b.claims.end())return false;
    const int endpoint=GC.getMap().plotNum(x,y);
    if(endpoint!=c->second.pair.first && endpoint!=c->second.pair.second)return false;
    const CvPlot* source=GC.getMap().plotByIndex(c->second.source);
    const CvPlot* a=GC.getMap().plotByIndex(c->second.pair.first);
    const CvPlot* z=GC.getMap().plotByIndex(c->second.pair.second);
    if(!a->getPlotCity() || !z->getPlotCity())return false;
    const CvPlotGroup* trade=source->getPlotGroup((PlayerTypes)owner);
    if(!trade || !trade->getLandConnectionCity(*source,1))return false;
    std::map<PairKey,Pending>::iterator p=b.pending.find(c->second.pair);
#ifdef C2C_PERFORMANCE_PORT_TEST
    if(p!=b.pending.end())audit("JOINED_NETWORK",owner,p->second,true,-1,group,-1,endpoint);
#endif
    // Keep the claim through both native route legs. Each ends normally, so
    // future manually appended orders are preserved and no failure is reported.
    fulfilled(b,c->second.pair,owner);return true;
}
void routeMissionEnded(int owner,int map,int group,int x,int y){
    State& s=state();std::map<std::pair<int,int>,Board>::iterator found=s.boards.find(std::make_pair(map,owner));
    if(found==s.boards.end() || (int)GC.getMap().getType()!=map)return;
    Board& b=found->second;const int endpoint=GC.getMap().plotNum(x,y);
    std::map<int,Claim>::iterator c=b.claims.find(group);
    if(c!=b.claims.end()){
        // Ignore the approach leg. Removal/cancellation of the final leg only
        // requests validation; it is never evidence of global impossibility.
        if(c->second.target!=endpoint)return;
        std::map<PairKey,Pending>::iterator p=b.pending.find(c->second.pair);
        if(p!=b.pending.end()){
            p->second.probe=true;
            if (p->second.assignedGroup == group) p->second.assignedGroup = -1;
#ifdef C2C_PERFORMANCE_PORT_TEST
            audit("END",owner,p->second,false,-1,group,-1,endpoint);
#endif
        }
        b.claims.erase(c);++s.revision;
    }else{
        // Existing save orders have no runtime claim record. Only jobs touching
        // their endpoint are checked, rather than rebuilding every producer.
        bool changed=false;
        for(std::map<PairKey,Pending>::iterator p=b.pending.begin();p!=b.pending.end();++p)
            if(p->first.first==endpoint || p->first.second==endpoint){
                p->second.probe=true;changed=true;
#ifdef C2C_PERFORMANCE_PORT_TEST
                audit("END_UNTRACKED",owner,p->second,false,-1,group,-1,endpoint);
#endif
            }
        if(changed)++s.revision;
    }
}
#ifdef C2C_PERFORMANCE_PORT_TEST
bool exerciseForBenchmark(){
    if(!PerformancePortTest::active())return false;
    static std::map<int,int> attempted;
    const int turn=GC.getGame().getGameTurn();
    const int flags=MOVE_SAFE_TERRITORY|MOVE_AVOID_ENEMY_UNITS|MOVE_OUR_TERRITORY|MOVE_RECONSIDER_ON_LEAVING_OWNED|MOVE_NO_ENEMY_TERRITORY;
    for(int owner=0;owner<MAX_PLAYERS;++owner){
        CvPlayerAI& player=GET_PLAYER((PlayerTypes)owner);
        if(!player.isAlive() || !player.isTurnActive() || (attempted.count(owner)&&attempted[owner]==turn))continue;
        prepare(owner);Board& b=board(owner);std::vector<Request> jobs;
        for(std::map<PairKey,Pending>::const_iterator p=b.pending.begin();p!=b.pending.end();++p)
            if(GC.getMap().plotByIndex(p->second.from)->getPlotCity() && GC.getMap().plotByIndex(p->second.to)->getPlotCity())
                jobs.push_back(Request(p->second.from,p->second.to));
        bool tried=false;
        foreach_(CvUnit* unit,player.units()){
            if(unit->AI_getUnitAIType()!=UNITAI_WORKER || unit->isCargo() || !unit->canMove() || !unit->canBuildRoute()
                || unit->getGroup()->getNumUnits()!=1 || unit->getGroup()->getLengthMissionQueue()!=0)continue;
            CvUnitAI& worker=*static_cast<CvUnitAI*>(unit);
            for(size_t i=0;i<jobs.size();++i){
                const CvPlot* from=GC.getMap().plotByIndex(jobs[i].source);
                const CvPlot* to=GC.getMap().plotByIndex(jobs[i].target);
                if(!active(owner,from,to) || !UnitTravelConnectivity::landUnitCanReach(unit,from)
                    || from->isVisibleEnemyUnit(unit) || to->isVisibleEnemyUnit(unit)
                    || player.AI_plotTargetMissionAIs(from,MISSIONAI_BUILD,unit->getGroup())
                    || player.AI_plotTargetMissionAIs(to,MISSIONAI_BUILD,unit->getGroup()))continue;
                tried=true;
                if(!canWork(worker,from,to,flags))continue;
                const int oldX=unit->getX(),oldY=unit->getY(),unitID=unit->getID();
                std::map<PairKey,Pending>::iterator pending=b.pending.find(pairKey(jobs[i].source,jobs[i].target));
                if(pending==b.pending.end())continue;
                // Controlled game-test setup only: use a real idle, capable
                // worker at the request's start. Road construction and every
                // subsequent step use the unmodified AI/mission procedures.
                audit("EXERCISE",owner,pending->second,false,unit->getID(),unit->getGroupID(),GC.getMap().plotNum(oldX,oldY),jobs[i].source);
                unit->setXY(from->getX(),from->getY(),false,true,false);
                const bool started=worker.AI_routeCityForBenchmark();
                if(started)return true;
                CvUnit* remaining=player.getUnit(unitID);
                if(!remaining || remaining->getGroup()->getLengthMissionQueue()>0)return true;
                remaining->setXY(oldX,oldY,false,true,false);
            }
        }
        if(tried || jobs.empty())attempted[owner]=turn;
    }
    return false;
}
#endif
std::vector<Request> candidates(const CvUnitAI& worker){
    std::vector<Request> result=prepare(worker.getOwner());
    AI_PERF_SCOPE(ROAD_WORKER_RANK);
    AI_PERF_COUNT(ROAD_WORKER_RANK_INPUT, result.size());
    if (CvWorkerService::UsesCityJobs(worker)) return workerRoadRequests(worker, result);
    // A worker approaches the nearer endpoint geographically. The native
    // pathfinder validates just the shortlisted job before issuing orders.
    for(size_t i=0;i<result.size();++i){
        const CvPlot* a=GC.getMap().plotByIndex(result[i].source);
        const CvPlot* b=GC.getMap().plotByIndex(result[i].target);
        if(b->getOwner()==worker.getOwner()&&stepDistance(worker.getX(),worker.getY(),b->getX(),b->getY())
            <stepDistance(worker.getX(),worker.getY(),a->getX(),a->getY()))std::swap(result[i].source,result[i].target);
    }
    std::stable_sort(result.begin(),result.end(),Nearer(worker));return result;
}
}
