"""Execute both real healer target selectors with failed/blocked paths."""
from NativeRegression import ROOT,function,compile_and_run
import subprocess
src=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
old=subprocess.check_output(['git','show','e153d25b3:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#define PROFILE_EXTRA_FUNC()
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix)for(bool once=true;once;)for(decl=(vec)[ix];once;once=false)
typedef int UnitCombatTypes;typedef int DomainTypes;typedef int PlayerTypes;
enum{NO_UNITCOMBAT=-1,MISSION_SKIP,MISSION_MOVE_TO,MOVE_WITH_CAUTION,MISSIONAI_HEAL_SUPPORT,MISSIONAI_WAIT_FOR_ESCORT,PUF_isHealUnitCombatType,PUF_isInjuredUnitCombatType};
struct CvPlot {int id,need,injured,count,turns;bool reachable,unsafe;std::vector<const CvPlot*> targets;
 int getUnitCombatsUnsupportedByHealer(int,int,int)const{return need;}
 int getInjuredUnitCombatsUnsupportedByHealer(int,int,int)const{return injured;}
 int plotCount(int,int,int,void*,int)const{return count;}
 const std::vector<const CvPlot*>& rect(int,int)const{return targets;}
 int getX()const{return id;}int getY()const{return 0;}
};
struct Group {int selected;bool waiting;Group():selected(-1),waiting(false){}
 bool pushMissionInternal(int,int x,int,int,bool,bool,int,const CvPlot*){selected=x;return true;}
 void pushMission(int,int,int,int,bool,bool,int){waiting=true;}
};
struct Base{CvPlot* here;const CvPlot* end;Group group;int paths;Base():here(0),end(0),paths(0){}
 int getBestHealingType()const{return 0;}int getOwner()const{return 0;}int getDomainType()const{return 0;}int getNumHealSupportTotal()const{return 5;}
 bool exposedToDanger(const CvPlot* p,int odds)const{assert(odds==80);return p->unsafe;}
 bool atPlot(const CvPlot* p)const{return p==here;}Group* getGroup(){return &group;}
 bool generateIgnoreDangerPath(const CvPlot* p,int* turns){++paths;*turns=p->turns;return p->reachable;}
 bool generateSafePathforVulnerable(const CvPlot* p){end=p;return p->reachable;}
 const CvPlot* getPathEndTurnPlot()const{return end;}
};
struct Old:Base{bool AI_fulfillHealerNeed(const CvPlot*);bool AI_fulfillImmediateHealerNeed(const CvPlot*);};
struct New:Base{bool AI_fulfillHealerNeed(const CvPlot*);bool AI_fulfillImmediateHealerNeed(const CvPlot*);};
'''
fixture+='namespace scoring {\n'+function(src,'bool healerTargetSafe(').replace('const CvUnitAI* unit','const Base* unit')+'\n}\n'
for sig in ['bool CvUnitAI::AI_fulfillHealerNeed(','bool CvUnitAI::AI_fulfillImmediateHealerNeed(']:
    fixture+=function(old,sig).replace('CvUnitAI::','Old::')+'\n'+function(src,sig).replace('CvUnitAI::','New::')+'\n'
fixture+=r'''
unsigned seed=772;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
int reference(CvPlot* here,const CvPlot* list,bool immediate){int best=0,id=-1;
 for(size_t i=0;i<list->targets.size();++i){const CvPlot* p=list->targets[i];int need=immediate?p->injured:p->need;int value=0;
  if(need>0){if(p==here)value=need+5;else if(p->reachable)value=need-(immediate?p->turns:p->turns/4);}
  else value=std::min(p->count,5);
  if(value>best&&(p==here||!p->unsafe)){best=value;id=p->id;}
 }return id;
}
int main(){int cases=0;
 for(int trial=0;trial<24000;++trial){CvPlot p[24];CvPlot list;for(int i=0;i<24;++i){p[i].id=i;p[i].need=rnd(20);p[i].injured=rnd(20);p[i].count=rnd(5);p[i].turns=rnd(12);p[i].reachable=rnd(3)!=0;p[i].unsafe=rnd(3)==0;list.targets.push_back(&p[i]);}
  for(int mode=0;mode<2;++mode){New u;u.here=&p[rnd(24)];int wanted=reference(u.here,&list,mode!=0);bool result=mode?u.AI_fulfillImmediateHealerNeed(&list):u.AI_fulfillHealerNeed(&list);
   assert(result==(wanted>=0));if(wanted>=0){assert(u.group.selected==wanted||(!p[wanted].reachable&&u.group.waiting));}++cases;
  }
 }
 // A negative-scoring first path followed by a blocked target used to leak
 // its value. A zero-need target then reassigns it; no phantom target wins.
 CvPlot a,b,c,list;a.id=0;b.id=1;c.id=2;a.need=a.injured=1;b.need=b.injured=20;c.need=c.injured=0;
 a.count=b.count=c.count=0;a.turns=20;b.turns=c.turns=0;a.reachable=c.reachable=true;b.reachable=false;a.unsafe=b.unsafe=c.unsafe=false;
 list.targets.push_back(&a);list.targets.push_back(&b);list.targets.push_back(&c);
 New u;u.here=&c;assert(!u.AI_fulfillHealerNeed(&list));assert(!u.AI_fulfillImmediateHealerNeed(&list));
 // An unsafe high-value candidate must not leak into the next blocked path.
 a.need=a.injured=30;b.need=b.injured=40;a.turns=b.turns=0;a.unsafe=true;c.count=1;
 New v;v.here=&c;assert(v.AI_fulfillHealerNeed(&list)&&v.group.selected==2);
 New q;q.here=&c;assert(q.AI_fulfillImmediateHealerNeed(&list)&&q.group.selected==2);
 puts("PASS 48000 real healer selections against independent per-target score, failed paths, unsafe targets, local healing, no need and safe dispatch");
}
'''
compile_and_run(fixture,'HealerCandidateValueRegression')
