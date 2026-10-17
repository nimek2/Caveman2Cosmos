"""Exercise the real nearby-first healing policy and its full-range fallback."""
import subprocess
from PerformancePortTestSupport import ROOT, function, compile_and_run
source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture=r'''
#include <cassert>
#include <cstdio>
#include <vector>
enum {DOMAIN_LAND=0,DOMAIN_SEA=1,DOMAIN_AIR=2};
struct CvUnitAI {bool human,nearSuccess,farSuccess;int domain;std::vector<int> calls;
 bool isHuman()const{return human;}int getDomainType()const{return domain;}
 bool AI_safety(int range){calls.push_back(range);return range==1?nearSuccess:farSuccess;}
 bool AI_moveIntoCity(int range){return AI_safety(range);}
 bool AI_healingSafety(int);
 bool AI_healingCity();
};
'''+function(source,'bool CvUnitAI::AI_healingSafety(')+function(source,'bool CvUnitAI::AI_healingCity(')+r'''
int main(){int cases=0;
 for(int human=0;human<2;++human)for(int domain=0;domain<3;++domain)
 for(int range=0;range<20;++range)for(int near=0;near<2;++near)for(int far=0;far<2;++far){
  CvUnitAI unit;unit.human=human!=0;unit.domain=domain;unit.nearSuccess=near!=0;unit.farSuccess=far!=0;
  bool result=unit.AI_healingSafety(range);bool quick=!human&&domain==DOMAIN_SEA&&range>1;
  if(quick){assert(unit.calls[0]==1);if(near){assert(result&&unit.calls.size()==1);}else{assert(unit.calls.size()==2&&unit.calls[1]==range&&result==(far!=0));}}
  else {assert(unit.calls.size()==1&&unit.calls[0]==range&&result==(range==1?(near!=0):(far!=0)));}
  ++cases;
 }
 for(int human=0;human<2;++human)for(int domain=0;domain<3;++domain)for(int near=0;near<2;++near)for(int far=0;far<2;++far){
  CvUnitAI unit;unit.human=human!=0;unit.domain=domain;unit.nearSuccess=near!=0;unit.farSuccess=far!=0;
  bool result=unit.AI_healingCity();
  if(!human&&domain==DOMAIN_SEA){assert(unit.calls[0]==1);assert(result==(near||far));if(!near)assert(unit.calls.size()==2&&unit.calls[1]==2);}
  else assert(unit.calls.size()==1&&unit.calls[0]==2&&result==(far!=0));
  ++cases;
 }
 printf("PASS %d actual policy decisions: AI ships try nearby safety; failed near search retains original range; human/land/air unchanged\n",cases);
}
'''
if __name__=='__main__':
    old=subprocess.check_output(['git','show','1fe51cf7d:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
    assert function(source,'bool CvUnitAI::AI_heal(').replace('AI_healingSafety(iMaxPath)','AI_safety(iMaxPath)').replace('AI_healingCity()','AI_moveIntoCity(2)')==function(old,'bool CvUnitAI::AI_heal(')
    compile_and_run(fixture,'naval_healing_safety')
