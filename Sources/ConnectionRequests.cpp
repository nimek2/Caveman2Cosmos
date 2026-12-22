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
#include "CvInfos.h"
#include "CvSelectionGroup.h"
#include "CvPathGenerator.h"
#include "CvGameCoreUtils.h"
#include "CvDLLFAStarIFaceBase.h"
#include "UnitTravelConnectivity.h"
#include "WorkerRouteQueryMemo.h"
#include "TradeNetworkViews.h"
#include "RoadConnectivity.h"
#include "ContractTravel.h"
#include "CvWorkerService.h"
#include "TenderRoadGeometry.h"
#include "StagingPathSearch.h"
#include "AIPerf.h"
#include <map>
#include <set>
#include <algorithm>
#include <queue>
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
    bool probe,fort;
    int from,to,checkedTurn,checkingGroup,assignedGroup;
    int gap, gapTurn;
    unsigned __int64 gapRevision, gapRoads, checkedRevision;
    Pending():probe(false),fort(false),from(-1),to(-1),checkedTurn(-1),checkingGroup(-1),assignedGroup(-1),
        gap(-1),gapTurn(-1),gapRevision(0),gapRoads(0),checkedRevision(0){}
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
    int resourceTurn, capital;
    unsigned __int64 resourceRevision, resourceRoads, resourceBonuses, resourceAccess;
    std::vector<ResourceJob> resources;
    std::map<int, std::pair<int,int> > resourceClaims;
    int probeTurn;
    unsigned __int64 probeRevision;
    std::set<WorkerProbeKey> failedWorkerProbes;
    int turn;unsigned __int64 revision;std::vector<Request> requests;
    std::map<int,Producer> producers;
    // Fort producers and their published orders are updated before unit AI.
    // Ordinary road mutations never make workers rebuild this list.
    bool fortsSeeded;
    unsigned __int64 fortTierRevision;
    std::set<int> fortSites, dirtyForts;
    std::map<int,Producer> fortProducers;
    std::map<int,Request> fortRequests;
    std::map<PairKey,Pending> pending;
    std::map<int,Claim> claims;
    Board():resourceTurn(-1),capital(-1),resourceRevision(0),resourceRoads(0),
        resourceBonuses(0),resourceAccess(0),probeTurn(-1),probeRevision(0),turn(-1),revision(0),
        fortsSeeded(false),fortTierRevision(0){}
};
struct State {
    unsigned __int64 revision,emptyRevision;std::map<std::pair<int,int>,Board> boards;
    State():revision(1),emptyRevision(1){}
};
State& state(){static State s;return s;}
int index(const CvPlot* tile){return GC.getMap().plotNum(tile->getX(),tile->getY());}
const CvCity* parent(const CvPlot* site){return site->getWorkingCity();}
Board& board(int owner){return state().boards[std::make_pair((int)GC.getMap().getType(),owner)];}
bool landConnected(int owner,Board&,const CvPlot* from,const CvPlot* to){
    // This board requests missing basic connections, for cities and forts
    // alike. Route upgrades and legal construction paths are separate jobs.
    return from && to && TradeNetworkViews::landConnectionAtTier((PlayerTypes)owner,*from,*to,1);
}
bool roadComplete(int owner,const CvPlot* from,const CvPlot* to){
    return landConnected(owner,board(owner),from,to);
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
    const std::map<int,Request>::iterator fort=b.fortRequests.find(p->second.to);
    if(fort!=b.fortRequests.end() && fort->second.source==p->second.from) b.fortRequests.erase(fort);
    if(!p->second.fort) ++state().revision;
    b.pending.erase(p);
}
struct Planning {
    int owner;bool available;
    explicit Planning(int player):owner(player),available(GET_PLAYER((PlayerTypes)player).getBestRoute(NULL)!=NO_ROUTE){}
    bool needsConnection(const CvPlot* from,const CvPlot* to){
        return available && from!=to && !roadComplete(owner,from,to);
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
Producer& producer(int owner,Board& b,std::map<int,Producer>& producers,int key,int identity,int source){
    Producer& p=producers[key];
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
void remember(int owner,Board& b,Producer& p,const CvPlot* target,bool fort=false){
    p.target=index(target);p.targetCity=target->getPlotCity()?target->getPlotCity()->getID():-1;
    p.lastEmptyTurn=-1;
    Pending& pending=b.pending[pairKey(p.source,p.target)];
    if(pending.from<0){
        pending.from=p.source;pending.to=p.target;
        pending.fort=fort;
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
    Producer& p=producer(city->getOwner(),b,b.producers,index(city->plot()),city->getID(),index(city->plot()));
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
bool isFortSite(const CvPlot* site){
    return site && site->getOwner()!=NO_PLAYER && !site->getPlotCity() && site->isActsAsCity();
}
bool fortParentInRange(const CvPlot* site,const CvCity* city){
    return city && stepDistance(site->getX(),site->getY(),city->getX(),city->getY())<=CITY_PLOTS_RADIUS;
}
void updateFort(int owner,int id,Board& b,Planning& plan){
    AI_PERF_COUNT(ROAD_FORT_PRODUCERS_CHECKED, 1);
    b.fortRequests.erase(id);
    const CvPlot* site=GC.getMap().plotByIndex(id);
    const CvCity* city=parent(site);
    if(!isFortSite(site) || site->getOwner()!=owner || !fortParentInRange(site,city)
        || city->getOwner()!=owner || city->plot()->getPlotCity()!=city
        || site->isWater() || city->plot()->isWater()){
        std::map<int,Producer>::iterator prev=b.fortProducers.find(id);
        if(prev!=b.fortProducers.end()){
            if(prev->second.target>=0)fulfilled(b,pairKey(prev->second.source,id),owner,false);
            b.fortProducers.erase(prev);
        }
        return;
    }
    // Never choose a different city. Connectivity changes can close or
    // reopen the same request, independently of workers asking for a job.
    const int source=index(city->plot());
    Producer& p=producer(owner,b,b.fortProducers,id,city->getID(),source);
    std::map<PairKey,Pending>::iterator pending=b.pending.find(pairKey(source,id));
    // A live tier proof already establishes an eligible land connection.
    // Ask it before building any separate physical travel connector graph.
    if(roadComplete(owner,city->plot(),site)){
        if(pending!=b.pending.end())fulfilled(b,pairKey(source,id),owner);
        p.target=-1;
        return;
    }
    // For a missing connection retain the original feasibility guard; a
    // detached island must not become an impossible road assignment.
    if(!UnitTravelConnectivity::land(owner,city->plot(),site,true)){
        if(pending!=b.pending.end())fulfilled(b,pairKey(source,id),owner,false);
        b.fortProducers.erase(id);
        return;
    }
    if(pending!=b.pending.end()){
        const bool needed=pending->second.probe ? plan.needsConnection(city->plot(),site)
            : !roadComplete(owner,city->plot(),site);
        if(!needed)fulfilled(b,pairKey(source,id),owner);
        else {
            pending->second.probe=false;
            b.fortRequests.insert(std::make_pair(id,Request(source,id)));
            return;
        }
        p.target=-1;
        return;
    }
    if(plan.needsConnection(city->plot(),site)){
        remember(owner,b,p,site,true);
        b.fortRequests.insert(std::make_pair(id,Request(source,id)));
        AI_PERF_COUNT(ROAD_FORT_ORDERS_PUBLISHED, 1);
        trace("POST",owner,-1,Request(source,id));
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
    for(std::map<int,Producer>::iterator p=b.producers.begin();p!=b.producers.end();){
        if(!live.count(p->first))b.producers.erase(p++);else ++p;
    }
    for(std::map<PairKey,Pending>::iterator p=b.pending.begin();p!=b.pending.end();){
        if(!p->second.fort && !known.count(p->first)){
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
#include "ResourceConnections.inl"
#include "CityRoadGaps.inl"

void reset(){state().boards.clear();++state().revision;++state().emptyRevision;}
void publishForts(int owner){
    Board& b=board(owner);
    if(!b.fortsSeeded){
        AI_PERF_SCOPE(ROAD_FORT_SEED);
        const std::vector<int>& sites=GET_PLAYER((PlayerTypes)owner).getDefensivePostPlotIndices();
        for(size_t i=0;i<sites.size();++i){
            const CvPlot* plot=GC.getMap().plotByIndex(sites[i]);
            if(isFortSite(plot) && plot->getOwner()==owner) b.fortSites.insert(sites[i]);
        }
        b.fortsSeeded=true;
        b.dirtyForts.insert(b.fortSites.begin(),b.fortSites.end());
    }
    if(b.fortSites.empty() && b.dirtyForts.empty())return;
    // Requests persist until the tier topology itself changes. New turns,
    // resource publication and unrelated physical-road generations do not
    // make a fort repeat its connectivity/feasibility assessment.
    const unsigned __int64 revision=TradeNetworkViews::landConnectionRevision((PlayerTypes)owner,1);
    if(b.fortTierRevision!=revision) b.dirtyForts.insert(b.fortSites.begin(),b.fortSites.end());
    b.fortTierRevision=revision;
    if(b.dirtyForts.empty())return;
    AI_PERF_SCOPE(ROAD_BOARD_SITES);
    Planning plan(owner);
    std::set<int> dirty;
    dirty.swap(b.dirtyForts);
    for(std::set<int>::const_iterator i=dirty.begin();i!=dirty.end();++i) updateFort(owner,*i,b,plan);
}
namespace {
void dirtyFort(int owner,const CvPlot* site,bool exists,bool recheck){
    if(owner==NO_PLAYER)return;
    State& s=state();
    std::map<std::pair<int,int>,Board>::iterator found=s.boards.find(std::make_pair((int)GC.getMap().getType(),owner));
    if(found==s.boards.end() || !found->second.fortsSeeded)return;
    Board& b=found->second;
    const int id=index(site);
    if(exists)b.fortSites.insert(id);
    else {
        b.fortSites.erase(id);
        b.fortRequests.erase(id);
    }
    if(recheck){
        const std::map<int,Producer>::const_iterator previous=b.fortProducers.find(id);
        if(previous!=b.fortProducers.end()){
            std::map<PairKey,Pending>::iterator order=b.pending.find(pairKey(previous->second.source,id));
            if(order!=b.pending.end())order->second.probe=true;
        }
    }
    b.dirtyForts.insert(id);
}
}
void fortSiteChanged(int oldOwner,const CvPlot* site){
    if(oldOwner!=NO_PLAYER) dirtyFort(oldOwner,site,false,false);
    if(isFortSite(site)) dirtyFort(site->getOwner(),site,true,false);
}
FortSiteChange::FortSiteChange(const CvPlot* site)
    :plot(site),owner(site->getOwner()),wasSite(isFortSite(site)){}
FortSiteChange::~FortSiteChange(){
    const bool isSite=isFortSite(plot);
    if(wasSite!=isSite || (isSite && owner!=plot->getOwner()))
        fortSiteChanged(wasSite ? owner : NO_PLAYER,plot);
}
void fortRoadChanged(const CvPlot*){
    // The route setter invalidates the existing tier cache. publishForts
    // observes its revision; do not also dirty nearby producers independently.
}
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
    if(found!=b.pending.end() && original){
        found->second.probe=false;found->second.checkedTurn=GC.getGame().getGameTurn();
        found->second.checkedRevision=state().revision;
    }
    // The tier cache above answers demand. canWork separately checks the
    // builder, reservations, native movement path and actual route actions.
    return true;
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
    // Refresh the original producer when a worker approached the other end.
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
    return city->getPlotCity()&&site->getOwner()==owner&&site->isActsAsCity()&&fortParentInRange(site,assigned)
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
bool probeWorker(CvUnitAI& worker, const CvPlot* source, const CvPlot* target, int flags, PathWorkBudget& budget, int* gap)
{
    if (gap) *gap = -1;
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
    bool accepted = false;
    if (needed(worker.getOwner(), source, target))
    {
        pending = b.pending.find(pair);
        if (gap && source->getPlotCity() && target->getPlotCity() && pending != b.pending.end()
            && !pending->second.fort && target->getOwner() == worker.getOwner())
        {
            *gap = cityGapForWorker(worker, pending->second, flags);
            accepted = *gap >= 0;
        }
        // Still release checkingGroup and record the worker probe below.
        if (!accepted && (!gap || *gap != CITY_GAP_DISCONNECTED))
        {
            const bool reachable = worker.atPlot(source)
                || group->generatePath(worker.plot(), source, flags, true, NULL, 6, -1, &budget);
            accepted = reachable && budget.available() && canWork(worker, source, target, flags, &budget);
        }
    }
    pending = b.pending.find(pair);
    if (pending != b.pending.end()) pending->second.checkingGroup = -1;
    if (!accepted) b.failedWorkerProbes.insert(key);
    return accepted;
}
void claim(CvUnitAI& worker,const CvPlot* source,const CvPlot* target, int gap){
    Board& b=board(worker.getOwner());const PairKey key=pairKey(index(source),index(target));
    std::map<PairKey,Pending>::iterator p=b.pending.find(key);
    if(p!=b.pending.end()){
        const int group = worker.getGroup()->getID();
        p->second.assignedGroup = group;
        b.claims[group]=Claim(key,gap >= 0 ? gap : index(target),p->second.from);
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
    if(endpoint!=c->second.target && endpoint!=c->second.pair.first && endpoint!=c->second.pair.second)return false;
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
            if(p->second.fort)b.dirtyForts.insert(p->second.to);
            if (p->second.assignedGroup == group) p->second.assignedGroup = -1;
#ifdef C2C_PERFORMANCE_PORT_TEST
            audit("END",owner,p->second,false,-1,group,-1,endpoint);
#endif
        }
        if(p==b.pending.end() || !p->second.fort)++s.revision;
        b.claims.erase(c);
    }else{
        // Existing save orders have no runtime claim record. Only jobs touching
        // their endpoint are checked, rather than rebuilding every producer.
        bool changed=false;
        for(std::map<PairKey,Pending>::iterator p=b.pending.begin();p!=b.pending.end();++p)
            if(p->first.first==endpoint || p->first.second==endpoint){
                p->second.probe=true;
                if(p->second.fort)b.dirtyForts.insert(p->second.to);
                else changed=true;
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
    const std::map<int,Request>& forts=board(worker.getOwner()).fortRequests;
    for(std::map<int,Request>::const_iterator i=forts.begin();i!=forts.end();++i)result.push_back(i->second);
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
