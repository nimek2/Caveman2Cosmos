"""Compile the production component cache, engine adapter and permission rules."""
from NativeRegression import ROOT, function, compile_and_run

cpp=(ROOT/'Sources/ReadOnlyUnitPathFilter.cpp').read_text(encoding='latin1')
adapter=cpp[cpp.index('namespace ReadOnlyUnitPathFilter {'):]
permission=function((ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1'),
                    'bool CvUnit::canEnterTerritory(')
source=r'''
#include <cassert>
#include <cstdio>
#include <climits>
#include <vector>
#include <string>
#include "ReadOnlyLandReachability.h"
#include "ReadOnlyPathFailures.h"
#include "ReadOnlyPathFailurePhase.h"
#include "ReadOnlyUnitPathFilter.h"
#define AI_PERF_SCOPE(x)
#define AI_PERF_COUNT(x,y) do{}while(0)
typedef int TeamTypes;
enum{MAX_TEAMS=4,NO_TEAM=-1,DOMAIN_LAND=0,DOMAIN_SEA=1,
 MOVE_SAFE_TERRITORY=1,MOVE_OUR_TERRITORY=2,MOVE_NO_ENEMY_TERRITORY=4,MOVE_THROUGH_ENEMY=8};
struct Team {bool alive,ready[4],open[4],limited[4],friendly[4],war[4];
 bool isFriendlyTerritory(int t)const{return friendly[t];}bool isOpenBorders(int t)const{return open[t];}
 bool isLimitedBorders(int t)const{return limited[t];}bool isAlive()const{return alive;}
 bool AI_isSneakAttackReady(int t)const{return ready[t];}} teams[4];
#define GET_TEAM(t) teams[t]
bool atWar(int a,int b){return teams[a].war[b];}
struct CvPlot{int x,y,team;bool water,tunnel,city,extra;
 int getX()const{return x;}int getY()const{return y;}int getTeam()const{return team;}
 bool isOwned()const{return team!=NO_TEAM;}bool isWater()const{return water;}
 bool isSeaTunnel()const{return tunnel;}bool isCity()const{return city;}};
struct CvMap {int w,h;bool wrap;std::vector<CvPlot>plots;
 CvMap(int a,int b):w(a),h(b),wrap(false),plots(a*b){for(int i=0;i<a*b;++i){plots[i].x=i%a;plots[i].y=i/a;plots[i].team=NO_TEAM;plots[i].water=plots[i].tunnel=plots[i].city=plots[i].extra=false;}}
 int numPlots()const{return w*h;}int plotNum(int x,int y)const{return y*w+x;}
 const CvPlot*plotByIndex(int i)const{return &plots[i];}
 const CvPlot*plot(int x,int y)const{return x>=0&&x<w&&y>=0&&y<h?&plots[y*w+x]:NULL;}
 const CvPlot*pathAdjacentPlot(const CvPlot*p,int d)const{int dx[]={0,1,1,1,0,-1,-1,-1},dy[]={-1,-1,0,1,1,1,0,-1};int x=p->x+dx[d],y=p->y+dy[d];if(wrap)x=(x+w)%w;return plot(x,y);}};
struct Globals{CvMap*map;bool waterCities;CvMap&getMap()const{return *map;}int getLAND_UNITS_CAN_ATTACK_WATER_CITIES()const{return waterCities;}}GC;
struct CvUnit;
struct Group{CvUnit*head;int id,count;int getHeadTeam()const;CvUnit*getHeadUnit()const{return head;}int getNumUnits()const{return count;}int getID()const{return id;}};
struct CvUnit{int team,domain,id,traits;bool human,allTerrain,cargo;const CvPlot*position;Group*group;mutable int calls,publications;
 CvUnit():team(0),domain(DOMAIN_LAND),id(1),traits(0),human(false),allTerrain(false),cargo(false),position(NULL),group(NULL),calls(0),publications(0){}
 int getID()const{return id;}int getTeam()const{return team;}int getDomainType()const{return domain;}
 bool isHuman()const{return human;}bool canMoveAllTerrain()const{return allTerrain;}bool isCargo()const{return cargo;}
 Group*getGroup()const{return group;}const CvPlot*plot()const{return position;}int getX()const{return position->x;}int getY()const{return position->y;}
 bool isEnemy(int t)const{return teams[team].war[t];}bool isRivalTerritory()const{return traits&1;}
 bool alwaysInvisible()const{return traits&2;}bool isHiddenNationality()const{return traits&4;}
 bool isOnlyDefensive()const{return traits&8;}bool canFight()const{return !(traits&16);}bool isPassage()const{return traits&32;}
 bool canEnterTerritory(TeamTypes,bool)const;
 bool generatePath(const CvPlot*,int,bool,int*,int=-1,int=-1)const;
};
int Group::getHeadTeam()const{return head->team;}
int stepDistance(int x,int y,int a,int b){int dx=abs(x-a);if(GC.map->wrap)dx=std::min(dx,GC.map->w-dx);return std::max(dx,abs(y-b));}
'''+permission+r'''
// Independent narrower step graph: includes native permission rules, plus
// extra terrain/danger obstacles intentionally absent from the optimistic map.
bool nativeAllows(const CvUnit&u,const CvPlot&p,int f){
 if((f&MOVE_SAFE_TERRITORY)&&p.isOwned()&&p.team!=u.team)return false;
 if((f&MOVE_OUR_TERRITORY)&&p.team!=u.team)return false;
 if((f&MOVE_NO_ENEMY_TERRITORY)&&p.isOwned()&&atWar(p.team,u.team))return false;
 if(p.isOwned()&&!u.canEnterTerritory(p.team,false)&&!teams[u.team].ready[p.team])return false;
 if(u.domain==DOMAIN_LAND&&p.water&&!u.allTerrain&&!p.tunnel&&!(p.city&&GC.waterCities))return false;
 return !p.extra;
}
bool CvUnit::generatePath(const CvPlot*target,int f,bool,int*turns,int limit,int)const{
 ++calls;CvMap&m=GC.getMap();int start=m.plotNum(getX(),getY()),end=m.plotNum(target->x,target->y);
 std::vector<int>distance(m.numPlots(),-1),queue(1,start);distance[start]=0;
 for(unsigned h=0;h<queue.size();++h){int p=queue[h];if(p==end){if(turns)*turns=distance[p];++publications;return true;}
  if(limit>=0&&distance[p]>=limit)continue;
  for(int d=0;d<8;++d){const CvPlot*n=m.pathAdjacentPlot(m.plotByIndex(p),d);if(!n)continue;int i=m.plotNum(n->x,n->y);if(distance[i]>=0)continue;
   if(i!=end&&!nativeAllows(*this,*n,f))continue;distance[i]=distance[p]+1;queue.push_back(i);}}
 if(turns)*turns=INT_MAX;return false;
}
'''+adapter+r'''
bool warmed(const CvUnit*u,const CvPlot*t,int f,ReadOnlyLandReachability&c){bool result=true;for(int i=0;i<9;++i)result=ReadOnlyUnitPathFilter::couldConnect(u,t,f,c);return result;}
unsigned seed=741911;unsigned rnd(unsigned n){seed=1664525*seed+1013904223;return(seed>>8)%n;}
void resetTeams(){for(int a=0;a<4;++a){teams[a].alive=true;for(int b=0;b<4;++b){teams[a].ready[b]=teams[a].open[b]=teams[a].limited[b]=teams[a].war[b]=false;teams[a].friendly[b]=a==b;}}}
int main(){long checks=0;resetTeams();
 ReadOnlyLandReachability threshold;
 for(int i=0;i<8;++i)assert(!threshold.shouldFilterQuery());
 assert(threshold.shouldFilterQuery());threshold.clear();assert(!threshold.shouldFilterQuery());
 for(int world=0;world<1000;++world){CvMap map(7+rnd(7),5+rnd(5));GC.map=&map;GC.waterCities=world%2!=0;map.wrap=world%3==0;
  for(int a=0;a<4;++a)for(int b=0;b<4;++b)if(a!=b){teams[a].ready[b]=rnd(4)==0;teams[a].war[b]=rnd(5)==0;teams[a].open[b]=rnd(3)==0;teams[a].limited[b]=rnd(3)==0;}
  for(int i=0;i<map.numPlots();++i){CvPlot&p=map.plots[i];p.team=(int)rnd(5)-1;p.water=rnd(6)==0;p.tunnel=p.water&&rnd(3)==0;p.city=p.water&&rnd(3)==0;p.extra=rnd(4)==0;}
  CvUnit unit;Group group={&unit,1,1};unit.group=&group;ReadOnlyLandReachability cache;
  for(int q=0;q<100;++q){unit.team=rnd(4);unit.traits=rnd(64);unit.position=&map.plots[rnd(map.numPlots())];const CvPlot*target=&map.plots[rnd(map.numPlots())];int flags=rnd(8),turns;
   bool actual=unit.generatePath(target,flags,true,&turns,-1);
   bool possible=ReadOnlyUnitPathFilter::couldConnect(&unit,target,flags,cache);assert(!actual||possible);++checks;
   int publications=unit.publications;bool selected=ReadOnlyUnitPathFilter::path(&unit,target,flags,&turns,-1,cache);assert(actual==selected);assert(unit.publications==publications+(actual?1:0));
  }
 }
 CvMap map(9,3);GC.map=&map;GC.waterCities=false;resetTeams();for(int y=0;y<3;++y)map.plots[y*9+4].team=1;
 CvUnit unit;Group group={&unit,1,1};unit.group=&group;unit.position=&map.plots[10];const CvPlot*target=&map.plots[16];ReadOnlyLandReachability cache;
 assert(!warmed(&unit,target,0,cache));
 // A plan against another state never opens this border. Only a READY plan
 // against the actual blocker, open/limited borders or unit rights can do so.
 teams[0].ready[2]=true;assert(!warmed(&unit,target,0,cache));
 teams[0].ready[1]=true;assert(warmed(&unit,target,0,cache));
 teams[0].war[1]=teams[1].war[0]=true;assert(warmed(&unit,target,0,cache));
 assert(!warmed(&unit,target,MOVE_NO_ENEMY_TERRITORY,cache));
 resetTeams();teams[0].limited[1]=true;unit.traits=8;assert(warmed(&unit,target,0,cache));unit.traits=0;assert(!warmed(&unit,target,0,cache));
 teams[0].open[1]=true;assert(warmed(&unit,target,0,cache));assert(!warmed(&unit,target,MOVE_SAFE_TERRITORY,cache));
 resetTeams();unit.human=true;assert(warmed(&unit,target,0,cache));unit.human=false;unit.allTerrain=true;assert(warmed(&unit,target,0,cache));unit.allTerrain=false;
 unit.cargo=true;assert(warmed(&unit,target,0,cache));unit.cargo=false;unit.domain=DOMAIN_SEA;assert(warmed(&unit,target,0,cache));unit.domain=DOMAIN_LAND;
 assert(warmed(&unit,target,MOVE_THROUGH_ENEMY,cache));
 CvUnit other;group.head=&other;assert(warmed(&unit,target,0,cache));group.head=&unit;group.count=8;assert(!warmed(&unit,target,0,cache));group.count=1;
 // A reused coordinate from a different map must fail open.
 CvPlot foreign=*target;assert(warmed(&unit,&foreign,0,cache));
 // Connected tunnel chains and water-city exceptions, including removal.
 for(int y=0;y<3;++y){CvPlot&p=map.plots[y*9+4];p.team=NO_TEAM;p.water=true;p.tunnel=false;p.city=false;}cache.clear();assert(!warmed(&unit,target,0,cache));
 map.plots[13].tunnel=true;cache.clear();assert(warmed(&unit,target,0,cache));map.plots[13].tunnel=false;map.plots[13].city=true;GC.waterCities=true;cache.clear();assert(warmed(&unit,target,0,cache));GC.waterCities=false;cache.clear();assert(!warmed(&unit,target,0,cache));
 // Preflight rejection is memoized; a cache hit does not evaluate the guard.
 ReadOnlyPathFailurePhase*slot=NULL;int turns;
 {ReadOnlyPathFailurePhase batch(slot);ReadOnlyPathFailures&memo=*batch.paths();ReadOnlyUnitPathFilter::Guard guard(&unit,target,0,memo.landReachability());int calls=unit.calls;for(int i=0;i<8;++i)assert(guard());
  assert(!memo.path(&unit,target,0,&turns,100,guard)&&turns==INT_MAX&&unit.calls==calls);
  unsigned builds=memo.landReachability().builds();assert(!memo.path(&unit,target,0,&turns,100,guard)&&memo.hits()==1&&memo.landReachability().builds()==builds);
  batch.beforeOrders();map.plots[13].tunnel=true;batch.completeCall();ReadOnlyUnitPathFilter::Guard opened(&unit,target,0,batch.paths()->landReachability());
  assert(batch.paths()->path(&unit,target,0,&turns,100,opened)&&unit.calls==calls+1);
  assert(batch.paths()->path(&unit,target,0,&turns,100,opened)&&unit.calls==calls+2);
 }
 printf("PASS %ld native adapter comparisons; actual permission rules, per-enemy war plans, limited/open borders, flags, group head, wrapping, water cities/tunnels, map ambiguity, before-orders invalidation and native success publication.\n",checks);
}
'''
compile_and_run(source,'readonly_unit_path_filter')
