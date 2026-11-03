"""Actual movement function vs uncached historical arithmetic, not hash identity."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run
current=(ROOT/'Sources/CvPlot.cpp').read_text(encoding='utf-8')
original=subprocess.check_output(['git','show','995adba2e:Sources/CvPlot.cpp'],cwd=ROOT).decode('utf-8')
fixture=r'''
#include <cassert>
#include <cstdio>
#include <algorithm>
#include <map>
#include "MovementCostCache.h"
#include "RailRoadRules.h"
#define FAssert(x) ((void)0)
#define FAssertMsg(x,y) ((void)0)
typedef int RouteTypes;typedef int FeatureTypes;typedef int TeamTypes;typedef int DomainTypes;
enum {NO_PLAYER=-1,NO_TERRAIN=-1,NO_FEATURE=-1,NO_ROUTE=-1,DOMAIN_LAND,DOMAIN_SEA,DOMAIN_AIR,DOMAIN_IMMOBILE};
bool option=true;namespace RailRoadRevolution{bool enabled(){return option;}}
struct Info{int movement,flat;bool rail,sea;int getMovementCost()const{return movement;}int getFlatMovementCost()const{return flat;}bool isRailInfrastructure()const{return rail;}bool isSeaTunnel()const{return sea;}};
typedef Info CvRouteInfo;
struct CvTeam{bool bridge,fast;int changes[8];bool isBridgeBuilding()const{return bridge;}bool isMoveFastPeaks()const{return fast;}int getRouteChange(int r)const{return changes[r];}}teams[4];
#define GET_TEAM(t) teams[t]
struct Player{unsigned getZobristValue()const{return 0;}}players[4];
#define GET_PLAYER(p) players[p]
struct Globals{Info terrains[4],features[4],routes[8];int hill,river,peak;int getMOVE_DENOMINATOR()const{return 100;}int getHILLS_EXTRA_MOVEMENT()const{return hill;}int getRIVER_EXTRA_MOVEMENT()const{return river;}int getPEAK_EXTRA_MOVEMENT()const{return peak;}const Info&getTerrainInfo(int i)const{return terrains[i];}const Info&getFeatureInfo(int i)const{return features[i];}const Info&getRouteInfo(int i)const{return routes[i];}}GC;
struct CvPlot;
struct CvUnit{
 int domain,owner,team,moves,discount;bool human,flat,ignore,riverIgnore,hillsDouble,featureDouble,terrainDouble;
 int getDomainType()const{return domain;}int getOwner()const{return owner;}int getTeam()const{return team;}
 const CvUnit&getUnitInfo()const{return *this;}int baseMoves()const{return moves;}int maxMoves()const{return moves*100;}
 bool isHuman()const{return human;}bool flatMovementCost()const{return flat;}bool ignoreTerrainCost()const{return ignore;}
 int getExtraMoveDiscount()const{return discount;}bool isRiverMoveIgnore()const{return riverIgnore;}bool isHillsDoubleMove()const{return hillsDouble;}
 bool isFeatureDoubleMove(int)const{return featureDouble;}bool isTerrainDoubleMove(int)const{return terrainDouble;}
 unsigned getMovementCharacteristicsHash()const{return 0;}
};
struct CvPlot{
 int terrain,feature,team,owner,dir,m_eRouteType,m_eUnderlyingRoadType;
 bool hills,peak,location,action,revealed,validRoute,river;
 static MovementCostCache*m_movementCostCache;
 int getTerrainType()const{return terrain;}int getFeatureType()const{return feature;}int getTeam()const{return team;}int getOwner()const{return owner;}
 bool isHills()const{return hills;}bool isAsPeak()const{return peak;}bool isRevealed(int,bool)const{return revealed;}
 bool isValidDomainForLocation(const CvUnit&)const{return location;}bool isValidDomainForAction(const CvUnit&)const{return action;}
 bool isValidRoute(const CvUnit*)const{return validRoute&&m_eRouteType!=NO_ROUTE;}bool isRiverCrossing(int d)const{return river&&(d&1);}
 int getRouteType()const{return m_eRouteType;}int getRoadRouteType()const{return option&&m_eRouteType>=0&&GC.routes[m_eRouteType].rail?m_eUnderlyingRoadType:m_eRouteType;}
 int getRailRouteType()const{return option&&m_eRouteType>=0&&GC.routes[m_eRouteType].rail?m_eRouteType:NO_ROUTE;}
 unsigned getMovementCharacteristicsHash()const{return 0;}
 int getRailRoadMovementCost(const CvUnit*,const CvPlot*)const;
 int originalRouteCost(const CvUnit*,const CvPlot*)const;
 int movementCost(const CvUnit*,const CvPlot*)const;int uncached(const CvUnit*,const CvPlot*)const;
};
MovementCostCache cache;MovementCostCache*CvPlot::m_movementCostCache=&cache;
int directionXY(const CvPlot*from,const CvPlot*to){return from->dir^to->dir;}
namespace NavigableRivers{bool pathNeedsRules(){return false;}bool boat(const CvUnit&){return false;}bool portage(const CvUnit&,const CvPlot&,const CvPlot&){return false;}}
'''
fixture+=function(current,'int CvPlot::getRailRoadMovementCost(')+'\n'
fixture+='namespace MovementCostInputs{'+function(current,'MovementCostCache::Key make(')+'}\n'
fixture+=function(current,'int CvPlot::movementCost(')+'\n'
fixture+=function(original,'int CvPlot::getRailRoadMovementCost(').replace('::getRailRoadMovementCost(', '::originalRouteCost(')+'\n'
old=function(original,'int CvPlot::movementCost(').replace('CvPlot::movementCost(', 'CvPlot::uncached(')
old=old.replace('getRailRoadMovementCost(', 'originalRouteCost(').replace('m_movementCostCache->get(iResultKeyHash)','-1').replace('m_movementCostCache->set(iResultKeyHash, iResult)','(void)0')
fixture+=old+r'''
unsigned seed=19271;unsigned rnd(){seed=seed*1664525U+1013904223U;return seed>>8;}
int main(){
 for(int i=0;i<4;++i){GC.terrains[i].movement=i+1;GC.features[i].movement=i+1;}
 for(int i=0;i<8;++i){GC.routes[i].movement=10+i*10;GC.routes[i].flat=i+1;GC.routes[i].rail=i>=4;GC.routes[i].sea=i==3;}
 CvPlot from,to;CvUnit u;
 for(int n=0;n<250000;++n){
  option=rnd()%2;GC.hill=rnd()%3;GC.river=rnd()%3;GC.peak=rnd()%4;
  for(int t=0;t<4;++t){teams[t].bridge=rnd()%2;teams[t].fast=rnd()%2;for(int r=0;r<8;++r)teams[t].changes[r]=(rnd()%15)-7;}
  CvPlot*p[2]={&from,&to};
  for(int j=0;j<2;++j){CvPlot&a=*p[j];a.terrain=rnd()%4;a.feature=(rnd()%5)-1;a.team=rnd()%4;a.owner=rnd()%4;a.dir=rnd()%8;a.m_eRouteType=(rnd()%9)-1;a.m_eUnderlyingRoadType=(rnd()%5)-1;
   a.hills=rnd()%3==0;a.peak=rnd()%5==0;a.location=rnd()%13!=0;a.action=rnd()%11!=0;a.revealed=rnd()%7!=0;a.validRoute=rnd()%3!=0;a.river=rnd()%2;}
  u.domain=rnd()%4;u.owner=rnd()%4;u.team=rnd()%4;u.moves=rnd()%20;u.discount=rnd()%6;u.human=rnd()%11==0;u.flat=rnd()%17==0;u.ignore=rnd()%2;u.riverIgnore=rnd()%2;u.hillsDouble=rnd()%2;u.featureDouble=rnd()%2;u.terrainDouble=rnd()%2;
  int expected=to.uncached(&u,&from);assert(to.movementCost(&u,&from)==expected);assert(to.movementCost(&u,&from)==expected);
  if(n%8191==0)cache.clear();
 }
 // Construct distinct complete keys with exactly the same 32-bit FNV hash.
 MovementCostCache::Key a,b; a.data[0]=1;b.data[0]=2;
 // At the second field choose the XOR operand that merges both FNV states.
 unsigned h1=(2166136261U^1U)*16777619U,h2=(2166136261U^2U)*16777619U;
 b.data[1]=static_cast<int>(h1^h2);assert(a.hash()==b.hash()&&!(a==b));
 cache.clear();cache.set(a,40);cache.set(b,100);assert(cache.get(a)==40&&cache.get(b)==100);
 for(int i=0;i<20000;++i){MovementCostCache::Key k;k.data[2]=i;cache.set(k,90+i);}
 assert(cache.get(a)==40&&cache.get(b)==100);cache.clear();assert(cache.get(a)==-1&&cache.get(b)==-1);
 printf("PASS 250000 actual movement cases vs historical uncached arithmetic; repeated hits, dynamic rules/profiles, human bypass, forced identical 32-bit hashes, grow and clear.\n");
}
'''
compile_and_run(fixture,'MovementCostIdentityRegression')
