"""Actual paired-layer movement, complete cache keys, and hostile rail exclusion."""
from NativeRegression import ROOT, function, compile_and_run

source = (ROOT/'Sources/CvPlot.cpp').read_text(encoding='utf-8-sig')
movement = function(source, 'int CvPlot::movementCost(')
key = function(source, 'MovementCostCache::Key make(')
assert 'routeForUnit(' not in movement and 'isValidRoute(' not in movement
assert 'routeForUnit(' not in key and 'isValidRoute(' not in key
assert 'ROUTE_EDGE_COST' in key and 'ROUTE_EDGE_COST' in movement
helpers = '\n'.join(function(source, signature) for signature in (
    'bool cooperativeTransport(', 'bool bridgeForUnit(',
    'int physicalRouteEdgeCost(', 'int railRate(', 'int edgeRouteCost('))
members = '\n'.join(function(source, signature) for signature in (
    'int CvPlot::sharedRailRate(', 'bool CvPlot::mayUseRail(', 'int CvPlot::routeMovementChangeForUnit('))
uncached = movement.replace('CvPlot::movementCost(', 'CvPlot::uncachedMovementCost(')
assert uncached.count('m_movementCostCache->get(resultKey)') == 1
assert uncached.count('m_movementCostCache->set(resultKey, iResult)') == 1
uncached = uncached.replace('m_movementCostCache->get(resultKey)', '-1')
uncached = uncached.replace('m_movementCostCache->set(resultKey, iResult)', '(void)0')

