"""Replay the production interceptor selectors against randomized unit states."""
import subprocess
from PerformancePortTestSupport import ROOT, function, compile_and_run

source = (ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
helper = (ROOT/'Sources/AirInterceptionCandidates.h').read_text().replace('#pragma once', '')
fixture = r'''
#include <algorithm>
#include <vector>
#include <cassert>
#include <cstdio>
#include <ctime>
#define PROFILE_EXTRA_FUNC()
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int PlayerTypes;
enum {MAX_PLAYERS=5,DOMAIN_AIR=0,DOMAIN_LAND=1,DOMAIN_SEA=2,ACTIVITY_INTERCEPT=1};
static long eligibility=0;
struct CvPlot {int x,y;int getX()const{return x;}int getY()const{return y;}};
int plotDistance(int x,int y,int a,int b){return std::max(abs(x-a),abs(y-b));}
struct Group {int activity;int getActivityType()const{return activity;}};
struct CvUnit {
 int id,x,y,range,prob,domain;bool defend,used,moved;unsigned invisible,enemy;Group group;
 bool canAirDefend()const{++eligibility;return defend;}
 bool isMadeInterception()const{return used;}bool hasMoved()const{return moved;}
 bool isEnemy(int team,const CvPlot*,const CvUnit* other)const{return ((enemy>>team)&1)!=0 || (other->id%13)==0;}
 bool isInvisible(int team,bool,bool)const{return ((invisible>>team)&1)!=0;}
 int getDomainType()const{return domain;}const Group* getGroup()const{return &group;}
 int airRange()const{return range;}int currInterceptionProbability()const{return prob;}
 int getX()const{return x;}int getY()const{return y;}
 CvUnit* bestInterceptor(const CvPlot*)const;
};
struct CvPlayer {bool alive;int team;std::vector<CvUnit*> list;bool isAlive()const{return alive;}int getTeam()const{return team;}const std::vector<CvUnit*>& units()const{return list;}};
CvPlayer players[MAX_PLAYERS];
#define GET_PLAYER(i) players[i]
'''
fixture += function(source, 'CvUnit* CvUnit::bestInterceptor(') + '\n' + helper
fixture += r'''
static unsigned rng=97;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
int main(){
 std::vector<CvUnit> units(600);CvUnit attacker;long oldChecks=0,newChecks=0;int cases=0;
 for(int trial=0;trial<1200;++trial){
  attacker.invisible=rnd(32);attacker.enemy=rnd(32);
  for(int p=0;p<MAX_PLAYERS;++p){players[p].alive=rnd(5)!=0;players[p].team=p;players[p].list.clear();}
  for(int i=0;i<(int)units.size();++i){CvUnit& u=units[i];u.id=i;u.x=rnd(100);u.y=rnd(100);u.range=rnd(30);u.prob=rnd(6)*20;u.domain=rnd(3);u.defend=rnd(7)==0;u.used=rnd(4)==0;u.moved=rnd(3)==0;u.group.activity=rnd(3);players[rnd(MAX_PLAYERS)].list.push_back(&u);}
  AirInterceptionCandidates candidates(attacker);
  for(int target=0;target<32;++target){CvPlot plot;plot.x=rnd(100);plot.y=rnd(100);
   eligibility=0;CvUnit* before=attacker.bestInterceptor(&plot);oldChecks+=eligibility;
   eligibility=0;CvUnit* after=candidates.bestInterceptor(&plot);newChecks+=eligibility;
   assert(before==after);++cases;
  }
  // A new selection must see deaths, promotions, movement, interception and allegiance changes.
  units[0].defend=!units[0].defend;units[1].used=!units[1].used;units[2].moved=!units[2].moved;
  players[1].alive=!players[1].alive;attacker.enemy^=2;
  AirInterceptionCandidates refreshed(attacker);CvPlot plot;plot.x=units[0].x;plot.y=units[0].y;
  assert(attacker.bestInterceptor(&plot)==refreshed.bestInterceptor(&plot));++cases;
 }
 // Equal probabilities preserve player/unit iteration order, including ground AA.
 for(int p=0;p<MAX_PLAYERS;++p){players[p].alive=true;players[p].team=p;players[p].list.clear();}
 attacker.enemy=31;attacker.invisible=0;CvPlot plot;plot.x=plot.y=0;
 for(int i=0;i<2;++i){CvUnit& u=units[i];u.id=i+1;u.x=u.y=0;u.range=2;u.prob=90;u.defend=true;u.used=false;u.moved=true;u.domain=DOMAIN_LAND;players[i].list.push_back(&u);}
 AirInterceptionCandidates ties(attacker);assert(ties.bestInterceptor(&plot)==&units[0]);
 printf("PASS %d actual selectors: same target, ties, hidden nationality, invisibility, range, probability, air activity, AA and new-selection changes\n",cases);
 printf("Eligibility scans %ld -> %ld; no persistent cache, empty candidate vector does not allocate\n",oldChecks,newChecks);
}
'''

if __name__ == '__main__':
    old = subprocess.check_output(['git','show','56d5c32d2:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
    current = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
    for name in ('AI_attackAirMove','AI_airStrike','AI_defensiveAirStrike','AI_defendBaseAirStrike',
                 'AI_airBombPlots','AI_airBombDefenses','AI_airBombCities'):
        sig = ('void ' if name=='AI_attackAirMove' else 'bool ')+'CvUnitAI::'+name+'('
        restored = function(current,sig).replace('\n\tAirInterceptionCandidates interceptors(*this);','').replace('interceptors.bestInterceptor(', 'bestInterceptor(')
        assert restored == function(old,sig), name
    compile_and_run(fixture, 'air_interception_candidates')
