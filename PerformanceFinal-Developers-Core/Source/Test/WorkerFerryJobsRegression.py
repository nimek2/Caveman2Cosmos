"""Execute the production worker ferry/job selectors with controlled world inputs.
Tests staffing, capabilities, placement, destinations, reservations and unloading;
no copied scoring algorithm, no game process, no synthetic full-turn claim.
"""
import os,subprocess
from pathlib import Path
from NativeRegression import ROOT,function,compile_and_run
s=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
common=Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip())
if not common.is_absolute():common=ROOT/common
deps=common.resolve().parent/'Build/deps'
os.environ['INCLUDE']=str(deps/'Boost-1.55.0/include')+os.pathsep+os.environ.get('INCLUDE','')
fixture=r'''
#include <cassert>
#include <cstdio>
#include <cstring>
#include <algorithm>
#include <vector>
#include <map>
#include <boost155/foreach.hpp>
#include "NavalCommitment.h"
#define foreach_ BOOST_155_FOREACH
#define PROFILE_FUNC()
#define FAssert(x) assert(x)
#define GET_PLAYER(x) player
#define CvUnit CvUnitAI
typedef int BuildTypes;typedef int BonusTypes;typedef int ImprovementTypes;
enum {NO_ROUTE=-1,NO_BUILD=-1,NO_BONUS=-1,NO_IMPROVEMENT=-1,UNITAI_WORKER=1,UNITAI_SETTLE=2,MISSIONAI_FOUND=3,MISSIONAI_BUILD=4,MISSION_MOVE_TO=5,MISSION_BUILD=6,MOVE_SAFE_TERRITORY=7,MISSIONAI_LOAD_SETTLER=8};
struct CvUnitAI;struct CvCity;struct CvArea{};
struct LocalResourceEconomy{int produced;LocalResourceEconomy():produced(0){}};
struct CvPlot {int owner,x,y,reserved;bool water,revealed,bonus,cottage,enemy,path,danger;int improvement,turns;CvArea* region;CvCity* city;CvCity* working;CvPlot* end;std::vector<CvUnitAI*> roster;
 CvPlot():owner(0),x(0),y(0),reserved(0),water(false),revealed(true),bonus(false),cottage(false),enemy(false),path(true),danger(false),improvement(-1),turns(0),region(NULL),city(NULL),working(NULL),end(NULL){}
 int getOwner()const{return owner;}int getX()const{return x;}int getY()const{return y;}CvArea*area()const{return region;}CvCity*getPlotCity()const{return city;}CvCity*getWorkingCity()const{return working;}
 bool isWater()const{return water;}bool isRevealed(int,bool)const{return revealed;}bool isVisibleEnemyUnit(const CvUnitAI*)const{return enemy;}
 std::vector<int> getMapResources(int,bool)const{return std::vector<int>(bonus?1:0,1);}int getBonusType(int)const{return bonus?1:-1;}int getImprovementType()const{return improvement;}
 const std::vector<CvUnitAI*>& units()const{return roster;}};
struct CvBuildInfo {int imp;const char*name;int getRoute()const{return -1;}int getImprovement()const{return imp;}const char*getType()const{return name;}};
struct Improvement {bool planter,trade;Improvement():planter(false),trade(false){}bool isPlacesBonus()const{return planter;}bool isImprovementBonusTrade(int)const{return trade;}};
struct Bonus {bool abstract;Bonus():abstract(false){}bool isAbstractResource()const{return abstract;}};
struct Map {CvPlot*target;CvPlot*plot(int,int){return target;}};
struct Globals {Map map;Map&getMap(){return map;}std::vector<CvBuildInfo> builds;std::vector<Improvement> improvements;Bonus bonus;const CvBuildInfo&getBuildInfo(int i){return builds[i];}const Improvement&getImprovementInfo(int i){return improvements[i];}const Bonus&getBonusInfo(int){return bonus;}int getInfoTypeForString(const char*name,bool){return strcmp(name,"BONUS_TEST")==0?0:-1;}}GC;
struct UnitInfo {std::vector<int> builds;const std::vector<int>&getBuilds()const{return builds;}};
struct Group {int mission,queue,pushedBuild,pushes;bool stranded,accept;CvPlot* target;CvPlot* moveTarget;CvUnitAI* unit;
 Group():mission(-1),queue(0),pushedBuild(-1),pushes(0),stranded(false),accept(true),target(NULL),moveTarget(NULL),unit(NULL){}
 bool isStranded()const{return stranded;}int AI_getMissionAIType()const{return mission;}CvPlot*AI_getMissionAIPlot()const{return target;}CvUnitAI*AI_getMissionAIUnit()const{return unit;}
 bool pushMissionInternal(int,int,int,int,bool,bool,int m,CvPlot*p){if(!accept)return false;mission=m;target=p;++queue;++pushes;return true;}
 void pushMission(int,int build,int,int,bool,bool,int m,CvPlot*p){mission=m;pushedBuild=build;target=p;++queue;++pushes;}
 int getLengthMissionQueue()const{return queue;}};
struct CvCity {CvPlot home;CvArea*region;int need,have;std::vector<CvPlot*>plots;std::vector<int>values,builds;LocalResourceEconomy economy;
 CvCity():region(NULL),need(1),have(0){home.city=this;home.working=this;plots.push_back(&home);values.push_back(0);builds.push_back(-1);}
 CvPlot*plot()const{return const_cast<CvPlot*>(&home);}CvArea*area()const{return region;}int getNumCityPlots()const{return plots.size();}CvPlot*getCityIndexPlot(int i)const{return plots[i];}
 int AI_getWorkersNeeded()const{return need;}int getNumWorkers()const{return have;}int AI_getBestBuildValue(int i)const{return values[i];}int AI_getBestBuild(int i)const{return builds[i];}
 int getX()const{return home.x;}int getY()const{return home.y;}bool hasRawVicinityBonus(int)const{return economy.produced>0;}const LocalResourceEconomy&getLocalEconomy(int)const{return economy;}};
struct CvPlayerAI {std::vector<CvCity*> roster;std::map<int,CvUnitAI*> units;int available;const std::vector<CvCity*>&cities()const{return roster;}int getNumAvailableBonuses(int)const{return available;}int AI_bonusVal(int,int)const{return 10;}
 int AI_plotTargetMissionAIs(const CvPlot*p,int,const Group*)const{return p->reserved;}CvUnitAI*getUnit(int i)const{std::map<int,CvUnitAI*>::const_iterator it=units.find(i);return it==units.end()?NULL:it->second;}}player;
int stepDistance(int x,int y,int a,int b){return std::max(abs(x-a),abs(y-b));}
struct CvUnitAI {int m_aiNavalCommitment[NavalCommitment::COUNT];int id,owner,role,settlers;CvPlot*tile;CvUnitAI*transport;Group group;UnitInfo info;bool buildLegal,unload,cargoMoves;bool available,finite,old;mutable CvPlot*last;mutable int paths;
 bool AI_navalDeliveryStillUseful(const CvPlot*);
 void AI_rememberNavalCommitment(int,const CvPlot*,int,int){}
 CvUnitAI():id(0),owner(0),role(UNITAI_WORKER),settlers(0),tile(NULL),transport(NULL),buildLegal(true),unload(true),cargoMoves(true),available(true),finite(true),old(true),last(NULL),paths(0){std::fill(m_aiNavalCommitment,m_aiNavalCommitment+NavalCommitment::COUNT,0);}
 int getOwner()const{return owner;}int getTeam()const{return owner;}int getID()const{return id;}int AI_getUnitAIType()const{return role;}CvPlot*plot()const{return tile;}int getX()const{return tile->x;}int getY()const{return tile->y;}CvArea*area()const{return tile->area();}
 bool isCargo()const{return transport!=NULL;}bool hasCargo()const{return true;}int getUnitAICargo(int r)const{return r==UNITAI_SETTLE?settlers:1;}bool canCargoAllMove()const{return cargoMoves;}CvUnitAI*getTransportUnit()const{return transport;}
 Group*getGroup()const{return const_cast<Group*>(&group);}const UnitInfo&getUnitInfo()const{return info;}bool canBuild(const CvPlot*,int b)const{return buildLegal&&std::find(info.builds.begin(),info.builds.end(),b)!=info.builds.end();}
 bool AI_plotValid(const CvPlot*p)const{return !p->enemy;}bool generatePath(CvPlot*p,int,bool,int*t)const{++paths;last=p;*t=p->turns;return p->path;}CvPlot*getPathEndTurnPlot()const{return last->end?last->end:last;}
 bool exposedToDanger(CvPlot*p,int)const{return p->danger;}bool atPlot(CvPlot*p)const{return p==tile;}bool canUnload()const{return unload;}void setTransportUnit(CvUnitAI*u){transport=u;}
 bool AI_bonusPlantBuild(const CvCity*,CvPlot**,BuildTypes*)const;bool AI_bonusPlantMove();bool AI_workerFerryJob(const CvCity*,bool* =NULL)const;bool AI_workerFerryDestination(const CvUnitAI*)const;bool AI_settlerSeaFerry();};
'''
fixture+=r'''
bool PUF_isAvailableUnitAITypeGroupie(const CvUnitAI*u,int,int,const CvUnitAI*){return u->available&&!u->isCargo();}
bool PUF_isFiniteRange(const CvUnitAI*u,int,int,const CvUnitAI*){return u->finite;}
bool PUF_isFiniteRangeAndNotJustProduced(const CvUnitAI*u,int,int,const CvUnitAI*){return u->finite&&u->old;}
'''
fixture+='namespace UnitTravelConnectivity{bool seaUnitCanReach(const CvUnitAI*,const CvPlot*){return true;}bool landUnitCanReach(const CvUnitAI*u,const CvPlot*p){return u->area()==p->area();}}\n'
fixture+=function(s,'static int orderedWorkerFerryPassengers(')+'\n'
for signature in ['bool CvUnitAI::AI_bonusPlantBuild(', 'bool CvUnitAI::AI_bonusPlantMove(', 'bool CvUnitAI::AI_workerFerryJob(', 'bool CvUnitAI::AI_workerFerryDestination(', 'bool CvUnitAI::AI_settlerSeaFerry(']:fixture+=function(s,signature)+'\n'
fixture=fixture.replace('UNITAI_WORKER=1,','UNITAI_SETTLER_SEA=9,UNITAI_WORKER=1,')
fixture+=function((ROOT/'Sources/CvNavalCommitment.inl').read_text(),'bool CvUnitAI::AI_navalDeliveryStillUseful(')+'\n'
fixture+=r'''
void add(CvCity&c,CvPlot&p,CvArea&a){c.region=&a;c.home.region=&a;p.region=&a;p.working=&c;c.plots.push_back(&p);c.values.push_back(10);c.builds.push_back(0);}
int main(){CvBuildInfo ordinary={0,"BUILD_ROAD"},plant={1,"BUILD_BONUS_TEST"};GC.builds.push_back(ordinary);GC.builds.push_back(plant);GC.improvements.resize(3);GC.improvements[1].planter=true;
 CvArea a,b;CvCity city;CvPlot job;add(city,job,b);player.roster.push_back(&city);player.available=1;
 CvUnitAI worker,ship;CvPlot sea;sea.region=&a;worker.tile=&sea;ship.tile=&sea;worker.info.builds.push_back(0);worker.id=1;player.units[1]=&worker;
 int cases=0;
 for(int need=0;need<8;++need)for(int have=0;have<10;++have)for(int flags=0;flags<256;++flags){
  city.need=need;city.have=have;city.values[1]=(flags&1)?10:0;city.builds[1]=(flags&2)?0:-1;worker.buildLegal=(flags&4)!=0;
  job.revealed=(flags&8)!=0;job.enemy=(flags&16)!=0;job.reserved=(flags&32)?1:0;job.region=(flags&64)?&b:&a;job.working=(flags&128)?&city:NULL;
  bool expected=need>have&&(flags&1)&&(flags&2)&&(flags&4)&&(flags&8)&&!(flags&16)&&!(flags&32)&&(flags&64)&&(flags&128);
  assert(worker.AI_workerFerryJob(&city)==expected);++cases;
 }
 city.need=2;city.have=0;city.values[1]=10;city.builds[1]=0;job.revealed=true;job.enemy=false;job.reserved=0;job.region=&b;job.working=&city;worker.buildLegal=true;
 // Count only explicit, matching-ship worker requests; preserve finite/age gates.
 for(int mask=0;mask<256;++mask){
  sea.roster.clear();sea.roster.push_back(&worker);worker.owner=(mask&1)?1:0;worker.role=(mask&2)?UNITAI_WORKER:UNITAI_SETTLE;
  worker.transport=(mask&4)?&ship:NULL;worker.group.mission=(mask&8)?MISSIONAI_LOAD_SETTLER:-1;worker.group.unit=(mask&16)?&ship:NULL;
  worker.available=(mask&32)!=0;worker.finite=(mask&64)!=0;worker.old=(mask&128)!=0;
  bool valid=!(mask&1)&&(mask&2)&&!(mask&4)&&(mask&8)&&(mask&16)&&(mask&32)&&(mask&64);
  assert(orderedWorkerFerryPassengers(&sea,&ship,true)==(valid?1:0));assert(orderedWorkerFerryPassengers(&sea,&ship,false)==(valid&&(mask&128)?1:0));
 }
 sea.roster.clear();worker.owner=0;worker.role=UNITAI_WORKER;worker.transport=NULL;worker.group=Group();worker.available=worker.finite=worker.old=true;
 // Overseas job is necessary, but never a proof that a ship can reach port.
 city.home.path=false;assert(!worker.AI_workerFerryDestination(&ship));city.home.path=true;assert(worker.AI_workerFerryDestination(&ship));
 worker.tile=&city.home;assert(!worker.AI_workerFerryDestination(&ship));worker.group.stranded=true;assert(worker.AI_workerFerryDestination(&ship));worker.group.stranded=false;
 // Future-city colonization remains available to ordinary builders.
 ship.settlers=1;assert(worker.AI_workerFerryDestination(&ship));ship.settlers=0;
 // Real placement build, not the ordinary city proposal or generic staffing.
 worker.info.builds.clear();worker.info.builds.push_back(1);city.have=20;CvPlot*p=NULL;int build=-1;
 assert(worker.AI_bonusPlantBuild(&city,&p,&build)&&p==&job&&build==1);assert(worker.AI_workerFerryJob(&city));ship.settlers=1;assert(!worker.AI_workerFerryDestination(&ship));ship.settlers=0;
 // A specialist must not be ranked by a city's unrelated generic worker deficit.
 {CvCity remote;CvPlot distantJob;add(remote,distantJob,b);remote.need=100;player.roster.push_back(&remote);
  ship.tile=&city.home;worker.tile=&city.home;worker.transport=&ship;city.home.roster.push_back(&worker);
  assert(ship.AI_settlerSeaFerry());assert(!worker.transport);city.home.roster.clear();player.roster.pop_back();ship.tile=&sea;
 }
 for(int flag=0;flag<9;++flag){if(flag==3||flag==5)continue;
  player.available=1;city.economy.produced=0;job.bonus=false;job.cottage=false;job.improvement=-1;GC.bonus.abstract=false;worker.buildLegal=true;job.water=false;job.reserved=0;
  if(flag==0)player.available=0;if(flag==1)city.economy.produced=1;if(flag==2)job.bonus=true;if(flag==3)job.cottage=true;if(flag==4)job.improvement=2;if(flag==5)GC.bonus.abstract=true;if(flag==6)worker.buildLegal=false;if(flag==7)job.water=true;if(flag==8)job.reserved=1;
  assert(!worker.AI_bonusPlantBuild(&city,&p,&build));
 }
 player.available=1;city.economy.produced=0;job.bonus=false;job.cottage=false;job.improvement=-1;GC.bonus.abstract=false;worker.buildLegal=true;job.water=false;job.reserved=0;
 worker.tile=&city.home;worker.group=Group();assert(worker.AI_bonusPlantMove());assert(worker.group.pushedBuild==1&&worker.group.target==&job);
 worker.group=Group();worker.group.accept=false;assert(!worker.AI_bonusPlantMove());assert(worker.group.pushedBuild==-1);
 // Actual ferry: never unload at a zero-progress waypoint; reserve true city.
 worker.info.builds.clear();worker.info.builds.push_back(0);worker.tile=&sea;worker.transport=&ship;sea.roster.push_back(&worker);city.have=0;city.home.end=&sea;
 assert(!ship.AI_settlerSeaFerry());assert(worker.transport==&ship);CvPlot middle;middle.region=&a;city.home.end=&middle;assert(ship.AI_settlerSeaFerry());assert(ship.group.target==&city.home&&worker.transport==&ship);
 // Too many passengers and settler escort cannot all be unloaded into one job.
 CvUnitAI extra,settler;extra.id=2;extra.info.builds.push_back(0);extra.tile=&city.home;extra.transport=&ship;settler.id=3;settler.role=UNITAI_SETTLE;settler.transport=&ship;settler.tile=&city.home;
 player.units[2]=&extra;player.units[3]=&settler;worker.tile=&city.home;ship.tile=&city.home;city.home.end=NULL;city.need=1;city.home.roster.push_back(&worker);city.home.roster.push_back(&extra);city.home.roster.push_back(&settler);
 assert(ship.AI_settlerSeaFerry());assert(!worker.transport&&extra.transport==&ship&&settler.transport==&ship);
 // Explicit recovery in a friendly port may land jobless workers, never settlers.
 city.have=5;assert(ship.AI_settlerSeaFerry());assert(!extra.transport&&settler.transport==&ship);
 // Live delivery validity, without searching alternative destinations.
 city.home.roster.clear();city.home.roster.push_back(&worker);worker.transport=&ship;ship.role=UNITAI_SETTLER_SEA;city.have=0;
 assert(ship.AI_navalDeliveryStillUseful(&city.home));
 ship.settlers=1;assert(!ship.AI_navalDeliveryStillUseful(&city.home));ship.settlers=0;
 ship.cargoMoves=false;assert(!ship.AI_navalDeliveryStillUseful(&city.home));ship.cargoMoves=true;
 worker.transport=NULL;assert(!ship.AI_navalDeliveryStillUseful(&city.home));worker.transport=&ship;
 city.have=5;assert(!ship.AI_navalDeliveryStillUseful(&city.home));city.have=0;
 // An accepted arrival unloads here even if another city has a larger deficit.
 CvCity alternative;CvPlot otherJob;add(alternative,otherJob,b);alternative.need=100;player.roster.push_back(&alternative);
 ship.m_aiNavalCommitment[NavalCommitment::KIND]=NavalCommitment::DELIVERY;GC.map.target=&city.home;
 assert(ship.AI_settlerSeaFerry());assert(!worker.transport);player.roster.pop_back();
 printf("PASS %d production staffing/capability cases, 512 ordered pickup contracts, 9 planting rejection contracts, real planting mission, ship reachability/rescue, true destination, zero-progress waypoint and selective unloading.\n",cases);
}
'''
compile_and_run(fixture,'worker_ferry_jobs')
# Production call sites: passenger validates destination before any transport path;
# specialist work is attempted before ordinary work/boarding, not a test-only shim.
worker=function(s,'void CvUnitAI::AI_workerMove(')
assert worker.index('AI_bonusPlantMove()')<worker.index('AI_load(UNITAI_SETTLER_SEA')
load=function(s,'bool CvUnitAI::AI_load(')
assert load.index('AI_workerFerryDestination(')<load.index('reachableLoadTransport(')
print('PASS production integration order; concrete worker jobs and selective unloading retained.')
