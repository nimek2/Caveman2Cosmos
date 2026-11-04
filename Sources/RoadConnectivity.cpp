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
        ReadOnlyRouteConnectivity graph;
        Entry():route(-1),size(0),revolution(false),graph(0){}
    };
    typedef std::map<std::pair<int,int>,Entry> Entries;
    Entries& entries(){static Entries value;return value;}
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
void invalidate(){entries().clear();}
void reset(){invalidate();}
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
    if(entry.route!=route || entry.size!=map.numPlots() || entry.revolution!=revolution) {
        entry.graph.reset(map.numPlots());entry.route=route;entry.size=map.numPlots();
        entry.revolution=revolution;
    }
    World world(map,owner,route);
    return entry.graph.connected(world,a,b);
}
}
