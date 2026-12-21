#include "CvGameCoreDLL.h"
#include "UnitTravelConnectivity.h"
#include "TransportRequests.h"
#include "ConnectionRequests.h"
#include "RoadConnectivity.h"
#include "WorkerRoadHopCache.h"
#include "TravelComponentGraph.h"
#include "CvGameAI.h"
#include "CvGlobals.h"
#include "CvInfos.h"
#include "CvMap.h"
#include "CvPlot.h"
#include "CvPlayerAI.h"
#include "CvTeamAI.h"
#include "CvImprovementInfo.h"
#include "CvUnit.h"
#include "CvSelectionGroup.h"
#include "CvWorkerService.h"
#include <set>

namespace UnitTravelConnectivity {
namespace {
    struct Layer {unsigned __int64 revision;bool dirty,potential;std::set<int> dependencies;TravelComponentGraph graph;Layer():revision(0),dirty(true),potential(false){}};
    struct Entry {Layer layers[4];};
    typedef std::map<std::pair<int,int>,std::set<Layer*> > Watchers;
    struct State {
        unsigned __int64 revision;std::map<std::pair<int,int>,Entry> players;Watchers watching;
        std::map<std::vector<bool>,int> policies;int policyOwners[MAX_TEAMS];
        void clearPolicies(){policies.clear();for(int t=0;t<MAX_TEAMS;++t)policyOwners[t]=-1;}
        State():revision(1){clearPolicies();}
    };
    State& state(){static State s;return s;}
    void removeDependencies(Watchers& watching, Layer& layer, int mapId)
    {
        for (std::set<int>::const_iterator i = layer.dependencies.begin(); i != layer.dependencies.end(); ++i)
        {
            const Watchers::iterator watched = watching.find(std::make_pair(mapId, *i));
            if (watched == watching.end()) continue;
            watched->second.erase(&layer);
            if (watched->second.empty()) watching.erase(watched);
        }
        layer.dependencies.clear();
    }
    struct Geography {
        CvMap& map;TeamTypes team;
        Geography(CvMap&m,int owner):map(m),team(GET_PLAYER((PlayerTypes)owner).getTeam()){}
        int size()const{return map.numPlots();}
        int area(int i)const{return map.plotByIndex(i)->getArea();}
        bool base(int i,int domain)const{return map.plotByIndex(i)->isWater()==(domain==1);}
        bool access(const CvPlot* p,bool enemy)const{
            const TeamTypes other=p->getTeam();
            return other==NO_TEAM || other==team || GET_TEAM(team).isOpenBorders(other)
                || GET_TEAM(other).isVassal(team) || (enemy && GET_TEAM(team).isAtWar(other));
        }
        bool connector(int i,int domain,bool potential)const{
            const CvPlot* p=map.plotByIndex(i);
            if(domain==0)return p->isWater() && p->isSeaTunnel() && (potential || access(p,false));
            if(p->isWater())return false;
            // Explicit sea passages also work inland. Ordinary friendly city
            // gates retain the native coastal restriction.
            if(p->isCanMoveSeaUnits())return potential || access(p,true);
            return p->isCity(true) && p->isCoastalLand() && (potential || access(p,false));
        }
        bool possibleConnector(int i,int domain)const{return connector(i,domain,true);}
        int neighbor(int i,int d)const{
            const CvPlot* p=map.plotByIndex(i);
            const CvPlot* n=plotDirection(p->getX(),p->getY(),(DirectionTypes)d);
            return n?map.plotNum(n->getX(),n->getY()):-1;
        }
    };
    enum Destination { DIRECT, ADJACENT, LAND_UNIT_DESTINATION };
    int policyOwner(int player)
    {
        const TeamTypes team=GET_PLAYER((PlayerTypes)player).getTeam();
        if(team<0 || team>=MAX_TEAMS)return player;
        State& s=state();int& owner=s.policyOwners[team];
        if(owner>=0)return owner;
        // Geography reads only these two access predicates. Equal political
        // permissions therefore share the existing real land/sea layers too,
        // across players and teams; no army, visibility or economy is cached.
        std::vector<bool> access;
        access.reserve(2*MAX_TEAMS);
        for(int t=0;t<MAX_TEAMS;++t)
        {
            const TeamTypes other=(TeamTypes)t;
            const bool friendly=other==team || GET_TEAM(team).isOpenBorders(other) || GET_TEAM(other).isVassal(team);
            access.push_back(friendly);
            access.push_back(friendly || GET_TEAM(team).isAtWar(other));
        }
        std::map<std::vector<bool>,int>::iterator found=s.policies.find(access);
        if(found==s.policies.end())
            found=s.policies.insert(std::make_pair(access,MAX_PLAYERS+(int)s.policies.size())).first;
        return owner=found->second;
    }
    bool query(int player,const CvPlot* from,const CvPlot* to,int domain,bool potential,Destination destination){
        const bool validSource=from && player>=0 && player<MAX_PLAYERS;
        if(!to || (!validSource && destination!=LAND_UNIT_DESTINATION))return true;
        CvMap& map=GC.getMap();
        const int b=map.plotIndexIfOwned(to);
        // Native adjacency and city lookups use the active map. A foreign
        // endpoint cannot provide a reliable reason to reject a path.
        if(b<0)return true;
        if(destination==LAND_UNIT_DESTINATION && to->isWater() && to->isCity() && !to->isSeaTunnel()){
            if(GC.getLAND_UNITS_CAN_ATTACK_WATER_CITIES()<=0)return false;
            destination=ADJACENT;
        }
        if(!validSource)return true;
        const int a=map.plotIndexIfOwned(from);
        if(a<0)return true;
        State&s=state();
        const int mapId=(int)map.getType();
        // Physical connectors do not read team permissions in potential mode.
        const int cacheOwner=potential ? NO_PLAYER : policyOwner(player);
        Layer& layer=s.players[std::make_pair(cacheOwner,mapId)].layers[domain+(potential?2:0)];
        if(layer.revision!=s.revision || layer.dirty){
            removeDependencies(s.watching,layer,mapId);
            Geography world(map,player);layer.graph.build(world,domain,potential);
            for(int i=0;i<world.size();++i)if(world.possibleConnector(i,domain)){
                layer.dependencies.insert(i);s.watching[std::make_pair(mapId,i)].insert(&layer);
            }
            layer.potential=potential;layer.revision=s.revision;layer.dirty=false;
        }
        // Special units can already stand outside this generic movement graph.
        // Unknown origins must fall through to their real movement rules.
        if(!layer.graph.active(a))return true;
        if(layer.graph.connected(a,b))return true;
        if(destination==ADJACENT){
            foreach_(const CvPlot* n,to->adjacent())
                if(layer.graph.connected(a,map.plotNum(n->getX(),n->getY())))return true;
        }
        return false;
    }
}
void invalidate(){RoadConnectivity::invalidate();ConnectionRequests::invalidate();++state().revision;state().clearPolicies();TransportRequests::invalidateAll();}
void reset()
{
    RoadConnectivity::reset();
    ConnectionRequests::reset();
    CvWorkerService::ResetCityJobs();
    WorkerRoadHops::shared().clear();
    State& s = state();
    s.watching.clear();
    s.players.clear();
    s.clearPolicies();
    ++s.revision;
}
void invalidatePlot(const CvPlot* plot,int newKinds,bool accessOnly){
    if(!plot)return;
    const CvMap& map=GC.getMap();
    const int id=map.plotIndexIfOwned(plot);
    if(id<0){
        // The plot has no map field. Invalidate conservatively rather than
        // dirtying the active map's watcher at matching coordinates.
        invalidate();
        return;
    }
    RoadConnectivity::invalidate();ConnectionRequests::invalidate();TransportRequests::invalidateAll();
    State&s=state();const int mapId=(int)map.getType();
    Watchers::iterator watched=s.watching.find(std::make_pair(mapId,id));
    if(watched!=s.watching.end())for(std::set<Layer*>::iterator i=watched->second.begin();i!=watched->second.end();++i)
        if(!accessOnly || !(*i)->potential)(*i)->dirty=true;
    // A newly created connector was not a dependency of the previous graph.
    // Announce it explicitly from its construction event; no polling is used.
    if(newKinds)for(std::map<std::pair<int,int>,Entry>::iterator e=s.players.begin();e!=s.players.end();++e)if(e->first.second==mapId)
        for(int k=0;k<4;++k)if(newKinds&(k%2==0?LAND:SEA))e->second.layers[k].dirty=true;
}
bool relevantImprovement(int type){return type!=NO_IMPROVEMENT && (GC.getImprovementInfo((ImprovementTypes)type).isActsAsCity() || GC.getImprovementInfo((ImprovementTypes)type).isCanMoveSeaUnits());}
bool relevant(const CvPlot* p){return p && (p->isCity(true) || p->isSeaTunnel() || (!p->isWater() && p->isCanMoveSeaUnits()));}
bool relevantRoute(int type){return type!=NO_ROUTE && GC.getRouteInfo((RouteTypes)type).isSeaTunnel();}
bool land(int player,const CvPlot* from,const CvPlot* to,bool potential){return query(player,from,to,0,potential,DIRECT);}
bool sea(int player,const CvPlot* from,const CvPlot* to,bool potential){return query(player,from,to,1,potential,DIRECT);}
bool landOrAdjacent(int player,const CvPlot* from,const CvPlot* to,bool potential){return query(player,from,to,0,potential,ADJACENT);}
bool landUnitCanReach(const CvUnit* unit,const CvPlot* target,bool potential){
    if(!unit || !target || unit->getDomainType()!=DOMAIN_LAND
        || (unit->getGroup()?unit->getGroup()->canMoveAllTerrain():unit->canMoveAllTerrain()))return true;
    const bool physical=potential || unit->isRivalTerritory();
    return query(unit->getOwner(),unit->plot(),target,0,physical,LAND_UNIT_DESTINATION);
}
bool seaUnitCanReach(const CvUnit* unit,const CvPlot* target,bool potential){
    return !unit || !target || unit->getDomainType()!=DOMAIN_SEA
        || (unit->getGroup()?unit->getGroup()->canMoveAllTerrain():unit->canMoveAllTerrain())
        || sea(unit->getOwner(),unit->plot(),target,potential || unit->isRivalTerritory());
}
bool seaUnitCanReachPickup(const CvUnit* unit,const CvPlot* target){
    // The reachable-set search can include a coastal endpoint or pick up
    // from one of its neighbors. Reject only disconnected physical water
    // components; access, enemies, range and real entry rules remain native.
    if(seaUnitCanReach(unit,target,true))return true;
    foreach_(const CvPlot* neighbor,target->adjacent())
        if(seaUnitCanReach(unit,neighbor,true))return true;
    return false;
}
}
