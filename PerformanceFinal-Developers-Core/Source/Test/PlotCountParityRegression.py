"""Execute current full/bounded counts against the pre-change production count."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

before = subprocess.check_output(['git', 'show', 'a29f3e0b03fc6d702497a4067bec38351dfc6d56:Sources/CvPlot.cpp'], cwd=ROOT).decode('latin1')
after = (ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
fixture = r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#define PROFILE_FUNC()
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int PlayerTypes;typedef int TeamTypes;enum{NO_PLAYER=-1,NO_TEAM=-1};
struct CvUnit{int id,owner,team,flags;bool dead;
 bool isDead()const{return dead;}int getOwner()const{return owner;}int getTeam()const{return team;}};
typedef bool(*ConstPlotUnitFunc)(const CvUnit*,int,int,const CvUnit*);
std::vector<int> trace;int witnessErrors=0;
bool first(const CvUnit*u,int a,int b,const CvUnit*w){trace.push_back(u->id*4+1);return ((u->flags+a+(w?w->flags:0))&3)!=b;}
bool second(const CvUnit*u,int a,int b,const CvUnit*w){trace.push_back(u->id*4+2);if(w)++witnessErrors;return (u->flags+a)%3!=b;}
struct CvPlot{bool rawNodes;std::vector<const CvUnit*> list;std::vector<const CvPlot*> nearby;
 const void*headUnitNode()const{return rawNodes||!list.empty()?this:NULL;}
 const std::vector<const CvUnit*>&units()const{return list;}
 const std::vector<const CvPlot*>&rect(int,int)const{return nearby;}
 int oldCount(ConstPlotUnitFunc,int=-1,int=-1,const CvUnit*=NULL,int=NO_PLAYER,int=NO_TEAM,ConstPlotUnitFunc=NULL,int=-1,int=-1,int=0)const;
 int plotCount(ConstPlotUnitFunc,int=-1,int=-1,const CvUnit*=NULL,int=NO_PLAYER,int=NO_TEAM,ConstPlotUnitFunc=NULL,int=-1,int=-1,int=0)const;
 int plotCountUpTo(int,ConstPlotUnitFunc,int=-1,int=-1,const CvUnit*=NULL,int=NO_PLAYER,int=NO_TEAM,ConstPlotUnitFunc=NULL,int=-1,int=-1,int=0)const;
};
'''.replace('CvUnit*=', 'CvUnit* =')
old = function(before, 'int CvPlot::plotCount(').replace('CvPlot::plotCount(', 'CvPlot::oldCount(').replace('plotX->plotCount(', 'plotX->oldCount(')
fixture += old+'\n'+function(after, 'int CvPlot::plotCount(')+'\n'+function(after, 'int CvPlot::plotCountUpTo(')
fixture += r'''
unsigned seed=491;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
int main(){long cases=0,oldVisits=0,boundedVisits=0;
 for(int trial=0;trial<2500;++trial){CvPlot tiles[9];CvUnit units[120],witness;witness.flags=rnd(16);
  for(int i=0;i<9;++i){tiles[i].rawNodes=rnd(4)==0;if(trial%11)tiles[0].nearby.push_back(&tiles[i]);}
  if(trial%3==0)tiles[0].nearby.push_back(&tiles[0]); // wrapped duplicate origin
  for(int i=0;i<120;++i){CvUnit&u=units[i];u.id=i;u.owner=rnd(3);u.team=rnd(3);u.flags=rnd(16);u.dead=rnd(5)==0;if(trial%7)tiles[rnd(9)].list.push_back(&u);}
  for(int kind=0;kind<16;++kind){int owner=kind%4-1,team=(kind/4)%4-1;
   ConstPlotUnitFunc a=kind&1?first:NULL,b=kind&2?second:NULL;
   int range=kind&4?2:0;const CvUnit*w=kind&8?&witness:NULL;
   trace.clear();int expected=tiles[0].oldCount(a,2,1,w,owner,team,b,3,2,range);std::vector<int> full=trace;
   trace.clear();assert(tiles[0].plotCount(a,2,1,w,owner,team,b,3,2,range)==expected);assert(trace==full);
   const int caps[]={-1,0,1,2,5,50,INT_MAX};
   for(int c=0;c<7;++c){trace.clear();int got=tiles[0].plotCountUpTo(caps[c],a,2,1,w,owner,team,b,3,2,range);
    assert(got==(caps[c]<=0?0:std::min(expected,caps[c])));
    assert(trace.size()<=full.size()&&std::equal(trace.begin(),trace.end(),full.begin()));++cases;oldVisits+=full.size();boundedVisits+=trace.size();}
   for(int group=0;group<5;++group){int capped=tiles[0].plotCountUpTo(group+1,a,2,1,w,owner,team,b,3,2,range);assert((expected==group)==(capped==group));}
  }
 }
 assert(witnessErrors==0&&boundedVisits<oldVisits);
 printf("PASS %ld bounded queries against production reference; full counts and predicate traces identical; short-circuit prefixes, witnesses, owner/team filters, corpses, empty/stale-node-only plots, wrapped/clipped ranges and INT_MAX caps. Predicate calls %ld -> %ld\n",cases,oldVisits,boundedVisits);
}
'''
compile_and_run(fixture, 'plot_count_parity')
