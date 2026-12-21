"""Execute the actual early protect gate for every mixed group up to 8 units."""
import os
import subprocess
from pathlib import Path
from NativeRegression import ROOT, function, compile_and_run

body = function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),
                'bool CvUnitAI::AI_protect(')
gate = body[body.index('bool hasMobileAttacker ='):body.index('CvPlot* pLoopPlot;')]
target_gate = body[body.index('bool hasAttackTarget ='):body.index('iValue = getGroup()->AI_attackOdds(')]
assert body.index('if (!hasMobileAttacker) return false;') < body.index('CvReachablePlotSet plotSet(')
assert body.index('isVisibleEnemyUnit(this)') < body.index('bool hasAttackTarget =')
boost = ROOT/'Build/deps/Boost-1.55.0/include'
if not boost.exists():
    common = Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip())
    if not common.is_absolute():
        common = ROOT/common
    boost = common.resolve().parent/'Build/deps/Boost-1.55.0/include'
os.environ['INCLUDE'] = str(boost)+os.pathsep+os.environ.get('INCLUDE','')
fixture = r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <boost155/foreach.hpp>
#define foreach_ BOOST_155_FOREACH
int queries=0,pathSearches=0;
enum{NO_PLAYER=-1};namespace MoveCheck{enum{Attack=1,IgnoreLocation=2};}
struct CvPlot;
struct CvUnit {bool attack,movable,entry,victim;
 bool canAttack()const{++queries;return attack;}bool canMove()const{return movable;}
 bool canEnterPlot(const CvPlot*,int flags)const{assert(flags==(MoveCheck::Attack|MoveCheck::IgnoreLocation));return entry;}};
struct CvPlot {bool hasDefender(bool,int,int,const CvUnit* u,bool)const{return u->victim;}};
struct Group {std::vector<CvUnit*> members;
 const std::vector<CvUnit*>& units()const{return members;}};
struct Unit {Group group;const Group* getGroup()const{return &group;}int getOwner()const{return 3;}
 __declspec(noinline) bool protect(){
''' + gate + r'''
 ++pathSearches;return true;
 }
 __declspec(noinline) bool target(const CvPlot* pLoopPlot){
  for(int once=0;once<1;++once){
''' + target_gate + r'''
   ++pathSearches;return true;
  }
  return false;
 }
};
int main(){int cases=0;CvUnit members[8];
 for(int n=0;n<=8;++n){unsigned masks=1U<<(2*n);
  for(unsigned mask=0;mask<masks;++mask){Unit u;bool expected=false;int first=-1;
   for(int i=0;i<n;++i){members[i].attack=(mask&(1U<<(2*i)))!=0;
    members[i].movable=(mask&(2U<<(2*i)))!=0;u.group.members.push_back(&members[i]);
    if(members[i].attack&&members[i].movable){expected=true;if(first<0)first=i;}}
   queries=pathSearches=0;assert(u.protect()==expected);
   assert(pathSearches==(expected?1:0));assert(queries==(expected?first+1:n));++cases;
  }
 }
 int targetCases=0;CvPlot candidate;
 for(int n=0;n<=4;++n){unsigned masks=1U<<(4*n);
  for(unsigned mask=0;mask<masks;++mask){Unit u;bool expected=false;
   for(int i=0;i<n;++i){unsigned bits=(mask>>(4*i))&15U;
    members[i].attack=(bits&1)!=0;members[i].movable=(bits&2)!=0;
    members[i].entry=(bits&4)!=0;members[i].victim=(bits&8)!=0;
    u.group.members.push_back(&members[i]);if(bits==15)expected=true;}
   pathSearches=0;assert(u.target(&candidate)==expected);
   assert(pathSearches==(expected?1:0));++targetCases;
  }
 }
 puts("Observed defend-only helicopter: movable and peaceful entry are insufficient; no mobile attacker => no target flood, odds query or protective move");
 printf("PASS %d actual protect gates: all mixed groups of 0..8 members, mobile non-leader attackers allowed, immobile/defensive groups rejected before pathfinding, exact short-circuit query counts\n",cases);
 printf("PASS %d actual per-target gates: real attack entry and a compatible visible victim required before combat odds or path queries\n",targetCases);
}
'''
compile_and_run(fixture,'protect_mobile_attacker')
