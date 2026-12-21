"""Actual VC71 frontier reuse versus prior full-map seed reconstruction."""
import ast,re,subprocess
from NativeRegression import ROOT,function,compile_and_run
BASE='3b0b1360b'
tree=ast.parse((ROOT/'Test/ReachableExpansionRegression.py').read_text())
fixture=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='fixture' for t in n.targets))
old=subprocess.check_output(['git','show',BASE+':Sources/CvReachablePlotSet.cpp'],cwd=ROOT).decode('latin1')
oldHeader=subprocess.check_output(['git','show',BASE+':Sources/CvReachablePlotSet.h'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvReachablePlotSet.cpp').read_text(encoding='latin1')
newHeader=(ROOT/'Sources/CvReachablePlotSet.h').read_text(encoding='latin1')
def actual(s,h,name):
 s=re.sub(r'^#include [^\n]+\n','',s,flags=re.M)
 h=re.sub(r'^#include [^\n]+\n','',h,flags=re.M)
 # Compare the frontier algorithms with one identical coordinate hash. The
 # master hash change intentionally changes the historical pointer iteration.
 h=h.replace('stdext::hash_map<CvPlot*,CvReachablePlotInfo>', 'stdext::hash_map<CvPlot*,CvReachablePlotInfo,StablePlotHash<CvPlot> >')
 s=s.replace('stdext::hash_map<CvPlot*,CvReachablePlotInfo>', 'stdext::hash_map<CvPlot*,CvReachablePlotInfo,StablePlotHash<CvPlot> >')
 h=re.sub(r'stdext::hash_map<CvPlot\*,\s+CvReachablePlotInfo>', 'stdext::hash_map<CvPlot*,CvReachablePlotInfo,StablePlotHash<CvPlot> >',h)
 s=re.sub(r'stdext::hash_map<CvPlot\*,\s+CvReachablePlotInfo>', 'stdext::hash_map<CvPlot*,CvReachablePlotInfo,StablePlotHash<CvPlot> >',s)
 # Modern Clang enforces the standard temporary-reference rule; copy this
 # iterator in the harness, matching the production compiler adaptation.
 h=h.replace('::const_iterator& itr','::const_iterator itr')
 s=s.replace('::const_iterator& itr','::const_iterator itr')
 s=s.replace(function(s,'bool CvReachablePlotSet::canMoveBetweenWithFlags('),'')
 s=re.sub(r'foreach_\(CvPlot\* pAdjacentPlot, \(\*itr\).first->adjacent\(\)\)\s*\{','for(size_t ai=0;ai<(*itr).first->adjacent().size();++ai){CvPlot* pAdjacentPlot=(*itr).first->adjacent()[ai];',s)
 h=re.sub(r'^#(?:pragma once|ifndef CvReachablePlotSet_h__|define CvReachablePlotSet_h__|endif[^\n]*)\s*$','',h,flags=re.M)
 return 'namespace '+name+'{\n'+h.replace('class CvPlot;','').replace('class CvSelectionGroup;','')+'\n'+s+'\n}\n'
fixture='#define _SILENCE_STDEXT_HASH_DEPRECATION_WARNINGS\n#include \"StablePlotHash.h\"\n'+fixture
fixture=fixture.replace('ACTUAL',actual(old,oldHeader,'Old')+actual(old,oldHeader,'Iterative')+actual(old,oldHeader,'Pilot')+actual(new,newHeader,'New'))
extra=r'''
+ clear();policy=0;int largeCases=0;
+ for(int n=0;n<100;++n){world(64+rnd(32),64+rnd(32),n%2!=0);for(size_t i=0;i<GC.map.data.size();++i)GC.map.data[i].visible=15;
+  CvSelectionGroup g={&GC.map.data[rnd(GC.map.numPlots())],0,0,0};
+  {Old::CvReachablePlotSet a(&g,0,16);New::CvReachablePlotSet b(&g,0,16);compare(a,b);
+   for(int range=17;range<=40;range+=3){trace.clear();a.Populate(range);std::vector<int> expected=trace;trace.clear();b.Populate(range);assert(trace==expected);compare(a,b);++largeCases;}}
+  clear();
+ }
+ printf("PASS: %d large-frontier extensions with identical edge/fallback/seed order and metadata\n",largeCases);
+'''.replace('\n+','\n')
marker=' traceEnabled=false;' if ' traceEnabled=false;' in fixture else ' clear();puts("PASS: correctness-only'
fixture=fixture.replace(marker,extra+'\n'+marker,1)
fixture=fixture.replace('clear();printf("MEMORY', 'printf("OBJECT old=%u new=%u bytes\\n",(unsigned)sizeof(Old::CvReachablePlotSet),(unsigned)sizeof(New::CvReachablePlotSet));clear();printf("MEMORY')
compile_and_run(fixture,'ReachableFrontierRegression')
