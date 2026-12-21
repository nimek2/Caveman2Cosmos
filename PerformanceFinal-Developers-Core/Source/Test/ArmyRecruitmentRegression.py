"""Actual army admission/release: no defensive role versus army-order loops."""
import os
import subprocess
from pathlib import Path
from NativeRegression import ROOT, function, compile_and_run

boost = ROOT/'Build/deps/Boost-1.55.0/include'
if not boost.exists():
    common = Path(subprocess.check_output(['git','rev-parse','--git-common-dir'], cwd=ROOT, text=True).strip())
    if not common.is_absolute(): common = ROOT/common
    boost = common.resolve().parent/'Build/deps/Boost-1.55.0/include'
os.environ['INCLUDE'] = str(boost)+os.pathsep+os.environ.get('INCLUDE','')
army = (ROOT/'Sources/CvArmy.cpp').read_text(encoding='latin1')
player = (ROOT/'Sources/CvPlayerAI.cpp').read_text(encoding='latin1')
assert player.count('!ArmyRecruitment::eligible(pGroup) || pGroup->getArmyID() != -1') == 2
turn = function(army,'void CvArmy::doTurn(')
assert turn.index('releaseInvalidAttackGroups();') < turn.index('pushMission(')
assert '!ArmyRecruitment::eligible(pLeaderGroup)' in turn
assert '!ArmyRecruitment::eligible(pGroup) || pGroup->getArmyID() != -1' in turn
leader = function(army,'CvSelectionGroup* CvArmy::findNewLeader(')
assert leader.count('!ArmyRecruitment::eligible(pGroup)') == 2
recycle = player[player.index('\t// Recycle disbanded/ineligible armies'):player.index('\t// End recycling;')]
balance = (ROOT/'Sources/OffensiveStackBalance.h').read_text()
policy = (ROOT/'Sources/ArmyRecruitment.h').read_text()
strip = lambda s: '\n'.join(l for l in s.splitlines() if not l.startswith('#include') and l != '#pragma once')
fixture = r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <boost155/foreach.hpp>
#define foreach_ BOOST_155_FOREACH
enum UnitAITypes {NO_UNITAI=-1,UNITAI_ATTACK,UNITAI_ATTACK_CITY,UNITAI_ATTACK_CITY_LEMMING,
 UNITAI_PARADROP,UNITAI_PILLAGE,UNITAI_ATTACK_SEA,UNITAI_HEALER,UNITAI_HEALER_SEA,
 UNITAI_GENERAL,UNITAI_GREAT_ADMIRAL,UNITAI_PROPERTY_CONTROL,UNITAI_PROPERTY_CONTROL_SEA,
 UNITAI_SEE_INVISIBLE,UNITAI_SEE_INVISIBLE_SEA,UNITAI_CITY_DEFENSE,UNITAI_COUNTER,
 UNITAI_RESERVE,UNITAI_WORKER,UNITAI_INFILTRATOR,NUM_ROLES};
enum {NO_PLAYER=-1,NO_INDEX=-1,DOMAIN_LAND,DOMAIN_SEA,ARMY_MISSION_ATTACK_CITY,
 ARMY_MISSION_DEFEND_BORDER,NO_MISSIONAI,MISSIONAI_GUARD_CITY,MISSIONAI_GUARD_BONUS,
 MISSIONAI_GUARD_TRADE_NET,MISSIONAI_GUARD_SPY,MISSIONAI_LOAD_SETTLER,
 MISSIONAI_LOAD_ASSAULT,MISSIONAI_LOAD_SPECIAL,MISSIONAI_GROUP,ACTIVITY_AWAKE};
struct CvSelectionGroup;
struct CvUnit {UnitAITypes role;bool fight,attack,defend,cargo,human;
 CvUnit():role(UNITAI_ATTACK_CITY),fight(true),attack(true),defend(false),cargo(false),human(false){}
 UnitAITypes AI_getUnitAIType()const{return role;}bool canFight()const{return fight;}
 bool canAttack()const{return attack;}bool isOnlyDefensive()const{return defend;}
 bool isCargo()const{return cargo;}bool isHuman()const{return human;}
 int getOwner()const{return 0;}CvSelectionGroup* getGroup()const{return NULL;}};
