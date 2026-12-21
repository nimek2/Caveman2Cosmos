"""Replay the actual player index, old/new selectors and local selector."""
from pathlib import Path
import subprocess
from NativeRegression import ROOT, function, compile_and_run

unit=(ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
player=(ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
old=subprocess.check_output(['git','show','2cb843fae:Sources/CvUnit.cpp'],cwd=ROOT).decode('latin1')
getter=function(player,'const std::vector<CvUnit*>& CvPlayer::getAirInterceptionCandidates()')
before=function(old,'CvUnit* CvUnit::bestInterceptor(').replace('CvUnit::bestInterceptor','CvUnit::legacyInterceptor',1)
after=function(unit,'CvUnit* CvUnit::bestInterceptor(')
assert after.replace('getAirInterceptionCandidates()','units()')==function(old,'CvUnit* CvUnit::bestInterceptor(')
for signature in ['void CvPlayer::uninit()','void CvPlayer::read(','CvUnit* CvPlayer::addUnit()','void CvPlayer::deleteUnit(','CvUnit* CvPlayer::getTempUnit(']:
 assert 'invalidateAirInterceptionCandidates()' in function(player,signature),signature
for signature in ['void CvUnit::reset(','CvUnit& CvUnit::operator=(','void CvUnit::changeExtraIntercept(']:
 assert 'invalidateAirInterceptionCandidates()' in function(unit,signature),signature
assert 'other.getOwner()' in function(unit,'CvUnit& CvUnit::operator=(')
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#define AI_PERF_SCOPE(x)
#define AI_PERF_COUNT(x,y)
#include <cstdio>
#include <cstdlib>
#include "AirInterceptionIndex.h"
#include "TargetDecisionDiagnostics.h"
#define PROFILE_EXTRA_FUNC()
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int PlayerTypes;
enum {MAX_PLAYERS=5,DOMAIN_AIR=0,DOMAIN_LAND=1,DOMAIN_SEA=2,ACTIVITY_INTERCEPT=1,
 GAMEOPTION_UNIT_GREAT_COMMANDERS=0,GAMEOPTION_UNIT_GREAT_COMMODORES=1};
int currentMap=0;long eligibility=0,indexUnitVisits=0;
#define CURRENT_MAP currentMap
struct Game {bool options[2];bool isOption(int k){return options[k];}} game;
struct Globals {Game& getGame(){return game;}} GC;
namespace StackPromotions {
 bool active=false;
 bool enabled(){return active;}
}
struct Info{int base;int getInterceptionProbability()const{return base;}};
struct CvPlot{int x,y;int getX()const{return x;}int getY()const{return y;}};
int plotDistance(int x,int y,int a,int b){return std::max(abs(x-a),abs(y-b));}
struct Group{int activity;int getActivityType()const{return activity;}};
struct CvUnit{
 int id,x,y,range,extra,external,stackSupport,domain;bool spy,cargo,valid,used,moved;unsigned invisible,enemy;Info info;Group group;
 const Info& getUnitInfo()const{++indexUnitVisits;return info;}
 int getExtraIntercept(bool,bool,bool ignoreSupport)const{return extra+(ignoreSupport||!StackPromotions::enabled()?0:stackSupport);}
 bool canAirDefend()const{++eligibility;
  return !spy&&currInterceptionProbability()>0&&(domain==DOMAIN_AIR||(valid&&!cargo));}
 bool isMadeInterception()const{return used;}bool hasMoved()const{return moved;}
 bool isEnemy(int team,const CvPlot*,const CvUnit* other)const{return ((enemy>>team)&1)!=0||(other->id%13)==0;}
 bool isInvisible(int team,bool,bool)const{return ((invisible>>team)&1)!=0;}
 int getDomainType()const{return domain;}const Group* getGroup()const{return &group;}
 int airRange()const{return range;}
 int currInterceptionProbability()const{return std::max(0,info.base+getExtraIntercept(false,false,false)
     +(game.options[0]||game.options[1]?external:0));}
 int getX()const{return x;}int getY()const{return y;}
 CvUnit* bestInterceptor(const CvPlot*)const;CvUnit* legacyInterceptor(const CvPlot*)const;
};
struct CvPlayer{
 bool alive;int team;std::vector<CvUnit*> list;mutable AirInterceptionIndex m_airInterceptionCandidates;
 bool isAlive()const{return alive;}int getTeam()const{return team;}
 const std::vector<CvUnit*>& units()const{return list;}
 const std::vector<CvUnit*>& getAirInterceptionCandidates()const;
 void invalidateAirInterceptionCandidates(){m_airInterceptionCandidates.invalidate();}
};
CvPlayer players[MAX_PLAYERS];
#define GET_PLAYER(i) players[i]
'''+getter+'\n'+before+'\n'+after+'\n'+(ROOT/'Sources/AirInterceptionCandidates.h').read_text().replace('#pragma once','')+r'''
unsigned rng=97;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
int main(){std::vector<CvUnit> units(600);CvUnit attacker;long oldWork=0,newWork=0;int cases=0;
 for(int trial=0;trial<2400;++trial){
  game.options[0]=trial%5==0;game.options[1]=trial%7==0;StackPromotions::active=trial%11==0;
  attacker.enemy=rnd(32);attacker.invisible=rnd(32);
  for(int p=0;p<MAX_PLAYERS;++p){players[p].alive=rnd(5)!=0;players[p].team=p;players[p].list.clear();players[p].invalidateAirInterceptionCandidates();}
  for(int i=0;i<(int)units.size();++i){CvUnit& u=units[i];u.id=i+1;u.x=rnd(80);u.y=rnd(80);u.range=rnd(30);
   u.info.base=rnd(12)==0?rnd(6)*20:0;u.extra=rnd(17)==0?rnd(80)-20:0;u.external=rnd(9)==0?50:0;u.stackSupport=rnd(13)==0?40:0;
   u.domain=rnd(3);u.spy=rnd(20)==0;u.cargo=rnd(7)==0;u.valid=rnd(8)!=0;u.used=rnd(4)==0;u.moved=rnd(3)==0;u.group.activity=rnd(3);
   players[rnd(MAX_PLAYERS)].list.push_back(&u);
  }
  AirInterceptionCandidates local(attacker);
  for(int q=0;q<16;++q){CvPlot target;target.x=rnd(80);target.y=rnd(80);
   eligibility=0;CvUnit* a=attacker.legacyInterceptor(&target);oldWork+=eligibility;
   eligibility=0;CvUnit* b=attacker.bestInterceptor(&target);newWork+=eligibility;
   assert(a==b&&a==local.bestInterceptor(&target));++cases;
  }
  // Dynamic readiness/location/cargo/health/range changes need no index reset.
  for(int i=0;i<12;++i){CvUnit& u=units[i];u.cargo=!u.cargo;u.used=!u.used;u.moved=!u.moved;u.valid=!u.valid;u.range=rnd(40);u.x=rnd(80);}
  CvPlot t;t.x=units[0].x;t.y=units[0].y;AirInterceptionCandidates fresh(attacker);
  assert(attacker.legacyInterceptor(&t)==attacker.bestInterceptor(&t));assert(attacker.bestInterceptor(&t)==fresh.bestInterceptor(&t));++cases;
  // Promotion gain/loss, deletion, creation/temp visibility and load invalidation.
  units[0].extra+=80;
  for(int p=0;p<MAX_PLAYERS;++p)players[p].invalidateAirInterceptionCandidates();
  assert(attacker.legacyInterceptor(&t)==attacker.bestInterceptor(&t));++cases;
  units[0].extra=0;units[0].info.base=0;
  players[0].list.clear();players[1].list.push_back(&units[0]);
  for(int p=0;p<MAX_PLAYERS;++p)players[p].invalidateAirInterceptionCandidates();
  assert(attacker.legacyInterceptor(&t)==attacker.bestInterceptor(&t));++cases;
  // Changing exact/commander mode always chooses the full list, even on a hit.
  game.options[0]=!game.options[0];
  assert(attacker.legacyInterceptor(&t)==attacker.bestInterceptor(&t));++cases;
  currentMap=1-currentMap;
  assert(attacker.legacyInterceptor(&t)==attacker.bestInterceptor(&t));++cases;
 }
 // Empty stable membership needs no repeated unit scan; ties preserve order.
 for(int p=0;p<MAX_PLAYERS;++p){players[p].list.clear();players[p].alive=true;players[p].team=p;players[p].invalidateAirInterceptionCandidates();}
 game.options[0]=game.options[1]=false;StackPromotions::active=false;attacker.enemy=31;attacker.invisible=0;
 for(int i=0;i<2;++i){CvUnit& u=units[i];u.id=i+1;u.info.base=90;u.extra=u.external=0;u.spy=u.cargo=u.used=u.moved=false;u.valid=true;u.domain=DOMAIN_LAND;u.x=u.y=0;u.range=2;players[0].list.push_back(&u);}
 CvPlot t;t.x=t.y=0;assert(attacker.bestInterceptor(&t)==&units[0]);long visits=indexUnitVisits;
 for(int q=0;q<1000;++q)assert(attacker.bestInterceptor(&t)==&units[0]);assert(indexUnitVisits==visits);
 for(int i=0;i<2;++i)units[i].info.base=units[i].stackSupport=0;
 players[0].invalidateAirInterceptionCandidates();
 assert(attacker.bestInterceptor(&t)==NULL);
 StackPromotions::active=true;
 units[1].stackSupport=90;
 assert(attacker.bestInterceptor(&t)==&units[1]);
 units[1].stackSupport=0;
 assert(attacker.bestInterceptor(&t)==NULL);
 StackPromotions::active=false;
 assert(newWork<oldWork);
 printf("PASS %d actual indexed/legacy/local choices: order, ties, hidden nationality, commander support, readiness/cargo/movement, membership changes, map changes\n",cases);
 printf("Eligibility checks %ld -> %ld; stable index hits do not revisit units; %u bytes/player before vector payloads\n",oldWork,newWork,(unsigned)sizeof(AirInterceptionIndex));
}
'''
compile_and_run(fixture,'air_interception_index')
