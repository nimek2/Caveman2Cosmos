"""Reject worthless local constructs without suppressing valuable cities."""
import ast,subprocess
from NativeRegression import ROOT,function,compile_and_run

tree=ast.parse((ROOT/'Test/PropertyConstructPathRegression.py').read_text())
fixture=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='fixture' for t in n.targets))
fixture=fixture.replace('struct CvPlot {','static long values=0;\nstruct CvPlot {',1)
fixture=fixture.replace('int AI_buildingValue(int b)const{return values[b];}', 'int AI_buildingValue(int b)const{++::values;return values[b];}')
old=subprocess.check_output(['git','show','f22281b19:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
for text,name in [(old,'legacy'),(new,'updated')]:
    fixture+=function(text,'int CvUnitAI::getBestConstructValue(').replace('CvUnitAI::getBestConstructValue','CvUnitAI::'+name).replace('stdext::hash_map','std::map')+'\n'
fixture+=r'''
static unsigned rng=98137;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
int main(){long bp=0,ap=0,bv=0,av=0;int cases=0;
 for(int trial=0;trial<80000;++trial){std::vector<CvCity> towns(1+rnd(30));player.towns.clear();planned.clear();
  for(size_t i=0;i<towns.size();++i){CvCity& c=towns[i];c.tile.id=i;c.tile.owner=rnd(2);c.tile.turns=rnd(55);
   c.tile.enemy=rnd(20)==0;c.tile.reachable=rnd(4)!=0;c.pop=1+rnd(120);
   for(int b=0;b<8;++b){c.built[b]=rnd(3)==0;c.legal[b]=rnd(3)!=0;c.values[b]=rnd(3)?0:rnd(300)-40;}player.towns.push_back(&c);}
  // Force zero in the first city, an unreachable positive city, then a
  // valuable reachable city. A zero memo or premature positive memo fails.
  if(towns.size()>2){towns[0].values[0]=0;towns[0].tile.reachable=true;
   towns[1].values[0]=1;towns[1].tile.reachable=false;
   towns[2].values[0]=250;towns[2].tile.reachable=true;}
  for(int b=0;b<8;++b){player.legal[b]=rnd(4)!=0;player.needed[b]=rnd(5);player.count[b]=rnd(5);}
  CvUnitAI u,reserved;u.location=towns[0].plot();reserved.location=towns.back().plot();u.domain=rnd(2);u.role=rnd(4);u.local=rnd(2)!=0;
  for(int b=0;b<8;++b)if(rnd(2))u.info.buildings.push_back(b);
  for(size_t i=0;i<towns.size();++i)for(int b=0;b<8;++b)if(rnd(18)==0)planned[CityConstruct(towns[i].plot(),b)]=&reserved;
  int maxCount=rnd(20),single=rnd(8),decay=rnd(2)?0:50,threshold=rnd(150)-15;bool same=rnd(4)!=0;GC.game.roll=rnd(100);
  CvPlot *ac=0,*ae=0,*bc=0,*be=0;CvUnitAI *au=0,*bu=0;int ab=-1,bb=-1;
  paths=orders=0;values=0;int answerBefore=u.legacy(maxCount,single,decay,threshold,same,ac,ae,au,ab);bp+=paths;bv+=values;
  paths=orders=0;values=0;int answerAfter=u.updated(maxCount,single,decay,threshold,same,bc,be,bu,bb);ap+=paths;av+=values;
  assert(answerBefore==answerAfter&&ac==bc&&ae==be&&au==bu&&ab==bb);++cases;
 }
 assert(ap<bp);
 printf("PASS %d actual selectors: equal city/building/value/end plot/reservation; zero and negative local values, later valuable cities, first-reachable positive memo, negative thresholds, other roles and same-value off. Paths %ld -> %ld, value queries %ld -> %ld; no global zero memo\n",cases,bp,ap,bv,av);
}
'''
compile_and_run(fixture,'animal_zero_value')