struct CvCity{};struct CvPlot {CvCity city;const CvCity* getPlotCity()const{return &city;}} tile;
struct CvSelectionGroup {int id,army,domain,mission,clears,activity;bool human,garrison;
 std::vector<const CvUnit*> members;
 CvSelectionGroup():id(0),army(-1),domain(DOMAIN_LAND),mission(NO_MISSIONAI),clears(0),activity(-1),human(false),garrison(false){}
 const CvPlot* plot()const{return &tile;}bool AI_isCityGarrison(const CvCity*)const{return garrison;}
 const std::vector<const CvUnit*>& units()const{return members;}
 const CvUnit* getHeadUnit()const{return members.empty()?NULL:members[0];}
 int getHeadUnitAI()const{return members.empty()?NO_UNITAI:members[0]->role;}
 int getDomainType()const{return domain;}bool isHuman()const{return human;}
 int getArmyID()const{return army;}void setArmyID(int a){army=a;}int getID()const{return id;}
 int AI_getMissionAIType()const{return mission;}void AI_setMissionAI(int m,void*,void*){mission=m;}
 void clearMissionQueue(){++clears;}void setActivityType(int a){activity=a;}};
struct Player {CvSelectionGroup* groups[10];CvSelectionGroup* getSelectionGroup(int id)const{return id<0||id>=10?NULL:groups[id];}}player;
#define GET_PLAYER(X) player
struct CvArmy {int m_iID,m_eMission,m_iLeaderGroupID;std::vector<int> m_groupIDs;
 CvArmy():m_iID(3),m_eMission(ARMY_MISSION_ATTACK_CITY),m_iLeaderGroupID(0){}
 int getOwner()const{return 0;}CvSelectionGroup* getLeader()const{return player.getSelectionGroup(m_iLeaderGroupID);}
 int getID()const{return m_iID;}int getMission()const{return m_eMission;}
 void addGroup(CvSelectionGroup*);void releaseInvalidAttackGroups();void disband();};
