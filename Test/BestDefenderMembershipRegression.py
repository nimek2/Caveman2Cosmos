"""Actual score/selector versus short-circuit owner-only best-defender query."""
import re,subprocess
from NativeRegression import ROOT,function,compile_and_run
# The pre-cache selector includes the current tie-break, origin and stack aid rules.
old=subprocess.check_output(['git','show','7aa8976ac:Sources/CvPlot.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
assert function(old,'int getDefenderScore(')==function(new,'int getDefenderScore(')
assert function(old,'CvUnit* CvPlot::getBestDefender(PlayerTypes')==function(new,'CvUnit* CvPlot::getBestDefender(PlayerTypes')
uold=subprocess.check_output(['git','show','f37534dc7:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
unew=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
sig='bool CvUnitAI::AI_guardCityBestDefender('
assert function(uold,sig).replace('pPlot->getBestDefender(getOwner()) == this','pPlot->isBestDefender(this)')==function(unew,sig)
fixture=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <map>
#include <algorithm>
#define PROFILE_FUNC()
#define PATH_OPP_ELEMENT(x)
#define FAssert(x) assert(x)
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
#define nullptr NULL
#define GET_PLAYER(x) player
namespace ECacheAccess{typedef int flags;enum {None=0,Read=1,Write=2,ReadWrite=3};}
typedef int PlayerTypes;const int NO_PLAYER=-1;
struct Player {int getTeam(){return 0;}} player;
struct CvChecksum {unsigned value;CvChecksum():value(719){}void add(int x){value=value*31+unsigned(x);}unsigned get(){return value;}};
struct CvPlot;
long scoreQueries,valueQueries;
struct CvUnit {CvPlot* tile;int owner,id,hp,predicted,value;bool dead;
 CvPlot* plot()const{return tile;}int AI_getPredictedHitPoints()const{return predicted;}bool isDead()const{return dead;}
 int getX()const{return 0;} int getY()const{return 0;} int getOwner()const{return owner;}int getID()const{return id;}int getHP()const{return hp;}
 bool isTargetOf(const CvUnit&)const{return true;}bool isInvisible(int,bool)const{return false;}
 bool isEnemy(int,const CvPlot*,const CvUnit* =NULL)const{return false;}
 bool isPotentialEnemy(int,const CvPlot*,const CvUnit* =NULL)const{return false;}
 bool canMove()const{return true;}bool isCargo()const{return false;}
 int defenderValue(const CvUnit*)const{++valueQueries;return value;}
};
namespace StackPromotions{bool detailedForCombat(bool){return true;}}
namespace TerritoryIncursions{bool targetFor(const CvUnit&,int){return false;}}
struct CombatDisplayQuery {static bool active(){return false;}};
bool isBeforeUnitCycle(const CvUnit* a,const CvUnit* b){return a->id<b->id;}
struct CvPlot {std::vector<CvUnit*> list;
 const std::vector<CvUnit*>& units()const{return list;}
 CvUnit* getBestDefender(PlayerTypes,PlayerTypes=NO_PLAYER,const CvUnit*=NULL,bool=false,bool=false,bool=false,bool=false,bool=false)const;
 bool isBestDefender(const CvUnit*)const;
};
struct unitDefenderInfo {int iHealth,iValue;bool exactAid;};typedef std::map<unsigned,unitDefenderInfo> DefenderScoreCache;
DefenderScoreCache scores;DefenderScoreCache* g_bestDefenderCache=&scores;const CvPlot* g_bestDefenderCachePlot=NULL;
SCORE
int getDefenderScore(const CvUnit* u,PlayerTypes o,PlayerTypes a,const CvUnit* attacker,bool war,bool potential,bool moves,bool assassinate,ECacheAccess::flags cache){++scoreQueries;return getDefenderScoreImpl(u,o,a,attacker,war,potential,moves,assassinate,cache);}
OLD
NEW
unsigned rng=149;unsigned next(){rng=rng*1664525+1013904223;return rng;}
void reset(){scores.clear();g_bestDefenderCachePlot=NULL;scoreQueries=valueQueries=0;}
int main(){long oldQueries=0,newQueries=0,oldValues=0,newValues=0;int cases=0;
 for(int trial=0;trial<40000;++trial){CvPlot plot,elsewhere;int n=(next()>>16)%64;std::vector<CvUnit> units(n+1);
  for(int i=0;i<=n;++i){CvUnit& u=units[i];u.tile=&plot;u.owner=i%7?0:1;u.id=i;u.hp=1+(next()>>16)%100;u.predicted=(next()>>16)%10?u.hp:0;u.dead=(next()>>16)%17==0;u.value=int((next()>>16)%40)-3;if(i<n)plot.list.push_back(&u);}
  int chosen=n?int((next()>>16)%(n+1)):0;CvUnit* candidate=&units[chosen];
  if(trial%13==0){candidate->tile=&elsewhere;plot.list.erase(std::remove(plot.list.begin(),plot.list.end(),candidate),plot.list.end());elsewhere.list.push_back(candidate);}
  for(int warm=0;warm<2;++warm){
   reset();if(warm)plot.getBestDefender(candidate->getOwner());scoreQueries=valueQueries=0;
   bool expected=plot.getBestDefender(candidate->getOwner())==candidate;oldQueries+=scoreQueries;oldValues+=valueQueries;
   reset();if(warm)plot.getBestDefender(candidate->getOwner());scoreQueries=valueQueries=0;
   bool got=plot.isBestDefender(candidate);newQueries+=scoreQueries;newValues+=valueQueries;assert(expected==got);++cases;
  }
  // Damage and a plot switch use the same existing score-cache rules.
  candidate->hp++;candidate->predicted=candidate->hp;
  reset();bool expected=plot.getBestDefender(candidate->getOwner())==candidate;reset();assert(plot.isBestDefender(candidate)==expected);
 }
 CvPlot ties;CvUnit a={&ties,0,1,100,100,20,false},b=a;b.id=2;ties.list.push_back(&a);ties.list.push_back(&b);
 reset();assert(ties.isBestDefender(&a));assert(!ties.isBestDefender(&b));assert(!ties.isBestDefender(NULL));
 a.dead=true;reset();assert(!ties.isBestDefender(&a));assert(ties.isBestDefender(&b));
 assert(newQueries<oldQueries&&newValues<=oldValues);
 printf("PASS %d cold/warm actual score/selector comparisons plus 40000 damage/plot cases; score queries %ld -> %ld; value evaluations %ld -> %ld; first-tie/dead/predicted-dead/foreign/absent candidates; existing cache only\n",cases,oldQueries,newQueries,oldValues,newValues);
}
'''.replace('const CvUnit*=NULL','const CvUnit* =NULL').replace('SCORE',function(new,'int getDefenderScore(').replace('int getDefenderScore(', 'int getDefenderScoreImpl(',1)).replace('OLD',function(old,'CvUnit* CvPlot::getBestDefender(PlayerTypes')).replace('NEW',function(new,'bool CvPlot::isBestDefender('))
compile_and_run(fixture,'best_defender_membership')
