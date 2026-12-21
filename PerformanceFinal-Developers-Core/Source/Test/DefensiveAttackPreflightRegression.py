"""Execute actual old/new AI_anyAttack for defensive roles and ships.

Explicit city-garrison staging is exercised by GarrisonAttackStagingRegression;
this fixture preserves the previous unassigned-group selector comparison.
"""
import re,subprocess
from NativeRegression import ROOT,function,compile_and_run
BASE='e10d8e24c'
old=subprocess.check_output(['git','show',BASE+':Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
def clean(s):
 while 'LOG_UNIT_BLOCK(' in s:
  a=s.index('LOG_UNIT_BLOCK(');b=s.index('(',a)+1;depth=1
  while depth:depth+=(s[b]=='(')-(s[b]==')');b+=1
  if s[b:b+1]==';':b+=1
  s=s[:a]+s[b:]
 return s
fixture=r'''
#include "TargetDecisionDiagnostics.h"
#include "NavalDecisionDiagnostics.h"
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <boost155/foreach.hpp>
#define PROFILE_FUNC()
#define PROFILE(x)
#define AI_PERF_SCOPE(x)
#define AI_PERF_COUNT(x,y)
#define FAssert(x) assert(x)
#define foreach_ BOOST_155_FOREACH
typedef int ImprovementTypes;
enum {NO_IMPROVEMENT=-1,NO_PLAYER=-1,DOMAIN_LAND=0,DOMAIN_SEA=1,MOVE_THROUGH_ENEMY=4,ACTIVITY_ID_ANY_ATTACK=0,MISSION_MOVE_TO=1,MOVE_DIRECT_ATTACK=2,MISSIONAI_ASSAULT=3};
struct CvUnitAI;
struct CvCity {int getOwner()const{return 0;}};
struct CvPlot {
 typedef std::vector<CvPlot*> rect_range;
 int id,owner,team,region,improvement,odds,threshold,turns,opaque;bool enemy,city,war,claim,allowed,reachable,danger,avoid,knownRoute;
 bool isVisibleEnemyUnit(const CvUnitAI*)const{return enemy;}bool isCity(bool)const{return city;}
 int getNumUnits()const{return enemy?1:0;}
 CvCity* getPlotCity()const{return NULL;}
 int getTeam()const{return team;}int getOwner()const{return owner;}int area()const{return region;}
 int getMilitaryImprovementType()const{return improvement;}
 int getImprovementType()const{return improvement;}
 int getNumVisibleEnemyTargetUnits(const CvUnitAI*)const{return enemy?1:0;}
 int getNumVisiblePotentialEnemyDefenders(const CvUnitAI*)const{return enemy?1:0;}
 bool isVisiblePotentialEnemyDefender(const CvUnitAI*)const{return enemy;}
 int getNumVisiblePotentialEnemyDefenderless(const CvUnitAI*)const{return city?1:0;}
 int getX()const{return id;}int getY()const{return 0;}
 std::vector<CvPlot*> rect(int,int)const;
};
static std::vector<CvPlot> plots;static int floods=0,paths=0,action=-1;
std::vector<CvPlot*> CvPlot::rect(int,int)const{std::vector<CvPlot*> r;for(size_t i=0;i<plots.size();++i)r.push_back(&plots[i]);return r;}
struct Info {int culture;int getCulture()const{return culture;}};
struct Globals {Info infos[3];const Info& getImprovementInfo(int i)const{return infos[i];}} GC;
struct Generator {bool haveRouteLength(CvPlot* p,void*,int,int& t){t=p->turns;return p->knownRoute;}} generator;
namespace MoveCheck{enum{Attack=1,DeclareWar=2,IgnoreLocation=4};}
struct CvUnit{bool mobile,attack,legal;CvUnit():mobile(true),attack(true),legal(true){}
 bool canMove()const{return mobile;}bool canAttack()const{return attack;}
 bool canEnterPlot(const CvPlot* p,int)const{return legal&&p->allowed;}};
static CvUnit defaultAttacker;static std::vector<CvUnit*> attackers(1,&defaultAttacker);
struct Group {
 bool AI_isCityGarrison(const CvCity*)const{return false;}
 int AI_getMissionAIType()const{return -1;}
 const std::vector<CvUnit*>& units()const{return attackers;}
 static Generator* getPathGenerator(){return &generator;}
 bool canEnterOrAttackPlot(const CvPlot* p,bool){return p->allowed;}
 bool canEnterPlot(CvPlot* p,bool){return p->reachable;}
 int AI_attackOdds(CvPlot* p,bool,bool,bool* win,int threshold){*win=p->odds>=threshold;return p->odds;}
 bool pushMissionInternal(int,int x,int,int){action=x;return true;}
};typedef Group CvSelectionGroup;
struct AssaultAttackPaths {CvPlot* endTurnPlot(const CvUnitAI*,CvPlot*,int){assert(false);return NULL;}};
struct CvReachablePlotSet {
 struct const_iterator {
  size_t ix;const_iterator(size_t i):ix(i){}const_iterator& operator++(){++ix;return *this;}
  bool operator!=(const const_iterator& x)const{return ix!=x.ix;}CvPlot* plot()const{return &plots[ix];}
  int stepDistance()const{return 0;}int getOpaqueInfo(int)const{return plots[ix].opaque;}
  void setOpaqueInfo(int,int v)const{plots[ix].opaque=v;}
 };
 CvReachablePlotSet(Group*,int,int){++floods;}const_iterator begin(){return const_iterator(0);}const_iterator end(){return const_iterator(plots.size());}
};
struct CvUnitAI {
 bool claimCapable;CvUnitAI():claimCapable(true){}
 bool defensive,ambush,ranged;int domain;mutable CvPlot* end;Group group;
 bool canMove(){return true;}bool AI_ambush(int){if(ambush)action=90;return ambush;}bool AI_rangeAttack(int){if(ranged)action=91;return ranged;}
 int AI_searchRange(int r){return r;}bool AI_isCityAIType(){return defensive;}
 CvPlot* plot()const{return &plots[0];}int area()const{return plots[0].region;}int getDomainType()const{return domain;}
 bool isCargo()const{return false;}bool isHuman()const{return false;}
 bool AI_potentialEnemy(int team){return team==1;}bool potentialWarAction(const CvPlot* p)const{return p->war;}
 bool canClaimTerritory(const CvPlot* p)const{return claimCapable&&(!p||p->claim);}
 int getOwner()const{return 0;}bool atPlot(const CvPlot* p)const{return p==plot();}Group* getGroup(){return &group;}
 bool AI_claimForts(CvReachablePlotSet*,int,int range){
  for(size_t i=0;i<plots.size();++i){CvPlot& p=plots[i];
   if(p.improvement>=0&&GC.infos[p.improvement].culture>0&&p.region==area()&&(p.war||p.owner==NO_PLAYER)&&p.claim&&p.reachable&&p.turns<=range){action=100+p.id;return true;}}
  return false;
 }
 int AI_finalOddsThreshold(CvPlot* p,int)const{return p->threshold;}
 bool generatePath(CvPlot* p,int,bool,int* t,int max)const{++paths;if(t)*t=p->turns;end=p;return p->reachable&&p->turns<=max;}
 CvPlot* getPathEndTurnPlot()const{return end;}bool exposedToDanger(const CvPlot* p,int){return p->danger;}
 CvPlot* AI_anyAttackDirectEndTurn(CvPlot*,int)const;
 bool AI_hasLocalAttackCandidate(int,int,int,bool,AttackCandidateMemo* memo=NULL,AttackCandidatePlots* candidates=NULL);bool legacy(int,int,int,bool,bool);bool updated(int,int,int,bool,bool,AssaultAttackPaths* = NULL,AttackCandidatePlots* candidates=NULL);
};
// This comparison isolates attack preflight; AnyAttackRouteFilterRegression
// exercises the physical and travel-time bounds independently.
namespace UnitTravelConnectivity {bool landUnitCanReach(const CvUnitAI*,const CvPlot*,bool){return true;}}
namespace ContractTravel {bool mayArrive(const CvUnitAI*,const CvPlot*,int){return true;}}
bool plotOpaqueInfoMatches(int opaque,int,int){return opaque==-1;}
bool shouldAvoidLowOddsRiverAttack(const CvUnitAI&,const CvPlot* p,int){return p->avoid;}
'''
fixture=(ROOT/'Sources/AttackCandidateMemo.h').read_text().replace('#pragma once','')+fixture
fixture+=function(new,'bool CvUnitAI::AI_hasLocalAttackCandidate(')+'\n'
fixture+=function(new,'CvPlot* CvUnitAI::AI_anyAttackDirectEndTurn(')+'\n'
fixture+=clean(function(old,'bool CvUnitAI::AI_anyAttack(')).replace('CvUnitAI::AI_anyAttack','CvUnitAI::legacy')+'\n'
fixture+=clean(function(new,'bool CvUnitAI::AI_anyAttack(')).replace('CvUnitAI::AI_anyAttack','CvUnitAI::updated')+'\n'
fixture+=r'''
static unsigned rng=17;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
int main(){
 GC.infos[0].culture=0;GC.infos[1].culture=1;GC.infos[2].culture=5;
 long oldFlood=0,newFlood=0;int cases=0;
 for(int trial=0;trial<16000;++trial){
  plots.assign(1+rnd(25),CvPlot());
  for(size_t i=0;i<plots.size();++i){CvPlot& p=plots[i];p.id=i;p.owner=rnd(3)-1;p.team=rnd(3)-1;p.region=rnd(2);p.improvement=rnd(4)-1;p.odds=rnd(101);p.threshold=rnd(100)+1;p.turns=rnd(5);p.opaque=rnd(10)==0?-1:0;p.enemy=rnd(12)==0;p.city=rnd(7)==0;p.war=rnd(2)!=0;p.claim=rnd(2)!=0;p.allowed=rnd(2)!=0;p.reachable=rnd(2)!=0;p.danger=rnd(5)==0;p.avoid=rnd(7)==0;p.knownRoute=rnd(3)==0;}
  plots[0].claim=false;plots[0].enemy=false;
  CvUnitAI unit;unit.defensive=rnd(2)!=0;unit.domain=rnd(2);unit.ambush=rnd(20)==0;unit.ranged=rnd(20)==0;
  int range=rnd(4),threshold=rnd(100),stack=rnd(2);bool cities=rnd(2)!=0,follow=rnd(2)!=0;
  std::vector<CvPlot> saved=plots;action=-1;floods=paths=0;
  bool before=unit.legacy(range,threshold,stack,cities,follow);int beforeAction=action,beforePaths=paths;oldFlood+=floods;
  plots=saved;action=-1;floods=paths=0;
  bool after=unit.updated(range,threshold,stack,cities,follow);newFlood+=floods;
  assert(before==after&&beforeAction==action&&beforePaths==paths);++cases;
 }
 // Peaceful garrisons and ships do not flood; other land roles are unchanged.
 plots.assign(9,CvPlot());for(size_t i=0;i<plots.size();++i){plots[i].id=i;plots[i].region=0;plots[i].improvement=-1;}
 CvUnitAI u;u.defensive=true;u.domain=DOMAIN_LAND;u.ambush=u.ranged=false;floods=0;
 assert(!u.updated(2,55,0,true,false)&&floods==0);
 u.defensive=false;assert(!u.updated(2,55,0,true,false)&&floods==0);
 u.domain=DOMAIN_SEA;assert(!u.updated(2,55,0,true,false)&&floods==0);
 // A nearby land city that the ship cannot enter is not a naval attack target.
 plots[1].city=true;plots[1].team=1;plots[1].allowed=false;floods=0;
 assert(!u.updated(2,55,0,true,false)&&floods==0);
 plots[1].city=false;plots[1].improvement=1;plots[1].war=true;plots[1].claim=false;
 u.domain=DOMAIN_LAND;u.defensive=true;floods=0;
 assert(!u.updated(2,55,0,true,false)&&floods==0);
 // Hopeless visible ships do not flood, but stack odds/territory bonuses remain authoritative.
 plots.assign(2,CvPlot());plots[0].id=0;plots[1].id=1;
 plots[0].improvement=plots[1].improvement=-1;
 plots[1].enemy=plots[1].allowed=plots[1].reachable=true;plots[1].turns=1;
 plots[1].odds=5;plots[1].threshold=55;plots[1].owner=1;
 u.domain=DOMAIN_SEA;u.defensive=false;floods=paths=0;
 assert(!u.updated(2,55,0,true,false)&&floods==0&&paths==0);
 plots[1].odds=75;floods=0;
 assert(u.updated(2,55,0,true,false)&&floods==1);
 plots[1].city=true;floods=0;
 assert(!u.updated(2,55,0,false,false)&&floods==0);

 // Whole-group capability, not the leader; ranged fire and forts remain usable.
 u.domain=DOMAIN_LAND;u.defensive=false;u.ranged=u.ambush=false;
 plots[1].city=false;plots[1].enemy=plots[1].allowed=plots[1].reachable=true;
 plots[1].odds=75;plots[1].threshold=55;plots[1].opaque=0;
 defaultAttacker.attack=false;floods=paths=0;action=-1;
 assert(!u.updated(2,55,0,true,false)&&floods==0&&paths==0&&action==-1);
 CvUnit second;attackers.push_back(&second);floods=paths=0;
 assert(u.updated(2,55,0,true,false)&&floods==1);
 second.mobile=false;floods=paths=0;assert(!u.updated(2,55,0,true,false)&&floods==0);
 second.mobile=true;second.legal=false;assert(!u.updated(2,55,0,true,false)&&floods==0);
 u.ranged=true;action=-1;assert(u.updated(2,55,0,true,false)&&action==91&&floods==0);u.ranged=false;
 u.ambush=true;assert(u.updated(2,55,0,true,false)&&action==90&&floods==0);u.ambush=false;
 plots[1].enemy=false;plots[1].improvement=1;plots[1].region=plots[0].region;
 plots[1].war=plots[1].claim=true;plots[1].turns=1;action=-1;floods=0;
 assert(u.updated(2,55,0,true,false)&&action==101&&floods==1);
 plots[1].claim=false;floods=0;assert(!u.updated(2,55,0,true,false)&&floods==0);
 printf("PASS %d actual old/new decisions; ambush/ranged first, forts, domains, odds, safety, routes, filters and identical orders; floods %ld -> %ld\n",cases,oldFlood,newFlood);
}
'''
compile_and_run(fixture,'defensive_attack_preflight')
