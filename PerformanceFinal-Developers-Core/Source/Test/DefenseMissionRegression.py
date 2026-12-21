"""Actual grouping, mission continuation and adjacent-combat queue methods."""
import DefenderDemandDispatchRegression as fixture
from NativeRegression import ROOT,function,compile_and_run

prefix=fixture.prefix
prefix=prefix.replace('[8][16]','[128][16]').replace('units[8]','units[128]').replace('id<8','id<128').replace('i<8','i<128')
prefix=prefix.replace('struct CvPlot {', '''bool mockEnemy[16],mockAttackable[16];int mockOdds[16];bool failGroupRoute=false;
struct MissionData{int eMissionType,iFlags,iData1,iData2;};
enum{NO_MISSIONAI=-1,NO_PLAYER=-1,MOVE_DIRECT_ATTACK=8};
struct CvPlot {''')
prefix=prefix.replace('bool isVisibleEnemyUnit(const CvUnit*)const{return false;}', 'bool isVisibleEnemyUnit(const CvUnit*)const{return mockEnemy[id];}\n const CvUnit*getBestDefender(int,int,const CvUnit*,bool)const;\n std::vector<const CvPlot*>neighbors;const std::vector<const CvPlot*>&adjacent()const{return neighbors;}')
prefix=prefix.replace('int getID()const{return id;}CvPlot* AI_getMissionAIPlot()', '''std::vector<MissionData> queue;bool canAllMove()const;
 const MissionData*getMissionFromQueue(int i)const{return i>=0&&i<(int)queue.size()?&queue[i]:NULL;}
 void clearMissionQueue(){queue.clear();}bool startMission();
 void AI_setMissionAI(int kind,const CvPlot*p,const CvUnit*){mission=kind;target=const_cast<CvPlot*>(p);}
 bool canEnterOrAttackPlot(const CvPlot*,bool)const{return true;}
 int AI_attackOdds(const CvPlot*p,bool)const{return mockOdds[p->id];}
 int getID()const{return id;}CvPlot* AI_getMissionAIPlot()''')
prefix=prefix.replace('struct CvUnit {int id', 'struct CvUnit {CvSelectionGroup*formation;int id')
prefix=prefix.replace('CvSelectionGroup* getGroup()const{return const_cast<CvSelectionGroup*>(&group);}', '''CvSelectionGroup* getGroup()const{return formation?formation:const_cast<CvSelectionGroup*>(&group);}
 bool canJoinGroup(const CvPlot*p,const CvSelectionGroup*g)const{return g&&g->atPlot(p);}
 void joinGroup(CvSelectionGroup*);
 bool isHuman()const{return false;}bool isNPC()const{return false;}bool isCargo()const{return transport;}
 bool canAttack()const{return defends;}bool canAttack(const CvUnit&)const{return defends;}bool isMadeAttack()const{return false;}bool isBlitz()const{return false;}''')
