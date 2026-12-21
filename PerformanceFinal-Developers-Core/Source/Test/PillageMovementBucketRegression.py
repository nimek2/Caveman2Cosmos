"""Execute the actual startMission pillage dispatcher, including fractional moves."""
import subprocess,sys
from NativeRegression import ROOT,function,compile_and_run
def dispatch(s):
    f=function(s,'bool CvSelectionGroup::startMission(')
    return function(f,'if (headMissionQueueNode()->m_data.eMissionType == MISSION_PILLAGE)')
before=dispatch(subprocess.check_output(['git','show','b6ad07da4:Sources/CvSelectionGroup.cpp'],cwd=ROOT).decode('latin1'))
after=dispatch((ROOT/'Sources/CvSelectionGroup.cpp').read_text(encoding='latin1'))
fixture=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <algorithm>
// One for-loop is essential: break must leave the entire foreach, just as
// the production foreach macro does, rather than re-enter the same actor.
#define foreach_(decl,vec) for(decl=beginUnits(vec);hasUnit();pLoopUnit=nextUnit())
enum{MISSION_PILLAGE=18};struct CvPlot{};
static int attempted[256],attempts;
struct CvUnit{int moves,bombard,id;bool legal,success;
 bool canMove()const{return moves>0;}bool canPillage(const CvPlot*)const{return legal;}
 const CvPlot* plot()const{return NULL;}int movesLeft()const{return moves;}int getBombardRate()const{return bombard;}
 bool pillage(){attempted[attempts++]=id;if(!success)return false;moves=std::max(0,moves-100);return true;}
};
static const std::vector<CvUnit*>* range;static size_t cursor;
static CvUnit* beginUnits(const std::vector<CvUnit*>& v){range=&v;cursor=0;return v.empty()?NULL:v[0];}
static bool hasUnit(){return cursor<range->size();}
static CvUnit* nextUnit(){++cursor;return hasUnit()?(*range)[cursor]:NULL;}
struct Node{struct Data{int eMissionType;}m_data;};
struct Group{std::vector<CvUnit*> list;bool human;Node node;
 const std::vector<CvUnit*>& units()const{return list;}bool isHuman()const{return human;}
 bool canAllMove()const{for(size_t i=0;i<list.size();++i)if(!list[i]->canMove())return false;return true;}
 Node* headMissionQueueNode(){node.m_data.eMissionType=MISSION_PILLAGE;return &node;}
 bool old(){bool bAction=false;OLD return bAction;}
 bool current(){bool bAction=false;NEW return bAction;}
};
static unsigned seed=78;int rnd(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
int main(){int fixed=0,identical=0,cases=0;
 for(int trial=0;trial<30000;++trial){
  Group a,b;a.human=b.human=trial%2!=0;CvUnit before[8],after[8];int count=1+rnd(8);bool allPositive=true;
  for(int i=0;i<count;++i){CvUnit u;u.id=i;u.moves=rnd(trial%3?650:100);u.bombard=rnd(2);u.legal=rnd(4)!=0;u.success=rnd(5)!=0;
   before[i]=after[i]=u;a.list.push_back(&before[i]);b.list.push_back(&after[i]);
   if(u.moves>0&&u.legal&&u.moves/(u.bombard?200:100)==0)allPositive=false;
  }
  attempts=0;bool x=a.old();int oldAttempts=attempts;int oldOrder[256];std::copy(attempted,attempted+attempts,oldOrder);
  attempts=0;bool y=b.current();
  // All former positive buckets execute first, in exactly their former order.
  // The fix can add a last fractional action after those even if the group
  // started with full movement (e.g. a different member has already stopped).
  assert(attempts>=oldAttempts);for(int i=0;i<oldAttempts;++i)assert(attempted[i]==oldOrder[i]);
  assert(!x||y);if(x==y&&attempts==oldAttempts)++identical;
  if(!x&&y)++fixed;
  // Independent progress invariant: every legal movable unit can attempt its
  // action, including the last partial movement point, unless a prior success
  // already completes the group decision.
  if(!y){for(int i=0;i<count;++i)assert(!(after[i].moves>0&&after[i].legal&&after[i].success));}
  ++cases;
 }
 for(int bombard=0;bombard<2;++bombard)for(int m=1;m<200;++m){
  Group g;g.human=false;CvUnit u={m,bombard,0,true,true};g.list.push_back(&u);attempts=0;
  const bool result=g.current();
  if(!result||attempts!=1||u.moves!=std::max(0,m-100)){printf("boundary m=%d bombard=%d result=%d attempts=%d remaining=%d\n",m,bombard,result,attempts,u.moves);fflush(stdout);}
  assert(result&&attempts==1&&u.moves==std::max(0,m-100));
 }
 // One legal low-move pillage must consume movement, so the same stale
 // resource cannot trigger fifty action-free AI updates.
 Group g;g.human=false;CvUnit u={6,0,0,true,true};g.list.push_back(&u);attempts=0;
 assert(g.current()&&u.moves==0&&attempts==1);
 assert(fixed>0);
 printf("PASS %d actual dispatch cases; positive-bucket action order preserved; %d complete decisions unchanged; %d previously lost actions execute; 398 fractional-move boundaries, mixed groups, failed actors and progress contract\n",cases,identical,fixed);
}
'''.replace('OLD',before).replace('NEW',after)
compile_and_run(fixture,'PillageMovementBucketRegression')