fixture = r'''
#include <cassert>
#include <cstdio>
#include <algorithm>
#include "MovementCostCache.h"
#include "PathQueryMemo.h"
#define FAssert(x) assert(x)
#define FAssertMsg(x,y) assert(x)
typedef int RouteTypes;typedef int TeamTypes;typedef int PlayerTypes;typedef int FeatureTypes;
enum {NO_ROUTE=-1,NO_TEAM=-1,NO_TERRAIN=-1,NO_FEATURE=-1,DOMAIN_LAND,DOMAIN_SEA,DOMAIN_AIR,DOMAIN_IMMOBILE};
const int ROUTES=8,TEAMS=3;
struct CvRouteInfo {int movement,flat;bool sea;int getMovementCost()const{return movement;}int getFlatMovementCost()const{return flat;}bool isSeaTunnel()const{return sea;}};
struct CvTeam {bool bridge,fast;int changes[ROUTES];bool isBridgeBuilding()const{return bridge;}bool isMoveFastPeaks()const{return fast;}int getRouteChange(int route)const{return changes[route];}} teams[TEAMS];
#define GET_TEAM(t) teams[t]
struct Globals {CvRouteInfo routes[ROUTES],terrains[4],features[4];int hills,river,peak;
 int getMOVE_DENOMINATOR()const{return 100;}int getHILLS_EXTRA_MOVEMENT()const{return hills;}int getRIVER_EXTRA_MOVEMENT()const{return river;}int getPEAK_EXTRA_MOVEMENT()const{return peak;}
 const CvRouteInfo& getRouteInfo(int route)const{assert(route>=0&&route<ROUTES);return routes[route];}
 const CvRouteInfo& getTerrainInfo(int t)const{return terrains[t];}const CvRouteInfo& getFeatureInfo(int f)const{return features[f];}} GC;
bool partners[TEAMS][TEAMS],wars[TEAMS][TEAMS],sharedBridge[TEAMS],supported[TEAMS][ROUTES];
int nativeRoadMax[TEAMS],sharedRoadMax[TEAMS],sharedChanges[TEAMS][ROUTES];
bool atWar(int a,int b){return b>=0&&wars[a][b];}
namespace TradeNetworkViews {
 bool directPartner(int a,int b){return a==b||partners[a][b];}
 bool sharedBridgeBuilding(int owner){return sharedBridge[owner];}
 bool sharedRouteSupported(int owner,int route){return supported[owner][route];}
 int sharedRouteChange(int owner,int route){return sharedChanges[owner][route];}
 int effectiveRoad(int owner,int physical,bool nativeOnly){return physical<0?-1:std::min(physical,nativeOnly?nativeRoadMax[owner]:sharedRoadMax[owner]);}
}
struct CvPlot;
struct CvUnit {int owner,team,domain,moves,discount;unsigned extraEnemies;bool hidden,human,flat,ignore,riverIgnore,hillsDouble,featureDouble,terrainDouble;
 int getOwner()const{return owner;}int getTeam()const{return team;}int getDomainType()const{return domain;}int baseMoves()const{return moves;}int maxMoves()const{return moves*100;}
 bool isHiddenNationality()const{return hidden;}bool isEnemy(int host,const CvPlot*)const{return host>=0&&(extraEnemies&(1U<<host))!=0;}
 bool isHuman()const{return human;}bool flatMovementCost()const{return flat;}bool ignoreTerrainCost()const{return ignore;}int getExtraMoveDiscount()const{return discount;}
 bool isRiverMoveIgnore()const{return riverIgnore;}bool isHillsDoubleMove()const{return hillsDouble;}bool isFeatureDoubleMove(int)const{return featureDouble;}bool isTerrainDoubleMove(int)const{return terrainDouble;}
};
long railReads=0;
struct CvPlot {int road,rail,host,terrain,feature,dir;bool location,action,revealed,river,hills,peak;
 static MovementCostCache* m_movementCostCache;
 bool isRoute()const{return road>=0||rail>=0;}
 int getRoadRouteType()const{return road;}int getRailRouteType()const{++railReads;return rail;}int getTeam()const{return host;}
 int getTerrainType()const{return terrain;}int getFeatureType()const{return feature;}bool isHills()const{return hills;}bool isAsPeak()const{return peak;}
 bool isRevealed(int,bool)const{return revealed;}bool isValidDomainForLocation(const CvUnit&)const{return location;}bool isValidDomainForAction(const CvUnit&)const{return action;}
 bool isRiverCrossing(int direction)const{return river&&(direction&1)!=0;}
 int sharedRailRate(const CvPlot&,const CvUnit&)const;bool mayUseRail(const CvUnit*)const;int routeMovementChangeForUnit(const CvUnit*,RouteTypes)const;
 int movementCost(const CvUnit*,const CvPlot*)const;int uncachedMovementCost(const CvUnit*,const CvPlot*)const;
};
int directionXY(const CvPlot* from,const CvPlot* to){return from->dir^to->dir;}
MovementCostCache cache;MovementCostCache* CvPlot::m_movementCostCache=&cache;
'''
fixture += 'namespace {\n'+helpers+'\n}\n'+members+'\n'
fixture += 'namespace MovementCostInputs {\n'+key+'\n}\n'+movement+'\n'+uncached+'\n'
fixture += r'''
// Independent model: enumerate complete physical layers rather than selecting
// one endpoint route. Policy stubs above are controlled fixture inputs.
bool cooperativeOracle(const CvPlot& plot,const CvUnit& unit){return !unit.hidden&&(plot.host<0||(!wars[unit.team][plot.host]&&!(unit.extraEnemies&(1U<<plot.host))&&(plot.host==unit.team||partners[unit.team][plot.host])));}
bool bridgeOracle(const CvPlot&,const CvUnit& unit){return teams[unit.team].bridge;}
int pairOracle(const CvPlot& from,const CvPlot& to,const CvUnit& unit,int a,int b){
 if(a<0||b<0)return -1;
 if(unit.domain==DOMAIN_SEA&&(GC.routes[a].sea||GC.routes[b].sea))return -1;
 int changes[2]={teams[unit.team].changes[a],teams[unit.team].changes[b]};
 int regular=GC.routes[a].movement+changes[0];if(regular<1)regular=1;
 int other=GC.routes[b].movement+changes[1];if(other<1)other=1;if(other>regular)regular=other;
 int flat=GC.routes[a].flat;if(GC.routes[b].flat>flat)flat=GC.routes[b].flat;flat*=unit.moves;
 int result=regular<flat?regular:flat;if(result>100)result=100;return result<1?1:result;
}
int edgeOracle(const CvPlot& from,const CvPlot& to,const CvUnit& unit){
 if(from.river&&((from.dir^to.dir)&1)&&!(bridgeOracle(from,unit)&&bridgeOracle(to,unit)))return -1;
 if(cooperativeOracle(from,unit)&&cooperativeOracle(to,unit)&&from.rail>=0&&to.rail>=0){
  const int a=GC.routes[from.rail].movement+teams[unit.team].changes[from.rail];
  const int b=GC.routes[to.rail].movement+teams[unit.team].changes[to.rail];
  return std::max(1,std::max(a,b))*unit.moves;
 }
 return pairOracle(from,to,unit,from.road,to.road);
}
int movementOracle(const CvPlot& from,const CvPlot& to,const CvUnit& unit){
 if(unit.flat||unit.domain==DOMAIN_AIR)return 100;
 if((unit.human&&!to.revealed)||!from.location)return unit.maxMoves();
 if(!to.action)return 100;
 int edge=edgeOracle(from,to,unit);if(edge>=0)return edge;
 int regular=1;
 if(!unit.ignore){regular=GC.terrains[to.terrain].movement;if(to.feature>=0)regular+=GC.features[to.feature].movement;
  if(to.hills)regular+=GC.hills;if(from.river&&((from.dir^to.dir)&1)&&!unit.riverIgnore)regular+=GC.river;
  if(to.peak){if(!teams[unit.team].fast)regular+=GC.peak;regular+=3;}}
 if(regular>0){regular-=unit.discount;if(regular<1)regular=1;}
 bool ignores=unit.ignore||regular<=1;regular*=100;
 bool featureDouble=(to.feature>=0&&unit.featureDouble)||(to.hills&&unit.hillsDouble);
 if(!ignores&&featureDouble)regular/=4;else if(unit.terrainDouble||(ignores&&featureDouble))regular/=2;
 return regular<90?90:regular;
}
void defaults(CvPlot& from,CvPlot& to,CvUnit& unit){
 GC.hills=1;GC.river=1;GC.peak=2;
 const int movements[ROUTES]={100,60,40,22,5,4,3,1};const int flats[ROUTES]={100,60,40,22,5,4,3,1};
 for(int r=0;r<ROUTES;++r){GC.routes[r].movement=movements[r];GC.routes[r].flat=flats[r];GC.routes[r].sea=false;}
 for(int i=0;i<4;++i){GC.terrains[i].movement=i+1;GC.features[i].movement=i+1;}
 for(int t=0;t<TEAMS;++t){teams[t].bridge=teams[t].fast=false;sharedBridge[t]=false;nativeRoadMax[t]=sharedRoadMax[t]=3;
  for(int j=0;j<TEAMS;++j){partners[t][j]=true;wars[t][j]=false;}
  for(int r=0;r<ROUTES;++r){supported[t][r]=true;sharedChanges[t][r]=teams[t].changes[r]=0;}}
 unit.owner=unit.team=0;unit.domain=DOMAIN_LAND;unit.moves=2;unit.discount=0;unit.extraEnemies=0;
 unit.hidden=unit.human=unit.flat=unit.ignore=unit.riverIgnore=unit.hillsDouble=unit.featureDouble=unit.terrainDouble=false;
 from.road=to.road=0;from.rail=to.rail=-1;from.host=to.host=0;from.terrain=to.terrain=0;from.feature=to.feature=-1;from.dir=to.dir=0;
 from.location=from.action=to.location=to.action=from.revealed=to.revealed=true;
 from.river=to.river=from.hills=to.hills=from.peak=to.peak=false;cache.clear();
}
long cases=0,railSkips=0;
void verify(CvPlot& from,CvPlot& to,CvUnit& unit){
 const int expected=movementOracle(from,to,unit);const bool forbidden=!cooperativeOracle(from,unit)||!cooperativeOracle(to,unit);
 railReads=0;int fresh=to.uncachedMovementCost(&unit,&from);assert(fresh==expected);if(forbidden)assert(railReads==0);
 railReads=0;int actual=to.movementCost(&unit,&from);assert(actual==fresh);if(forbidden){assert(railReads==0);++railSkips;}
 railReads=0;assert(to.movementCost(&unit,&from)==fresh);if(forbidden)assert(railReads==0);++cases;
}
unsigned randomState=19072026U;unsigned rnd(unsigned n){randomState=randomState*1664525U+1013904223U;return(randomState>>8)%n;}
int main(){CvPlot from,to;CvUnit unit;defaults(from,to,unit);
 // No physical layer spans this edge: rail must not join a neighboring road.
 from.road=-1;from.rail=4;to.road=0;to.rail=-1;to.terrain=2;
 assert(edgeRouteCost(from,to,unit,100)==-1);assert(to.movementCost(&unit,&from)==300);verify(from,to,unit);
 // A faster underlying highway must not beat a usable rail pair.
 defaults(from,to,unit);from.road=to.road=3;from.rail=4;to.rail=7;
 for(int m=1;m<=24;++m){
  unit.moves=m;assert(edgeRouteCost(from,to,unit,100)==5*m);verify(from,to,unit);
  int moves=unit.maxMoves(), steps=0;
  while(moves>0){moves-=to.movementCost(&unit,&from);++steps;}
  assert(steps==20);
 }
 // One search may reuse a permission, but a nested search and a
 // subsequent query must see their own state, including negative results.
 defaults(from,to,unit);from.rail=to.rail=4;from.host=to.host=1;
 { PathQueryMemo::Scope outer(&unit,true);
   assert(edgeRouteCost(from,to,unit,100)==10);
   CvUnit hidden=unit;hidden.hidden=true;
   assert(edgeRouteCost(from,to,hidden,100)==100);
   { PathQueryMemo::Scope inner(&unit,true);wars[0][1]=true;
     assert(edgeRouteCost(from,to,unit,100)==100); }
   wars[0][1]=false;
   assert(edgeRouteCost(from,to,unit,100)==10); }
 wars[0][1]=true;
 { PathQueryMemo::Scope next(&unit,true);assert(edgeRouteCost(from,to,unit,100)==100); }
 // Native arithmetic is min(max regular, max flat*moves), not max(min endpoint costs).
 defaults(from,to,unit);unit.moves=1;from.road=0;to.road=1;GC.routes[0].movement=100;GC.routes[0].flat=2;GC.routes[1].movement=2;GC.routes[1].flat=100;
 assert(edgeRouteCost(from,to,unit,100)==100);verify(from,to,unit);
 // Partner technologies cannot alter a unit's native route modifiers.
 defaults(from,to,unit);from.road=to.road=1;from.host=1;to.host=2;sharedChanges[0][1]=-30;wars[0][2]=true;
 assert(edgeRouteCost(from,to,unit,100)==60);verify(from,to,unit);
 // Endpoints must both authorize rail BEFORE either getter is called.
 defaults(from,to,unit);from.rail=to.rail=7;from.host=1;to.host=2;wars[0][2]=true;
 railReads=0;MovementCostCache::Key hostile=MovementCostInputs::make(to,unit,from,100);assert(railReads==0);verify(from,to,unit);
 wars[0][2]=false;unit.hidden=true;railReads=0;MovementCostCache::Key hidden=MovementCostInputs::make(to,unit,from,100);assert(railReads==0);verify(from,to,unit);
 unit.hidden=false;unit.extraEnemies=1U<<1;verify(from,to,unit);unit.extraEnemies=0;
 // Crossing a river needs the unit team's own bridge capability.
 from.river=true;from.dir=1;to.dir=0;sharedBridge[0]=true;wars[0][2]=true;teams[0].bridge=false;
 assert(edgeRouteCost(from,to,unit,100)==-1);verify(from,to,unit);teams[0].bridge=true;assert(edgeRouteCost(from,to,unit,100)>=0);verify(from,to,unit);
 // Changing trade technology profiles must not alter movement or cache identity.
 defaults(from,to,unit);from.rail=to.rail=7;from.host=to.host=1;verify(from,to,unit);
 const int nativeCost=edgeRouteCost(from,to,unit,100);
 supported[0][7]=false;verify(from,to,unit);supported[0][7]=true;sharedChanges[0][7]=-10;verify(from,to,unit);
 assert(edgeRouteCost(from,to,unit,100)==nativeCost);
 wars[0][1]=true;nativeRoadMax[0]=0;verify(from,to,unit);wars[0][1]=false;verify(from,to,unit);
 // Mechanically equal route costs share a key regardless of unused terrain data.
 defaults(from,to,unit);from.road=to.road=3;MovementCostCache::Key sameA=MovementCostInputs::make(to,unit,from,100);
 to.terrain=3;to.hills=true;to.feature=2;MovementCostCache::Key sameB=MovementCostInputs::make(to,unit,from,100);assert(sameA==sameB);
 for(int n=0;n<100000;++n){
  unit.owner=unit.team=rnd(TEAMS);unit.domain=rnd(3);unit.moves=1+rnd(8);unit.discount=rnd(5);unit.extraEnemies=rnd(8);unit.hidden=rnd(5)==0;unit.human=rnd(7)==0;
  unit.flat=rnd(11)==0;unit.ignore=rnd(2)!=0;unit.riverIgnore=rnd(2)!=0;unit.hillsDouble=rnd(2)!=0;unit.featureDouble=rnd(2)!=0;unit.terrainDouble=rnd(2)!=0;
  CvPlot* plots[2]={&from,&to};for(int i=0;i<2;++i){CvPlot& p=*plots[i];p.road=(int)rnd(5)-1;p.rail=(int)rnd(5)+3;if(p.rail==3)p.rail=-1;
   p.host=(int)rnd(TEAMS+1)-1;p.terrain=rnd(4);p.feature=(int)rnd(5)-1;p.dir=rnd(8);p.river=rnd(2)!=0;p.hills=rnd(2)!=0;p.peak=rnd(5)==0;
   p.location=rnd(13)!=0;p.action=rnd(11)!=0;p.revealed=rnd(7)!=0;}
  for(int t=0;t<TEAMS;++t){teams[t].bridge=rnd(2)!=0;teams[t].fast=rnd(2)!=0;sharedBridge[t]=rnd(2)!=0;nativeRoadMax[t]=rnd(4);sharedRoadMax[t]=rnd(4);
   for(int j=0;j<TEAMS;++j){partners[t][j]=rnd(2)!=0;wars[t][j]=rnd(4)==0;}
   for(int r=0;r<ROUTES;++r){supported[t][r]=rnd(2)!=0;sharedChanges[t][r]=(int)rnd(41)-20;teams[t].changes[r]=(int)rnd(41)-20;}}
  GC.hills=rnd(3);GC.river=rnd(3);GC.peak=rnd(4);GC.routes[2].sea=rnd(2)!=0;
  verify(from,to,unit);if(n%8191==0)cache.clear();
 }
 printf("PASS %ld actual movement/key cases vs independent paired-layer oracle and uncached production; %ld hostile/HN rail skips, cross-layer gaps, native modifiers, bridges, policy changes and repeated cache hits\n",cases,railSkips);
}
'''

if __name__ == '__main__':
    compile_and_run(fixture, 'TradeMovementCostRegression')
