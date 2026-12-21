"""Compare real legacy/new culture relaxation, including every update in order."""
from NativeRegression import ROOT, compile_and_run, function
import subprocess

BASE = '6f2111c4967f0c14ab2abbd0e2ac475e85c01661'
new = (ROOT/'Sources/CvCity.cpp').read_text('latin1')
old = subprocess.check_output(['git','show',BASE+':Sources/CvCity.cpp'],cwd=ROOT).decode('latin1')
signatures = ['int CvCity::cultureDistance(', 'void CvCity::recalculateCultureDistances(', 'int CvCity::calculateCultureDistance(']
bodies = []
for text, cls in [(old,'Before'),(new,'After')]:
    for sig in signatures:
        body = function(text,sig).replace('CvCity::',cls+'::')
        body = body.replace('const int iNewValue = calculateCultureDistance(plotX, iMaxDistance);',
            'const int iNewValue = calculateCultureDistance(plotX, iMaxDistance); trace.push_back(std::make_pair(plotX->id, iNewValue));')
        body = body.replace('const int iNewValue = calculateCultureDistance(plotX, iMaxDistance, &workspace);',
            'const int iNewValue = calculateCultureDistance(plotX, iMaxDistance, &workspace); trace.push_back(std::make_pair(plotX->id, iNewValue));')
        bodies.append(body)
bodies.append(function(new, 'int CvCity::cultureTerrainDistance(').replace('CvCity::','After::'))
bodies.append(function(new, 'std::vector<int> CvCity::cultureDistanceInputs(').replace('CvCity::','After::'))
bodies.append(function(new, 'void CvCity::clearCultureDistanceCache(').replace('CvCity::','After::'))
for code, cls in [(subprocess.check_output(['git','show','e98f8d094:Sources/CvCity.cpp'],cwd=ROOT).decode('latin1'),'Before'),(new,'After')]:
    bodies.append(function(code,'void CvCity::doPlotCulture(').replace('CvCity::',cls+'::').replace('CvPlot* plotX','const CvPlot* plotX'))
