"""Actual policy: unmet need and retaining a controller that prevents a shortage."""
import ast
from PerformancePortTestSupport import ROOT, function, compile_and_run

tree=ast.parse((ROOT/'Test/PropertyControlOptimizationRegression.py').read_text())
fixture=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='source' for t in n.targets))
source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture=fixture[:fixture.index('int main(){')]
fixture='#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)\n'+fixture
fixture=fixture.replace('struct PropertyInfo{int weight;int getAIWeight()const{return weight;}};', '''struct PropertyInfo{int weight,target,eraTarget;bool eraSpecific;int getAIWeight()const{return weight;}
 bool isTargetLevelbyEraType(int era)const{return eraSpecific&&era==3;}int getTargetLevelbyEraType(int)const{return eraTarget;}int getTargetLevel()const{return target;}};
typedef PropertyInfo CvPropertyInfo;''')
fixture=fixture.replace('struct CvUnit{Info info;', '''struct Player{int era;int getCurrentEra()const{return era;}} player;
#define GET_PLAYER(x) ::player
struct CvProperties{std::vector<int> levels,changes;int getValueByProperty(int p)const{return levels[p];}int getChangeByProperty(int p)const{return changes[p];}};
struct CvCity {int owner;CvProperties props;int getOwner()const{return owner;}const CvProperties* getPropertiesConst()const{return &props;}
 int getPropertyNeed(int p)const{const PropertyInfo& info=GC.properties[p];int target=info.isTargetLevelbyEraType(player.era)?info.eraTarget:info.target;
  int gap=(target-props.levels[p]-props.changes[p]*10)*(info.weight/50);return gap>0?gap:-1;}};
struct CvPlot {CvCity* city;const CvCity* getPlotCity()const{return city;}};
struct CvUnit{int owner;CvPlot tile;const CvPlot* plot()const{return &tile;}int getOwner()const{return owner;}Info info;''',1)
helpers='\n'.join(function(source,sig) for sig in ('void addPropertyControlSources(', 'PropertyTypes propertyControlCapabilities(', 'bool propertyControllerConstructsLocally(const CvUnit* unit)\n'))
fixture=fixture.replace('HELPERS',helpers)+r'''
int main(){GC.lines.resize(1);GC.lines[0].buildup=true;GC.properties.resize(101);GC.promotions.resize(1);
 GC.promotions[0].line=0;CvPropertySourceConstant effect;effect.type=PROPERTYSOURCE_CONSTANT;effect.object=GAMEOBJECT_CITY;
 GC.promotions[0].sources.sources.push_back(&effect);long cases=0,balancedNeeded=0,surplus=0;
 const int levels[]={-120,-80,-1,0,1,80,120};
 for(int sign=-1;sign<=1;sign+=2)for(int p=0;p<101;++p)for(int active=0;active<2;++active)for(int owner=0;owner<2;++owner)
 for(int era=1;era<=3;++era)for(int li=0;li<7;++li)for(int drift=-5;drift<=5;drift+=5)for(int factor=1;factor<=2;++factor){
  for(int i=0;i<101;++i){GC.properties[i].weight=sign*100;GC.properties[i].target=0;GC.properties[i].eraTarget=sign*20;GC.properties[i].eraSpecific=true;}
  player.era=era;CvUnit unit;CvCity city;city.owner=owner;city.props.levels.assign(101,0);city.props.changes.assign(101,0);
  city.props.levels[p]=sign*levels[li];city.props.changes[p]=sign*drift;unit.owner=0;unit.tile.city=&city;unit.object.factor=factor;
  effect.property=p;effect.amount=sign*7;unit.promotions[0].m_bHasPromotion=active!=0;
  int target=era==3?sign*20:0;
  long rawWithout=city.props.levels[p]+10L*city.props.changes[p]-10L*effect.amount*factor;
  bool expected=active&&owner==0&&(target-rawWithout)*sign>0;
  assert(propertyControllerConstructsLocally(&unit)==expected);++cases;
  if(expected&&city.getPropertyNeed(p)==-1)++balancedNeeded;
  if(active&&owner==0&&!expected)++surplus;
 }
 // The dominant effect can be surplus while a minor active BuildUp is needed.
 for(int i=0;i<101;++i){GC.properties[i].weight=-100;GC.properties[i].target=0;GC.properties[i].eraSpecific=false;}
 CvUnit unit;CvCity city;unit.owner=city.owner=0;unit.tile.city=&city;unit.object.factor=1;
 city.props.levels.assign(101,0);city.props.changes.assign(101,0);city.props.levels[0]=-100000;
 CvPropertySourceConstant dominant=effect;dominant.property=0;dominant.amount=-90;unit.info.sources.sources.push_back(&dominant);
 effect.property=100;effect.amount=-7;unit.promotions[0].m_bHasPromotion=true;city.props.levels[100]=-30;
 assert(city.getPropertyNeed(100)==-1&&propertyControllerConstructsLocally(&unit));
 city.props.levels[100]=-70;assert(!propertyControllerConstructsLocally(&unit)); // Exactly meets target without this unit.
 city.props.levels[100]=-69;assert(propertyControllerConstructsLocally(&unit));
 city.props.levels[100]=-1000;assert(!propertyControllerConstructsLocally(&unit)); // Genuine surplus can relocate.
 city.props.levels[100]=1;assert(propertyControllerConstructsLocally(&unit));
 unit.promotions[0].m_bHasPromotion=false;assert(!propertyControllerConstructsLocally(&unit));
 unit.tile.city=NULL;assert(!propertyControllerConstructsLocally(&unit));
 assert(balancedNeeded>0&&surplus>0);
 printf("PASS %ld actual construction policies; %ld balanced-but-needed cases; %ld surplus cases; positive/negative properties, 101 XML IDs, era targets, BuildUp, drift, non-dominant effects and foreign cities\n",cases,balancedNeeded,surplus);
}
'''
if __name__=='__main__':compile_and_run(fixture,'property_construction_stationing')