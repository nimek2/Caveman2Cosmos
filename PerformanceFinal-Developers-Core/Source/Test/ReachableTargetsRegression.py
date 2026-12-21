"""Compare actual target-limited floods with full floods, using VC71 containers."""
import ast,re,subprocess
from NativeRegression import ROOT,function,compile_and_run
BASE='f6d51288e'
tree=ast.parse((ROOT/'Test/ReachableExpansionRegression.py').read_text())
fixture=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='fixture' for t in n.targets))
fixture=fixture[:fixture.index('int main(){')]
old=subprocess.check_output(['git','show',BASE+':Sources/CvReachablePlotSet.cpp'],cwd=ROOT).decode('latin1')
oldHeader=subprocess.check_output(['git','show',BASE+':Sources/CvReachablePlotSet.h'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvReachablePlotSet.cpp').read_text(encoding='latin1')
newHeader=(ROOT/'Sources/CvReachablePlotSet.h').read_text(encoding='latin1')
def actual(s,h,name):
 s=re.sub(r'^#include [^\n]+\n','',s,flags=re.M)
 s=s.replace(function(s,'bool CvReachablePlotSet::canMoveBetweenWithFlags('),'')
 s=re.sub(r'foreach_\(CvPlot\* pAdjacentPlot, \(\*itr\).first->adjacent\(\)\)\s*\{','for(size_t ai=0;ai<(*itr).first->adjacent().size();++ai){CvPlot* pAdjacentPlot=(*itr).first->adjacent()[ai];',s)
 h=re.sub(r'^#(?:pragma once|ifndef CvReachablePlotSet_h__|define CvReachablePlotSet_h__|endif[^\n]*)\s*$','',h,flags=re.M)
 return 'namespace '+name+'{\n'+h.replace('class CvPlot;','').replace('class CvSelectionGroup;','')+'\n'+s+'\n}\n'
fixture=fixture.replace('ACTUAL',actual(old,oldHeader,'Old')+actual(old,oldHeader,'Iterative')+actual(old,oldHeader,'Pilot')+actual(new,newHeader,'New'))
fixture+=r'''
int main(){int cases=0;unsigned long saved=0;
 for(int trial=0;trial<3000;++trial){
  clear();world(4+rnd(26),4+rnd(22),trial%2!=0);worldSeed=rng;policy=trial%3!=0;
  CvSelectionGroup g={&GC.map.data[rnd(GC.map.numPlots())],rnd(4),rnd(4),rnd(8)};
  int flags=rnd(16),range=trial%3==0?INT_MAX:rnd(20);
  std::vector<CvPlot*> goals;for(int k=0;k<1+trial%7;++k)goals.push_back(&GC.map.data[rnd(GC.map.numPlots())]);
  trace.clear();Old::CvReachablePlotSet before(&g,flags,range,false);size_t fullChecks=trace.size();
  trace.clear();New::CvReachablePlotSet after(&g,flags);after.PopulateForTargets(goals,range);size_t checks=trace.size();
  assert(checks<=fullChecks);saved+=(unsigned long)(fullChecks-checks);
  for(size_t k=0;k<goals.size();++k){
   Old::CvReachablePlotSet::const_iterator a=before.find(goals[k]);New::CvReachablePlotSet::const_iterator b=after.find(goals[k]);
   assert((a!=before.end())==(b!=after.end()));if(a!=before.end()){assert(a.stepDistance()==b.stepDistance());assert(a.outsideBorderDistance()==b.outsideBorderDistance());}
  }
  ++cases;
 }
 clear();world(96,64,false);policy=0;for(size_t k=0;k<GC.map.data.size();++k)GC.map.data[k].visible=15;
 CvSelectionGroup g={&GC.map.data[32*96+48],0,0,0};std::vector<CvPlot*> goals;goals.push_back(&GC.map.data[32*96+49]);goals.push_back(goals[0]);
 trace.clear();{Old::CvReachablePlotSet a(&g,0,INT_MAX,false);}size_t full=trace.size();
 trace.clear();{New::CvReachablePlotSet a(&g,0);a.PopulateForTargets(goals);assert(a.find(goals[0])!=a.end());}size_t limited=trace.size();assert(limited<full/20);
 // A private incomplete view never satisfies a subsequent full cached view.
 trace.clear();{New::CvReachablePlotSet a(&g,0,INT_MAX);}assert(trace.size()>limited);
 // A preexisting complete cache can answer targets without any edge callbacks.
 trace.clear();{New::CvReachablePlotSet a(&g,0);a.PopulateForTargets(goals);}assert(trace.empty());
 New::CvReachablePlotSet::ClearCache();goals.clear();{New::CvReachablePlotSet empty(&g,0);empty.PopulateForTargets(goals);assert(!(empty.begin()!=empty.end()));}
 clear();printf("PASS: %d target/full flood comparisons; %lu checks avoided; open-map checks %u -> %u; complete-cache reuse, duplicate/origin/unreachable goals, flags/ranges and partial-view isolation\n",cases,saved,(unsigned)full,(unsigned)limited);
}
'''
compile_and_run(fixture,'ReachableTargetsRegression')
