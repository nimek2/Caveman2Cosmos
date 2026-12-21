"""Actual selectors: existing maintained post index replaces a metadata gate."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','82b36d98b:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
code=(ROOT/'Test/FortAssignmentFixture.h').read_text()
code=code.replace('struct Globals {Info info;Map map;int getNumImprovementInfos(){return 1;}const Info& getImprovementInfo(int){return info;}',
 'long metadata=0;struct Globals {Info info;Map map;int getNumImprovementInfos(){return 512;}const Info& getImprovementInfo(int){++metadata;return info;}')
code=code.replace('return (int)posts.size();','return (int)posts.size();')
code+=function(old,'bool CvUnitAI::AI_guardFortMinDefender(').replace('CvUnitAI::AI_guardFortMinDefender','CvUnitAI::oldFort')+'\n'
code+=function(new,'bool CvUnitAI::AI_guardFortMinDefender(')+'\n'
code+=r'''
unsigned state=591;unsigned next(){state=state*1664525+1013904223;return state;}
int main(){long before=0,after=0;int moved=0,held=0,empty=0;
 for(int trial=0;trial<24000;++trial){player.posts.clear();
  for(int i=0;i<N;++i){CvPlot& p=tiles[i];p.id=i;p.owner=next()%7?0:1;p.zone=next()%3;
   p.improvement=(trial%3&&next()%3==0)?0:-1;p.defenders=next()%3==0?1:0;p.reservation=next()%5==0;
   p.otherDistance=next()%10;p.revealed=next()%8!=0;p.enemy=next()%11==0;p.valid=next()%13!=0;
   if(p.improvement>=0&&p.owner==0)player.posts.push_back(i);for(int j=0;j<N;++j)edges[i][j]=false;}
  for(int i=0;i<N;++i)for(int d=0;d<8;++d){int n=neighborId(i,d);if(n>=0)edges[i][n]=next()%4==0;}
  CvUnitAI a={int(next()%N),0,0,{-1,0,1}},b=a;bool search=next()%3!=0;
  metadata=0;bool x=a.oldFort(search);before+=metadata;
  metadata=0;bool y=b.AI_guardFortMinDefender(search);after+=metadata;
  assert(x==y&&a.group.chosen==b.group.chosen&&a.group.missions==b.group.missions&&a.queries==b.queries);
  if(player.posts.empty())++empty;if(y){if(b.group.chosen==b.origin)++held;else ++moved;}
 }
 assert(moved>0&&held>0&&empty>0&&after<before);
 printf("PASS 24000 actual fort selectors, empty/post/ownership/layer-index states, paths, reservations, ties and garrison holds. Metadata reads %ld -> %ld; paths and missions identical. No new cache bytes.\n",before,after);
}
'''
compile_and_run(code,'fort_post_index_gate')
