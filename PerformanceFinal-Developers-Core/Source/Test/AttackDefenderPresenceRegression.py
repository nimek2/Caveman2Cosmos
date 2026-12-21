"""Execute both production plot traversals and both production visibility APIs.

The predicates are shared controlled dependencies: differences must come from
existence vs counting, never from replacing visibility/hostility semantics.
"""
from NativeRegression import ROOT, function, compile_and_run

source=(ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int PlayerTypes;typedef int TeamTypes;
enum {NO_PLAYER=-1,NO_TEAM=-1};
struct CvPlot;
static long checks=0;
struct CvUnit{bool dead,defender;int owner,team,hostility,visible;
 bool isDead()const{++checks;return dead;}int getOwner()const{return owner;}int getTeam()const{return team;}
 int isAlwaysHostile(const CvPlot*)const{return hostility;}
};
typedef bool (*ConstPlotUnitFunc)(const CvUnit*,int,int,const CvUnit*);
bool PUF_canDefendPotentialEnemyAgainst(const CvUnit* u,int owner,int hostile,const CvUnit*){
 return u->defender && u->owner!=owner && (hostile || u->hostility);}
bool PUF_isVisible(const CvUnit* u,int owner,int,const CvUnit*){return (u->visible&(1<<owner))!=0;}
struct CvPlot{std::vector<CvUnit*> list;int visibility;
 const std::vector<CvUnit*>& units()const{return list;}
 const void* headUnitNode()const{return list.empty()?NULL:this;}
 std::vector<const CvPlot*> rect(int,int)const{return std::vector<const CvPlot*>();}
 bool isVisible(int team,bool)const{return (visibility&(1<<team))!=0;}
 int plotCount(ConstPlotUnitFunc,int=-1,int=-1,const CvUnit*=NULL,PlayerTypes=NO_PLAYER,TeamTypes=NO_TEAM,ConstPlotUnitFunc=NULL,int=-1,int=-1,int=0)const;
 CvUnit* plotCheck(ConstPlotUnitFunc,int=-1,int=-1,const CvUnit*=NULL,PlayerTypes=NO_PLAYER,TeamTypes=NO_TEAM,ConstPlotUnitFunc=NULL,int=-1,int=-1)const;
 int getNumVisiblePotentialEnemyDefenders(const CvUnit*)const;
 bool isVisiblePotentialEnemyDefender(const CvUnit*)const;
};
'''.replace('CvUnit*=','CvUnit* =')
for sig in ['int CvPlot::plotCount(', 'CvUnit* CvPlot::plotCheck(',
            'int CvPlot::getNumVisiblePotentialEnemyDefenders(',
            'bool CvPlot::isVisiblePotentialEnemyDefender(']:
    fixture+=function(source,sig)+'\n'
fixture+=r'''
static unsigned rng=91;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
int main(){long oldChecks=0,newChecks=0;int cases=0;
 CvUnit units[600];
 for(int t=0;t<12000;++t){CvPlot p;p.visibility=rnd(16);int n=rnd(601);
  for(int i=0;i<n;++i){CvUnit& u=units[i];u.dead=rnd(7)==0;u.defender=rnd(3)!=0;
   u.owner=rnd(4);u.team=rnd(4);u.hostility=rnd(2);u.visible=rnd(16);p.list.push_back(&u);}
  for(int k=0;k<4;++k){CvUnit attacker;attacker.owner=k;attacker.team=rnd(4);attacker.hostility=rnd(2);
   checks=0;bool a=p.getNumVisiblePotentialEnemyDefenders(&attacker)>0;oldChecks+=checks;
   checks=0;bool b=p.isVisiblePotentialEnemyDefender(&attacker);newChecks+=checks;
   assert(a==b);++cases;
  }
 }
 assert(newChecks<oldChecks);
 assert(!CvPlot().isVisiblePotentialEnemyDefender(NULL));
 printf("PASS %d actual count/check queries; empty/large stacks, dead/foreign/hidden/nondefending units, team visibility and hostility; member visits %ld -> %ld; no cache or persistent fields\n",cases,oldChecks,newChecks);
}
'''
compile_and_run(fixture,'attack_defender_presence')
