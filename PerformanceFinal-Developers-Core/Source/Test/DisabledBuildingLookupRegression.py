"""VC71 differential test of the actual derived city membership cache."""
from pathlib import Path
import os,subprocess
root=Path(__file__).resolve().parents[1]
sdk=Path('C:/civ4-dev/Caveman2Cosmos/Build/deps')
out=root/'Build/DisabledBuildingLookupTests';out.mkdir(exist_ok=True)
source=(root/'Sources/CvCity.cpp').read_text(encoding='latin1')
a=source.index('bool CvCity::isDisabledBuilding(const short');b=source.index('{',a);e=source.index('\n}',b)+2
getter=source[a:e].replace('CvCity::','City::')
body=r'''
#include "DisabledBuildingSet.h"
#include <cstdio>
#include <cstdlib>
#define FASSERT_BOUNDS(a,b,c)
#define CHECK(x) if(!(x)){printf("FAIL line %d\n",__LINE__);return 1;}
struct Globals{int count;Globals():count(9000){}int getNumBuildingInfos()const{return count;}} GC;
struct City {
 std::vector<short> m_vDisabledBuildings;DisabledBuildingSet::Lookup m_disabledBuildingLookup;
 bool isDisabledBuilding(const short)const;
 void publish(short id){m_disabledBuildingLookup.update(id,DisabledBuildingSet::contains(m_vDisabledBuildings,id));}
};
ACTUAL_GETTER
unsigned int seed=71;
int random(int n){seed=1664525U*seed+1013904223U;return (seed>>8)%n;}
int main(){City city;unsigned long probes=0;
 for(int i=0;i<700;++i)city.m_vDisabledBuildings.push_back((short)random(9000));
 city.m_vDisabledBuildings.push_back(9);city.m_vDisabledBuildings.push_back(9);
 DisabledBuildingSet::normalize(city.m_vDisabledBuildings);city.m_disabledBuildingLookup.invalidate();
 for(int step=0;step<60000;++step){
  short id=(short)random(9500);int op=random(20);
  if(op<3){DisabledBuildingSet::insert(city.m_vDisabledBuildings,id);city.publish(id);}
  else if(op<6){DisabledBuildingSet::remove(city.m_vDisabledBuildings,id);city.publish(id);}
  else if(step%1000==0){city.m_vDisabledBuildings.clear();city.m_disabledBuildingLookup.invalidate();}
  if(step%137==0)GC.count=8000+random(2000); // XML remapping/new info count
  for(int p=0;p<16;++p){short q=(short)(random(10000)-5);CHECK(city.isDisabledBuilding(q)==(std::find(city.m_vDisabledBuildings.begin(),city.m_vDisabledBuildings.end(),q)!=city.m_vDisabledBuildings.end()));++probes;}
 }
 // A callback can change another building and leave duplicate legacy entries.
 city.m_vDisabledBuildings.clear();city.m_vDisabledBuildings.push_back(2);city.m_vDisabledBuildings.push_back(2);city.m_disabledBuildingLookup.invalidate();
 CHECK(city.isDisabledBuilding(2));
 DisabledBuildingSet::insert(city.m_vDisabledBuildings,3);city.publish(3);
 DisabledBuildingSet::remove(city.m_vDisabledBuildings,2);city.publish(2);
 CHECK(city.isDisabledBuilding(2) && city.isDisabledBuilding(3));
 DisabledBuildingSet::remove(city.m_vDisabledBuildings,2);city.publish(2);CHECK(!city.isDisabledBuilding(2));
 city.m_vDisabledBuildings.clear();city.m_disabledBuildingLookup.invalidate();CHECK(!city.isDisabledBuilding(3));
 printf("PASS: %lu actual city getter probes; mutation/callback/duplicates/reset/load/XML resize/invalid-ID fallback\n",probes);
 return 0;
}
'''.replace('ACTUAL_GETTER',getter)
(out/'regression.cpp').write_text(body)
toolkit=sdk/'Microsoft Visual C++ Toolkit 2003';env=dict(os.environ)
env['PATH']=str(toolkit/'bin')+os.pathsep+env['PATH']
subprocess.run([str(toolkit/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/I'+str(toolkit/'include'),'/I'+str(root/'Sources'),'/Fe'+str(out/'regression.exe'),'/Fo'+str(out/'regression.obj'),str(out/'regression.cpp'),'/link','/LIBPATH:'+str(toolkit/'lib')],cwd=out,env=env,check=True)
subprocess.run([str(out/'regression.exe')],cwd=out,env=env,check=True)
assert source.count('m_vDisabledBuildings.clear();\n\tm_disabledBuildingLookup.invalidate();')==2
assert 'DisabledBuildingSet::normalize(m_vDisabledBuildings);\n\t\tm_disabledBuildingLookup.invalidate();' in source
assert 'm_disabledBuildingLookup.update((short)eIndex,DisabledBuildingSet::contains(m_vDisabledBuildings,(short)eIndex));' in source
assert 'WRAPPER_WRITE(wrapper, "CvCity", m_disabledBuildingLookup)' not in source
print('PASS: all canonical mutations/reset/load hooks; derived lookup not serialized')