prefix=prefix.replace('++pathCalls;lastLimit=limit;', '++pathCalls;lastLimit=limit;if(failGroupRoute&&getGroup()->getNumUnits()>1)return false;')
prefix=prefix.replace('assert(flags==(MOVE_NO_ENEMY_TERRITORY|MOVE_AVOID_ENEMY_UNITS)&&reuse);', 'assert((flags==(MOVE_NO_ENEMY_TERRITORY|MOVE_AVOID_ENEMY_UNITS)||(flags==MOVE_DIRECT_ATTACK&&limit==1))&&reuse);')
prefix=prefix.replace('void contractFulfilled(){m_contractsLastEstablishedTurn=-1;m_contractualState=0;}', 'void contractFulfilled();void AI_finishDefenseDemandContract(){contractFulfilled();}')
prefix=prefix.replace('bool AI_fulfillDefenseDemand(const CvPlot*,int);', 'bool AI_fulfillDefenseDemand(const CvPlot*,int);bool AI_continueDefenseDemand();bool AI_defenseDemandAdjacentAttack();')
prefix=prefix.replace('bool AI_continueDefenseDemand();','bool AI_continueDefenseDemand();bool AI_hasDefenseDemandDestination()const;static bool AI_canRegroupDefense(const CvUnit*,const CvUnit*);')
prefix=prefix.replace('bool canJoinGroup(const CvPlot*p,const CvSelectionGroup*g)const{return g&&g->atPlot(p);}','bool canJoinGroup(const CvPlot*,const CvSelectionGroup*)const;')
prefix=prefix.replace('int groupDefenseReinforcements(CvUnit*,const CvPlot*,int){return 0;}', 'int groupDefenseReinforcements(CvUnit*,const CvPlot*,int);')
# Replace order execution doubles with the real queue API's append semantics.
prefix=prefix[:prefix.index('void CvSelectionGroup::pushMission(int kind')]+'''

// This mission integration fixture leaves the conservative preflight open.
// ReadOnlyUnitPathFilterRegression exercises its actual graph adapter.

const CvUnit*CvPlot::getBestDefender(int,int,const CvUnit*,bool)const{return mockAttackable[id]?&units[127]:NULL;}
void CvUnit::joinGroup(CvSelectionGroup* to){
 CvSelectionGroup*old=getGroup();for(size_t i=0;i<old->members.size();++i)if(old->members[i]==this){old->members.erase(old->members.begin()+i);break;}
 if(!to){group.members.clear();to=&group;}formation=to;to->members.push_back(this);
}
void CvUnitAI::contractFulfilled(){m_contractsLastEstablishedTurn=-1;m_contractualState=0;if(activeBroker)activeBroker->internalRemoveUnit(id);}
bool CvUnit::canJoinGroup(const CvPlot*p,const CvSelectionGroup*g)const{
 if(p&&g&&g!=getGroup()&&g->getHeadUnit()&&!CvUnitAI::AI_canRegroupDefense(this,g->getHeadUnit()))return false;
 return g&&getOwner()==g->getHeadUnit()->getOwner()&&p==plot()&&g->getHeadUnit()->plot()==p;
}
bool CvSelectionGroup::canAllMove()const{for(size_t i=0;i<members.size();++i)if(!members[i]->canMove())return false;return !members.empty();}
void CvSelectionGroup::pushMission(int kind,int x,int y,int flags,bool append,bool manual,int ai,const CvPlot*goal){pushMissionInternal(kind,x,y,flags,append,manual,ai,goal);}
bool CvSelectionGroup::pushMissionInternal(int kind,int x,int y,int flags,bool append,bool,int ai,const CvPlot*goal){
 if(!append)clearMissionQueue();mission=ai;target=const_cast<CvPlot*>(goal);MissionData m={kind,flags,x,y};queue.push_back(m);lastOrder=kind;
 if(!append)startMission();return orderResult;
}
bool CvSelectionGroup::startMission(){
 CvUnit*u=const_cast<CvUnit*>(getHeadUnit());if(!u)return false;
 if(simulateDeath){u->delayed=true;return true;}
 if(simulateArrival&&!queue.empty()&&queue[0].eMissionType==MISSION_MOVE_TO){
  MissionData m=queue[0];u->tile=&tiles[m.iData2*4+m.iData1];mockEnemy[u->tile->id]=false;queue.erase(queue.begin());
 }return true;
}
'''
setup=fixture.setup.replace('u.id=i;', 'u.formation=NULL;u.id=i;')
setup=setup.replace('i<8','i<128')
setup=setup.replace('u.group.id=i;', 'u.group.queue.clear();u.group.id=i;')
setup=setup.replace('GC.turn=100;pathCalls=0;', 'GC.turn=100;pathCalls=0;simulateArrival=simulateDeath=failGroupRoute=false;orderResult=true;')
setup=setup.replace('tiles[i].id=i;', 'mockEnemy[i]=false;mockAttackable[i]=true;mockOdds[i]=0;tiles[i].neighbors.clear();tiles[i].id=i;')
source=(ROOT/'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
unit=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
actual=fixture.actual+'\n'+function(source,'int CvContractBroker::groupDefenseReinforcements(')
actual+='\n'+function(unit,'bool CvUnitAI::AI_continueDefenseDemand(')+'\n'+function(unit,'bool CvUnitAI::AI_defenseDemandAdjacentAttack(')
actual+='\n'+function(unit,'bool CvUnitAI::AI_hasDefenseDemandDestination(')+'\n'+function(unit,'bool CvUnitAI::AI_canRegroupDefense(')
assert 'if(!AI_canRegroupDefense(this,pUnit))return false;' in function(unit,'bool CvUnitAI::AI_allowGroup(')
assert '!CvUnitAI::AI_canRegroupDefense(this,pSelectionGroup->getHeadUnit())' in function((ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1'),'bool CvUnit::canJoinGroup(')
merge=function((ROOT/'Sources/CvSelectionGroup.cpp').read_text(encoding='latin1'),'void CvSelectionGroup::mergeIntoGroup(')
assert merge.index('AI_canRegroupDefense')<merge.index('AI_setUnitAIType(')
body=r'''
int main(){
 reset();CvContractBroker b=broker();activeBroker=&b;tiles[15].improvement=0;tiles[15].desired=3;player.posts.push_back(15);
 int x,y,limit;bool defense;CvUnit*join=NULL;
 // Only the extra defender in the same origin and destination can group.
 cities[0].minimum=cities[0].happy=0;cities[0].minimumStrength=0;
 assert(b.makeContract(&units[0],x,y,join,false,&defense,&limit));
 int leader=0;int grouped=b.groupDefenseReinforcements(&units[leader],&tiles[15],4);
 assert(grouped==1&&units[0].getGroup()->getNumUnits()==2&&units[1].getGroup()==units[0].getGroup());
 assert(units[2].getGroup()!=units[0].getGroup());
 // Incoming count includes every member of the group once, not one head.
 units[0].getGroup()->AI_setMissionAI(MISSIONAI_GUARD_BONUS,&tiles[15],NULL);
 b.m_workRequests.clear();b.m_defenseDemandTurn=-1;b.refreshDefenderRequests();assert(b.m_workRequests.size()==1);
 // Continue the saved group destination without recruiting or new demand.
 units[0].contractFulfilled();assert(units[0].AI_continueDefenseDemand());
 assert(units[0].getGroup()->target==&tiles[15]&&units[0].getGroup()->queue[0].iData1==3&&units[0].getGroup()->queue[0].iData2==3);
 // Temporary exhaustion and path failure preserve destination and end retry.
 units[1].movable=false;assert(units[0].AI_continueDefenseDemand()&&lastOrder==MISSION_SKIP&&units[0].getGroup()->target==&tiles[15]);units[1].movable=true;
 orderResult=false;assert(units[0].AI_continueDefenseDemand()&&lastOrder==MISSION_SKIP&&units[0].getGroup()->target==&tiles[15]);orderResult=true;
 units[0].AI_continueDefenseDemand();tiles[0].neighbors.push_back(&tiles[1]);paths[0][1]=1;mockEnemy[1]=true;mockOdds[1]=94;
 assert(!units[0].AI_defenseDemandAdjacentAttack());mockOdds[1]=95;
 // A detected city-blending criminal is not a combat target. Even 100%
 // nominal odds must not replace a guard's destination with a pointless visit.
 mockAttackable[1]=false;
 for(int turn=0;turn<500;++turn){assert(!units[0].AI_defenseDemandAdjacentAttack());assert(units[0].getGroup()->queue.size()==1&&units[0].getGroup()->target==&tiles[15]);}
 mockAttackable[1]=true;
 // Both orders exist before the first can execute; destination stays final.
 assert(units[0].AI_defenseDemandAdjacentAttack());CvSelectionGroup*g=units[0].getGroup();
 assert(g->queue.size()==2&&g->queue[0].iFlags==MOVE_DIRECT_ATTACK&&g->queue[0].iData1==1&&g->queue[1].iData1==3&&g->queue[1].iData2==3&&g->target==&tiles[15]);
 assert(!units[0].AI_defenseDemandAdjacentAttack());
 // An illegal common path rolls back grouping and keeps reservations.
 reset();b=broker();activeBroker=&b;tiles[15].improvement=0;tiles[15].desired=3;player.posts.push_back(15);cities[0].minimum=cities[0].happy=0;cities[0].minimumStrength=0;
 assert(b.makeContract(&units[0],x,y,join,false,&defense,&limit));failGroupRoute=true;
 assert(b.groupDefenseReinforcements(&units[0],&tiles[15],4)==0&&units[0].getGroup()->getNumUnits()==1&&units[1].getGroup()->getNumUnits()==1&&b.m_pendingDefenders.count(1)==1);
 // Hostile ownership invalidates the destination rather than retargeting it.
 units[0].getGroup()->AI_setMissionAI(MISSIONAI_GUARD_BONUS,&tiles[15],NULL);tiles[15].owner=1;assert(!units[0].AI_continueDefenseDemand()&&units[0].getGroup()->mission==NO_MISSIONAI);
 // One hundred defenders share one group's destination and leave the
 // protected final defender in their source city. No small stack-size cap.
 reset();b=broker();activeBroker=&b;b.m_advertisingUnits.clear();player.formations.clear();player.defenders.clear();
 for(int t=0;t<16;++t)tiles[t].occupants.clear();
 cities[0].minimum=cities[0].happy=1;cities[0].minimumStrength=20;cities[1].minimum=cities[1].happy=cities[1].minimumStrength=0;
 for(int u=0;u<101;++u){units[u].tile=&tiles[0];tiles[0].occupants.push_back(&units[u]);player.formations.push_back(units[u].getGroup());player.defenders.push_back(&units[u]);advertisingUnit a={-1,-1,u,-1,20,0};b.m_advertisingUnits.push_back(a);}
 tiles[15].improvement=0;tiles[15].desired=100;player.posts.push_back(15);
 assert(b.makeContract(&units[0],x,y,join,false,&defense,&limit));
 assert(b.groupDefenseReinforcements(&units[0],&tiles[15],4)==99&&units[0].getGroup()->getNumUnits()==100&&units[100].getGroup()!=units[0].getGroup());
 // An unrelated army cannot recruit an en-route guard or overwrite its
 // destination with WAIT_FOR_ESCORT. Forming reserved groups above still works.
 reset();b=broker();activeBroker=&b;tiles[15].improvement=0;units[0].getGroup()->mission=MISSIONAI_GUARD_BONUS;units[0].getGroup()->target=&tiles[15];
 assert(units[0].AI_hasDefenseDemandDestination());
 assert(!CvUnitAI::AI_canRegroupDefense(&units[1],&units[0])&&!CvUnitAI::AI_canRegroupDefense(&units[0],&units[1]));
 assert(!units[1].canJoinGroup(&tiles[0],units[0].getGroup())&&!units[0].canJoinGroup(&tiles[0],units[1].getGroup()));
 units[0].tile=&tiles[15];assert(!units[0].AI_hasDefenseDemandDestination()&&CvUnitAI::AI_canRegroupDefense(&units[0],&units[1]));
 units[0].tile=&tiles[0];tiles[15].owner=1;assert(!units[0].AI_hasDefenseDemandDestination());
 tiles[15].owner=0;tiles[15].improvement=-1;assert(!units[0].AI_hasDefenseDemandDestination());
 printf("PASS actual defender grouping and persistent mission: source protection, 100-unit same-destination groups, incoming members, blocked/exhausted continuation, 95%% adjacent attack and return, rollback, hostile target cancellation and protection against external recruitment\n");
}
'''
if __name__=='__main__':
 compile_and_run(prefix+fixture.proximity+'\n'+actual+'\n'+(ROOT/'Sources/DefenderDemand.inl').read_text()+'\n'+setup+body,'defense_mission')
