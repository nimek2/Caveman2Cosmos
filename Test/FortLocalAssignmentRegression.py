"""Actual minimum-fort selectors against a separate four-turn admission oracle."""
import ast
import subprocess
from NativeRegression import ROOT,function,compile_and_run

# Retain the small fixture from the superseded preflight, not its algorithm.
trial=subprocess.check_output(['git','show','2de08ff51:Test/FortApproachRegression.py'],cwd=ROOT).decode('utf-8')
tree=ast.parse(trial)
node=next(n.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='fixture' for t in n.targets))
while isinstance(node,ast.BinOp):node=node.left
fixture=ast.literal_eval(node).replace('#include "FortApproach.h"','')
fixture=fixture.replace('int origin,last,queries;Group group;','int origin,last,queries;bool oracle;Group group;')
fixture=fixture.replace('++queries;int dist=distance(p->id);','++queries;if(oracle)limit=std::min(limit,4);int dist=distance(p->id);')
old=subprocess.check_output(['git','show','eb09d79d7:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
before=function(old,'bool CvUnitAI::AI_guardFortMinDefender(').replace('CvUnitAI::AI_guardFortMinDefender','CvUnitAI::oldFort')
after=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),'bool CvUnitAI::AI_guardFortMinDefender(')
assert 'std::min(4, defenderFortPathLimit(' in after
assert after.index('fortDepartingCityDefenders')<after.index('std::min(4,')
fixture+='\n'+before+'\n'+after+r'''
unsigned state=17;unsigned next(){state=state*1664525+1013904223;return state;}
int main(){int assignments=0,holds=0;
 for(int trial=0;trial<20000;++trial){player.posts.clear();
  for(int i=0;i<N;++i){CvPlot& p=tiles[i];p.id=i;p.owner=next()%7?0:1;p.zone=next()%3;
   p.improvement=next()%3==0?0:-1;p.defenders=next()%3==0?1:0;p.reservation=next()%5==0;
   p.otherDistance=next()%10;p.revealed=next()%8!=0;p.enemy=next()%11==0;p.valid=next()%13!=0;
   if(p.improvement>=0)player.posts.push_back(i);for(int j=0;j<N;++j)edges[i][j]=false;}
  for(int i=0;i<N;++i)for(int d=0;d<8;++d){int n=neighborId(i,d);if(n>=0)edges[i][n]=next()%5==0;}
  CvUnitAI a={int(next()%N),0,0,true,{-1,0,1}},b=a;b.oracle=false;
  bool x=a.oldFort(true),y=b.AI_guardFortMinDefender(true);
  assert(x==y&&a.group.chosen==b.group.chosen&&a.group.missions==b.group.missions);
  if(y){assert(b.distance(b.group.chosen)<=4);if(b.group.chosen==b.origin)++holds;else ++assignments;}
 }
 assert(assignments>0&&holds>0);
 printf("PASS 20000 actual fort selectors against independent arrival<=4 oracle; live garrisons/reservations/ties preserved, no area/terrain shortcut; assignments %d holds %d\n",assignments,holds);
}
'''
compile_and_run(fixture,'fort_local_assignment')
