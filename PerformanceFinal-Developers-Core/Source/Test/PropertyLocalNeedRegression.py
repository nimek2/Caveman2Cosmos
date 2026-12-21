"""A contributing controller should not leave an owned city still needing it."""
from PerformancePortTestSupport import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture=r'''
#include <cassert>
#include <cstdio>
#include <cstddef>
typedef int PropertyTypes;enum{NO_PROPERTY=-1};
struct CvCity {int owner,needs[101];int getOwner()const{return owner;}int getPropertyNeed(int p)const{return needs[p];}};
struct CvPlot {const CvCity* city;const CvCity* getPlotCity()const{return city;}};
struct CvUnit {CvPlot tile;int owner;const CvPlot* plot()const{return &tile;}int getOwner()const{return owner;}};
'''+function(source,'bool propertyControllerNeededLocally(')+r'''
int main(){CvUnit unit;CvCity city;unit.owner=0;long cases=0;
 for(int p=0;p<101;++p)for(int need=-100;need<=100;++need)for(int owner=0;owner<2;++owner){
  city.owner=owner;city.needs[p]=need;unit.tile.city=&city;
  assert(propertyControllerNeededLocally(&unit,p)==(owner==0&&need>0));++cases;
 }
 unit.tile.city=NULL;assert(!propertyControllerNeededLocally(&unit,7));
 unit.tile.city=&city;assert(!propertyControllerNeededLocally(&unit,NO_PROPERTY));
 printf("PASS %ld actual local-need checks, arbitrary property IDs, owned/foreign cities, zero/surplus/shortage, no city and no effective property\n",cases);
}
'''
if __name__=='__main__':
    f=function(source,'bool CvUnitAI::AI_fulfillPropertyControlNeed(')
    assert f.index('propertyControlCapabilities(')<f.index('propertyControllerNeededLocally(')<f.index('std::vector<PropertyControlCandidate> candidates;')
    compile_and_run(fixture,'property_local_need')
