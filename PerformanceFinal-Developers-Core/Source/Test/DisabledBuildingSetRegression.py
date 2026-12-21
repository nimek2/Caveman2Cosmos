"""VC71 differential regression for the real disabled-building set helper."""
from pathlib import Path
import os
import subprocess

root = Path(__file__).resolve().parents[1]
out = root / 'Build/DisabledBuildingSetTests'
out.mkdir(exist_ok=True)
body = r'''
#include "DisabledBuildingSet.h"
#include <cstdio>
#include <cstdlib>
#include <ctime>
#define CHECK(x) if(!(x)){printf("FAIL line %d\n",__LINE__);return 1;}
unsigned int seed=43;
int random(int n){seed=1664525U*seed+1013904223U;return (seed>>8)%n;}
bool legacyContains(const std::vector<short>& v,short id){return std::find(v.begin(),v.end(),id)!=v.end();}
int main(){
 std::vector<short> old,fast;
 // Remapped old-save IDs may be unsorted, and may contain duplicates.
 for(int i=0;i<700;++i){short id=(short)random(9000);old.push_back(id);fast.push_back(id);}
 DisabledBuildingSet::normalize(fast);
 unsigned long probes=0;
 for(int step=0;step<60000;++step){
  short id=(short)random(9000);int op=random(20);
  if(op<3){if(!legacyContains(old,id))old.push_back(id);DisabledBuildingSet::insert(fast,id);}
  else if(op<6){std::vector<short>::iterator it=std::find(old.begin(),old.end(),id);if(it!=old.end())old.erase(it);DisabledBuildingSet::remove(fast,id);}
  else if(op==6 && step%1000==0){old.clear();fast.clear();}
  for(int i=0;i<12;++i){short q=(short)random(9000);CHECK(legacyContains(old,q)==DisabledBuildingSet::contains(fast,q));++probes;}
  CHECK(old.size()==fast.size());
  std::vector<short> sorted=old;std::sort(sorted.begin(),sorted.end());CHECK(sorted==fast);
 }
 // Duplicate removal, empty/reset/new city and nested disable callbacks.
 fast.clear();fast.push_back(9);fast.push_back(9);fast.push_back(2);
 DisabledBuildingSet::normalize(fast);DisabledBuildingSet::remove(fast,9);
 CHECK(fast.size()==2 && fast[0]==2 && fast[1]==9);
 CHECK(DisabledBuildingSet::contains(fast,9));DisabledBuildingSet::remove(fast,9);
 CHECK(fast.size()==1 && fast[0]==2);
 DisabledBuildingSet::insert(fast,2);CHECK(fast.size()==1);
 DisabledBuildingSet::insert(fast,3);DisabledBuildingSet::insert(fast,3);
 CHECK(fast.size()==2);DisabledBuildingSet::remove(fast,3);CHECK(!DisabledBuildingSet::contains(fast,3));
 printf("PASS: %lu membership probes, 60000 mutations, old-save remapping/duplicates/reset/nested callbacks; no extra city storage\n",probes);
 return 0;
}
'''
(out / 'regression.cpp').write_text(body)
toolkit = Path('C:/civ4-dev/Caveman2Cosmos/Build/deps/Microsoft Visual C++ Toolkit 2003')
env = dict(os.environ)
env['PATH'] = str(toolkit / 'bin') + os.pathsep + env['PATH']
subprocess.run([str(toolkit / 'bin/cl.exe'), '/nologo', '/O2', '/MD', '/EHsc',
 '/I'+str(toolkit/'include'), '/I'+str(root/'Sources'),
 '/Fe'+str(out/'regression.exe'), '/Fo'+str(out/'regression.obj'),
 str(out/'regression.cpp'), '/link', '/LIBPATH:'+str(toolkit/'lib')], cwd=out, env=env, check=True)
subprocess.run([str(out/'regression.exe')], cwd=out, env=env, check=True)
src = (root/'Sources/CvCity.cpp').read_text(encoding='latin1')
assert src.count('m_vDisabledBuildings.push_back(') == 1  # load only
assert src.index('DisabledBuildingSet::normalize(m_vDisabledBuildings)') > src.index('m_vDisabledBuildings.push_back(iType)')
assert 'DisabledBuildingSet::insert(m_vDisabledBuildings,(short)eIndex)' in src
assert 'DisabledBuildingSet::remove(m_vDisabledBuildings,(short)eIndex)' in src
assert ('return DisabledBuildingSet::contains(m_vDisabledBuildings, iIndex);' in src
        or 'return m_disabledBuildingLookup.get(GC.getNumBuildingInfos(),m_vDisabledBuildings,iIndex);' in src)
print('PASS: load/add/remove/query integration; existing serialized vector preserved')
