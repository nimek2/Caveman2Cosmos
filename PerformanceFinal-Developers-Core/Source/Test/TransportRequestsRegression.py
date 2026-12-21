"""Execute the production request index and native stranded-cache integration."""
import re,subprocess,os
from NativeRegression import ROOT,function,compile_and_run,native_sdk
source=(ROOT/'Sources/TransportRequests.cpp').read_text(encoding='latin1')
source=re.sub(r'^#include[^\n]*\n','',source,flags=re.M)
group=(ROOT/'Sources/CvSelectionGroup.cpp').read_text(encoding='latin1')
native=function(group,'bool CvSelectionGroup::calculateIsStranded(')
old=function((ROOT/'Test/fixtures/CivilianTransport/StrandedPolicyBefore.cpp').read_text(),'bool CvSelectionGroup::calculateIsStranded(')
policy=native.replace('(bool bTransportWait)','()').replace(' > 0 && !bTransportWait',' > 0').replace('!canAllMove() && !bTransportWait','!canAllMove()').replace(' != NO_MISSIONAI && !bTransportWait',' != NO_MISSIONAI').replace(' != ACTIVITY_HOLD\n\t\t&& !(bTransportWait && getActivityType() == ACTIVITY_MISSION))',' != ACTIVITY_HOLD)')
# The performanceFinal cleanup restored the single improvement layer.
policy=policy.replace('plot()->getImprovementType() != NO_IMPROVEMENT\n\t\t&& GC.getImprovementInfo(plot()->getImprovementType()).isActsAsCity()',
                      'plot()->getMilitaryImprovementType() != NO_IMPROVEMENT\n\t\t&& GC.getImprovementInfo(plot()->getMilitaryImprovementType()).isActsAsCity()')