'''
fixture += strip(balance)+'\n'+strip(policy)+'\n'
for signature in ['void CvArmy::addGroup(', 'void CvArmy::releaseInvalidAttackGroups(', 'void CvArmy::disband(']:
    fixture += function(army,signature)+'\n'
fixture += r'''
template<class T>struct FFreeListTrashArray:std::vector<T>{};
struct ArmyOwner {FFreeListTrashArray<CvArmy> m_armies;int removed;
 ArmyOwner():removed(0){}void deleteArmy(int id){for(size_t i=0;i<m_armies.size();++i)
 if(m_armies[i].getID()==id){m_armies[i].disband();m_armies.erase(m_armies.begin()+i);++removed;return;}}
 void recycle(){
''' + recycle + '\n}};\n'
fixture += r'''
int main(){CvUnit a,d,worker;d.attack=false;d.defend=true;worker.fight=worker.attack=false;worker.role=UNITAI_WORKER;
 int cases=0;
 for(int role=0;role<NUM_ROLES;++role)for(int attackers=0;attackers<8;++attackers)
 for(int defenders=0;defenders<8;++defenders)for(int domain=0;domain<2;++domain){
  CvUnit head=a;head.role=(UnitAITypes)role;head.attack=false;head.fight=false;
  CvSelectionGroup g;g.domain=domain==0?DOMAIN_LAND:DOMAIN_SEA;g.members.push_back(&head);
  for(int n=0;n<attackers;++n)g.members.push_back(&a);
  for(int n=0;n<defenders;++n)g.members.push_back(&d);
  bool combatRole=role==UNITAI_ATTACK||role==UNITAI_ATTACK_CITY||role==UNITAI_ATTACK_CITY_LEMMING||role==UNITAI_PARADROP||role==UNITAI_COUNTER||role==UNITAI_RESERVE;
  assert(ArmyRecruitment::eligible(&g)==(domain==0&&combatRole&&attackers>0&&defenders<=attackers));++cases;
 }
 CvSelectionGroup g[10];for(int n=0;n<10;++n){g[n].id=n;g[n].members.push_back(&a);player.groups[n]=&g[n];}
 CvArmy army;g[0].army=3;
 army.addGroup(&g[1]);army.addGroup(&g[1]);assert(army.m_groupIDs.size()==1);
 army.addGroup(&g[0]);assert(army.m_groupIDs.size()==1); // never recruit own leader as follower
 CvUnit defenderHead=a;defenderHead.role=UNITAI_CITY_DEFENSE;g[2].members[0]=&defenderHead;
 army.addGroup(&g[2]);assert(g[2].army==-1);
 g[3].army=8;army.addGroup(&g[3]);assert(g[3].army==8);
 g[4].mission=MISSIONAI_GUARD_BONUS;army.addGroup(&g[4]);assert(g[4].army==-1);
 // Legacy follower: its role retasks to a fort, but the old army used to drag it back.
 army.m_groupIDs.push_back(2);g[2].army=3;g[2].mission=MISSIONAI_GROUP;
 army.m_groupIDs.push_back(4);g[4].army=3;
 army.m_groupIDs.push_back(3); // stale member belongs to another army
 army.m_groupIDs.push_back(5);g[5].army=3;g[5].members.clear();
 army.releaseInvalidAttackGroups();assert(army.m_groupIDs.size()==1&&army.m_groupIDs[0]==1);
 assert(g[2].army==-1&&g[2].clears==1&&g[2].mission==NO_MISSIONAI&&g[2].activity==ACTIVITY_AWAKE);
 assert(g[4].army==-1&&g[4].clears==0&&g[4].mission==MISSIONAI_GUARD_BONUS);
 assert(g[3].army==8&&g[3].clears==0&&g[5].army==-1);
 army.releaseInvalidAttackGroups();assert(g[2].clears==1); // idempotent
 // Live promotions/deaths, not a stale cached admission decision.
 g[1].members[0]=&d;army.releaseInvalidAttackGroups();assert(g[1].army==-1&&army.m_groupIDs.empty());
 g[1].members[0]=&a;army.addGroup(&g[1]);g[1].mission=MISSIONAI_GROUP;army.disband();
 assert(g[0].army==-1&&g[1].army==-1&&army.m_iLeaderGroupID==NO_INDEX);
 assert(g[1].clears==1&&g[1].mission==NO_MISSIONAI);
 g[6].human=true;assert(!ArmyRecruitment::eligible(&g[6]));g[6].human=false;
 g[6].garrison=true;assert(!ArmyRecruitment::eligible(&g[6]));g[6].garrison=false;
 a.cargo=true;assert(!ArmyRecruitment::eligible(&g[6]));a.cargo=false;
 ArmyOwner owner;CvArmy live,obsolete;live.m_iID=1;obsolete.m_iID=2;obsolete.m_iLeaderGroupID=NO_INDEX;
 owner.m_armies.push_back(live);owner.m_armies.push_back(obsolete);owner.recycle();
 assert(owner.removed==1&&owner.m_armies.size()==1&&owner.m_armies[0].getID()==1);
 g[0].members[0]=&defenderHead;owner.recycle();assert(owner.m_armies.empty()&&owner.removed==2);
 puts("PASS actual army admission, legacy release and disband: defensive/worker/property roles, live combat balance, protected missions, duplicate/foreign membership and leader cleanup");
 printf("PASS %d exhaustive role/domain/composition cases; no persistent memory or path queries\n",cases);
}
'''
# Preserve the actual enum result type, as in the DLL.
fixture=fixture.replace('int getHeadUnitAI()const','UnitAITypes getHeadUnitAI()const')
# Legacy disband has a French comment; generated harnesses use ASCII.
compile_and_run(fixture.encode('ascii','replace').decode('ascii'),'army_recruitment')
