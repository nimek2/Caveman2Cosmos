"""Production persistent proofs vs native routeValid and real route fast paths."""
import re, subprocess
from NativeRegression import ROOT, function, compile_and_run

BASE = 'f53374e75a4caa5578d12bb6a42fd9159b367779'
player = (ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
plot = (ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
native = subprocess.check_output(['git','show',BASE+':Sources/CvGameCoreUtils.cpp'],cwd=ROOT).decode('latin1')
strip = lambda s: re.sub(r'^#include[^\n]*\n','',s,flags=re.M)
prefix = r'''
#include <vector>
#include <map>
#include <cassert>
#include <cstdio>
#include <algorithm>
#include <cstdlib>
typedef int PlayerTypes;typedef int TeamTypes;typedef int RouteTypes;typedef int BuildTypes;
enum{MAX_PLAYERS=4,NO_ROUTE=-1,NO_TECH=-1};
#define PROFILE_FUNC()
#define foreach_(decl,seq) for(size_t ix=0;ix<(seq).size();++ix) for(bool once=true;once;once=false) for(decl=(seq)[ix];once;once=false)
unsigned long GetCurrentThreadId(){return 1;}
#include "RoadConnectivity.h"
#include "ReadOnlyRouteConnectivity.h"
#include "WorkerRouteQueryMemo.h"
#include "NativeRoutePolicy.h"
struct CvUnit {bool hasBuild(int)const{return true;}bool canBuild(const struct CvPlot*,int)const{return true;}};
unsigned physicalReads=0,legalQueries=0;
struct CvPlot {
 int id,owner,m_eRouteType,m_eUnderlyingRoadType,fallback[MAX_PLAYERS];bool useful;
 std::vector<const CvPlot*> links;
 bool isOwned()const{return owner>=0;}int getTeam()const;int getOwner()const{return owner;}
 int getX()const{return id%8;}int getY()const{return id/8;}
 const std::vector<const CvPlot*>&adjacent()const{return links;}
 RouteTypes getRouteType()const;RouteTypes getRoadRouteType()const;RouteTypes getRailRouteType()const;
 RouteTypes getRouteTypeForBuild(RouteTypes)const;
};
struct CvCity {CvPlot*tile;const CvPlot*plot()const{return tile;}};
struct CvMap {int type;CvPlot plots[64];int numPlots()const{return 64;}int getType()const{return type;}
 int plotNum(int x,int y)const{return y*8+x;}CvPlot*plotByIndex(int i){assert(i>=0&&i<64);return &plots[i];}
 CvPlot*plotSorenINLINE(int x,int y){return plotByIndex(plotNum(x,y));}};
struct Build {bool disabled;bool isDisabled()const{return disabled;}int getTechPrereq()const{return 0;}int getObsoleteTech()const{return -1;}};
struct Info {bool rail;bool isRailInfrastructure()const{return rail;}};
struct Game {int turn;int getGameTurn()const{return turn;}int getCurrentMap()const;};
struct Globals {int current;CvMap maps[2];Info routes[4];Build builds[4];Game game;
 CvMap&getMap(){return maps[current];}Game&getGame(){return game;}
 const Info&getRouteInfo(int r)const{assert(r>=0&&r<4);return routes[r];}
 const Build&getBuildInfo(int b)const{assert(b>=0&&b<4);return builds[b];}}GC;
int Game::getCurrentMap()const{return GC.current;}
struct Team {bool isHasTech(int)const{return true;}}teams[4];
#define GET_TEAM(x) teams[x]
struct CvPlayer {int id,team,preferred;bool alive;mutable int m_eBestRoute,m_eBestRouteBuild;std::vector<const CvCity*>towns;
 int getID()const{return id;}int getTeam()const{return team;}bool isAlive()const{return alive;}
 const std::vector<const CvCity*>&cities()const{return towns;}
 bool canBuild(const CvPlot*,int)const{++legalQueries;return false;}
 RouteTypes getRouteConnectivityPreference()const;
 bool isRouteValid(RouteTypes,BuildTypes,const CvPlot*,const CvUnit*)const;
 RouteTypes getBestRoute(const CvPlot*,bool=true,const CvUnit*=NULL)const;
 RouteTypes getBestRouteInternal(const CvPlot*p,bool,const CvUnit*,BuildTypes*b=NULL,BuildTypes=-1)const{
  if(b)*b=preferred;return p?p->fallback[id]:preferred;}
}players[4];
#define GET_PLAYER(x) players[x]
int CvPlot::getTeam()const{return owner<0?-1:players[owner].team;}
bool option=false;int planPlayer=-1,planMap=-1,planTurn=-1;unsigned long planGeneration=0;
namespace RailRoadRevolution {
 bool enabled(){return option;}
 bool usefulRailPlot(const CvPlot&p,int owner){
  if(p.owner!=owner)return false;
  if(planPlayer!=owner||planMap!=GC.current||planTurn!=GC.game.turn){
   planPlayer=owner;planMap=GC.current;planTurn=GC.game.turn;++planGeneration;}
  return p.useful;
 }
}
struct FAStar{int owner;};struct FAStarNode{int m_iX,m_iY;};
struct Face{int GetInfo(FAStar*f){return f->owner;}};
struct DLL{Face face;Face*getFAStarIFace(){return &face;}}dll,*gDLL=&dll;
'''.replace('const CvUnit*=NULL','const CvUnit* =NULL')
assert 'bool bConnect = true' in (ROOT/'Sources/CvPlayer.h').read_text(encoding='latin1')
production = function(player,'bool CvPlayer::isRouteValid(') + '\n' + function(player,'RouteTypes CvPlayer::getBestRoute(')
for signature in ('RouteTypes CvPlot::getRouteType() const','RouteTypes CvPlot::getRoadRouteType() const',
                  'RouteTypes CvPlot::getRailRouteType() const','RouteTypes CvPlot::getRouteTypeForBuild('):
    part = function(plot,signature)
    if signature == 'RouteTypes CvPlot::getRouteTypeForBuild(': part=part.replace('{','{++physicalReads;',1)
    production += '\n'+part
production += '\n'+function((ROOT/'Sources/CvPlayer.h').read_text(encoding='latin1'),'RouteTypes getRouteConnectivityPreference() const').replace('RouteTypes getRouteConnectivityPreference()', 'RouteTypes CvPlayer::getRouteConnectivityPreference()',1)
production += '\n'+function(native,'int routeValid(').replace('int routeValid(','int originalRouteValid(',1)
production += '\n'+strip((ROOT/'Sources/RoadConnectivity.cpp').read_text())
body = r'''
unsigned seed=0x68239;unsigned rnd(){seed=1664525u*seed+1013904223u;return seed>>8;}
bool oracle(int owner,int a,int b){
 bool seen[64]={false};std::vector<int>q(1,a);seen[a]=true;FAStar finder;finder.owner=owner;FAStarNode parent,node;
 for(size_t i=0;i<q.size();++i){if(q[i]==b)return true;
  const std::vector<const CvPlot*>&neighbors=GC.getMap().plots[q[i]].links;
  for(size_t j=0;j<neighbors.size();++j){int n=neighbors[j]->id;node.m_iX=n%8;node.m_iY=n/8;
   if(!seen[n]&&originalRouteValid(&parent,&node,0,NULL,&finder)){seen[n]=true;q.push_back(n);}}
 }return false;
}
void init(bool ready=false){
 RoadConnectivity::reset();planPlayer=planMap=planTurn=-1;GC.current=0;GC.game.turn=20;
 for(int p=0;p<4;++p){players[p].id=p;players[p].team=p;players[p].preferred=1;
  players[p].m_eBestRoute=-1;players[p].alive=p<3;players[p].towns.clear();}
 for(int r=0;r<4;++r){GC.routes[r].rail=r==3;GC.builds[r].disabled=false;}
 for(int m=0;m<2;++m){CvMap&map=GC.maps[m];map.type=m;
  for(int i=0;i<64;++i){CvPlot&p=map.plots[i];p.id=i;p.owner=0;p.m_eRouteType=ready?1:-1;p.m_eUnderlyingRoadType=-1;p.useful=true;p.links.clear();
   for(int o=0;o<4;++o)p.fallback[o]=-1;
   for(int dy=-1;dy<=1;++dy)for(int dx=-1;dx<=1;++dx)if(dx||dy){int x=i%8+dx,y=i/8+dy;
    if(x>=0&&x<8&&y>=0&&y<8)p.links.push_back(&map.plots[y*8+x]);}}
 }
}
int main(){unsigned comparisons=0,proofs=0;
 unsigned __int64 physical=RoadConnectivity::landGeneration();RoadConnectivity::invalidate(false);
 assert(RoadConnectivity::landGeneration()==physical);RoadConnectivity::invalidate();assert(RoadConnectivity::landGeneration()!=physical);
 physical=RoadConnectivity::landGeneration();RoadConnectivity::reset();assert(RoadConnectivity::landGeneration()!=physical);
 for(int trial=0;trial<300;++trial){init();option=trial%2!=0;
  for(int m=0;m<2;++m)for(int i=0;i<64;++i){CvPlot&p=GC.maps[m].plots[i];p.owner=(int)(rnd()%5)-1;
   p.m_eRouteType=(int)(rnd()%5)-1;p.m_eUnderlyingRoadType=(int)(rnd()%4)-1;p.useful=rnd()%3!=0;
   for(int o=0;o<4;++o)p.fallback[o]=(int)(rnd()%5)-1;
   if(trial%5==0){p.owner=0;p.m_eRouteType=1;}
  }
  for(int phase=0;phase<4;++phase){GC.current=phase%2;int owner=phase%4;
   players[owner].preferred=trial%7==0?3:1;players[owner].m_eBestRoute=-1;
   for(int a=0;a<64;++a)for(int b=0;b<64;++b){
    bool proof=RoadConnectivity::connected(owner,&GC.getMap().plots[a],&GC.getMap().plots[b]);
    bool native=oracle(owner,a,b);assert(!proof||native);proofs+=proof;++comparisons;
   }
   // Current-world legality/scoring can change without any geometry event.
   // Persistent misses must never suppress the exact native fallback.
   for(int i=0;i<64;++i)GC.getMap().plots[i].fallback[owner]=(int)(rnd()%5)-1;
   for(int i=0;i<64;++i){int b=rnd()%64;bool proof=RoadConnectivity::connected(owner,&GC.getMap().plots[i],&GC.getMap().plots[b]);assert(!proof||oracle(owner,i,b));++comparisons;}
   {RoadConnectivity::Change change;CvPlot&p=GC.getMap().plots[rnd()%64];p.m_eRouteType=(int)(rnd()%5)-1;p.owner=(int)(rnd()%5)-1;}
  }
 }
 // Dense completed roads: reuse across turns, boards and owners without
 // rescanning plots. A missing start is the native directional exception.
 init(true);option=false;
 assert(RoadConnectivity::connected(0,&GC.getMap().plots[0],&GC.getMap().plots[63]));
 physicalReads=0;for(int i=0;i<100000;++i){++GC.game.turn;assert(RoadConnectivity::connected(0,&GC.getMap().plots[i%64],&GC.getMap().plots[63]));}
 assert(physicalReads==0);
 {RoadConnectivity::Change change;for(int i=0;i<64;++i)GC.getMap().plots[i].m_eRouteType=-1;
  assert(!RoadConnectivity::connected(0,&GC.getMap().plots[0],&GC.getMap().plots[63]));}
 // Equal-value route identities, no route, allied/neutral versus enemy land,
 // independent road/rail layers, and current map pointer guards.
 init(true);CvPlot&a=GC.getMap().plots[0],&b=GC.getMap().plots[63];
 {RoadConnectivity::Change change;for(int i=0;i<64;++i){GC.getMap().plots[i].m_eRouteType=2;GC.getMap().plots[i].fallback[0]=2;}}
 assert(!RoadConnectivity::connected(0,&a,&b)&&oracle(0,0,63));
 players[0].preferred=2;players[0].m_eBestRoute=-1;assert(RoadConnectivity::connected(0,&a,&b));
 players[0].preferred=-1;players[0].m_eBestRoute=-1;assert(!RoadConnectivity::connected(0,&a,&b));
 GC.current=1;assert(!RoadConnectivity::connected(0,&a,&b));
 init(true);{RoadConnectivity::Change change;GC.getMap().plots[0].m_eRouteType=-1;}
 assert(RoadConnectivity::connected(0,&GC.getMap().plots[0],&GC.getMap().plots[63]));
 assert(!RoadConnectivity::connected(0,&GC.getMap().plots[63],&GC.getMap().plots[0]));
 // Native road connectivity uses bConnect=true, so rails need no corridor
 // snapshot at all. Queries must neither create nor alter the planner.
 init();option=true;players[0].preferred=3;for(int i=0;i<64;++i)GC.getMap().plots[i].m_eRouteType=3;
 unsigned long generation=planGeneration;
 assert(RoadConnectivity::connected(0,&GC.getMap().plots[0],&GC.getMap().plots[63])&&planGeneration==generation);
 assert(oracle(0,0,63));assert(RoadConnectivity::connected(0,&GC.getMap().plots[0],&GC.getMap().plots[63]));
 planPlayer=1;GC.getMap().plots[63].useful=false;
 assert(RoadConnectivity::connected(0,&GC.getMap().plots[0],&GC.getMap().plots[63]));
 assert(oracle(0,0,63));assert(planGeneration==generation);
 assert(players[0].getBestRoute(&GC.getMap().plots[63],false)==-1);
 // A stale per-player preference can differ from a NULL-plot re-ranking.
 // Existing infrastructure still takes the original fast path literally.
 init(true);option=false;players[0].m_eBestRoute=1;players[0].m_eBestRouteBuild=1;
 players[0].preferred=2;GC.builds[1].disabled=true;
 assert(players[0].getBestRoute(NULL)==2);
 assert(RoadConnectivity::connected(0,&GC.getMap().plots[0],&GC.getMap().plots[63])&&oracle(0,0,63));
 // Full recalculation drops stale labels and warms all alive players' roads.
 init(true);option=false;CvCity cities[4];
 for(int p=0;p<4;++p){players[p].team=0;cities[p].tile=&GC.getMap().plots[p];players[p].towns.push_back(&cities[p]);}
 RoadConnectivity::rebuild();physicalReads=0;
 for(int p=0;p<3;++p)assert(RoadConnectivity::connected(p,&GC.getMap().plots[p],&GC.getMap().plots[63]));
 assert(physicalReads==0);
 assert(proofs>10000);
 printf("PASS %u native-route comparisons, %u positive proofs; actual getBestRoute/isRouteValid/layer getters; 100000 cross-turn warm queries with zero plot reads; live fallback scoring, route identity, mutations, player/map/rail snapshot isolation and all-alive recalculation warmup\n",comparisons,proofs);
}
'''
compile_and_run(prefix+production+body,'shared_road_connectivity')

# Hook audit complements execution of the actual invalidation methods in the
# layer/travel suites: route mutation callbacks must see neither old nor interim labels.
for signature in ('void CvPlot::setRouteType(', 'void CvPlot::setRouteLayers(', 'void CvPlot::migrateRailRoadRevolution()'):
    assert 'RoadConnectivity::Change' in function(plot,signature)
travel=(ROOT/'Sources/UnitTravelConnectivity.cpp').read_text()
for signature in ('void invalidate(){','void reset(){','void invalidatePlot('):
    assert 'RoadConnectivity::' in function(travel,signature)
recalc=function((ROOT/'Sources/CvGame.cpp').read_text(encoding='latin1'),'void CvGame::recalculateModifiers()')
assert recalc.index('RoadConnectivity::reset()') < recalc.index('RailRoadRevolution::migrateLegacyRoutes()')
assert recalc.index('RoadConnectivity::rebuild()') > recalc.index('kLoopPlayer.recordHistory()')
print('PASS route/layer/ownership/topology/load/recalculation invalidation and warmup hook audit')
