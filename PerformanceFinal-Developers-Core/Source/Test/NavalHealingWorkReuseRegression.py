"""Keep land healing/group-split work reuse unchanged. Naval port recovery has its own differential test."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run
old=subprocess.check_output(['git','show','411fb34a2:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
oldheal=function(old,'bool CvUnitAI::AI_heal(').replace('CvUnitAI::AI_heal(', 'CvUnitAI::before(')
newheal=function(new,'bool CvUnitAI::AI_heal(')
sea=function(new,'void CvUnitAI::AI_attackSeaMove(')
start=sea.index('if (AI_heal(50, 3))')
end=sea.index('\n\t}\n',start)
pair=sea[start:end].replace('return;', 'return true;')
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
enum {MISSION_HEAL, MISSION_CLAIM_TERRITORY, DOMAIN_LAND, DOMAIN_SEA};
namespace NavalCommitment {enum {REPAIR};}
struct CvUnitAI;
struct Group;
struct Plot {int damage,owner,defenders,rate;bool city,adjacent,hostile;
 int getTotalTurnDamage(Group*)const{return damage;}bool isCity(bool=false)const{return city;}
 int getOwner()const{return owner;}int getTeam()const{return hostile?1:0;}
 int getNumVisibleAdjacentEnemyDefenders(CvUnitAI*)const{return adjacent?1:0;}
 int getNumDefenders(int)const{return defenders;}} tile;
struct Team {bool isAtWar(int x){return x==1;}} team;
long healQueries,refugeQueries;std::vector<int> missions;
struct Group {std::vector<CvUnitAI*> members;
 bool canStartMission(int,int,int){return false;}
 int getNumUnits(){return (int)members.size();}std::vector<CvUnitAI*>& units(){return members;}
 void pushMission(int type,int=-1,int=-1,int=0,bool=false,bool=false,int=0,Plot*=NULL);
};
struct CvUnitAI {int id,damage,turns;bool human,always,moved,claim,canheal;Group* group;
 void AI_rememberNavalCommitment(int,const Plot*){}
 Group solo;bool cityResult,safetyResult,retreatResult;
 Plot* plot(){return &tile;}Group* getGroup(){return group;}
 // This fixture deliberately covers land; shipyard dispatch must stay unreachable.
 bool isHurt(){return damage>0;}bool AI_shipyardRepair(){assert(false);return false;}
 int getDomainType(){return DOMAIN_LAND;}bool isHuman(){return human;}int getDamage(){return damage;}int getMaxHP(){return 100;}
 int getLeaderUnitType(){return NO_UNIT;}bool hasMoved(){return moved;}bool isAlwaysHeal(){return always;}
 int healTurns(Plot*){++healQueries;return turns;}bool canHeal(Plot*){return canheal;}
 int getOwner(){return 0;}int getTeam(){return 0;}bool canClaimTerritory(Plot*){return claim;}
 int healRate(Plot*){return tile.rate;}
 bool AI_moveIntoCity(int){++refugeQueries;return cityResult;}
 bool AI_healingCity(){++refugeQueries;return cityResult;}
 bool AI_retreatToCity(){++refugeQueries;return retreatResult;}
 bool AI_healingSafety(int){++refugeQueries;return safetyResult;}
 void joinGroup(Group*){for(size_t i=0;i<group->members.size();++i)if(group->members[i]==this){group->members.erase(group->members.begin()+i);break;}solo.members.clear();solo.members.push_back(this);group=&solo;}
 bool before(int,int);bool AI_heal(int,int);
 bool oldPair(){return before(50,3)||before(0,MAX_INT);}
 bool newPair(){PAIR_CODE return false;}
};
typedef CvUnitAI CvUnit;
typedef Group CvSelectionGroup;
void Group::pushMission(int type,int,int,int,bool,bool,int,Plot*){for(size_t i=0;i<members.size();++i)missions.push_back(100*members[i]->id+type);}
OLD
NEW
unsigned rng=419;unsigned next(){rng=1664525*rng+1013904223;return rng;}
struct Case {CvUnitAI units[6];Group group;
 Case(unsigned seed){rng=seed;int n=1+next()%6;tile.damage=next()%9==0;tile.owner=next()%2;tile.defenders=n+next()%8;tile.rate=next()%16;tile.city=next()%3==0;tile.adjacent=next()%2;tile.hostile=next()%2;
 bool human=next()%5==0,claim=next()%4==0,city=next()%5==0,safety=next()%7==0,retreat=next()%9==0;
 for(int i=0;i<n;++i){CvUnitAI& u=units[i];u.id=i;u.damage=next()%101;u.turns=next()%6;u.always=next()%7==0;u.moved=next()%3==0;u.human=human;u.claim=claim;u.canheal=next()%3==0;u.group=&group;u.cityResult=city;u.safetyResult=safety;u.retreatResult=retreat;group.members.push_back(&u);}}
};
int main(){long oldHeals=0,newHeals=0,oldRefuge=0,newRefuge=0;int cases=0;
 for(unsigned seed=1;seed<=60000;++seed){
  Case a(seed);missions.clear();healQueries=refugeQueries=0;bool x=a.units[0].before(10,2);std::vector<int> expected=missions;int left=a.units[0].group->getNumUnits();oldHeals+=healQueries;
  Case b(seed);missions.clear();healQueries=refugeQueries=0;bool y=b.units[0].AI_heal(10,2);newHeals+=healQueries;
  assert(x==y&&expected==missions&&left==b.units[0].group->getNumUnits());
  Case c(seed);missions.clear();healQueries=refugeQueries=0;x=c.units[0].oldPair();expected=missions;left=c.units[0].group->getNumUnits();oldRefuge+=refugeQueries;
  Case d(seed);missions.clear();healQueries=refugeQueries=0;y=d.units[0].newPair();newRefuge+=refugeQueries;
  assert(x==y&&expected==missions&&left==d.units[0].group->getNumUnits());++cases;
 }
 assert(newHeals<oldHeals&&newRefuge<=oldRefuge);
 printf("PASS %d actual healing/group-split decisions and naval dispatches; heal-turn queries %ld -> %ld; refuge/safety queries %ld -> %ld; no persistent cache\n",cases,oldHeals,newHeals,oldRefuge,newRefuge);
}
'''.replace('Plot*=NULL','Plot* =NULL').replace('PAIR_CODE',pair).replace('OLD',oldheal).replace('NEW',newheal)
# Repeat eligibility remains for both thresholds wherever splitting is legal.
assert 'if (AI_heal())' in sea
fixture=fixture.replace('bool AI_heal(int,int);','bool AI_heal(int=0,int=MAX_INT);')
compile_and_run(fixture,'naval_healing_work_reuse')
print('The two original naval healing attempts are retained. Only unused split-candidate evaluation is removed.')
