"""Differential test of actual pool builders using the real 28 XML profiles."""
import contextlib, io, runpy, subprocess
import NativeRegression as native
from NativeRegression import ROOT, function, compile_and_run
held=[]; original=native.compile_and_run
try:
    native.compile_and_run=lambda code,name:held.append(code)
    with contextlib.redirect_stdout(io.StringIO()):
        runpy.run_path(str(ROOT/'Test/StackPromotionsNewAidRegression.py'))
finally:
    native.compile_and_run=original
cpp=held[0].split('int main(){setup();',1)[0]
old=subprocess.check_output(['git','show','7fab4384b:Sources/StackPromotions.cpp'],cwd=ROOT,text=True)
cpp+=function(old,'Pool& pool(').replace('Pool& pool(', 'Pool& poolBefore(',1)
# Counter is in the actual recipient body, shared by both pool builders.
pos=cpp.index('bool recipient('); pos=cpp.index('{',pos)+1
cpp=cpp[:pos]+'++recipientCalls;'+cpp[pos:]
cpp='unsigned long recipientCalls=0;\n'+cpp
cpp+=r'''
#include <ctime>
int main(){setup();
 for(std::map<int,Profile>::const_iterator p=ruleProfiles.begin();p!=ruleProfiles.end();++p)active.profiles.push_back(p->second);
 Runtime before=active,after=active;
 std::vector<CvUnit> units;
 for(int i=0;i<240;++i){CvUnit u=unit(TYPE);u.strength=1+(i*53)%1000;u.team=i%4;u.cargo=i%17==0;u.dead=i%19==0;units.push_back(u);}
 home.occupants.clear();for(size_t i=0;i<units.size();++i)home.occupants.push_back(&units[i]);
 for(int trial=0;trial<2000;++trial){
  CvUnit& changed=units[trial%units.size()];changed.delayed=trial%7==0;changed.strength=1+trial%900;++home.revision;
  recipientCalls=0;Pool a=poolBefore(before,home,trial%4);assert(recipientCalls>0);
  recipientCalls=0;const Pool& b=pool(after,home,trial%4);assert(recipientCalls==0);
  assert(a.strength==b.strength&&a.count[0]==b.count[0]&&a.count[1]==b.count[1]);
  unsigned builds=after.poolBuilds;pool(after,home,trial%4);assert(after.poolBuilds==builds);
 }
 volatile long long checksum=0;clock_t start=clock();recipientCalls=0;
 for(int i=0;i<10000;++i){++home.revision;checksum+=poolBefore(before,home,i%4).strength[0];}
 double oldSeconds=double(clock()-start)/CLOCKS_PER_SEC;unsigned long checks=recipientCalls;
 start=clock();recipientCalls=0;
 for(int i=0;i<10000;++i){++home.revision;checksum+=pool(after,home,i%4).strength[0];}
 double newSeconds=double(clock()-start)/CLOCKS_PER_SEC;assert(recipientCalls==0);
 printf("PASS 2000 differential pools: all strengths/counts equal, cache revisions/teams/cargo/death; 10000 rebuilds CPU %.6f -> %.6f s; unused recipient checks %lu -> 0.\n",oldSeconds,newSeconds,checks);
}
'''
# Use a real military unit present in the fixture's unit() switch.
# Fixture embeds its switch IDs: recover the first actual case without duplicating
# the unit classification or the support algorithms.
import re
unitid=re.search(r'CvUnit unit\(int type\).*?case (\d+):',cpp,re.S).group(1)
cpp=cpp.replace('CvUnit u=unit(TYPE);','CvUnit u=unit('+unitid+');')
compile_and_run(cpp,'stack_pool_differential')