assert policy==old,'All other native stranded policy must remain intact'
push=function(group,'bool CvSelectionGroup::pushMissionInternal(')
assert push.index('AI_setMissionAI(eMissionAI, pMissionAIPlot, pMissionAIUnit)')<push.index('TransportRequests::considerIdle(this, bDeferIdleTransport)')<push.index('insertAtEndMissionQueue(mission, !bAppend)')
assert 'if (!bManual && eMission == MISSION_SKIP && eMissionAI == NO_MISSIONAI)'in push
prefix=r'''
#define C2C_RECALCULATED_BENCHMARK
#include <vector>
#include <map>
#include <set>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <climits>
#define MAX_INT INT_MAX
#include "TransportRequests.h"
#include "TransportRouting.h"
#include <boost155/foreach.hpp>
#define foreach_ BOOST_155_FOREACH
#define FLTA_INDEX_MASK 65535
namespace FFreeList{const int INVALID_INDEX=-1;}
#define MAX_PLAYERS 4
#define PROFILE_FUNC()
#define AI_PERF_SCOPE(x)
typedef int PlayerTypes;
enum{DOMAIN_LAND,DOMAIN_SEA,NO_MISSIONAI=-1,MISSIONAI_PICKUP=3,MISSIONAI_EXPLORE=4,MISSION_SKIP=5,MISSION_MOVE_TO=6,MOVE_NO_ENEMY_TERRITORY=8,MOVE_WITH_CAUTION=16};
class CvSelectionGroup;
struct CvPlot{int id;bool coast,danger;CvPlot():id(0),coast(true),danger(false){}int getX()const{return id;}int getY()const{return 0;}bool isCoastalLand()const{return coast;}};
struct CvUnit{int id,owner,role;bool cargo,dead,full;CvSelectionGroup*group;
 CvUnit():id(0),owner(0),role(3),cargo(false),dead(false),full(false),group(NULL){}
 int getID()const{return id;}int getOwner()const{return owner;}bool isCargo()const{return cargo;}
 bool isDelayedDeath()const{return dead;}bool isFull()const{return full;}bool canMoveAllTerrain()const{return false;}CvSelectionGroup*getGroup()const{return group;}int getDomainType()const;int getX()const;int getY()const{return 0;}};
struct MissionData{int eMissionType,iData1,iData2;};struct Node{MissionData m_data;};
class CvSelectionGroup{public:
 int id,owner,domain,location,members,mission,length;bool move,needed,m_bIsStrandedCache,m_bIsStrandedCacheValid;Node node;CvPlot tile;CvUnit*head,*target;int calculations;
 CvSelectionGroup():id(0),owner(0),domain(DOMAIN_LAND),location(0),members(1),mission(NO_MISSIONAI),length(0),move(true),needed(true),m_bIsStrandedCache(false),m_bIsStrandedCacheValid(false),head(NULL),target(NULL),calculations(0){node.m_data.eMissionType=MISSION_SKIP;tile.id=0;}
 int getOwner()const{return owner;}int getID()const{return id;}CvUnit*getHeadUnit()const{return head;}
 int getHeadUnitAI()const{return head?head->role:0;}int getNumUnits()const{return members;}int getDomainType()const{return domain;}
 CvPlot*plot(){return &tile;}int getX()const{return location;}int getY()const{return 0;}
 int AI_getMissionAIType()const{return mission;}CvUnit*AI_getMissionAIUnit()const{return target;}
 int getLengthMissionQueue()const{return length;}Node*headMissionQueueNode(){return &node;}
 bool calculateIsStranded(bool wait){++calculations;return needed&&head&&!head->cargo&&!head->dead&&(mission==NO_MISSIONAI||wait)&&(!length||wait)&&(move||wait);}
 bool isStranded();void invalidateIsStrandedCache();
 bool controlled;bool AI_isControlled()const{return controlled;}
 CvPlot*missionPlot;bool path;int pathCalls;
 bool atPlot(const CvPlot*p)const{return p&&p->id==location;}
 CvPlot*AI_getMissionAIPlot()const{return missionPlot;}
 void clearMissionQueue(){length=0;invalidateIsStrandedCache();}
 void AI_setMissionAI(int value,const CvPlot*p,const CvUnit*u){mission=value;missionPlot=const_cast<CvPlot*>(p);target=const_cast<CvUnit*>(u);invalidateIsStrandedCache();}
 bool generatePath(const CvPlot*,const CvPlot*,int,bool,int*turns=NULL,int limit=INT_MAX){++pathCalls;if(turns)*turns=1;return path&&limit>=1;}
 bool pushMissionInternal(int value,int x,int y,int,bool,bool,int ai,const CvPlot*p,const CvUnit*u){node.m_data.eMissionType=value;node.m_data.iData1=x;node.m_data.iData2=y;length=1;AI_setMissionAI(ai,p,u);return true;}
 void pushMission(int value){clearMissionQueue();AI_setMissionAI(NO_MISSIONAI,NULL,NULL);TransportRequests::considerIdle(this);node.m_data.eMissionType=value;length=1;}
};
int CvUnit::getDomainType()const{return group?group->domain:DOMAIN_LAND;}
int CvUnit::getX()const{return group?group->location:0;}
struct Map{int type;std::map<int,CvPlot*>tiles;Map():type(0){}int getType()const{return type;}int plotNum(int x,int)const{return x;}CvPlot*plotByIndex(int i){return tiles.count(i)?tiles[i]:NULL;}};
struct Game{int turn;Game():turn(10){}bool isFinalInitialized()const{return true;}int getGameTurn()const{return turn;}};
struct Globals{Map map;Game game;Map&getMap(){return map;}Game&getGame(){return game;}}GC;
struct Player{bool npc;std::vector<CvSelectionGroup*>all[2];std::map<int,CvUnit*>units[2];
 Player():npc(false){}bool isNPC()const{return npc;}
 bool AI_getAnyPlotDanger(const CvPlot*p,int,bool)const{return p&&p->danger;}
 const std::vector<CvSelectionGroup*>&groups()const{return all[GC.map.type];}
 CvSelectionGroup*getSelectionGroup(int id)const{const std::vector<CvSelectionGroup*>&v=groups();for(size_t i=0;i<v.size();++i)if(v[i]->id==id)return v[i];return NULL;}
 CvUnit*getUnit(int id)const{const std::map<int,CvUnit*>&v=units[GC.map.type];std::map<int,CvUnit*>::const_iterator i=v.find(id);return i==v.end()?NULL:i->second;}
}players[4];
#define GET_PLAYER(x) players[x]
struct CvString{static CvString format(const char*,...){return CvString();}const char*c_str()const{return "";}};
struct DLL{void logMsg(const char*,const char*){}}dll,*gDLL=&dll;
CvPlot* nextCoast=NULL;
namespace TransportRouting {
 bool safeCoast(CvSelectionGroup*,const CvPlot*p){return p&&p->coast&&!p->danger;}
 CvPlot*chooseCoast(CvSelectionGroup*){return nextCoast&&!nextCoast->danger?nextCoast:NULL;}
 bool nearestAvailable(CvSelectionGroup*,const CvUnit*,const CvPlot*,const std::set<int>&){return true;}
 bool RequestOrder::operator()(CvSelectionGroup*a,CvSelectionGroup*b)const{return a->id<b->id;}
}
'''
body=source+'\n'+function(group,'bool CvSelectionGroup::isStranded(')+'\n'+function(group,'void CvSelectionGroup::invalidateIsStrandedCache(')
tests=r'''
void add(CvSelectionGroup&g,CvUnit&u,int id,int unit,int owner=0,int domain=DOMAIN_LAND){g.controlled=true;g.missionPlot=NULL;g.path=true;g.pathCalls=0;g.id=id;g.owner=u.owner=owner;g.domain=domain;g.head=&u;u.id=unit;u.group=&g;players[owner].all[GC.map.type].push_back(&g);players[owner].units[GC.map.type][unit]=&u;TransportRequests::dirty(&g);}
int main(){using namespace TransportRequests;
 CvSelectionGroup a,b,c,sa,sb;CvUnit ua,ub,uc,usa,usb;
 add(a,ua,0x10001,101);add(b,ub,0x20003,102);add(c,uc,0x30002,103);b.needed=false;
 add(sa,usa,0x40004,501,0,DOMAIN_SEA);add(sb,usb,0x50005,502,0,DOMAIN_SEA);
 if(!enabled()){prepare(0);assert(candidates(0).empty());assert(a.calculations==0);puts("PASS request OFF has no native assessment or posted demands");return 0;}
 prepare(0);std::vector<CvSelectionGroup*>v=candidates(0);assert(v.size()==2&&v[0]==&a&&v[1]==&c);
 const int reads=a.calculations+b.calculations+c.calculations;
 for(int i=0;i<10000;++i){assert(candidates(0).size()==2);}assert(reads==a.calculations+b.calculations+c.calculations);
 const int unrelated=b.calculations;
 for(int i=0;i<10000;++i){b.invalidateIsStrandedCache();prepare(0);assert(candidates(0).size()==2);}
 assert(b.calculations==unrelated); // No broker scan for unrelated orders/turns.
 b.needed=true;assert(b.isStranded());assert(candidates(0).size()==3);
 b.needed=false;b.invalidateIsStrandedCache();prepare(0);assert(candidates(0).size()==2);
 sa.mission=MISSIONAI_PICKUP;sa.target=&ua;assign(0,a.id,usa.id);assert(awaiting(&a));
 a.length=1;a.move=false;a.invalidateIsStrandedCache();prepare(0);assert(awaiting(&a)&&waitingOnly(&a));
 // A real new order must not be mistaken for a transport wait.
 a.node.m_data.eMissionType=MISSION_MOVE_TO;a.invalidateIsStrandedCache();prepare(0);assert(!waitingOnly(&a)&&!awaiting(&a));
 a.node.m_data.eMissionType=MISSION_SKIP;a.length=0;a.move=true;a.invalidateIsStrandedCache();assert(a.isStranded());prepare(0);
 assign(0,a.id,usa.id);assert(awaiting(&a));usa.dead=true;assert(!awaiting(&a));
 sb.mission=MISSIONAI_PICKUP;sb.target=&ua;assign(0,a.id,usb.id);assert(awaiting(&a));
 // Reconstruct accepted pickup from the native mission after a load/reset.
 a.length=1;a.move=false;reset();prepare(0);assert(awaiting(&a));
 // Loading, new passage, changed head/group, ownership and death cancel or
 // rebuild requests; no game-object pointer survives in the index.
 ua.cargo=true;a.invalidateIsStrandedCache();prepare(0);assert(!awaiting(&a)&&candidates(0).size()==1);
 ua.cargo=false;a.length=0;a.move=true;a.invalidateIsStrandedCache();assert(a.isStranded());prepare(0);assert(candidates(0).size()==2);
 a.needed=false;invalidateAll();prepare(0);assert(candidates(0).size()==1&&!awaiting(&a));
 // A group without a request discovers a new need during its own next
 // native assessment (doTurn/move/order already invalidates this cache).
 a.needed=true;invalidateAll();a.invalidateIsStrandedCache();assert(a.isStranded());prepare(0);assert(candidates(0).size()==2);
 ua.id=104;players[0].units[0][104]=&ua;a.invalidateIsStrandedCache();prepare(0);assert(candidates(0).size()==2);
 forget(&a);players[0].all[0].erase(players[0].all[0].begin());assert(candidates(0).size()==1);
 GC.map.type=1;CvSelectionGroup other;CvUnit uother;add(other,uother,c.id,uc.id);prepare(0);assert(candidates(0).size()==1);
 other.needed=false;other.invalidateIsStrandedCache();prepare(0);assert(candidates(0).empty());GC.map.type=0;assert(candidates(0).size()==1);
 players[1].npc=true;CvSelectionGroup npc;CvUnit unpc;add(npc,unpc,7,107,1);prepare(1);assert(candidates(1).empty());
 prepare(2);CvSelectionGroup fresh;CvUnit ufresh;add(fresh,ufresh,9,109,2);prepare(2);assert(fresh.calculations==0&&candidates(2).empty());
 fresh.controlled=false;considerIdle(&fresh);assert(fresh.calculations==0&&candidates(2).empty());fresh.controlled=true;
 fresh.mission=MISSIONAI_EXPLORE;considerIdle(&fresh);assert(fresh.calculations==0);fresh.mission=NO_MISSIONAI;
 fresh.length=1;considerIdle(&fresh);assert(fresh.calculations==0);fresh.length=0;
 considerIdle(&fresh);assert(fresh.calculations==1&&candidates(2).size()==1);
 for(int i=0;i<10000;++i)considerIdle(&fresh);assert(fresh.calculations==1);
 CvSelectionGroup testShip;CvUnit testBoat;add(testShip,testBoat,10,110,2,DOMAIN_SEA);
 rejected(2,fresh.id,110,1);assert(candidates(2,110).size()==1);
 rejected(2,fresh.id,110,INT_MAX);assert(candidates(2,110).empty());
 testShip.location=1;assert(candidates(2,110).size()==1);rejected(2,fresh.id,110,INT_MAX);
 ++GC.game.turn;assert(candidates(2,110).size()==1);
 CvPlot shore;shore.id=77;GC.map.tiles[77]=&shore;nextCoast=&shore;
 fresh.tile.coast=false;fresh.location=10;fresh.invalidateIsStrandedCache();prepare(2);
 assert(candidates(2).empty());assert(advanceLand(&fresh));
 assert(fresh.mission==MISSIONAI_PICKUP&&fresh.node.m_data.eMissionType==MISSION_MOVE_TO&&waitingOnly(&fresh));
 const int plannedPaths=fresh.pathCalls;assert(!advanceLand(&fresh));assert(fresh.pathCalls==plannedPaths);
 fresh.location=20;fresh.invalidateIsStrandedCache();prepare(2);assert(waitingOnly(&fresh)&&candidates(2).empty());
 fresh.location=77;fresh.tile.coast=true;fresh.invalidateIsStrandedCache();prepare(2);
 assert(advanceLand(&fresh)&&fresh.mission==NO_MISSIONAI&&candidates(2).size()==1);
 // Native plot/mission payload is sufficient to reconstruct the coast leg.
 fresh.location=20;fresh.tile.coast=false;fresh.node.m_data.eMissionType=MISSION_MOVE_TO;
 fresh.node.m_data.iData1=77;fresh.node.m_data.iData2=0;fresh.length=1;fresh.AI_setMissionAI(MISSIONAI_PICKUP,&shore,NULL);
 reset();prepare(2);assert(waitingOnly(&fresh)&&candidates(2).empty());
 fresh.needed=false;invalidateAll();prepare(2);
 assert(candidates(2).empty()&&fresh.mission==NO_MISSIONAI&&fresh.length==0);
 fresh.needed=true;fresh.invalidateIsStrandedCache();considerIdle(&fresh);shore.danger=true;
 assert(advanceLand(&fresh)); // No safe target: wait, never march into danger.
 assert(fresh.node.m_data.eMissionType==MISSION_SKIP);shore.danger=false;nextCoast=NULL;
 ufresh.dead=true;fresh.invalidateIsStrandedCache();prepare(2);assert(candidates(2).empty());
 reset();assert(candidates(0).size()==1);puts("PASS actual transport request index:10000 warm reads without native reassessment; native ordering, publish/cancel, assigned wait, skip vs real order, transport death/reassignment, load reconstruction, boarding, reopened land route, head/group loss, NPC and map isolation. No stored pointers or new serialized fields.");
}
'''
compile_and_run(prefix+body+tests,'transport_requests')
env=dict(os.environ,C2C_TRANSPORT_REQUESTS='0');env['PATH']=str(native_sdk()/'bin')+os.pathsep+env['PATH']
subprocess.run([str(ROOT/'Build/NativeAIRegression/transport_requests.exe')],env=env,check=True)
