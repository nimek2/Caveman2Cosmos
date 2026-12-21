"""Actual b260/current route chooser: skip non-route XML entries, same decisions."""
import runpy,sys
import NativeRegression
from NativeRegression import ROOT,compile_and_run
captured=[]
previous=NativeRegression.compile_and_run
arguments=sys.argv[:]
try:
    NativeRegression.compile_and_run=lambda source,name:captured.append(source)
    sys.argv=['RouteRejectedBuildRegression.py','b260d5d8e']
    runpy.run_path(str(ROOT/'Test/RouteRejectedBuildRegression.py'),run_name='capture')
finally:
    NativeRegression.compile_and_run=previous
    sys.argv=arguments
assert len(captured)==1
source=captured[0]
source=source.replace('struct Globals{','long infoReads=0;struct Globals{')
source=source.replace('getBuildInfo(int b)const{return builds[b];}', 'getBuildInfo(int b)const{++infoReads;return builds[b];}')
source=source.replace('int main(){long beforeCalls=0,','int main(){long beforeReads=0,afterReads=0;long beforeCalls=0,')
source=source.replace('revolution=false;useful=', 'revolution=trial%2==0;useful=')
source=source.replace('callbacks.clear();scores=0;int x=', 'callbacks.clear();scores=0;infoReads=0;int x=')
source=source.replace('beforeCalls+=(long)callbacks.size();', 'beforeReads+=infoReads;beforeCalls+=(long)callbacks.size();')
source=source.replace('callbacks.clear();scores=0;int z=', 'callbacks.clear();scores=0;infoReads=0;int z=')
source=source.replace('afterCalls+=(long)callbacks.size();', 'afterReads+=infoReads;afterCalls+=(long)callbacks.size();assert(callbacks==oldCalls);')
source=source.replace('assert(reductions>0&&afterCalls<beforeCalls&&afterScores<beforeScores&&foreignBuilders>1000&&ownBuilders>1000);',
    'assert(reductions==0&&afterCalls==beforeCalls&&afterScores==beforeScores&&beforeReads>afterReads&&foreignBuilders>1000&&ownBuilders>1000);')
source=source.replace('printf("PASS 80000 actual route fallbacks;',
    'printf("PASS indexed route scan: metadata reads %ld -> %ld; 80000 exact b260/current decisions, callbacks/order and score reads identical in both option modes\\n",beforeReads,afterReads);\n printf("PASS 80000 actual route fallbacks;')
compile_and_run(source,'route_build_index')
