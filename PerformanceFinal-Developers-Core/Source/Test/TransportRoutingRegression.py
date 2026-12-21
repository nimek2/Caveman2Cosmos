"""Production coast/ship policy against independent exhaustive route oracles."""
from NativeRegression import ROOT,compile_and_run
prefix=r'''
#include <vector>
#include <map>
#include <set>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <climits>
#include <boost155/foreach.hpp>
#include "TransportRouting.h"
#define foreach_ BOOST_155_FOREACH
#define AI_PERF_SCOPE(x)
#define MAX_INT INT_MAX
#define FLTA_INDEX_MASK 65535
typedef int SpecialUnitTypes;typedef int DomainTypes;
enum{DOMAIN_LAND,DOMAIN_SEA,NO_MISSIONAI=-1,MISSIONAI_PICKUP=3,UNITAI_SETTLER_SEA=29,ACTIVITY_AWAKE=0,ACTIVITY_SLEEP=1,GAMEOPTION_COMBAT_SIZE_MATTERS=1,MOVE_NO_ENEMY_TERRITORY=8,MOVE_WITH_CAUTION=16};
struct CvUnit;struct CvSelectionGroup;
struct CvPlot{int id;bool coast,enemy,owned,hostile,land,water,friendly,danger;std::vector<CvPlot*>neighbors;
 CvPlot():id(0),coast(false),enemy(false),owned(false),hostile(false),land(true),water(false),friendly(false),danger(false){}
 int getX()const{return id;}int getY()const{return 0;}bool isCoastalLand()const{return coast;}bool isWater()const{return water;}
 bool isOwned()const{return owned;}int getTeam()const{return hostile?2:0;}bool isVisibleEnemyUnit(const CvUnit*)const{return enemy;}
 bool isFriendlyCity(const CvUnit&,bool)const{return friendly;}const std::vector<CvPlot*>&adjacent()const{return neighbors;}};
struct CvUnit{int id,domain,special;bool dead,cargo;CvPlot*tile;CvSelectionGroup*group;std::map<int,int>sea;std::map<int,bool>physical;
 CvUnit():id(0),domain(DOMAIN_SEA),special(4),dead(false),cargo(false),tile(NULL),group(NULL){}
 bool isDelayedDeath()const{return dead;}bool isCargo()const{return cargo;}int getDomainType()const{return domain;}int getSpecialUnitType()const{return special;}
 int getID()const{return id;}int getX()const{return tile->getX();}int getY()const{return 0;}int getOwner()const{return 0;}
 CvPlot*plot()const{return tile;}bool atPlot(const CvPlot*p)const{return p==tile;}CvSelectionGroup*getGroup()const{return group;}
 bool isEnemy(int team,const CvPlot*)const{return team==2;}};
struct CvSelectionGroup{CvUnit*head;bool controlled,cargo,busy,move,allTerrain;int activity,mission,length,space,special,domain,volume,velocity;mutable int paths;std::map<int,int>land;
 CvSelectionGroup():head(NULL),controlled(true),cargo(false),busy(false),move(true),allTerrain(false),activity(ACTIVITY_AWAKE),mission(NO_MISSIONAI),length(0),space(10),special(-1),domain(DOMAIN_LAND),volume(3),velocity(3),paths(0){}
 CvUnit*getHeadUnit()const{return head;}int getOwner()const{return 0;}bool AI_isControlled()const{return controlled;}bool hasCargo()const{return cargo;}
 bool isBusy()const{return busy;}bool canAllMove()const{return move;}bool canMoveAllTerrain()const{return allTerrain;}
 int getActivityType()const{return activity;}int AI_getMissionAIType()const{return mission;}int getLengthMissionQueue()const{return length;}
 int baseMoves()const{return velocity;}int getNumUnits()const{return 1;}int getNumUnitCargoVolumeTotal()const{return volume;}int getCargoSpaceAvailable(int s,int d)const{return (special<0||s==special)&&(domain<0||d==domain)?space:0;}
 int getX()const{return head->getX();}int getY()const{return 0;}CvPlot*plot()const{return head->tile;}bool atPlot(const CvPlot*p)const{return head->atPlot(p);}
 bool generatePath(const CvPlot*,const CvPlot*to,int,bool,int*turns,int limit)const{
  ++paths;const std::map<int,int>&dist=head->domain==DOMAIN_LAND?land:head->sea;
  std::map<int,int>::const_iterator i=dist.find(to->id);if(i==dist.end()||i->second<0||i->second>limit)return false;*turns=i->second;return true;
 }};
struct Game{bool sm;Game():sm(false){}bool isOption(int)const{return sm;}};
struct Map{std::vector<CvPlot>all;std::vector<CvPlot>&plots(){return all;}int plotNum(int x,int)const{return x;}};
struct Global{Game game;Map map;Game&getGame(){return game;}Map&getMap(){return map;}}GC;
struct Player{std::vector<CvUnit*>ships;const std::vector<CvUnit*>&getUnitsByAIRole(int)const{return ships;}
 bool AI_getAnyPlotDanger(const CvPlot*p,int,bool)const{return p->danger;}}player;
#define GET_PLAYER(x) player
int stepDistance(int x,int,int a,int){return abs(x-a);}
namespace UnitTravelConnectivity{
 bool landUnitCanReach(const CvUnit*,const CvPlot*p){return p->land;}
 bool seaUnitCanReachPickup(const CvUnit*u,const CvPlot*p){std::map<int,bool>::const_iterator i=u->physical.find(p->id);return u->group->allTerrain||(i!=u->physical.end()&&i->second);}
}
'''
tests=r'''
static unsigned seed=9137;unsigned rnd(unsigned n){seed=seed*1664525u+1013904223u;return seed%n;}
bool oracleReady(const CvUnit&u){const CvSelectionGroup&g=*u.group;return !u.dead&&!u.cargo&&u.domain==DOMAIN_SEA&&g.head==&u&&g.controlled&&!g.cargo&&g.activity==ACTIVITY_AWAKE&&!g.busy&&g.move&&g.mission==NO_MISSIONAI&&g.length==0;}
bool oracleFits(const CvUnit&u,const CvSelectionGroup&land){const CvSelectionGroup&g=*u.group;return g.space>=(GC.game.sm?land.volume:1)&&(g.special<0||g.special==land.head->special)&&(g.domain<0||g.domain==land.head->domain);}
bool oraclePhysical(const CvUnit&u,const CvPlot&p){return u.group->allTerrain||(u.physical.count(p.id)&&u.physical.find(p.id)->second);}
int oracleArrival(const CvUnit&u,const CvPlot&p){
 if(!oraclePhysical(u,p))return -1;int best=INT_MAX;
 std::vector<const CvPlot*>v;v.push_back(&p);for(size_t i=0;i<p.neighbors.size();++i)v.push_back(p.neighbors[i]);
 for(size_t i=0;i<v.size();++i){const CvPlot*q=v[i];if(q->enemy)continue;
  if(q==u.tile){best=0;continue;}if(!u.group->allTerrain&&!q->water&&!q->friendly)continue;
  std::map<int,int>::const_iterator d=u.sea.find(q->id);if(d!=u.sea.end()&&d->second>=0)best=std::min(best,d->second);
 }return best==INT_MAX?-1:best;
}
bool oracleNearest(const CvSelectionGroup&land,const CvUnit&current,const CvPlot&coast,const std::set<int>&blocked){
 double ourDistance=std::max(0,abs(current.getX()-coast.id)-1),ourETA=ourDistance/std::max(1,current.group->velocity);
 for(size_t i=0;i<player.ships.size();++i){const CvUnit&u=*player.ships[i];if(&u==&current||blocked.count(u.id)||!oracleReady(u)||!oracleFits(u,land)||!oraclePhysical(u,coast))continue;
  double d=std::max(0,abs(u.getX()-coast.id)-1),eta=d/std::max(1,u.group->velocity);
  if(eta<ourETA||(eta==ourETA&&(d<ourDistance||(d==ourDistance&&(u.id&65535)<(current.id&65535)))))return false;
 }return true;
}
CvPlot* oracleCoast(CvSelectionGroup&g){CvPlot*best=NULL;bool boatBest=false;int etaBest=INT_MAX,distBest=INT_MAX;
 for(size_t j=0;j<GC.map.all.size();++j){CvPlot*p=&GC.map.all[j];if(!p->coast||p->enemy||!p->land||p->danger||(p->owned&&p->hostile))continue;
  int t=-1;if(p==g.head->tile)t=0;else if(g.land.count(p->id))t=g.land[p->id];if(t<0)continue;
  bool boat=false;for(size_t i=0;i<player.ships.size();++i){CvUnit&u=*player.ships[i];if(oracleReady(u)&&oracleFits(u,g)&&oraclePhysical(u,*p))boat=true;}
  int d=abs(g.getX()-p->id);
  if(!best||boat>boatBest||(boat==boatBest&&(d<distBest||(d==distBest&&p->id<best->id)))){best=p;boatBest=boat;etaBest=t;distBest=d;}
 }return best;
}
int main(){int accepted=0;long paths=0;
 for(int trial=0;trial<20000;++trial){
  GC.map.all.assign(48,CvPlot());std::vector<CvPlot>&tiles=GC.map.all;for(int i=0;i<48;++i){tiles[i].id=i;tiles[i].coast=i<12;tiles[i].water=i>=12;tiles[i].enemy=rnd(7)==0;tiles[i].danger=rnd(7)==0;tiles[i].land=rnd(7)!=0;tiles[i].owned=rnd(3)==0;tiles[i].hostile=rnd(3)==0;tiles[i].friendly=rnd(11)==0;}
  for(int i=0;i<12;++i)for(int j=0;j<3;++j)tiles[i].neighbors.push_back(&tiles[12+i*3+j]);
  CvUnit passenger;CvSelectionGroup land;land.head=&passenger;passenger.group=&land;passenger.tile=&tiles[rnd(12)];passenger.domain=DOMAIN_LAND;land.volume=1+rnd(8);GC.game.sm=rnd(2)!=0;
  for(int i=0;i<12;++i)land.land[i]=rnd(5)?int(rnd(9)):-1;
  CvUnit ships[8];CvSelectionGroup groups[8];player.ships.clear();
  for(int i=0;i<8;++i){CvUnit&u=ships[i];CvSelectionGroup&g=groups[i];u.id=100+i;u.group=&g;g.head=&u;u.tile=&tiles[12+rnd(36)];u.dead=rnd(17)==0;u.cargo=rnd(17)==0;g.controlled=rnd(13)!=0;g.cargo=rnd(11)==0;g.busy=rnd(13)==0;g.move=rnd(11)!=0;g.activity=rnd(7)?ACTIVITY_AWAKE:ACTIVITY_SLEEP;g.length=rnd(7)==0;g.mission=rnd(7)?NO_MISSIONAI:MISSIONAI_PICKUP;g.velocity=1+rnd(8);g.space=rnd(10);g.special=rnd(7)?-1:7;g.domain=rnd(9)?DOMAIN_LAND:DOMAIN_SEA;g.allTerrain=rnd(29)==0;
   for(int p=0;p<48;++p)u.sea[p]=rnd(4)?int(rnd(12)):-1;for(int p=0;p<12;++p)u.physical[p]=rnd(3)!=0;player.ships.push_back(&u);}
  CvPlot*expected=oracleCoast(land);CvPlot*actual=TransportRouting::chooseCoast(&land);assert(actual==expected);
  CvPlot&coast=tiles[rnd(12)];std::set<int>blocked;for(int i=1;i<8;++i)if(rnd(9)==0)blocked.insert(ships[i].id);
  bool expectedShip=oracleNearest(land,ships[0],coast,blocked),actualShip=TransportRouting::nearestAvailable(&land,&ships[0],&coast,blocked);
  assert(actualShip==expectedShip);if(actualShip)++accepted;
  long before=0;for(int i=0;i<8;++i)before+=groups[i].paths;
  for(int repeat=0;repeat<5;++repeat)assert(TransportRouting::nearestAvailable(&land,&ships[0],&coast,blocked)==expectedShip);
  long after=0;for(int i=0;i<8;++i)after+=groups[i].paths;assert(before==0&&after==0);paths+=after;
 }
 printf("PASS 20000 production coast and nearest-available selections match exhaustive independent geographic/safety oracles; %d current ships accepted, %ld native path calls; all ship comparisons use zero paths. Disconnected seas, danger/enemy land, manual/sleeping/busy/committed ships, cargo type/volume and geographic distance/speed ordering covered.\n",accepted,paths);
}
'''
compile_and_run(prefix+(ROOT/'Sources/CvTransportRouting.inl').read_text()+tests,'transport_routing')
