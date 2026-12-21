"""Compare the original and current landing selectors on ordinary and wrapping maps."""
import subprocess
from NativeRegression import ROOT, compile_and_run, function

path = 'Sources/CvUnitAI.cpp'
signature = 'bool CvUnitAI::AI_paradrop('
original = subprocess.check_output(['git', 'show', 'f9e66d415:' + path], cwd=ROOT).decode('latin1')
current = (ROOT / path).read_text(encoding='latin1')
unit = (ROOT / 'Sources/CvUnit.cpp').read_text(encoding='latin1')
fixture = r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include "DecisionCityValues.h"
#define foreach_(decl, range) for (size_t ix=0; ix<(range).size(); ++ix) for (bool once=true; once;) for (decl=(range)[ix]; once; once=false)
#define FAssert(x) assert(x)
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define AI_PERF_SCOPE(x)
#define AI_PERF_COUNT(x,y)
typedef int PlayerTypes;
typedef int TeamTypes;
enum {NO_PLAYER=-1, NO_BONUS=-1, NO_TEAM=-1, PUF_isParadrop=1, MISSION_PARADROP=2, UNITAI_PARADROP=3, MAX_PLAYERS=4, MAX_TEAMS=4};
enum {DOMAIN_AIR=0, DOMAIN_LAND=1, ACTIVITY_INTERCEPT=1};
struct CvUnitAI;
struct CvPlot;
struct CvCity {
 int owner;
 int getOwner() const { return owner; }
};
static long eligibilityChecks, probabilityReads, distanceChecks, indexWarms, originCounts;
struct InterceptorGroup { int getActivityType() const { return ACTIVITY_INTERCEPT; } };
struct CvUnit {
 int x,y,interception;
 const InterceptorGroup* getGroup() const { static InterceptorGroup group;return &group; }
 int getX() const {return x;} int getY() const {return y;}
 int airRange() const { return 0; }
 int currInterceptionProbability() const { ++probabilityReads;return interception; }
 bool canAirDefend() const { ++eligibilityChecks;return true; }
 bool isMadeInterception() const { return false; }
 bool isInvisible(int team,bool,bool) const {return team==0;}
 bool isEnemy(int team,const CvPlot*,const CvUnit*) const {return team>0;}
 int getDomainType() const {return DOMAIN_LAND;}
 bool hasMoved() const {return false;}
 CvUnit* bestInterceptor(const CvPlot*) const;
};
struct CvPlot {
 int x,y,owner,bonus,defense,odds,defenders,attackers;
 bool legal,intercept;
 CvCity* city;
 mutable std::vector<const CvPlot*> near;
 int getX() const { return x; }
 int getY() const { return y; }
 int getTeam() const { return owner; }
 int getOwner() const { return owner; }
 int getNonObsoleteBonusType(int) const { return bonus; }
 int getBonusType() const { return bonus; }
 int getNumVisiblePotentialEnemyDefenders(const CvUnitAI*) const { return defenders; }
 int defenseModifier(int,bool) const { return defense; }
 int plotCount(int,int,int,void*,int) const { ++originCounts;return 2; }
 const CvCity* getPlotCity() const { return city; }
 const std::vector<const CvPlot*>& rect(int,int) const;
};
struct CvMap {
 int width,height;
 bool wrapX,wrapY;
 std::vector<CvPlot> plots;
 bool isWrapX() const { return wrapX; }
 bool isWrapY() const { return wrapY; }
 int getType() const { return 0; }
 int getGridWidth() const { return width; }
 int getGridHeight() const { return height; }
 int numPlots() const {return (int)plots.size();}
 int plotNum(int x,int y) const {return y*width+x;}
 const CvPlot* plotByIndex(int index) const { return &plots[index]; }
 const CvPlot* plot(int x,int y) const {
  if (wrapX) x=(x%width+width)%width;
  if (wrapY) y=(y%height+height)%height;
  return x>=0 && x<width && y>=0 && y<height ? &plots[y*width+x] : NULL;
 }
} map;
struct Globals { const CvMap& getMap() const { return map; } } GC;
static const CvPlot* origin;
static long scanned, checks, cityEvals;
const std::vector<const CvPlot*>& CvPlot::rect(int sx,int sy) const {
 if (!near.empty()) return near;
 for(int dx=-sx; dx<=sx; ++dx)
  for(int dy=-sy; dy<=sy; ++dy) {
   const CvPlot* p=map.plot(x+dx,y+dy);
   if(p) near.push_back(p);
  }
 if(this==origin) scanned+=(long)near.size();
 return near;
}
int plotDistance(int x,int y,int a,int b) {
 ++distanceChecks;
 int dx=std::abs(x-a),dy=std::abs(y-b);
 if(map.wrapX) dx=std::min(dx,map.width-dx);
 if(map.wrapY) dy=std::min(dy,map.height-dy);
 return std::max(dx,dy)+std::min(dx,dy)/2;
}
struct CvPlayer {
 int team,paratroopers;
 mutable bool ready;
 std::vector<int> owned;
 std::vector<CvUnit*> interceptors;
 bool isAlive() const {return true;}
 const std::vector<CvUnit*>& getAirInterceptionCandidates() const {return interceptors;}
 int getTeam() const { return team; }
 int AI_totalUnitAIs(int role) const {assert(role==UNITAI_PARADROP);return paratroopers;}
 const std::vector<int>* cachedOwnedPlotIndices(int) const { return ready ? &owned : NULL; }
 const std::vector<int>& getOwnedPlotIndices() const {assert(!ready);++indexWarms;ready=true;return owned;}
 int AI_adjacentPotentialAttackers(const CvPlot* p,bool) const { return p->attackers; }
 int AI_bonusVal(int bonus) const { return bonus; }
} players[MAX_PLAYERS];
#define GET_PLAYER(x) players[x]
NATIVE_INTERCEPTOR
#include "AirInterceptionCandidates.h"
bool isPotentialEnemy(int, int other) { return other>0 && other!=3; }
struct UnitInfo { bool hostile; bool isAlwaysHostile() const { return hostile; } };
struct Group {
 int n;
 const CvPlot* target;
 int getNumUnits() const { return n; }
 void pushMission(int type,int x,int y) { assert(type==MISSION_PARADROP);target=map.plot(x,y); }
};
struct CvUnitAI : CvUnit {
 Group group;
 int drop, speed;
 bool ready, suicide;
 UnitInfo info;
 int hiddenNationality;
 const UnitInfo& getUnitInfo() const { return info; }
 int getHiddenNationalityCount() const { return hiddenNationality; }
 Group* getGroup() { return &group; }
 const CvPlot* plot() const { return origin; }
 int getX() const { return origin->x; }
 int getY() const { return origin->y; }
 int getTeam() const { return 0; }
 int getOwner() const { return 0; }
 int getDropRange() const { return drop; }
 bool canParadrop(const CvPlot*) const { return ready; }
 int AI_searchRange(int n) const { return (n+1)*(speed+1); }
 bool isPotentialEnemy(int team,const CvPlot*) const {
  return ::isPotentialEnemy(getTeam(),team) || (team==3 && (info.hostile || hiddenNationality));
 }
 bool canParadropAt(const CvPlot* from,int x,int y) const {
  ++checks;
  const CvPlot* p=map.plot(x,y);
  return from!=p && p->legal && plotDistance(from->x,from->y,x,y)<=drop;
 }
 int AI_attackOdds(const CvPlot* p,bool) { ++cityEvals; return p->odds; }
 bool ignoreBuildingDefense() const { return false; }
 bool isSuicide() const { return suicide; }
 int evasionProbability() const { return 25; }
 bool before(int);
 bool after(int);
};
SPATIAL
ORIGINAL
CURRENT
unsigned seed=41;
unsigned draw(unsigned n) { seed=1664525U*seed+1013904223U;return (seed>>8)%n; }
int main() {
 long oldScans=0,newScans=0,oldChecks=0,newChecks=0,oldCities=0,newCities=0;
 long oldEligibility=0,newEligibility=0,oldProbabilities=0,newProbabilities=0;
 long oldDistances=0,newDistances=0,oldOriginCounts=0,newOriginCounts=0;
 for(int t=0;t<6000;++t) {
  map.width=1+draw(23);map.height=1+draw(23);
  map.wrapX=draw(2)!=0;map.wrapY=draw(2)!=0;
  map.plots.clear();map.plots.resize(map.width*map.height);
  std::vector<CvCity> cities(map.plots.size());
  std::vector<CvUnit> defenders(map.plots.size());
  for(int k=0;k<MAX_PLAYERS;++k) {
   players[k].team=k; players[k].paratroopers=t%2==0?300:1; players[k].ready=t%13!=0; players[k].owned.clear(); players[k].interceptors.clear();
  }
  for(int k=0;k<(int)map.plots.size();++k) {
   CvPlot& p=map.plots[k];
   p.x=k%map.width;p.y=k/map.width;p.owner=(int)draw(5)-1;
   if(t%10==0) p.owner=0;
   if(p.owner>=0) players[p.owner].owned.push_back(k);
   p.bonus=draw(3)==0 ? 10+(int)draw(10) : NO_BONUS;
   p.defense=draw(5);p.odds=50+(int)draw(3);p.defenders=draw(3);p.attackers=draw(3);
   p.legal=draw(4)!=0;p.intercept=draw(5)==0;
   if(p.intercept && p.owner>0) {
    CvUnit& defender=defenders[k];defender.x=p.x;defender.y=p.y;defender.interception=k%3*35;
    players[p.owner].interceptors.push_back(&defender);
   }
   cities[k].owner=p.owner;p.city=draw(6)==0 ? &cities[k] : NULL;
  }
  origin=&map.plots[draw((unsigned)map.plots.size())];
  const int searchX=draw(12),searchY=draw(12),drop=1+draw(12);
  for(int owner=0;owner<MAX_PLAYERS;++owner){
   bool expected=false;
   for(int x=-searchX;x<=searchX&&!expected;++x)for(int y=-searchY;y<=searchY;++y){
    const CvPlot* p=map.plot(origin->x+x,origin->y+y);
    if(p&&p!=origin&&p->owner==owner&&plotDistance(origin->x,origin->y,p->x,p->y)<=drop){expected=true;break;}
   }
   assert(hasOwnedPlotInDropRange(map,players[owner].owned,*origin,searchX,searchY,drop)==expected);
  }
  CvUnitAI a;
  a.x=a.y=a.interception=0;
  a.group.n=draw(12)==0 ? 2 : 1;
  a.group.target=NULL;
  a.drop=1+draw(5);a.speed=1+draw(3);a.ready=draw(10)!=0;a.suicide=draw(3)==0;
  a.info.hostile=draw(5)==0;a.hiddenNationality=draw(7)==0;
  CvUnitAI b=a;
  int requested=1+draw(6);
  scanned=checks=cityEvals=eligibilityChecks=probabilityReads=distanceChecks=originCounts=0;
  bool expected=a.before(requested);
  oldOriginCounts+=originCounts;
  long cs=scanned,cc=checks,ce=cityEvals;
  oldEligibility+=eligibilityChecks;oldProbabilities+=probabilityReads;
  oldDistances+=distanceChecks;
  for(size_t i=0;i<map.plots.size();++i)map.plots[i].near.clear();
  scanned=checks=cityEvals=eligibilityChecks=probabilityReads=distanceChecks=originCounts=0;
  assert(b.after(requested)==expected && a.group.target==b.group.target);
  assert(originCounts==(cityEvals>0?1:0));newOriginCounts+=originCounts;
  assert(scanned<=cs && checks<=cc && cityEvals<=ce);
  if(t%10==0 && t%13!=0 && !a.info.hostile && !a.hiddenNationality) assert(scanned==0);
  oldScans+=cs;newScans+=scanned;oldChecks+=cc;newChecks+=checks;oldCities+=ce;newCities+=cityEvals;
  newEligibility+=eligibilityChecks;newProbabilities+=probabilityReads;
  newDistances+=distanceChecks;
 }
 assert(newScans<oldScans && newChecks==oldChecks && newCities==oldCities);
 assert(newEligibility==oldEligibility && newProbabilities==oldProbabilities && newDistances<oldDistances);

 map.width=128;map.height=64;map.wrapX=map.wrapY=false;
 map.plots.clear();map.plots.resize(map.width*map.height);
 for(int i=0;i<map.numPlots();++i){map.plots[i].x=i%map.width;map.plots[i].y=i/map.width;map.plots[i].owner=0;}
 origin=&map.plots[0];
 for(int k=0;k<MAX_PLAYERS;++k){players[k].ready=true;players[k].owned.clear();players[k].interceptors.clear();}
 players[1].owned.push_back(map.numPlots()-1);map.plots.back().owner=1;players[1].ready=false;
 CvUnitAI a;
 a.x=a.y=a.interception=0;a.group.n=1;a.group.target=NULL;a.ready=true;a.suicide=false;
 a.info.hostile=false;a.hiddenNationality=0;a.drop=12;a.speed=4;
 players[0].paratroopers=1;scanned=indexWarms=0;
 assert(!a.after(4)&&scanned>0&&indexWarms==0);
 map.plots[0].near.clear();players[0].paratroopers=300;scanned=0;
 assert(!a.after(4)&&scanned==0&&indexWarms==1);
 assert(!a.after(4)&&scanned==0&&indexWarms==1);
 assert(newOriginCounts<oldOriginCounts);
 printf("PASS 24000 exact wrapped/nonwrapped spatial queries and 6000 unchanged paradrop choices; scanned plots %ld -> %ld, distances %ld -> %ld, stack counts %ld -> %ld; cold fallback and one warm confirmed\n",
        oldScans,newScans,oldDistances,newDistances,oldOriginCounts,newOriginCounts);
}
'''
compile_and_run(fixture.replace('NATIVE_INTERCEPTOR', function(unit, 'CvUnit* CvUnit::bestInterceptor('))
                .replace('SPATIAL', function(current, 'static bool hasOwnedPlotInDropRange('))
                .replace('ORIGINAL', function(original, signature).replace('::AI_paradrop(', '::before('))
                .replace('CURRENT', function(current, signature).replace('::AI_paradrop(', '::after(')),
                'paradrop_decision')
