#include "CvGameCoreDLL.h"
#include "RoadConnectivity.h"
#include "ReadOnlyRouteConnectivity.h"
#include "RailRoadRevolution.h"
#include "CvGlobals.h"
#include "CvMap.h"
#include "CvPlot.h"
#include "CvPlayerAI.h"
#include "CvInfos.h"
#include "CvCity.h"

namespace RoadConnectivity {
namespace {
    struct Entry {
        int route,size;bool revolution;
        unsigned __int64 revision;
        struct Proof {
            int from,to;bool value;
            Proof():from(-1),to(-1),value(false){}
        };
        enum { PROOF_SLOTS=16 };
        Proof proofs[PROOF_SLOTS];
        ReadOnlyRouteConnectivity graph;
        Entry():route(-1),size(0),revolution(false),revision(0),graph(0){}
    };
    typedef std::map<std::pair<int,int>,Entry> Entries;
    Entries& entries(){static Entries value;return value;}
    unsigned __int64& revision(){static unsigned __int64 value=1;return value;}
    unsigned __int64& landRevision(){static unsigned __int64 value=1;return value;}
    struct World {
        CvMap& map;int owner;RouteTypes route;
        World(CvMap& m,int p,RouteTypes r):map(m),owner(p),route(r){}
        bool accepts(int node) {
            const CvPlot* plot=map.plotByIndex(node);
            // This exact global-best route takes getBestRoute's existing-route
            // fast path. routeValid's getBestRoute(plot) uses bConnect=true,
            // so even rails need no corridor-planner snapshot. No yields,
            // finance, canBuild or Python inputs enter this proof.
            // Equal-tier replacements are NOT interchangeable.
            return (!plot->isOwned() || plot->getTeam()==GET_PLAYER((PlayerTypes)owner).getTeam())
                && plot->getRouteTypeForBuild(route)==route;
        }
        void adjacent(int node,std::vector<int>& result) {
            foreach_(const CvPlot* next,map.plotByIndex(node)->adjacent())
                result.push_back(map.plotNum(next->getX(),next->getY()));
        }
    };
}
// C2C: expire every proof at the same existing mutation barriers, but retain
// page allocations for the next cold search. Load/reset still releases all data.
void invalidate(bool landChanged){
    if(++revision()==0){entries().clear();revision()=1;}
    if(landChanged && ++landRevision()==0)landRevision()=1;
}
void reset(){entries().clear();++routeTypesGeneration();if(++revision()==0)revision()=1;if(++landRevision()==0)landRevision()=1;}
unsigned __int64 generation(){return revision();}
unsigned __int64 landGeneration(){return landRevision();}
void rebuild() {
    reset();
    // Recalculation warms existing road components near settlements for every
    // alive player. Other components stay lazy. No native planner is primed.
    for(int p=0;p<MAX_PLAYERS;++p)if(GET_PLAYER((PlayerTypes)p).isAlive())
        foreach_(const CvCity* city,GET_PLAYER((PlayerTypes)p).cities())
            foreach_(const CvPlot* next,city->plot()->adjacent())connected(p,city->plot(),next);
}
bool connected(int owner,const CvPlot* from,const CvPlot* to) {
    if(!from || !to || owner<0 || owner>=MAX_PLAYERS)return false;
    CvMap& map=GC.getMap();
    const int a=map.plotNum(from->getX(),from->getY()),b=map.plotNum(to->getX(),to->getY());
    if(a<0 || b<0 || a>=map.numPlots() || b>=map.numPlots()
        || map.plotByIndex(a)!=from || map.plotByIndex(b)!=to)return false;
    if(from==to)return true;
    const RouteTypes route=GET_PLAYER((PlayerTypes)owner).getRouteConnectivityPreference();
    if(route==NO_ROUTE)return false;
    const bool revolution=RailRoadRevolution::enabled();
    Entry& entry=entries()[std::make_pair(owner,(int)map.getType())];
    if(entry.revision!=revision() || entry.route!=route || entry.size!=map.numPlots() || entry.revolution!=revolution) {
        entry.graph.reset(map.numPlots());entry.route=route;entry.size=map.numPlots();
        entry.revolution=revolution;entry.revision=revision();
        for(int i=0;i<Entry::PROOF_SLOTS;++i)entry.proofs[i].from=-1;
    }
    // C2C: workers often validate the same road job consecutively. Reuse only
    // bounded physical proofs (including an inconclusive false), never the native
    // fallback's answer. All existing route/access/reset barriers expire it.
    // Full directed keys make slot collisions misses, preserving root exemption.
    const unsigned int key=(unsigned int)a^((unsigned int)a>>4)^((unsigned int)b*37u)^((unsigned int)b>>4);
    Entry::Proof& memo=entry.proofs[key&(Entry::PROOF_SLOTS-1)];
    if(memo.from==a && memo.to==b)return memo.value;
    World world(map,owner,route);
    const bool proof=entry.graph.connected(world,a,b);
    memo.from=a;memo.to=b;memo.value=proof;
    return proof;
}
}
