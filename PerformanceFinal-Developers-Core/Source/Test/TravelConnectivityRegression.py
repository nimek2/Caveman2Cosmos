"""Actual engine cache: connector provenance, dependencies and invalidation."""
import re
from NativeRegression import ROOT,compile_and_run
source=(ROOT/'Sources/UnitTravelConnectivity.cpp').read_text()
source=re.sub(r'^#include[^\n]*\n','',source,flags=re.M)
prefix=r'''
namespace RoadConnectivity {void invalidate(){}void reset(){}}
#include <vector>
#include <map>
#include <set>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include "TravelComponentGraph.h"
#include "UnitTravelConnectivity.h"
#include "WorkerRoadHopCache.h"
namespace TransportRequests{void invalidateAll(){}}
namespace ConnectionRequests{void invalidate(){}void reset(){}}
namespace CvWorkerService{void ResetCityJobs(){}}
typedef int TeamTypes;typedef int PlayerTypes;typedef int ImprovementTypes;typedef int RouteTypes;typedef int DirectionTypes;
enum{NO_TEAM=-1,NO_PLAYER=-1,NO_IMPROVEMENT=-1,NO_ROUTE=-1,MAX_PLAYERS=4,MAX_TEAMS=4,DOMAIN_LAND=0,DOMAIN_SEA=1};
#define foreach_(decl,seq) for(size_t ix=0;ix<(seq).size();++ix) for(bool once=true;once;once=false) for(decl=(seq)[ix];once;once=false)
struct CvPlot{int id,areaId,owner,improvement,route;bool water,city,coastal;std::vector<int> edges;
 int getX()const{return id;}int getY()const{return 0;}int getArea()const{return areaId;}int getTeam()const{return owner;}
 bool isWater()const{return water;}bool isSeaTunnel()const{return route==0;}bool isCity(bool=false)const{return city||improvement==0;}
 bool isCanMoveSeaUnits()const{return water||improvement==0;}bool isCoastalLand()const{return coastal;}int getImprovementType()const{return improvement;}
 std::vector<const CvPlot*>adjacent()const;
};
struct CvMap{int type;std::vector<CvPlot>plots;mutable long reads;int getType()const{return type;}int numPlots()const{return (int)plots.size();}
 CvPlot*plotByIndex(int i)const{++reads;return const_cast<CvPlot*>(&plots[i]);}int plotNum(int x,int)const{return x;}
 int plotIndexIfOwned(const CvPlot*p)const{return p&&p->id>=0&&p->id<numPlots()&&p==&plots[p->id]?p->id:-1;}};
struct Info{bool isActsAsCity()const{return true;}bool isCanMoveSeaUnits()const{return true;}bool isSeaTunnel()const{return true;}};
struct Globals{CvMap maps[2];int current,waterCities;Info info;int getLAND_UNITS_CAN_ATTACK_WATER_CITIES()const{return waterCities;}CvMap&getMap(){return maps[current];}const Info&getImprovementInfo(int)const{return info;}const Info&getRouteInfo(int)const{return info;}}GC;
const CvPlot*plotDirection(int x,int,int d){const CvPlot&p=GC.getMap().plots[x];return d<(int)p.edges.size()?&GC.getMap().plots[p.edges[d]]:NULL;}
std::vector<const CvPlot*>CvPlot::adjacent()const{std::vector<const CvPlot*>v;for(size_t i=0;i<edges.size();++i)v.push_back(&GC.getMap().plots[edges[i]]);return v;}
struct Team{bool borders[4],war[4],vassal[4];bool isOpenBorders(int o)const{return borders[o];}bool isAtWar(int o)const{return war[o];}bool isVassal(int o)const{return vassal[o];}}teams[4];
struct Player{int team;int getTeam()const{return team;}}players[4];
#define GET_TEAM(x) teams[x]
#define GET_PLAYER(x) players[x]
struct CvSelectionGroup{bool all;bool canMoveAllTerrain()const{return all;}};
struct CvUnit{int owner,domain;CvPlot*tile;bool rival,all,river;CvSelectionGroup*group;
 int getDomainType()const{return domain;}bool canMoveAllTerrain()const{return all;}CvSelectionGroup*getGroup()const{return group;}
 int getOwner()const{return owner;}CvPlot*plot()const{return tile;}bool isRivalTerritory()const{return rival;}};
namespace NavigableRivers{bool boat(const CvUnit&u){return u.river;}}
'''
body=r'''
using namespace UnitTravelConnectivity;
void init(){reset();GC.current=0;GC.waterCities=1;for(int m=0;m<2;++m){CvMap&map=GC.maps[m];map.type=m;map.reads=0;map.plots.resize(20);for(int i=0;i<20;++i){CvPlot&p=map.plots[i];p.id=i;p.areaId=100+i;p.owner=0;p.improvement=p.route=-1;p.water=p.city=p.coastal=false;p.edges.clear();}}
 for(int i=0;i<4;++i){players[i].team=i;for(int j=0;j<4;++j)teams[i].borders[j]=teams[i].war[j]=teams[i].vassal[j]=false;}}
CvPlot&tile(int i){return GC.getMap().plots[i];}
void edge(int a,int b){tile(a).edges.push_back(b);tile(b).edges.push_back(a);}
int main(){
 // Different civilizations with identical political access share the same
 // real layer. A permission change immediately separates or reunites them.
 init();tile(0).water=tile(1).water=true;tile(2).city=tile(2).coastal=true;tile(2).owner=2;edge(0,2);edge(2,1);
 for(int i=0;i<4;++i)for(int j=0;j<4;++j)teams[i].borders[j]=true;
 assert(sea(0,&tile(0),&tile(1)));long sharedReads=GC.getMap().reads;
 for(int i=0;i<10000;++i)for(int p=1;p<4;++p)assert(sea(p,&tile(0),&tile(1)));
 assert(GC.getMap().reads==sharedReads&&state().policies.size()==1);
 {Change c;teams[1].borders[2]=false;}
 assert(!sea(1,&tile(0),&tile(1))&&sea(0,&tile(0),&tile(1)));
 assert(state().policies.size()==2);
 // Sea-unit passages accept war access, coastal city gates do not. Keep
 // both permission masks in the shared key, including asymmetric vassals.
 {Change c;teams[1].war[2]=true;tile(2).improvement=0;}
 assert(sea(1,&tile(0),&tile(1)));
 {Change c;tile(2).improvement=-1;}
 assert(!sea(1,&tile(0),&tile(1)));
 {Change c;teams[2].vassal[1]=true;}
 assert(sea(1,&tile(0),&tile(1)));
 {Change c;teams[1].borders[2]=true;}
 assert(sea(0,&tile(0),&tile(1)));sharedReads=GC.getMap().reads;
 assert(sea(1,&tile(0),&tile(1))&&GC.getMap().reads==sharedReads);
 // The political row is built once per team/epoch; unrelated plot edits
 // retain sharing while connector edits dirty this one shared layer.
 {PlotChange c(&tile(2));tile(2).city=tile(2).coastal=false;}
 assert(!sea(2,&tile(0),&tile(1)));sharedReads=GC.getMap().reads;
 assert(!sea(3,&tile(0),&tile(1))&&GC.getMap().reads==sharedReads);
 init();tile(0).water=tile(1).water=true;edge(0,2);edge(2,1);edge(0,3);edge(3,1);
 assert(!sea(0,&tile(0),&tile(1)));
 {PlotChange c(&tile(2),SEA);tile(2).city=tile(2).coastal=true;}assert(sea(0,&tile(0),&tile(1)));
 {PlotChange c(&tile(3),SEA);tile(3).improvement=0;}assert(sea(0,&tile(0),&tile(1)));
 // Two independent gates: destroying one retains the other.
 {PlotChange c(&tile(2));tile(2).city=false;}assert(sea(0,&tile(0),&tile(1)));
 {PlotChange c(&tile(3));tile(3).improvement=-1;}assert(!sea(0,&tile(0),&tile(1)));
 assert(state().watching.empty());
 {PlotChange c(&tile(3),SEA);tile(3).improvement=0;tile(3).owner=1;}
 assert(!sea(0,&tile(0),&tile(1))&&sea(0,&tile(0),&tile(1),true));
 {PlotChange c(&tile(3),0,true);tile(3).owner=0;}assert(sea(0,&tile(0),&tile(1)));
 long reads=GC.getMap().reads;
 for(int i=0;i<10000;++i)assert(sea(0,&tile(0),&tile(1)));
 assert(GC.getMap().reads==reads); // Warm queries never rescan geography.
 {PlotChange c(&tile(10),0,true);tile(10).owner=1;}assert(sea(0,&tile(0),&tile(1))&&GC.getMap().reads==reads);
 {PlotChange c(&tile(3),0,true);tile(3).owner=1;}assert(!sea(0,&tile(0),&tile(1)));
 {Change c;teams[0].borders[1]=true;}assert(sea(0,&tile(0),&tile(1)));
 {Change c;teams[0].borders[1]=false;}assert(!sea(0,&tile(0),&tile(1)));
 // Live permissions differ, while optimistic sea layers share one build on
 // this map. The second map repeats the coordinates/areas without a canal.
 assert(sea(1,&tile(0),&tile(1)));
 assert(sea(0,&tile(0),&tile(1),true));reads=GC.getMap().reads;
 assert(sea(1,&tile(0),&tile(1),true)&&GC.getMap().reads==reads);
 CvMap& first=GC.maps[0];
 GC.current=1;tile(0).water=tile(1).water=true;
 assert(!sea(1,&tile(0),&tile(1))&&!sea(1,&tile(0),&tile(1),true));
 reads=GC.getMap().reads;
 assert(sea(1,&first.plots[0],&first.plots[1])&&sea(1,&tile(0),&first.plots[1])&&GC.getMap().reads==reads);
 // A mutation of an inactive plot cannot dirty only the active map's
 // watcher with the same coordinates and leave the old canal cached.
 {PlotChange c(&first.plots[3]);first.plots[3].improvement=-1;}
 GC.current=0;assert(!sea(1,&tile(0),&tile(1))&&!sea(1,&tile(0),&tile(1),true));
 init();edge(0,1);edge(1,2);edge(2,3);edge(3,4);tile(1).water=tile(3).water=true;
 assert(!land(0,&tile(0),&tile(4)));
 {PlotChange c(&tile(1),LAND);tile(1).route=0;}assert(land(0,&tile(0),&tile(2))&&!land(0,&tile(0),&tile(4)));
 {PlotChange c(&tile(3),LAND);tile(3).route=0;}assert(land(0,&tile(0),&tile(4)));
 {PlotChange c(&tile(1));tile(1).route=-1;}assert(!land(0,&tile(0),&tile(4))&&land(0,&tile(2),&tile(4)));
 assert(landOrAdjacent(0,&tile(0),&tile(1),true));
 {PlotChange c(&tile(1),LAND);tile(1).route=0;tile(1).owner=1;}assert(!land(0,&tile(0),&tile(4))&&land(0,&tile(0),&tile(4),true));
 reads=GC.getMap().reads;
 assert(land(1,&tile(0),&tile(4),true)&&GC.getMap().reads==reads);
 assert(!land(0,&tile(0),&tile(2))&&land(1,&tile(0),&tile(2)));
 // The special water-city rule still rejects on this map. A foreign city
 // with the same coordinates must defer to native path rules instead.
 CvUnit soldier;CvSelectionGroup infantry;infantry.all=false;soldier.group=&infantry;soldier.owner=0;soldier.domain=DOMAIN_LAND;soldier.tile=&tile(0);soldier.rival=soldier.all=soldier.river=false;
 GC.waterCities=0;tile(5).water=tile(5).city=true;
 assert(!landUnitCanReach(&soldier,&tile(5)));
 soldier.tile=NULL;assert(!landUnitCanReach(&soldier,&tile(5)));soldier.tile=&tile(0);
 soldier.owner=-1;assert(!landUnitCanReach(&soldier,&tile(5)));soldier.owner=0;
 GC.maps[1].plots[5].water=GC.maps[1].plots[5].city=true;
 assert(landUnitCanReach(&soldier,&GC.maps[1].plots[5]));
 reset();assert(land(0,&tile(0),&tile(4),true));
 // Rescue may stop on a coastal endpoint or its neighboring water. Closed
 // canals are admitted optimistically, then checked by native movement.
 init();tile(0).water=tile(1).water=tile(3).water=true;tile(0).areaId=tile(1).areaId=10;tile(3).areaId=20;
 tile(5).coastal=true;edge(5,3);
 CvUnit boat;CvSelectionGroup group;group.all=false;boat.group=&group;boat.owner=0;boat.domain=DOMAIN_SEA;boat.tile=&tile(0);boat.rival=boat.all=boat.river=false;
 assert(!seaUnitCanReachPickup(&boat,&tile(5)));
 edge(5,1);assert(seaUnitCanReachPickup(&boat,&tile(5)));tile(5).edges.pop_back();tile(1).edges.clear();
 edge(0,2);edge(2,3);{PlotChange c(&tile(2),SEA);tile(2).city=tile(2).coastal=true;tile(2).owner=1;}
 assert(!sea(0,&tile(0),&tile(3))&&seaUnitCanReachPickup(&boat,&tile(5)));
 {PlotChange c(&tile(2));tile(2).city=false;}assert(!seaUnitCanReachPickup(&boat,&tile(5)));
 assert(state().watching.find(std::make_pair(0,2))!=state().watching.end());
 assert(!sea(0,&tile(0),&tile(3)));
 assert(state().watching.find(std::make_pair(0,2))==state().watching.end());
 group.all=true;assert(seaUnitCanReachPickup(&boat,&tile(5)));group.all=false;
 boat.domain=DOMAIN_LAND;assert(seaUnitCanReachPickup(&boat,&tile(5)));boat.domain=DOMAIN_SEA;
 boat.tile=&tile(8);assert(seaUnitCanReachPickup(&boat,&tile(5)));
 assert(seaUnitCanReachPickup(NULL,&tile(5))&&seaUnitCanReachPickup(&boat,NULL));
 puts("PASS actual connectivity: map-specific land and sea, warm shared optimistic layers and live player permissions, inactive mutations, foreign endpoints, water-city and rescue policy, 10000 warm queries and reset.");
}
'''
compile_and_run(prefix+source+body,'travel_connectivity')
