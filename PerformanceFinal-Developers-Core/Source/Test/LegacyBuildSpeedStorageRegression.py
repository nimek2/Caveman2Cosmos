"""Exercise the actual allocation against the unchanged legacy read/write width."""
from NativeRegression import ROOT, compile_and_run
import re

source=(ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
match=re.search(r'const int buildSpeedSlots =.*?std::fill\([^;]+;',source,re.S)
assert match
block=match.group(0)
for operation in ('READ','WRITE'):
    pattern=r'WRAPPER_'+operation+r'_CLASS_ARRAY\(wrapper, "CvPlayer", REMAPPED_CLASS_TYPE_IMPROVEMENTS, GC.getNumImprovementInfos\(\), m_paiBuildWorkerSpeedModifierSpecific\);'
    assert len(re.findall(pattern,source))==1,'Legacy field/domain/tag must remain unchanged'
cpp=r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
struct Globals{int builds,improvements;int getNumBuildInfos()const{return builds;}int getNumImprovementInfos()const{return improvements;}}GC;
int main(){unsigned cases=0;int sizes[]={0,1,123,151,176,375,452,453,600,1000};
 for(int a=0;a<10;++a)for(int b=0;b<10;++b){GC.builds=sizes[a];GC.improvements=sizes[b];int* m_paiBuildWorkerSpeedModifierSpecific=0;
'''+block+r'''
  assert(buildSpeedSlots>=GC.builds&&buildSpeedSlots>=GC.improvements);
  for(int i=0;i<buildSpeedSlots;++i)assert(m_paiBuildWorkerSpeedModifierSpecific[i]==0);
  // Both legacy read and write use improvement IDs, including the exact
  // crashing remap ID 452 in a 452-build game with more improvement entries.
  for(int i=0;i<GC.improvements;++i)m_paiBuildWorkerSpeedModifierSpecific[i]=i%3?-i:i;
  long long checksum=0;for(int i=0;i<GC.improvements;++i)checksum+=m_paiBuildWorkerSpeedModifierSpecific[i];
  for(int i=0;i<GC.builds;++i)m_paiBuildWorkerSpeedModifierSpecific[i]=0;
  for(int i=0;i<GC.builds;++i)assert(m_paiBuildWorkerSpeedModifierSpecific[i]==0);
  delete[]m_paiBuildWorkerSpeedModifierSpecific;++cases;
 }
 printf("PASS %u actual allocation/initialization cases; legacy read and write fit, build reset fits, zero padding, unchanged serialized field/tag/domain.\n",cases);
}
'''
compile_and_run(cpp,'LegacyBuildSpeedStorageRegression')
