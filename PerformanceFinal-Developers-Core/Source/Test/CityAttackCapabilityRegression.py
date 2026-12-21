"""Execute the complete city-assault selector; do not confuse approach with attack."""
import os
import subprocess
from pathlib import Path
from NativeRegression import ROOT, function, compile_and_run

body=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),
              'bool CvUnitAI::AI_cityAttack(')
assert body.index('if (!hasMobileAttacker) return false;') < body.index('AI_searchRange(')
assert body.index('if (!hasCityAttacker) continue;') < body.index('generatePath(')
boost=ROOT/'Build/deps/Boost-1.55.0/include'
if not boost.exists():
    common=Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip())
    if not common.is_absolute():common=ROOT/common
    boost=common.resolve().parent/'Build/deps/Boost-1.55.0/include'
os.environ['INCLUDE']=str(boost)+os.pathsep+os.environ.get('INCLUDE','')
fixture=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <boost155/foreach.hpp>
#define foreach_ BOOST_155_FOREACH
#define PROFILE_FUNC()
#define FAssert(X) assert(X)
#define LOG_UNIT_BLOCK(LEVEL,BLOCK)
namespace MoveCheck {typedef int flags;enum{Attack=1,DeclareWar=2,IgnoreLocation=4};}
enum {MISSION_SKIP,MISSION_MOVE_TO,MOVE_DIRECT_ATTACK,UNITAI_CITY_DEFENSE};
struct CvPlot;struct Group;
struct CvCity {bool AI_isDefended()const{return true;}} city;
struct Player{bool isAnimal()const{return false;}}player;
#define GET_PLAYER(x) player
struct CvUnit {
 bool attacker,movable;int mask,checks;Group* group;
 CvUnit():attacker(false),movable(false),mask(0),checks(0),group(NULL){}
 int getOwner()const{return 0;}bool isNoCapture()const{return false;}bool isHiddenNationality()const{return false;}bool isBlendIntoCity()const{return false;}bool isCargo()const{return false;}bool canCoexistWithTeamOnPlot(int,const CvPlot&)const{return false;}
 bool canAttack()const{return attacker;}bool canMove()const{return movable;}
 bool canEnterPlot(const CvPlot*,int)const;
 Group* getGroup(){return group;}
 void AI_setUnitAIType(int){}void AI_setAsGarrison(CvCity*){}
};
struct CvPlot {
 int id,odds;bool valid,enemy,cityPlot,reachable,safe;std::vector<const CvPlot*> neighbors;
 int getTeam()const{return 1;}int getX()const{return id;}int getY()const{return 0;}
 bool isVisiblePotentialEnemyDefender(const CvUnit*)const{return true;}int getNumVisiblePotentialEnemyDefenderless(const CvUnit*)const{return 0;}
 bool isCity(bool=false)const{return cityPlot;}CvCity* getPlotCity()const{return &city;}
 const std::vector<const CvPlot*>& rect(int,int)const{return neighbors;}
} plots[5],home;
bool CvUnit::canEnterPlot(const CvPlot* p,int flags)const{
 assert(flags==(MoveCheck::Attack|MoveCheck::DeclareWar|MoveCheck::IgnoreLocation));return(mask&(1<<p->id))!=0;}
