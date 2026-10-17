"""Actual generic capability helper, including non-dominant property/BuildUp."""
import ast
from PerformancePortTestSupport import ROOT, function, compile_and_run
tree=ast.parse((ROOT/'Test/PropertyControlOptimizationRegression.py').read_text())
fixture=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='source' for t in n.targets))
source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture=fixture[:fixture.index('int main(){')]
fixture='#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)\n'+fixture
fixture=fixture.replace('struct CvUnit{Info info;', '''struct CvCity {int owner;std::vector<int> needs;int getOwner()const{return owner;}int getPropertyNeed(int p)const{return needs[p];}};
struct CvPlot {CvCity* city;const CvCity* getPlotCity()const{return city;}};
struct CvUnit{int owner;CvPlot tile;const CvPlot* plot()const{return &tile;}int getOwner()const{return owner;}Info info;''',1)
helpers='\n'.join(function(source,sig) for sig in ('void addPropertyControlSources(', 'PropertyTypes propertyControlCapabilities(', 'bool propertyControllerConstructsLocally(const CvUnit* unit)\n'))
fixture=fixture.replace('HELPERS',helpers)+r'''
int main(){GC.lines.resize(1);GC.lines[0].buildup=true;GC.properties.resize(101);GC.promotions.resize(1);
 for(int p=0;p<101;++p)GC.properties[p].weight=-100;
 GC.promotions[0].line=0;CvPropertySourceConstant effect;effect.type=PROPERTYSOURCE_CONSTANT;effect.object=GAMEOBJECT_CITY;effect.amount=-7;
 GC.promotions[0].sources.sources.push_back(&effect);long cases=0;
 for(int p=0;p<101;++p)for(int active=0;active<2;++active)for(int owner=0;owner<2;++owner)for(int need=-4;need<=4;++need){
  CvUnit unit;CvCity city;city.owner=owner;city.needs.assign(101,0);city.needs[p]=need;unit.owner=0;unit.tile.city=&city;unit.object.factor=1;
  effect.property=p;unit.promotions[0].m_bHasPromotion=active!=0;
  assert(propertyControllerConstructsLocally(&unit)==(active&&owner==0&&need>0));++cases;
 }
 // A minor useful effect still matters even when the dominant one is satisfied.
 CvUnit unit;CvCity city;unit.owner=city.owner=0;unit.tile.city=&city;unit.object.factor=1;city.needs.assign(101,0);
 CvPropertySourceConstant dominant=effect;dominant.property=0;dominant.amount=-90;unit.info.sources.sources.push_back(&dominant);
 effect.property=100;unit.promotions[0].m_bHasPromotion=true;city.needs[100]=1;
 assert(propertyControllerConstructsLocally(&unit));unit.promotions[0].m_bHasPromotion=false;assert(!propertyControllerConstructsLocally(&unit));
 unit.tile.city=NULL;assert(!propertyControllerConstructsLocally(&unit));
 printf("PASS %ld actual local-construction policy cases: 101 generic properties, BuildUp removal, foreign cities, surplus and non-dominant effects\n",cases);
}
'''
if __name__=='__main__':compile_and_run(fixture,'property_construction_stationing')
