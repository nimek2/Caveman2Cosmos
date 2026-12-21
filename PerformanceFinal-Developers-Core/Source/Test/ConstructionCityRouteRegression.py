"""Actual construction selectors: eliminate duplicate flood/routes, retain choices."""
import ast
import subprocess
from NativeRegression import ROOT, function, compile_and_run

BASE='3a59f3d8a'
tree=ast.parse((ROOT/'Test/PropertyConstructPathRegression.py').read_text())
fixture=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
             and any(isinstance(t,ast.Name) and t.id=='fixture' for t in n.targets))
fixture=fixture.replace('bool enemy,reachable;', 'bool enemy,reachable,exact,own;CvPlot* routeEnd;CvPlot* ownEnd;')
fixture=fixture.replace('bool generatePath(CvPlot* p,int,bool,int* turns=NULL,int limit=MAX_INT){++paths;end=p;if(turns)*turns=p->turns;return p->reachable&&p->turns<=limit;}',
    'bool generatePath(CvPlot* p,int flags,bool,int* turns=NULL,int limit=MAX_INT){++paths;end=flags==MOVE_OUR_TERRITORY?p->ownEnd:p->routeEnd;if(turns)*turns=p->turns;return p->reachable&&p->exact&&(flags!=MOVE_OUR_TERRITORY||p->own)&&p->turns<=limit;}')
old=subprocess.check_output(['git','show',BASE+':Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
body=function(new,'int CvUnitAI::getBestConstructValue(')
assert 'CvReachablePlotSet' not in body
assert 'MOVE_NO_ENEMY_TERRITORY, true, &cityPathTurns' in body
assert 'cityEndTurnPlot = getPathEndTurnPlot()' in body
assert 'pBestPlot = cityEndTurnPlot' in body
# The exact path retains the existing revealed-intermediate rule; it cannot
# cross black map tiles merely because the redundant flood was removed.
path_source=(ROOT/'Sources/CvGameCoreUtils.cpp').read_text(encoding='latin1')
assert '!pPlot->isRevealed(pSelectionGroup->getHeadTeam(), false)' in function(path_source,'bool pathValidInternal(')
for source,name in ((old,'legacy'),(new,'updated')):
    fixture+=function(source,'int CvUnitAI::getBestConstructValue(').replace(
        'CvUnitAI::getBestConstructValue','CvUnitAI::'+name).replace('stdext::hash_map','std::map')+'\n'
fixture+=r'''
static unsigned rng=5181;int rnd(int n){rng=rng*1664525U+1013904223U;return(rng>>8)%n;}
int main(){long bf=0,af=0,bp=0,ap=0,bo=0,ao=0;int cases=0;
 for(int trial=0;trial<40000;++trial){
  std::vector<CvCity> towns(1+rnd(24));std::vector<CvPlot> endpoints(towns.size()*2);
  player.towns.clear();planned.clear();
  for(size_t i=0;i<towns.size();++i){CvCity& c=towns[i];c.tile.id=i;c.tile.owner=rnd(2);c.tile.turns=rnd(40);
   c.tile.enemy=rnd(20)==0;c.tile.reachable=rnd(4)!=0;c.tile.exact=rnd(5)!=0;c.tile.own=rnd(2)!=0;
   c.tile.routeEnd=&endpoints[i*2];c.tile.ownEnd=&endpoints[i*2+1];c.pop=1+rnd(120);
   for(int b=0;b<8;++b){c.built[b]=rnd(3)==0;c.legal[b]=rnd(3)!=0;c.values[b]=rnd(300)-30;}
   player.towns.push_back(&c);
  }
  for(int b=0;b<8;++b){player.legal[b]=rnd(4)!=0;player.needed[b]=rnd(5);player.count[b]=rnd(5);}
  CvUnitAI u,reserved;u.location=towns[0].plot();reserved.location=towns.back().plot();u.domain=rnd(2);
  u.role=rnd(4);u.local=rnd(2)!=0;for(int b=0;b<8;++b)if(rnd(2))u.info.buildings.push_back(b);
  for(size_t i=0;i<towns.size();++i)for(int b=0;b<8;++b)if(rnd(18)==0)planned[CityConstruct(towns[i].plot(),b)]=&reserved;
  int maxCount=rnd(20),single=rnd(8),decay=rnd(2)?0:50,threshold=rnd(150);bool same=rnd(2)!=0;GC.game.roll=rnd(100);
  CvPlot *ac=0,*ae=0,*bc=0,*be=0;CvUnitAI *au=0,*bu=0;int ab=-1,bb=-1;
  floods=paths=orders=0;int av=u.legacy(maxCount,single,decay,threshold,same,ac,ae,au,ab);bf+=floods;bp+=paths;bo+=orders;
  floods=paths=orders=0;int bv=u.updated(maxCount,single,decay,threshold,same,bc,be,bu,bb);af+=floods;ap+=paths;ao+=orders;
  assert(av==bv&&ac==bc&&ae==be&&au==bu&&ab==bb);assert(orders<=1);++cases;
 }
 assert(af==0&&bf>0&&ao<=bo);
 printf("PASS: %d actual selectors; same value/city/building/reservation/end-turn plot; land/sea, local property duty, limits, decay/RNG, illegal and unreachable targets\n",cases);
 printf("Floods %ld -> %ld; exact paths %ld -> %ld; reservation scans %ld -> %ld\n",bf,af,bp,ap,bo,ao);
}
'''
compile_and_run(fixture,'construction_city_route')
