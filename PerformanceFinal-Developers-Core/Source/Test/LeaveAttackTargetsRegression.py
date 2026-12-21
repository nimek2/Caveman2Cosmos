"""Actual old/new AI_leaveAttack decisions and eliminated empty-city strength queries."""
import ast, os, re, subprocess
from pathlib import Path
from NativeRegression import ROOT, function, compile_and_run
BASE='b80847336'
old=subprocess.check_output(['git','show',BASE+':Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
collector=function(new,'bool CvUnitAI::AI_leaveAttack(').split('if (targets.empty())')[0]
assert collector.index('isVisibleEnemyUnit') < collector.index('canEnterOrAttackPlot')
# The victim API itself checks canAttack(defender), including base canAttack().
# The new behavioral requirement is legal Attack entry, not merely duplicating
# that capability check before asking the victim API.
plot_source=(ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
assert '(!bCheckCanAttack || !pAttacker || pAttacker->canAttack(*unitX))' in function(plot_source,'bool CvPlot::hasDefender(')

tree=ast.parse((ROOT/'Test/DefensiveAttackPreflightRegression.py').read_text())
fixture=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
             and any(isinstance(t,ast.Name) and t.id=='fixture' for t in n.targets))
# This fixture supplies its own richer city and city-plot relationship below.
for common in ('struct CvCity {int getOwner()const{return 0;}};\n',
               ' CvCity* getPlotCity()const{return NULL;}\n'):
 assert fixture.count(common)==1
 fixture=fixture.replace(common,'',1)
fixture=fixture.replace('#define PROFILE_FUNC()', '#define PROFILE_FUNC()\n#define PROFILE_EXTRA_FUNC()')
# Use the real break/continue semantics, including nested group iteration.
fixture,replacements=re.subn(r'^#define foreach_\([^\n]+', '#include <boost155/foreach.hpp>\n#define foreach_ BOOST_155_FOREACH',
                            fixture, flags=re.M)
assert replacements==1
boost=ROOT/'Build/deps/Boost-1.55.0/include'
if not boost.exists():
 common=Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip())
 if not common.is_absolute():common=ROOT/common
 boost=common.resolve().parent/'Build/deps/Boost-1.55.0/include'
os.environ['INCLUDE']=str(boost)+os.pathsep+os.environ.get('INCLUDE','')
fixture=fixture.replace('struct CvUnitAI;', '''struct CvUnitAI; struct CvCity;
static CvCity* cityRef=0;
static int ourQueries=0,enemyQueries=0,countQueries=0,oddsCalls=0,defenderCount=0;
enum { PUF_canDefend=1 };''',1)
fixture=fixture.replace('danger,avoid,knownRoute;', 'danger,avoid,knownRoute,valid;')
# The common attack fixture now models mobile ordinary attackers. This sortie
# fixture has its own richer CvUnit stub below.
start=fixture.index('namespace MoveCheck{')
end=fixture.index('struct Group {',start)
fixture=fixture[:start]+fixture[end:]
fixture=fixture.replace(' const std::vector<CvUnit*>& units()const{return attackers;}\n','')
fixture=fixture.replace('struct CvUnitAI;', 'struct CvUnitAI;struct CvUnit;namespace MoveCheck{enum {Attack=1,IgnoreLocation=2};}',1)
fixture=fixture.replace('knownRoute,valid;', 'knownRoute,valid,liveVictim,enemyCity,captureEntry;')
fixture=fixture.replace('int getX()const{return id;}', '''bool hasDefender(bool,int,int,const CvUnit*,bool)const;
 bool isEnemyCity(const CvUnit&)const{return enemyCity;}
 int getX()const{return id;}''',1)
fixture=fixture.replace('struct Group {', '''struct CvUnit {
 bool movable,entry,victim,nocapture,attackable;
 CvUnit():movable(true),entry(true),victim(true),nocapture(false),attackable(true){}
 bool canAttack()const{return attackable;}bool canMove()const{return movable;}bool isNoCapture()const{return nocapture;}
 bool canEnterOrAttackPlot(const CvPlot* p,bool)const{return entry&&p->allowed;}
 bool canEnterPlot(const CvPlot* p,int)const{return entry&&p->captureEntry;}
};
bool CvPlot::hasDefender(bool,int,int,const CvUnit* u,bool)const{return liveVictim&&u->victim&&u->attackable;}
static std::vector<CvUnit*> sortieUnits;
struct Group {
 const std::vector<CvUnit*>& units()const{return sortieUnits;}
''',1)
fixture=fixture.replace('int getX()const{return id;}', '''CvCity* getPlotCity()const;
 int plotCount(int,int,int,void*,int)const{++countQueries;return defenderCount;}
 int getX()const{return id;}''',1)
fixture=fixture.replace('struct Group {', '''struct Group {
 int AI_attackOdds(const CvPlot* p,bool){++oddsCalls;return p->odds;}''',1)
fixture=fixture.replace('bool defensive,ambush,ranged;', 'bool defensive,ambush,ranged,defend;',1)
fixture=fixture.replace('int AI_searchRange(int r){return r;}', '''bool beforeLeave(int,int,int);bool afterLeave(int,int,int);
 bool canDefend()const{return defend;}bool AI_plotValid(const CvPlot* p)const{return p->valid;}
 int AI_searchRange(int r){return r;}''')
fixture=fixture.replace('AI_potentialEnemy(int team){', 'AI_potentialEnemy(int team,const CvPlot* =0){')
fixture=fixture.replace('AI_finalOddsThreshold(CvPlot* p,int)', 'AI_finalOddsThreshold(const CvPlot* p,int)')
fixture=fixture.replace('generatePath(CvPlot* p,int,bool,int* t,int max)const', 'generatePath(const CvPlot* p,int,bool,int* t,int max)const')
fixture=fixture.replace('end=p;return p->reachable', 'end=p->opaque<0?const_cast<CvPlot*>(p):\u0026plots[p->opaque];return p->reachable')
fixture+=r'''
struct CvCity {int owner;int getOwner()const{return owner;}} city;
CvCity* CvPlot::getPlotCity()const{return id==0?cityRef:0;}
struct Player {int our,enemy;
 int AI_getOurPlotStrength(CvPlot*,int,bool,bool){++ourQueries;return our;}
 int AI_getEnemyPlotStrength(CvPlot*,int,bool,bool){++enemyQueries;return enemy;}
} player;
#define GET_PLAYER(x) player
int plotDistance(int,int,int,int){return 1;}
'''
def clean(body):
 while 'LOG_UNIT_BLOCK(' in body:
  a=body.index('LOG_UNIT_BLOCK(');b=body.index('(',a)+1;depth=1
  while depth:depth+=(body[b]=='(')-(body[b]==')');b+=1
  if body[b:b+1]==';':b+=1
  body=body[:a]+body[b:]
 return body
fixture=(ROOT/'Sources/AttackCandidateMemo.h').read_text().replace('#pragma once','')+fixture
fixture+=clean(function(old,'bool CvUnitAI::AI_leaveAttack(')).replace('CvUnitAI::AI_leaveAttack','CvUnitAI::beforeLeave')+'\n'
fixture+=clean(function(new,'bool CvUnitAI::AI_leaveAttack(')).replace('CvUnitAI::AI_leaveAttack','CvUnitAI::afterLeave')+'\n'
fixture+=r'''
static unsigned rng=8291;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
int main(){
 CvUnit first,second;sortieUnits.push_back(&first);
 int oldOur=0,newOur=0,oldEnemy=0,newEnemy=0;
 for(int trial=0;trial<60000;++trial){
  plots.assign(1+rnd(49),CvPlot());
  for(size_t i=0;i<plots.size();++i){CvPlot& p=plots[i];p.id=i;p.owner=rnd(3)-1;p.team=rnd(3)-1;
   p.odds=rnd(101);p.threshold=rnd(100)+1;p.turns=rnd(6);p.enemy=rnd(25)==0;p.city=rnd(15)==0;
   p.allowed=true;p.opaque=-1;p.reachable=rnd(3)!=0;p.danger=rnd(5)==0;p.valid=rnd(4)!=0;
   p.liveVictim=p.enemy;p.enemyCity=p.city&&p.team==1;p.captureEntry=true;}
  plots[0].city=true;plots[0].owner=plots[0].team=0;plots[0].enemy=false;
  city.owner=rnd(3)-1;cityRef=trial%7==0?0:&city;player.our=rnd(10000);player.enemy=rnd(3)==0?0:rnd(10000);
  defenderCount=rnd(10);CvUnitAI u;u.defend=rnd(2)!=0;
  const int range=rnd(4),odds=30+rnd(60),strength=75+rnd(125);
  std::vector<CvPlot> saved=plots;action=-1;paths=oddsCalls=ourQueries=enemyQueries=0;
  bool a=u.beforeLeave(range,odds,strength);int expectedAction=action,expectedPaths=paths,expectedOdds=oddsCalls;
  oldOur+=ourQueries;oldEnemy+=enemyQueries;
  plots=saved;action=-1;paths=oddsCalls=ourQueries=enemyQueries=0;
  bool b=u.afterLeave(range,odds,strength);newOur+=ourQueries;newEnemy+=enemyQueries;
  assert(a==b && expectedAction==action && expectedPaths==paths && expectedOdds==oddsCalls);
 }
 assert(newOur<oldOur && newEnemy<oldEnemy);
 plots.assign(9,CvPlot());for(int i=0;i<9;++i){plots[i].id=i;plots[i].team=plots[i].owner=0;plots[i].valid=true;}
 plots[0].city=true;cityRef=&city;city.owner=0;defenderCount=4;player.our=500;player.enemy=0;
 CvUnitAI u;u.defend=true;ourQueries=enemyQueries=countQueries=0;assert(!u.beforeLeave(1,70,175));
 assert(ourQueries==1 && enemyQueries==1 && countQueries==1);
 ourQueries=enemyQueries=countQueries=0;assert(!u.afterLeave(1,70,175));assert(ourQueries==0 && enemyQueries==0 && countQueries==0);
 // A real target still cannot draw out the last defender.
 plots[1].allowed=true;plots[1].captureEntry=true;plots[1].opaque=-1;plots[1].enemy=plots[1].reachable=plots[1].liveVictim=true;plots[1].turns=1;plots[1].odds=100;plots[1].threshold=50;
 defenderCount=1;assert(!u.afterLeave(1,70,175));defenderCount=4;
 ourQueries=0;assert(u.afterLeave(1,70,175) && action==1 && ourQueries==0);
 // A path to the enemy whose turn endpoint is an empty staging tile must
 // not cause a defensive sortie. The old code does leave and guard returns.
 plots[1].opaque=2;plots[2].danger=false;action=-1;
 assert(u.beforeLeave(2,70,175)&&action==2);action=-1;
 assert(!u.afterLeave(2,70,175)&&action==-1);
 plots[1].opaque=-1;plots[1].allowed=false;
 assert(!u.afterLeave(2,70,175));plots[1].allowed=true;
 assert(u.afterLeave(2,70,175)&&action==1);
 // Visible hostility plus peaceful entry is not a real attack or capture.
 plots[1].liveVictim=false;plots[1].enemyCity=false;paths=0;action=-1;
 assert(u.beforeLeave(1,70,175)&&action==1);paths=0;action=-1;
 assert(!u.afterLeave(1,70,175)&&action==-1&&paths==0);
 // An actual capturable city remains valid, but no-capture / forbidden entry do not.
 plots[1].enemyCity=plots[1].captureEntry=true;
 assert(u.afterLeave(1,70,175)&&action==1);first.nocapture=true;
 assert(!u.afterLeave(1,70,175));first.nocapture=false;plots[1].captureEntry=false;
 assert(!u.afterLeave(1,70,175));plots[1].enemyCity=false;plots[1].liveVictim=true;plots[1].captureEntry=true;
 // A different mobile group member may attack; an idle/invalid member may not.
 first.victim=false;assert(!u.afterLeave(1,70,175));sortieUnits.push_back(&second);
 assert(u.afterLeave(1,70,175));second.movable=false;assert(!u.afterLeave(1,70,175));
 second.movable=true;second.entry=false;assert(!u.afterLeave(1,70,175));
 // Peaceful movement and a defender are insufficient without a real attacker.
 first.victim=true;first.attackable=false;paths=0;action=-1;
 assert(!u.afterLeave(1,70,175)&&paths==0&&action==-1);
 second.entry=true;second.attackable=true;assert(u.afterLeave(1,70,175));
 second.attackable=false;assert(!u.afterLeave(1,70,175));
 first.attackable=true;assert(u.afterLeave(1,70,175));
 plots[1].captureEntry=false;paths=0;action=-1;
 assert(!u.afterLeave(1,70,175)&&paths==0&&action==-1);
 plots[1].captureEntry=true;assert(u.afterLeave(1,70,175));
 printf("PASS: 60000 actual leaveAttack comparisons; identical target order, paths, combat evaluations and missions; strength queries own %d -> %d, enemy %d -> %d\n",oldOur,newOur,oldEnemy,newEnemy);
 puts("PASS: empty searches skip city/strength queries; zero hostile strength skips own-strength query; last-defender safety retained; staging-only and forbidden attacks rejected; no persistent storage");
 puts("PASS: peaceful coexistence never starts a sortie; real victims and city capture remain valid; all group members, movement and capture eligibility respected");
}
'''
compile_and_run(fixture,'leave_attack_targets')
