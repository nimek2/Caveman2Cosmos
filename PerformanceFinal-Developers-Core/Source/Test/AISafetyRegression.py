"""Test the actual safety bound and selection code with an independent movement oracle.

The oracle enumerates movement states (plot, turn, remaining movement), including
routes, overspending the last move, exhausted initial movement and map wrapping.
Baseline and optimized builds execute the extracted AI_safety/AI_safetyEval code
and must choose identical missions and consume identical random draws.
"""
from pathlib import Path
import argparse
import os
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--deps', type=Path, default=ROOT / 'Build/deps')
args = parser.parse_args()
out = ROOT / 'Build/AISafetyTests'
out.mkdir(parents=True, exist_ok=True)
source = (ROOT / 'Sources/CvUnitAI.cpp').read_text()

def function(signature):
    start = source.index(signature)
    opening = source.index('{', start)
    depth, end = 1, opening + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]

body = function('class SafetyMovementReach') + ';\n' + '\n'.join(function(signature) for signature in (
    'void CvUnitAI::AI_safetyEval(', 'bool CvUnitAI::AI_safety(int iRange)'))
fixture = r'''
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include <queue>
#include <map>
#include <functional>
#include <climits>
#define PROFILE_FUNC()
#define AI_PERF_SCOPE(x)
#define AI_PERF_COUNT(x,y) do{}while(0)
#define AI_PERF_SAFETY_TRACE()
#define AI_PERF_SAFETY_QUERY(x,y) do{}while(0)
#define AI_PERF_SAFETY_PREDICT(x) do{}while(0)
#define CHECK(x) do{if(!(x)){fprintf(stderr,"FAIL line %d\n",__LINE__);exit(1);}}while(0)
#define FAssert(x) CHECK(x)
#define foreach_(decl,range) for(size_t idx=0;idx<(range).size();++idx) \
 for(bool once=true;once;) for(decl=(range)[idx];once;once=false)
#define NO_PLAYER -1
#define DOMAIN_LAND 0
#define DOMAIN_SEA 1
#define DOMAIN_AIR 2
#define MOVE_IGNORE_DANGER 1
#define MPOPTION_SIMULTANEOUS_TURNS 0
#define MISSION_SKIP 0
#define MISSION_MOVE_TO 1
// Cache lifetime is covered by PlotDangerCacheRegression; this movement fixture has no mutable danger state.
struct PlotDangerCacheScope {explicit PlotDangerCacheScope(int){}};
const int W=13,N=W*W,MAXMOVES=181,TURNS=4;
struct CvUnit;struct CvUnitAI;struct CvPlot;
CvPlot* origin;CvPlot* endPlot;CvUnitAI* current;
int moveDenom=100,maxMoves=100,initialMoves=100,groupSize=1,domain=DOMAIN_LAND,damage=0;
bool simultaneous=false,flat=false;
unsigned randomState=1;
unsigned randomNumber(unsigned limit){randomState=randomState*1664525+1013904223;return randomState%limit;}
struct CvString {static std::string format(const char*,...){return "test";}};
void OutputDebugString(const char*){}
bool atWar(int,int){return false;}
int stepDistance(int x1,int y1,int x2,int y2) {
 int x=abs(x1-x2),y=abs(y1-y2);return std::max(std::min(x,W-x),std::min(y,W-y));
}
struct Group {
 CvUnit* head;bool friendGroup;
 int mission,target;
 Group():head(NULL),friendGroup(false),mission(-1),target(-1){}
 int getNumUnits()const{return groupSize;}
 CvUnit* getHeadUnit()const{return head;}
 bool isWaiting()const{return friendGroup;}
 bool canMove()const{return !friendGroup;}
 void pushMission(int m){mission=m;target=-1;}
 bool pushMissionInternal(int m,int x,int y,int=0){mission=m;target=y*W+x;return true;}
};
struct CvUnit {
 Group* group;int owner;
 CvUnit():group(NULL),owner(0){}
 Group* getGroup()const{return group;}
 int getOwner()const{return owner;}
 bool canDefend()const{return true;}
 bool canMove()const{return group->canMove();}
 bool isWaiting()const{return group->isWaiting();}
 int getDomainType()const{return domain;}
 int movesLeft()const{return initialMoves;}
 int maxMoves()const{return ::maxMoves;}
 CvPlot* plot()const{return origin;}
};
struct CvPlot {
 int id,owner,defense,terrainDamage,movement,end;
 bool enemy,route,danger,valid,blocked;
 std::vector<const CvUnit*> friends;
 int getX()const{return id%W;}int getY()const{return id/W;}
 int getOwner()const{return owner;}int getTeam()const{return owner;}
 bool isRoute()const{return route;}
 bool isVisibleEnemyUnit(const CvUnit*)const{return enemy;}
 int defenseModifier(int,bool)const{return defense;}
 int getTotalTurnDamage(Group*)const{return terrainDamage;}
 const std::vector<const CvUnit*>& units()const{return friends;}
  std::vector<const CvPlot*> rect(int x,int y)const;
std::vector<const CvPlot*> adjacent()const;
int movementCost(const CvUnit*,const CvPlot* from)const {
 if(flat)return moveDenom;
 return route&&from->route?1:movement;
}
} plots[N];
std::vector<const CvPlot*> CvPlot::rect(int x,int y)const {
 std::vector<const CvPlot*> v;
 for(int a=-x;a<=x;++a)for(int b=-y;b<=y;++b)
  v.push_back(&plots[((getY()+b+W*10)%W)*W+(getX()+a+W*10)%W]);
 return v;
}
std::vector<const CvPlot*> CvPlot::adjacent()const {
std::vector<const CvPlot*> v;
for(int a=-1;a<=1;++a)for(int b=-1;b<=1;++b)if(a||b)
 v.push_back(&plots[((getY()+b+W)%W)*W+(getX()+a+W)%W]);
return v;
}
struct FakePlayer {
 bool AI_getVisiblePlotDanger(const CvPlot*,int,bool)const{return true;}
 bool AI_getAnyPlotDanger(const CvPlot* p,int,bool)const{return p->danger;}
} player;
#define GET_PLAYER(x) player
struct FakeGame {
 int draws;
 FakeGame():draws(0){}
 bool isMPOption(int)const{return simultaneous;}
 int getSorenRandNum(int n,const char*){++draws;return randomNumber(n);}
};
struct Globals {FakeGame game;FakeGame& getGame(){return game;}int getMOVE_DENOMINATOR()const{return moveDenom;}}GC;
struct CvReachablePlotSet {
 struct const_iterator {
  int index;
  const_iterator(int i=0):index(i){}
  bool operator!=(const const_iterator& b)const{return index!=b.index;}
  void operator++(){++index;}
  const CvPlot* plot()const{return &plots[index];}
 };
 CvReachablePlotSet(Group*,int,int=-1){}
 void Populate(int){}
 const_iterator begin()const{return const_iterator(0);}
 const_iterator end()const{return const_iterator(N);}
};
// Independent oracle enumerates every (plot, turn, remaining) state; it does
// not use the optimized flood's earliest-turn/highest-movement dominance rule.
bool reachable[N];
void movementOracle(int range) {
std::fill(reachable,reachable+N,false);if(range<0)return;
const int stride=maxMoves+1;
std::vector<char> visited(TURNS*N*stride,0);
std::queue<int> queue;
int start=origin->id*stride+initialMoves;visited[start]=1;queue.push(start);
while(!queue.empty()) {
 int state=queue.front();queue.pop();
 int remaining=state%stride,plot=(state/stride)%N,turn=state/(stride*N);
 reachable[plot]=true;
 int nextTurn=turn+(remaining==0);if(nextTurn>range)continue;
 const CvPlot& from=plots[plot];
 for(int a=-1;a<=1;++a)for(int b=-1;b<=1;++b)if(a||b) {
  int next=((from.getY()+b+W)%W)*W+(from.getX()+a+W)%W;
  int cost=flat?moveDenom:plots[next].movement;
  if(!flat&&from.route&&plots[next].route)cost=1;
  int left=std::max(0,(remaining==0?maxMoves:remaining)-cost);
  int key=(nextTurn*N+next)*stride+left;
  if(!visited[key]) {visited[key]=1;queue.push(key);}
 }
}
}
struct CvUnitAI: CvUnit {
 int pathCalls,m_iID,m_iX,m_iY;
 CvUnitAI():pathCalls(0),m_iID(1),m_iX(0),m_iY(0){}
 int getX()const{return origin->getX();}int getY()const{return origin->getY();}
 int getTeam()const{return 0;}int getDamagePercent()const{return damage;}
 bool atPlot(const CvPlot* p)const{return p==origin;}
 bool AI_plotValid(const CvPlot* p)const{return p->valid;}
 int AI_searchRange(int range)const{return range<1?1:(range+1)*(::maxMoves/moveDenom+1);}
 std::wstring getDescription()const{return L"test";}
 bool generatePath(const CvPlot* p,int flags,bool,int* turns,int range) {
  ++pathCalls;
  if(!reachable[p->id]||(!flags&&p->blocked))return false;
  *turns=range<0?0:(stepDistance(getX(),getY(),p->getX(),p->getY())>1?1:0);
  endPlot=&plots[p->end];return true;
 }
 CvPlot* getPathEndTurnPlot()const{return endPlot;}
 void AI_safetyEval(const CvPlot*,int,int,bool,int&,const CvPlot**);
 bool AI_safety(int);
};
BODY
int main() {
 Group group,friendGroup;CvUnitAI unit;CvUnit friendUnit;
 unit.group=&group;group.head=&unit;
 friendUnit.group=&friendGroup;friendGroup.head=&friendUnit;friendGroup.friendGroup=true;
 for(int trial=0;trial<1200;++trial) {
  randomState=100+trial;moveDenom=trial%3==0?60:trial%3==1?100:120;maxMoves=moveDenom*(1+randomNumber(3));initialMoves=randomNumber(maxMoves+1);
  groupSize=trial%13==0?2:1;domain=trial%17==0?DOMAIN_AIR:trial%3==0?DOMAIN_SEA:DOMAIN_LAND;
  flat=trial%7==0;simultaneous=trial%5==0;damage=randomNumber(90);
  int range=trial%31==0?-1:randomNumber(3),search=unit.AI_searchRange(range);
  origin=&plots[randomNumber(N)];
  for(int i=0;i<N;++i) {
   CvPlot& p=plots[i];p.id=i;p.route=trial%4==0&&randomNumber(7)==0;
   p.owner=(int)randomNumber(3)-1;p.defense=randomNumber(150);p.terrainDamage=randomNumber(5)*10;
   p.movement=90+60*randomNumber(4);p.enemy=randomNumber(10)==0;p.danger=randomNumber(4)==0;
   p.valid=randomNumber(20)!=0;p.blocked=randomNumber(5)==0;p.end=randomNumber(2)==0?i:origin->id;
   p.friends.clear();if(randomNumber(9)==0)p.friends.push_back(&friendUnit);
  }
  if(flat)for(int i=0;i<N;++i)plots[i].movement=moveDenom;
  if(trial%29==0) {
   damage=99;for(int i=0;i<N;++i) {plots[i].defense=0;plots[i].terrainDamage=100;plots[i].friends.clear();}
  }
  origin->enemy=false;origin->valid=true;origin->blocked=false;
  movementOracle(range);
  // The actual flood must retain every oracle-reachable plot, even if the
 // weighted generator later rejects it for danger or other restrictions.
 SafetyMovementReach movement(&unit,range,search);
 for(int i=0;i<N;++i)if(reachable[i])CHECK(movement.canReach(&plots[i]));
 if(groupSize!=1||domain==DOMAIN_AIR||range<0)
  for(int i=0;i<N;++i)CHECK(movement.canReach(&plots[i]));
  group.mission=-1;group.target=-1;unit.pathCalls=0;GC.game.draws=0;
  bool result=unit.AI_safety(range);
  if(trial%29==0)CHECK(!result); // Both passes must run when every score rounds to zero.
  printf("%d %d %d %d %d %u %d\n",trial,result,group.mission,group.target,GC.game.draws,randomState,unit.pathCalls);
 }
 return 0;
}
'''.replace('BODY', (ROOT/'Sources/NavalRefugePathLimit.h').read_text().replace('#pragma once','') + '\n' + body)
(out / 'safety.cpp').write_text(fixture)
toolkit = args.deps / 'Microsoft Visual C++ Toolkit 2003'
environment = dict(os.environ)
environment['PATH'] = str(toolkit / 'bin') + os.pathsep + environment['PATH']
results = {}
for name, flags in [('baseline', ['/DC2C_AI_SAFETY_BASELINE']), ('optimized', []),
                    ('old-generator', ['/DUSE_OLD_PATH_GENERATOR'])]:
    command = [str(toolkit / 'bin/cl.exe'), '/nologo', '/O2', '/MD', '/EHsc', *flags,
               '/I'+str(toolkit / 'include'), '/Fe'+str(out / (name+'.exe')),
               '/Fo'+str(out / (name+'.obj')), str(out / 'safety.cpp'),
               '/link', '/LIBPATH:'+str(toolkit / 'lib')]
    subprocess.run(command, cwd=out, env=environment, check=True)
    lines = subprocess.check_output([str(out / (name+'.exe'))], cwd=out, env=environment, text=True).splitlines()
    results[name] = [line.split() for line in lines]
base, optimized = results['baseline'], results['optimized']
assert all(a[:-1] == b[:-1] for a, b in zip(base, optimized)), 'Selected mission or RNG sequence changed'
assert len(base) == len(optimized) == 1200
assert results['old-generator'] == base, 'Old generator must retain baseline evaluations'
before, after = sum(int(row[-1]) for row in base), sum(int(row[-1]) for row in optimized)
assert after < before
print('PASS: 1200 exhaustive movement-state/route/wrapping cases; identical actual safety choices and RNG; paths %d -> %d' % (before, after))