workspace = new[new.index('namespace\n{\n    struct CultureDistancePool'):new.index('void CvCity::recalculateCultureDistances(')]
source = r'''
#include <vector>
#include <map>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#include <intrin.h>
#include "DenseCultureDistances.h"
typedef long LONG;
#define InterlockedCompareExchange _InterlockedCompareExchange
#define InterlockedExchange _InterlockedExchange
#define PROFILE_FUNC()
#define foreach_(decl,range) for(decl:range)
int limitHits=0;
#define FAssertMsg(c,msg) do{if(!(c))++limitHits;}while(0)
#define FAssert(c) assert(c)
#define FASSERT_BOUNDS(a,b,c) assert((c)>=(a)&&(c)<(b))
enum {MAX_INT=INT_MAX,NO_BONUS=-1,NO_FEATURE=-1,NO_IMPROVEMENT=-1,NO_ROUTE=-1,
 GAMEOPTION_CULTURE_REALISTIC_SPREAD, GAMEOPTION_CULTURE_MIN_CITY_BORDER,GAMEOPTION_CULTURE_1_CITY_TILE_FOUNDING};
enum {NUM_DIRECTION_TYPES=8,MAX_PLAYERS=3};typedef int DirectionTypes;
std::vector<std::pair<int,int> > cultureEvents;
typedef int PlayerTypes;typedef int TerrainTypes;typedef int RouteTypes;typedef int FeatureTypes;
unsigned seed=37;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
struct CvMap;
struct CvPlot {
 int id,x,y,terrain,feature,improvement,route,owner;bool water,city,bonus,peak,hill,fresh,landNear,influence[3],rivers[8];CvMap* map;
 int getX()const{return x;}int getY()const{return y;}bool isWater()const{return water;}bool isCity()const{return city;}
 int getBonusType(int)const{return bonus?0:NO_BONUS;}int getTerrainType()const{return terrain;}int getFeatureType()const{return feature;}
 int getImprovementType()const{return improvement;}int getRouteType()const{return route;}int getOwner()const{return owner;}
 bool isAsPeak()const{return peak;}bool isHills()const{return hill;}bool isFreshWater()const{return fresh;}bool isAdjacentToLand()const{return landNear;}
 bool isInCultureRangeOfCityByPlayer(int p)const{return p>=0 && influence[p];}bool isRiverCrossing(int d)const{return rivers[d];}
 bool isPotentialCityWorkForArea(int)const{return true;}
 void changeCulture(int,int amount,bool)const{cultureEvents.push_back(std::make_pair(id,amount));}
 void setInCultureRangeOfCityByPlayer(int p)const{const_cast<CvPlot*>(this)->influence[p]=true;}
 typedef std::vector<const CvPlot*> adjacent_range;
 adjacent_range adjacent()const;adjacent_range cardinalDirectionAdjacent()const;adjacent_range rect(int,int)const;
};
struct CvMap {
 int w,h;bool wrapX,wrapY;std::vector<CvPlot> plots;
 int numPlots()const{return w*h;}int plotNum(int x,int y)const{return y*w+x;}
 const CvPlot* plotByIndex(int id)const{return id>=0&&id<numPlots()?&plots[id]:0;}
 const CvPlot* at(int x,int y)const{
  if(wrapX)x=(x%w+w)%w;if(wrapY)y=(y%h+h)%h;
  return x<0||y<0||x>=w||y>=h?0:&plots[plotNum(x,y)];}
} world;
CvPlot::adjacent_range CvPlot::rect(int rx,int ry)const{adjacent_range r;for(int dx=-rx;dx<=rx;++dx)for(int dy=-ry;dy<=ry;++dy)if(const CvPlot*p=map->at(x+dx,y+dy))r.push_back(p);return r;}
CvPlot::adjacent_range CvPlot::adjacent()const{adjacent_range r;for(int dx=-1;dx<=1;++dx)for(int dy=-1;dy<=1;++dy)if(dx||dy)if(const CvPlot*p=map->at(x+dx,y+dy))r.push_back(p);return r;}
CvPlot::adjacent_range CvPlot::cardinalDirectionAdjacent()const{adjacent_range r;const int dx[]={0,1,0,-1},dy[]={1,0,-1,0};for(int i=0;i<4;++i)if(const CvPlot*p=map->at(x+dx[i],y+dy[i]))r.push_back(p);return r;}
int plotDistance(int x,int y,int tx,int ty){int dx=abs(tx-x),dy=abs(ty-y);if(world.wrapX)dx=std::min(dx,world.w-dx);if(world.wrapY)dy=std::min(dy,world.h-dy);return std::max(dx,dy);}
int directionXY(const CvPlot*a,const CvPlot*b){int dx=b->x-a->x,dy=b->y-a->y;return (dx>0?1:dx<0?2:0)+(dy>0?3:dy<0?5:0);}
struct CvTeam {bool fast,pass,found,water[3],optics,farm,bridge,river;
 bool isMoveFastPeaks()const{return fast;}bool isCanPassPeaks()const{return pass;}bool isCanFoundOnPeaks()const{return found;}
 bool isTerrainTrade(int t)const{return water[t];}bool isExtraWaterSeeFrom()const{return optics;}bool isCanFarmDesert()const{return farm;}
 bool isBridgeBuilding()const{return bridge;}bool isRiverTrade()const{return river;}}team;
#define GET_TEAM(x) team
struct Info {int cost,value;bool ignore;int getLevel()const{return value;}int getCultureDistance()const{return cost;}int getValue()const{return value;}bool isIgnoreTerrainCulture()const{return ignore;}};
typedef Info CvFeatureInfo;
struct Game {bool realistic,minBorder,oneTile;bool isOption(int i)const{return i==GAMEOPTION_CULTURE_REALISTIC_SPREAD?realistic:i==GAMEOPTION_CULTURE_MIN_CITY_BORDER?minBorder:oneTile;}}game;
struct Globals {Info terrain[3],features[3],routes[5];Game&getGame(){return game;}CvMap&getMap(){return world;}
 Info getCultureLevelInfo(int v)const{Info i;i.value=v;return i;}
 const Info&getTerrainInfo(int i)const{return terrain[i];}const Info&getFeatureInfo(int i)const{return features[i];}const Info&getRouteInfo(int i)const{return routes[i];}
 int getTERRAIN_PEAK()const{return 2;}int getTERRAIN_HILL()const{return 1;}}GC;
WORKSPACE
struct State {
 const CvPlot* origin;int level;mutable std::map<const CvPlot*,int>m_aCultureDistances;mutable std::vector<int>m_cultureDistanceInputs;
 const CvPlot*plot()const{return origin;}int getX()const{return origin->x;}int getY()const{return origin->y;}
 int area()const{return 0;}static int cultureDistanceDropoff(int rate,int level,int distance){return rate+level-distance;}
 int getTeam()const{return 0;}int getOwner()const{return 0;}int getCultureLevel()const{return level;}
};
std::vector<std::pair<int,int> >trace;
struct Before:State{void doPlotCulture(int,int);void clearCultureDistanceCache(){m_aCultureDistances.clear();}int cultureDistance(const CvPlot&)const;void recalculateCultureDistances(int)const;int calculateCultureDistance(const CvPlot*,int)const;};
struct After:State{void doPlotCulture(int,int);int cultureTerrainDistance(const CvPlot*)const;std::vector<int>cultureDistanceInputs(int)const;void clearCultureDistanceCache();int cultureDistance(const CvPlot&)const;void recalculateCultureDistances(int)const;int calculateCultureDistance(const CvPlot*,int,CultureDistanceWorkspace* =0)const;};
BODIES
int main(){long comparisons=0,updates=0,reused=0,rebuilt=0;
 for(int test=0;test<5000;++test){
  world.w=1+rnd(13);world.h=1+rnd(12);world.wrapX=rnd(2)!=0;world.wrapY=rnd(2)!=0;world.plots.resize(world.numPlots());
  game.realistic=true;game.minBorder=rnd(2)!=0;game.oneTile=rnd(2)!=0;
  team.fast=rnd(2);team.pass=rnd(2);team.found=rnd(2);team.optics=rnd(2);team.farm=rnd(2);team.bridge=rnd(2);team.river=rnd(2);
  for(int i=0;i<3;++i){GC.terrain[i].cost=rnd(7);GC.features[i].cost=rnd(5);GC.features[i].ignore=rnd(4)==0;team.water[i]=rnd(2);}
  for(int i=0;i<5;++i)GC.routes[i].value=i;
  for(int i=0;i<world.numPlots();++i){CvPlot&p=world.plots[i];p.id=i;p.x=i%world.w;p.y=i/world.w;p.map=&world;
   p.terrain=rnd(3);p.feature=rnd(4)-1;p.improvement=rnd(3)-1;p.route=rnd(6)-1;p.owner=rnd(4)-1;
   p.water=rnd(3)==0;p.city=rnd(12)==0;p.bonus=rnd(6)==0;p.peak=rnd(8)==0;p.hill=rnd(3)==0;p.fresh=rnd(2);p.landNear=rnd(2);
   for(int j=0;j<3;++j)p.influence[j]=rnd(2);for(int j=0;j<8;++j)p.rivers[j]=rnd(2);}
  Before a;After b;a.origin=world.plotByIndex(rnd(world.numPlots()));a.level=rnd(7);static_cast<State&>(b)=a;
  // Include pre-existing zero/MAX_INT/finite seeds, and calls without a clear.
  if(test%3==0)for(int i=0;i<world.numPlots();++i)if(rnd(5)==0)a.m_aCultureDistances[world.plotByIndex(i)]=rnd(4)==0?MAX_INT:rnd(12);
  b.m_aCultureDistances=a.m_aCultureDistances;
  trace.clear();limitHits=0;a.recalculateCultureDistances(a.level);std::vector<std::pair<int,int> >expected=trace;int expectedLimits=limitHits;
  trace.clear();limitHits=0;b.recalculateCultureDistances(b.level);
  assert(trace==expected);assert(limitHits==expectedLimits);assert(a.m_aCultureDistances==b.m_aCultureDistances);updates+=trace.size();++comparisons;
  for(int i=0;i<world.numPlots();++i){const CvPlot*p=world.plotByIndex(i);assert(a.cultureDistance(*p)==b.cultureDistance(*p));assert(a.m_aCultureDistances==b.m_aCultureDistances);++comparisons;}
  assert(cultureDistancePool.busy==0);
  a.m_aCultureDistances.clear();b.clearCultureDistanceCache();
  for(int turn=0;turn<12;++turn){
   // Some turns have no edit; others alter each family of effective inputs.
   CvPlot& p=world.plots[rnd(world.numPlots())];
   if(turn%3==1){switch(test%10){
    case 0:p.route=rnd(6)-1;break;case 1:p.feature=rnd(4)-1;break;
    case 2:p.water=!p.water;break;case 3:p.city=!p.city;break;
    case 4:p.bonus=!p.bonus;break;case 5:p.fresh=!p.fresh;break;
    case 6:p.rivers[rnd(8)]=!p.rivers[rnd(8)];break;
    case 7:team.bridge=!team.bridge;break;case 8:team.water[rnd(3)]=rnd(2);break;
    case 9:a.level=b.level=rnd(7);break;}}
   const std::vector<CvPlot> saved=world.plots;
   cultureEvents.clear();trace.clear();a.doPlotCulture(0,37);
   const std::vector<std::pair<int,int> >expectedEvents=cultureEvents;
   const std::vector<CvPlot> after=world.plots;
   world.plots=saved;
   cultureEvents.clear();trace.clear();b.doPlotCulture(0,37);
   assert(cultureEvents==expectedEvents);assert(a.m_aCultureDistances==b.m_aCultureDistances);
   for(int i=0;i<world.numPlots();++i)for(int j=0;j<3;++j)assert(world.plots[i].influence[j]==after[i].influence[j]);
   if(trace.empty())++reused;else ++rebuilt;
   // A query between passes can expand/reseed the map; it must cancel reuse.
   if(turn==7){a.cultureDistance(*world.plotByIndex(0));b.cultureDistance(*world.plotByIndex(0));}
   if(turn==10){a.m_aCultureDistances.clear();b.clearCultureDistanceCache();}
   ++comparisons;
  }
 }
 // A nested borrower must not overwrite the busy shared scratch. Foreign
 // plots at the same coordinates must keep distinct map keys.
 std::map<const CvPlot*,int>a,b;const CvPlot*p=world.plotByIndex(0);CvPlot foreign=*p;
 {CultureDistanceWorkspace outer(a,world);outer.value(p)=37;outer.value(&foreign)=91;
  {CultureDistanceWorkspace inner(b,world);inner.value(p)=72;}
  assert(outer.value(p)==37);assert(cultureDistancePool.busy==1);}
 assert(a[p]==37&&a[&foreign]==91&&b[p]==72&&cultureDistancePool.busy==0);
 assert(reused>5000);printf("Cross-turn cache: %ld reused / %ld rebuilt passes, exact per-plot culture events and map entries after edits and external queries\n",reused,rebuilt);
 printf("PASS culture: %ld map/query comparisons, %ld identical ordered relaxation updates; 5000 terrain/feature/route/team cases; tiny wrapped maps, all border modes, prior seeds, missing queries, reuse and nested/foreign-map fallback\n",comparisons,updates);
}
'''
source=source.replace('WORKSPACE',workspace).replace('BODIES','\n'.join(bodies))
if __name__=='__main__':compile_and_run(source,'culture_distance_buffer')