struct Group {
 std::vector<CvUnit*> members;int orders,oddsCalls,target;
 Group():orders(0),oddsCalls(0),target(-1){}
 const std::vector<CvUnit*>& units()const{return members;}
 int AI_attackOdds(const CvPlot* p,bool){++oddsCalls;return p->odds;}
 bool pushMissionInternal(int,int x,int,int){++orders;target=x;return true;}
 CvUnit* AI_ejectBestDefender(const CvPlot*){return NULL;}void pushMission(int){}
};
struct CvUnitAI: CvUnit {
 Group army;int paths,searches;const CvPlot* endpoint;
 CvUnitAI():paths(0),searches(0),endpoint(&home){group=&army;movable=true;}
 CvPlot* plot()const{return &home;}bool atPlot(const CvPlot* p)const{return p==&home;}
 int AI_searchRange(int r){++searches;return r;}
 bool AI_plotValid(const CvPlot* p)const{return p->valid;}
 bool AI_potentialEnemy(int,const CvPlot* p)const{return p->enemy;}
 bool canEnterOrAttackPlot(const CvPlot*,bool)const{return true;} // peaceful entry alone is insufficient
 bool generatePath(const CvPlot* p,int,bool,int* turns,int){++paths;*turns=1;endpoint=p;return p->reachable;}
 const CvPlot* getPathEndTurnPlot()const{return endpoint;}
 bool exposedToDanger(const CvPlot* p,int)const{return !p->safe;}
 int AI_finalOddsThreshold(const CvPlot*,int threshold)const{return threshold;}
 bool AI_cityAttack(int,int,bool);
};
bool shouldAvoidLowOddsRiverAttack(const CvUnitAI&,const CvPlot*,int){return false;}
''' + '\n#include "CityAssaultOutcome.h"\n' + body + r'''
unsigned seed=515;unsigned next(){seed=seed*1664525+1013904223;return seed;}
int main(){int cases=0,rejected=0;home.cityPlot=false;
 for(int run=0;run<40000;++run){CvUnitAI u;CvUnit members[4];bool follow=next()%2!=0;
  int count=next()%5;bool mobile=false;home.neighbors.clear();
  for(int i=0;i<count;++i){members[i].attacker=(next()%3)!=0;members[i].movable=(next()%3)!=0;
   members[i].mask=next()%32;u.army.members.push_back(&members[i]);
   mobile|=members[i].attacker&&members[i].movable;}
  int expected=-1,best=0;
  for(int k=0;k<5;++k){CvPlot& p=plots[k];p.id=k;p.odds=next()%101;
   p.valid=next()%5!=0;p.enemy=next()%5!=0;p.cityPlot=next()%5!=0;p.safe=true;p.reachable=next()%4!=0;
   home.neighbors.push_back(&p);bool capable=false;
   for(int j=0;j<count;++j)capable|=members[j].attacker&&members[j].movable&&(members[j].mask&(1<<k))!=0;
   if(p.valid&&p.enemy&&p.cityPlot&&capable&&(follow||p.reachable)&&p.odds>=35&&p.odds>best){best=p.odds;expected=k;}
  }
  bool result=u.AI_cityAttack(3,35,follow);
  assert(result==(expected>=0));assert(u.army.target==expected);assert(u.army.orders==(expected>=0?1:0));
  if(!mobile){assert(u.searches==0&&u.paths==0&&u.army.oddsCalls==0);++rejected;}
  ++cases;
 }
 // A defensive head with a legal mobile attacker must still be allowed to attack.
 CvUnitAI u;CvUnit defender,attacker;defender.attacker=false;defender.movable=true;
 attacker.attacker=attacker.movable=true;attacker.mask=1;u.army.members.push_back(&defender);u.army.members.push_back(&attacker);
 plots[0].valid=plots[0].enemy=plots[0].cityPlot=plots[0].reachable=plots[0].safe=true;plots[0].odds=100;plots[0].id=0;
 home.neighbors.clear();home.neighbors.push_back(&plots[0]);assert(u.AI_cityAttack(3,35,false));
 // Arrival/status/capture restrictions may remove the last legal attacker: no path and no order.
 attacker.mask=0;u.paths=u.army.orders=u.army.oddsCalls=0;
 assert(!u.AI_cityAttack(3,35,true));assert(u.paths==0&&u.army.orders==0&&u.army.oddsCalls==0);
 printf("PASS actual complete city-attack selector: %d cases, %d pure/nonmobile groups rejected before scan/path; mixed heads and per-city legal entry checked\n",cases,rejected);
}
'''
compile_and_run(fixture,'CityAttackCapabilityRegression')
