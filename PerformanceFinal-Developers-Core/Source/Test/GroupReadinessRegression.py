"""Real ready predicates retain validation side effects while rejecting idle groups early."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run
old=subprocess.check_output(['git','show','4fb026c4f:Sources/CvSelectionGroup.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvSelectionGroup.cpp').read_text(encoding='latin1')
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
enum {ACTIVITY_AWAKE,ACTIVITY_SLEEP,ACTIVITY_HEAL,ACTIVITY_SENTRY,ACTIVITY_INTERCEPT};
static long checks;
struct CvUnit {bool movable;bool canMove()const{++checks;return movable;}
 struct fn {struct canMove {bool operator()(const CvUnit* u)const{return u->canMove();}};};};
namespace algo {
 template<class R,class P>bool all_of(const R& r,P p){for(size_t i=0;i<r.size();++i)if(!p(r[i]))return false;return true;}
 template<class R,class P>bool any_of(const R& r,P p){for(size_t i=0;i<r.size();++i)if(p(r[i]))return true;return false;}
 template<class R,class P>int count_if(const R& r,P p){int n=0;for(size_t i=0;i<r.size();++i)if(p(r[i]))++n;return n;}
}
struct CvSelectionGroup {std::vector<const CvUnit*> members;int activity;bool mission,busy,cargo;int busyQueries;
 int getNumUnits()const{return members.size();}const std::vector<const CvUnit*>& units()const{return members;}
 int getActivityType()const{return activity;}void setActivityType(int a){activity=a;}
 const void* headMissionQueueNode()const{return mission?this:0;}bool isBusy(){++busyQueries;return busy;}bool isCargoBusy()const{return cargo;}
 bool canAllMove()const;bool canAnyMove(bool);bool before(bool,bool);bool after(bool,bool);bool beforeAuto()const;bool afterAuto()const;};
'''
for sig in ['bool CvSelectionGroup::canAllMove(', 'bool CvSelectionGroup::canAnyMove(']:fixture+=function(new,sig)+'\n'
for text,name in [(old,'before'),(new,'after')]:
 fixture+=function(text,'bool CvSelectionGroup::readyToMove(').replace('::readyToMove','::'+name)+'\n'
 fixture+=function(text,'bool CvSelectionGroup::readyToAuto(').replace('::readyToAuto','::'+name+'Auto')+'\n'
fixture+=r'''
int main(){long beforeChecks=0,afterChecks=0,autoBefore=0,autoAfter=0;int cases=0,validations=0;
 for(int n=0;n<=10;++n)for(int mask=0;mask<(1<<n);++mask)for(int state=0;state<5;++state)for(int flags=0;flags<32;++flags){
  CvUnit units[10];CvSelectionGroup u;u.activity=state;u.mission=(flags&1)!=0;u.busy=(flags&2)!=0;u.cargo=(flags&4)!=0;u.busyQueries=0;
  for(int i=0;i<n;++i){units[i].movable=(mask&(1<<i))!=0;u.members.push_back(&units[i]);}
  bool any=(flags&8)!=0,validate=(flags&16)!=0;CvSelectionGroup a=u,b=u;
  checks=0;bool x=a.before(any,validate);beforeChecks+=checks;
  checks=0;bool y=b.after(any,validate);afterChecks+=checks;assert(x==y&&a.activity==b.activity);
  if(a.activity!=u.activity){++validations;assert(validate&&any&&!u.busy&&state==ACTIVITY_AWAKE);}
  checks=0;x=u.beforeAuto();autoBefore+=checks;checks=0;y=u.afterAuto();autoAfter+=checks;assert(x==y);++cases;
 }
 assert(afterChecks<beforeChecks&&autoAfter<autoBefore&&validations>0);
 printf("PASS %d real readiness decisions incl empty/mixed groups, missions, all activity modes, busy/cargo, any/all and validation; %d mixed-move sleep transitions retained; move checks %ld -> %ld; auto checks %ld -> %ld; no persistent memory\n",cases,validations,beforeChecks,afterChecks,autoBefore,autoAfter);
}
'''
compile_and_run(fixture,'group_readiness')
