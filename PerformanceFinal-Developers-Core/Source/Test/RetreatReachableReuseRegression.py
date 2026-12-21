"""Execute the actual retreat flag/view dispatch through all four passes."""
from NativeRegression import ROOT,function,compile_and_run
s=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),'bool CvUnitAI::AI_retreatToCity(')
a=s.index('    CvReachablePlotSet cautiousView(')
b=s.index('\n\t\tforeach_(const CvCity * cityX',a)
dispatch=s[a:b].replace('iPass < 4','iPass < passes')
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
enum{MOVE_IGNORE_DANGER=4};struct CvPlot{};
int calls,seen[4],sizes[4];void* getGroup(){return 0;}
struct CvReachablePlotSet{int flags;CvReachablePlotSet(void*,int f):flags(f){}
 void PopulateForTargets(const std::vector<CvPlot*>& goals,int range){assert(range==73);assert(goals.size()==3);++calls;}
};
void run(int passes){int iSearchRange=73;CvPlot p;std::vector<CvPlot*> targets(3,&p);
DISPATCH
 seen[iPass]=plotSet.flags;sizes[iPass]=calls;
 }
}
int main(){for(int n=1;n<=4;++n){calls=0;run(n);assert(calls==(n<=2?1:2));for(int p=0;p<n;++p){assert(seen[p]==(p>1?MOVE_IGNORE_DANGER:0));assert(sizes[p]==(p>1?2:1));}}
 puts("PASS: actual retreat dispatch; same flags/range/targets, at most two floods for four read-only passes");}
'''
compile_and_run(fixture.replace('DISPATCH',dispatch),'RetreatReachableReuseRegression')
