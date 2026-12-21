"""Real fort selectors: trade connectivity changes order, never eligibility."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','e685c8b47:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
code=(ROOT/'Test/FortAssignmentFixture.h').read_text()
code+=function(old,'bool CvUnitAI::AI_guardFortMinDefender(').replace('CvUnitAI::AI_guardFortMinDefender','CvUnitAI::oldFort')+'\n'
code+=function(new,'bool CvUnitAI::AI_guardFortMinDefender(')+'\n'
code+=r'''
unsigned state=211;unsigned next(){state=state*1664525+1013904223;return state;}
int main(){long before=0,after=0;int moved=0,held=0,unknown=0;
 for(int trial=0;trial<30000;++trial){player.posts.clear();
  for(int i=0;i<N;++i){CvPlot& p=tiles[i];p.id=i;p.owner=next()%7?0:1;p.zone=next()%3;
   p.improvement=next()%3==0?0:-1;p.defenders=next()%3==0?1:0;p.reservation=next()%5==0;
   p.otherDistance=next()%10;p.revealed=next()%8!=0;p.enemy=next()%11==0;p.valid=next()%13!=0;
   if(p.improvement>=0&&p.owner==0)player.posts.push_back(i);for(int j=0;j<N;++j)edges[i][j]=false;}
  for(int i=0;i<N;++i)for(int d=0;d<8;++d){int n=neighborId(i,d);if(n>=0)edges[i][n]=next()%4==0;}
  CvUnitAI a={int(next()%N),0,0,{-1,0,1}},b=a;
  bool x=a.oldFort(true),y=b.AI_guardFortMinDefender(true);before+=a.queries;after+=b.queries;
  assert(x==y&&a.group.chosen==b.group.chosen&&a.group.missions==b.group.missions);
  if(y){if(b.group.chosen==b.origin)++held;else ++moved;if(!b.plot()->getPlotGroup(0))++unknown;}
 }
 assert(moved>0&&held>0&&unknown>0);
 // The production policy leaves remote staffing to the broker, while the
 // unit still holds its own post when its minimum garrison needs it.
 DefenseDemandPerf::demandEnabled=true;
 CvUnitAI unit={0,0,0,{-1,0,1}};
 tiles[0].owner=0;tiles[0].improvement=0;tiles[0].defenders=3;
 assert(!unit.AI_guardFortMinDefender(true)&&unit.queries==0);
 tiles[0].defenders=1;
 assert(unit.AI_guardFortMinDefender(true)&&unit.group.chosen==0);
 printf("PASS 30000 actual fort selections: same winners/missions, garrison holds, null networks and disconnected fallback; queries %ld -> %ld (random hints, not a speed forecast). No persistent cache.\n",before,after);
}
'''
compile_and_run(code,'fort_network_order')
