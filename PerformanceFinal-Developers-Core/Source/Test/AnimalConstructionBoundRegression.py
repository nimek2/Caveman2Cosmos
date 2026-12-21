"""Strict travel bounds checked against actual unbounded construction selection."""
import ast,subprocess
from NativeRegression import ROOT,function,compile_and_run

tree=ast.parse((ROOT/'Test/PropertyConstructPathRegression.py').read_text())
fixture=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='fixture' for t in n.targets))
fixture=fixture.replace('static int floods=0,paths=0,orders=0;', 'static int floods=0,paths=0,orders=0;static long budget=0;')
fixture=fixture.replace('++paths;end=p;', '++paths;budget+=std::min(p->turns,limit)+1;end=p;')
old=subprocess.check_output(['git','show','43922da6b:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
for text,name in [(old,'legacy'),(new,'updated')]:
    fixture+=function(text,'int CvUnitAI::getBestConstructValue(').replace('CvUnitAI::getBestConstructValue','CvUnitAI::'+name).replace('stdext::hash_map','std::map')+'\n'
fixture+=r'''
static unsigned rng=51387;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
int main(){long checks=0,bp=0,ap=0,bbudget=0,abudget=0;
 for(int v=1;v<200;v+=3)for(int pop=0;pop<150;pop+=3)for(int best=0;best<300;best+=7){
  int limit=constructionWinningPathLimit(v,pop,best);
  for(int turns=0;turns<90;++turns){int score=((v*5)/(4+turns))*(5+pop)/10;assert((turns<=limit)==(score>best));++checks;}
 }
 assert(constructionWinningPathLimit(INT_MAX,INT_MAX,INT_MAX)==MAX_INT);
 for(int trial=0;trial<60000;++trial){std::vector<CvCity> towns(1+rnd(30));player.towns.clear();planned.clear();
  for(size_t i=0;i<towns.size();++i){CvCity& c=towns[i];c.tile.id=i;c.tile.owner=rnd(2);c.tile.turns=rnd(55);
   c.tile.enemy=rnd(20)==0;c.tile.reachable=rnd(4)!=0;c.pop=1+rnd(120);
   for(int b=0;b<8;++b){c.built[b]=rnd(3)==0;c.legal[b]=rnd(3)!=0;c.values[b]=rnd(300)-30;}player.towns.push_back(&c);}
  for(int b=0;b<8;++b){player.legal[b]=rnd(4)!=0;player.needed[b]=rnd(5);player.count[b]=rnd(5);}
  CvUnitAI u,reserved;u.location=towns[0].plot();reserved.location=towns.back().plot();u.domain=rnd(2);u.role=rnd(4);u.local=rnd(2)!=0;
  for(int b=0;b<8;++b)if(rnd(2))u.info.buildings.push_back(b);
  for(size_t i=0;i<towns.size();++i)for(int b=0;b<8;++b)if(rnd(18)==0)planned[CityConstruct(towns[i].plot(),b)]=&reserved;
  int maxCount=rnd(20),single=rnd(8),decay=rnd(2)?0:50,threshold=rnd(150);bool same=rnd(4)!=0;GC.game.roll=rnd(100);
  CvPlot *ac=0,*ae=0,*bc=0,*be=0;CvUnitAI *au=0,*bu=0;int ab=-1,bb=-1;
  paths=orders=0;budget=0;int av=u.legacy(maxCount,single,decay,threshold,same,ac,ae,au,ab);bp+=paths;bbudget+=budget;
  paths=orders=0;budget=0;int bv=u.updated(maxCount,single,decay,threshold,same,bc,be,bu,bb);ap+=paths;abudget+=budget;
  assert(av==bv&&ac==bc&&ae==be&&au==bu&&ab==bb);
 }
 assert(ap<bp&&abudget<bbudget);
 printf("PASS %ld nested-rounding bounds and 60000 actual selectors: same city/building/value/end plot/reservation, ties, decay, mixed building limits and retry after a tighter failed route. Paths %ld -> %ld; synthetic travel budget %ld -> %ld; only per-call scalars\n",checks,bp,ap,bbudget,abudget);
}
'''
compile_and_run(fixture,'animal_construction_bound')
