import subprocess
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='utf-8');old=subprocess.check_output(['git','show','b64f9ad96013cc3900d16a88c1116a95566924dc:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('utf-8')
def clean(s):
 while 'LOG_UNIT_BLOCK(' in s:
  a=s.index('LOG_UNIT_BLOCK(');b=s.index('(',a)+1;depth=1
  while depth:depth+=(s[b]=='(')-(s[b]==')');b+=1
  if s[b:b+1]==';':b+=1
  s=s[:a]+s[b:]
 return s
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define foreach_(decl,vec) for(size_t ix=0,fb=0;ix<(vec).size()&&!fb;++ix) for(bool once=true;once;once=false) for(decl=(vec)[ix];once&&(fb=1);once=false,fb=0)
enum {GAMEOPTION_ANIMAL_RECKLESS=0,MISSION_SKIP=1};
struct CvPlot{bool isVisibleToCivTeam()const;};
static bool nearCivilization=true;static int nearQueries=0;
bool CvPlot::isVisibleToCivTeam()const{return nearCivilization;}
namespace FaunaInterest{bool nearCivilization(const CvPlot*){++nearQueries;return ::nearCivilization;}}
struct Game{int turn;unsigned seed;bool reckless;int getGameTurn()const{return turn;}bool isOption(int)const{return reckless;}int getHandicapType()const{return 0;}int getSorenRandNum(int n,const char*){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}};
struct Handicap{int getAnimalAttackProb()const{return 20;}};
struct Globals{Game game;Handicap handicap;Game& getGame(){return game;}Handicap& getHandicapInfo(int){return handicap;}}GC;
struct CvUnit{bool animal,attack,hurt,fighting;CvPlot* where;CvUnit():animal(true),attack(false),hurt(false),fighting(false),where(NULL){}bool isAnimal()const{return animal;}bool canAttack()const{return attack;}bool isHurt()const{return hurt;}bool isFighting()const{return fighting;}CvPlot* plot()const{return where;}};
struct Group{std::vector<CvUnit*> members;bool held;Group():held(false){}int getNumUnits()const{return members.size();}const std::vector<CvUnit*>& units()const{return members;}void pushMission(int){held=true;}};
struct CvUnitAI: CvUnit{Group group;CvPlot center;int id,owner,calls;bool attackResult,dangerResult,safetyResult,healResult,patrolResult;CvUnitAI():id(0),owner(42),calls(0),attackResult(false),dangerResult(false),safetyResult(false),healResult(false),patrolResult(false){where=&center;group.members.push_back(this);}Group* getGroup(){return &group;}int getOwner()const{return owner;}int getID()const{return id;}int getMyAggression(int)const{return 4;}bool AI_anyAttack(int,int,int,bool){calls=calls*7+1;return attackResult;}bool exposedToDanger(const CvPlot*,int,bool){calls=calls*7+2;return dangerResult;}bool AI_safety(){calls=calls*7+3;return safetyResult;}bool AI_heal(){calls=calls*7+4;return healResult;}bool AI_patrol(bool){calls=calls*7+5;return patrolResult;}void legacy();void updated();};
'''
fixture+=clean(function(old,'void CvUnitAI::AI_animalMove(')).replace('CvUnitAI::AI_animalMove','CvUnitAI::legacy')+'\n'
fixture+=clean(function(source,'void CvUnitAI::AI_animalMove(')).replace('CvUnitAI::AI_animalMove','CvUnitAI::updated')+'\n'
fixture+=r'''
int main(){int skipped=0,normal=0;int phases[3]={0};for(int trial=0;trial<100000;++trial){CvUnitAI u;CvUnit member;member.where=u.where;u.id=trial%1000;u.owner=40+trial%6;GC.game.turn=trial%300;GC.game.reckless=(trial&1)!=0;nearCivilization=trial%4==0;u.attack=trial%7==0;u.hurt=trial%11==0;u.fighting=trial%13==0;u.animal=trial%17!=0;member.attack=trial%19==0;member.hurt=trial%23==0;member.fighting=trial%29==0;if(trial%3==0)u.group.members.push_back(&member);u.attackResult=(trial&2)!=0;u.dangerResult=(trial&4)!=0;u.safetyResult=(trial&8)!=0;u.healResult=(trial&16)!=0;u.patrolResult=(trial&32)!=0;
 bool inactive=u.animal&&!u.attack&&!u.hurt&&!u.fighting&&(GC.game.turn+u.owner+u.id)%3!=0&&!nearCivilization&&(u.group.members.size()==1||(!member.attack&&!member.hurt&&!member.fighting));
 GC.game.seed=trial+11;u.legacy();int oldCalls=u.calls;unsigned oldSeed=GC.game.seed;bool oldHeld=u.group.held;u.calls=0;u.group.held=false;GC.game.seed=trial+11;u.updated();assert(nearQueries==0);if(inactive){assert(u.calls==0&&u.group.held&&GC.game.seed==(unsigned)(trial+11));++skipped;}else{assert(u.calls==oldCalls&&GC.game.seed==oldSeed&&u.group.held==oldHeld);++normal;}}
 for(int turn=0;turn<3;++turn){GC.game.turn=turn;nearCivilization=false;for(int id=0;id<300;++id){CvUnitAI u;u.id=id;u.owner=42;u.patrolResult=true;u.updated();if(u.calls)++phases[turn];}}for(int t=0;t<3;++t)assert(phases[t]==100);
 printf("PASS 100000 actual activity decisions: %d quiet out-of-sight skips, %d unchanged active/predator/hurt/combat/mixed/non-animal decisions; exactly one third active each turn, no RNG consumed while held.\n",skipped,normal);
}
'''
compile_and_run(fixture,'fauna_activity_three_turns')
