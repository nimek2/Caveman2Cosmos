"""Execute the full old/current AI_heal with ports, land garrisons and mixed fleets."""
import subprocess,sys
from NativeRegression import ROOT,function,compile_and_run
before=subprocess.check_output(['git','show','33a2f743d:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
after=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
a=function(before,'bool CvUnitAI::AI_heal(').replace('CvUnitAI::AI_heal(', 'CvUnitAI::before(')
b=function(after,'bool CvUnitAI::AI_heal(')
fixture=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <algorithm>
#include <climits>
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
#define GET_TEAM(x) team
#define NO_TEAM -1
#define NO_UNIT -1
#define MISSIONAI_CLAIM_TERRITORY 1
enum {MISSION_HEAL,MISSION_SKIP,MISSION_CLAIM_TERRITORY,DOMAIN_LAND,DOMAIN_SEA,DOMAIN_AIR};
struct CvUnitAI;struct Group;
struct Plot{int damage,owner,defenders,rate;bool city,adjacent,hostile;
 int getTotalTurnDamage(Group*)const{return damage;}bool isCity(bool=false)const{return city;}
 int getOwner()const{return owner;}int getTeam()const{return hostile?1:0;}
 int getNumVisibleAdjacentEnemyDefenders(CvUnitAI*)const{return adjacent?1:0;}
 int getNumDefenders(int)const{return defenders;}} tile;
struct Team{bool isAtWar(int x){return x==1;}}team;
int refugeQueries;std::vector<int> missions;
struct Group{std::vector<CvUnitAI*> members;
 int getNumUnits(){return (int)members.size();}std::vector<CvUnitAI*>& units(){return members;}
 bool canStartMission(int,int,int);
 void pushMission(int type,int=-1,int=-1,int=0,bool=false,bool=false,int=0,Plot* =NULL){missions.push_back(type);}
};
struct CvUnitAI{int id,damage,turns,domain;bool human,always,moved,claim,canheal;Group* group;Group solo;
 Plot* plot(){return &tile;}Group* getGroup(){return group;}bool isHuman(){return human;}
 int getDomainType(){return domain;}int getDamage(){return damage;}int getMaxHP(){return 100;}
 int getLeaderUnitType(){return NO_UNIT;}bool hasMoved(){return moved;}bool isAlwaysHeal(){return always;}
 int healTurns(Plot*){return turns;}bool canHeal(Plot*){return canheal&&damage>0&&tile.rate>0;}
 int getOwner(){return 0;}int getTeam(){return 0;}bool canClaimTerritory(Plot*){return claim;}
 int healRate(Plot*){return tile.rate;}
 bool AI_moveIntoCity(int){++refugeQueries;return false;}bool AI_healingCity(){++refugeQueries;return false;}
 bool AI_retreatToCity(){++refugeQueries;return false;}bool AI_healingSafety(int){++refugeQueries;return false;}
 void joinGroup(Group*){assert(false);}
 bool before(int,int);bool AI_heal(int,int);
};
bool Group::canStartMission(int m,int,int){assert(m==MISSION_HEAL);for(size_t i=0;i<members.size();++i)if(members[i]->canHeal(&tile))return true;return false;}
typedef CvUnitAI CvUnit;typedef Group CvSelectionGroup;
OLD
NEW
int main(){int cases=0,oldMissed=0,newMissed=0,unaffected=0,oldRefuge=0,newRefuge=0;
 for(int count=2;count<=8;count+=2)for(int hurt=0;hurt<=count;++hurt)for(int tail=0;tail<2;++tail)
 for(int garrison=0;garrison<3;++garrison)for(int human=0;human<2;++human)
 for(int domain=DOMAIN_LAND;domain<=DOMAIN_AIR;++domain)for(int city=0;city<2;++city)
 for(int hostile=0;hostile<2;++hostile)for(int rate=0;rate<2;++rate)
 for(int capable=0;capable<2;++capable)for(int moved=0;moved<2;++moved){
 tile.damage=0;tile.owner=0;tile.defenders=count+garrison*30;tile.rate=rate?20:0;
 tile.city=city!=0;tile.hostile=hostile!=0;tile.adjacent=false;
 CvUnitAI units[8];Group group;for(int i=0;i<count;++i){CvUnitAI& u=units[i];u.id=i;u.damage=(tail?i>=count-hurt:i<hurt)?3:0;u.turns=1;
 u.domain=domain;u.human=human!=0;u.always=false;u.moved=moved!=0;u.claim=false;u.canheal=capable!=0;u.group=&group;group.members.push_back(&u);}
 bool eligible=!human&&domain==DOMAIN_SEA&&city&&!hostile&&rate&&capable&&hurt>0;
 missions.clear();refugeQueries=0;bool x=units[0].before(30,2);std::vector<int> old=missions;int oq=refugeQueries;
 missions.clear();refugeQueries=0;bool y=units[0].AI_heal(30,2);int nq=refugeQueries;
 if(eligible){oldMissed+=!(x&&old.size()==1&&old[0]==MISSION_HEAL);newMissed+=!(y&&missions.size()==1&&missions[0]==MISSION_HEAL);oldRefuge+=oq;newRefuge+=nq;}
 else {assert(x==y&&old==missions);++unaffected;}++cases;
 }
 assert(oldMissed>0);assert(EXPECT?newMissed==0:newMissed==oldMissed);
 printf("PASS %d actual full AI_heal decisions; port repair denied by unrelated garrison %d -> %d; %d unaffected decisions identical; refuge scans in repair cases %d -> %d\n",cases,oldMissed,newMissed,unaffected,oldRefuge,newRefuge);
}
'''.replace('OLD',a).replace('NEW',b).replace('EXPECT','0' if '--reproduce' in sys.argv else '1')
compile_and_run(fixture,'NavalPortRepairRegression')
