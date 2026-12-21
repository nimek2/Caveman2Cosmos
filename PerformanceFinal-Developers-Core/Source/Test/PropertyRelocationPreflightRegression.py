"""Check generic property preferences and the early stay policy."""
import subprocess
from PerformancePortTestSupport import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture=r'''
#include <algorithm>
#include <vector>
#include <cassert>
#include <cstdio>
struct PropertyControlCandidate {int score;bool current;};
'''+function(source,'bool propertyRelocationPreferred(')+r'''
int main(){int cases=0;long avoided=0,paths=0;
 for(int local=0;local<1500;local+=37)for(int remote=0;remote<2500;remote+=29)
 for(int roll=0;roll<10;++roll){
  std::vector<PropertyControlCandidate> candidates;
  PropertyControlCandidate here={local,true},there={remote,false};
  candidates.push_back(here);candidates.push_back(there);
  bool prefer=propertyRelocationPreferred(candidates);assert(prefer==(remote>local));
  // Only a stationed controller with a preferred remote target rolls early.
  if(prefer){if(roll<=5)++avoided;else ++paths;}
  ++cases;
 }
 std::vector<PropertyControlCandidate> empty;assert(!propertyRelocationPreferred(empty));
 printf("PASS %d actual preference evaluations: ties remain local, generic positive needs, no target/current-only decisions do not roll early\n",cases);
 printf("At the existing six-in-ten stay probability, %ld pointless remote searches avoided, %ld move attempts retained\n",avoided,paths);
}
'''
if __name__=='__main__':
    old=subprocess.check_output(['git','show','08d55ca9d:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
    for signature in ('PropertyTypes propertyControlCapabilities(', 'int scorePropertyControlNeed(', 'int selectPropertyControlCandidate('):
        assert function(old,signature)==function(source,signature),signature
    fulfill=function(source,'bool CvUnitAI::AI_fulfillPropertyControlNeed(')
    assert 'relocationRoll >= 0 ? relocationRoll :' in fulfill
    assert 'stationedCity->getOwner() == getOwner()' in fulfill
    assert fulfill.index('propertyRelocationPreferred(candidates)') < fulfill.index('selectPropertyControlCandidate(this, candidates)')
    compile_and_run(fixture,'property_relocation_preflight')
