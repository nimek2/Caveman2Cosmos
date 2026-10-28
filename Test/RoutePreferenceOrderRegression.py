"""Actual chooser/legality functions: plot-independent shared route preference."""
import ast,subprocess
from NativeRegression import ROOT,function,compile_and_run
new=(ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
old=subprocess.check_output(['git','show','f2f3ad5e9:Sources/CvPlayer.cpp'],cwd=ROOT).decode('latin1')
# Reuse immutable engine substitutes, not the old test's main or assertions.
tree=ast.parse((ROOT/'Test/RouteRejectedBuildRegression.py').read_text())
code=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
          and any(isinstance(t,ast.Name) and t.id=='code' for t in n.targets))
code=code.replace('const CvUnit*,int* =NULL)const;','const CvUnit*,int* =NULL,int=NO_BUILD)const;')
for text,name in [(old,'Before'),(new,'CvPlayer')]:
 for sig in ('bool CvPlayer::isRouteValid(','RouteTypes CvPlayer::getBestRoute(','RouteTypes CvPlayer::getBestRouteInternal('):
  code+=function(text,sig).replace('CvPlayer::',name+'::')+'\n'
code+=r'''
unsigned rng=77193;int rnd(int n){rng=1664525*rng+1013904223;return(rng>>8)%n;}
int main(){unsigned checks=0;
 for(int trial=0;trial<6000;++trial){
  CvPlot plots[4];CvUnit unit;unit.teamId=trial%2;
  revolution='''+('true' if 'RailRoadRevolution::enabled' in function(new,'RouteTypes CvPlayer::getBestRoute(') else 'false')+r''';
  trouble=trial%3==0;RailRoadRevolution::builds.clear();
  for(int team=0;team<2;++team)for(int t=0;t<5;++t)teams[team].tech[t]=true;
  for(int r=0;r<8;++r){GC.routes[r].rail=r>=4;GC.routes[r].value=r+1;for(int y=0;y<3;++y)deltas[r][y]=rnd(5)-2;}
  for(int b=0;b<24;++b){CvBuildInfo&v=GC.builds[b];v.route=b<16?b%8:NO_ROUTE;v.cost=b<16?b*3:0;
   v.disabled=false;v.tech=NO_TECH;v.obsolete=NO_TECH;unit.support[b]=true;
   if(v.route>=0)RailRoadRevolution::builds.push_back(b);
   for(int p=0;p<4;++p)plots[p].legal[b]=(p==0)||((b+p)%3!=0);
  }
  for(int p=0;p<4;++p){plots[p].road=plots[p].rail=NO_ROUTE;}
  // A disabled fastest action must not poison the theoretical preference.
  GC.builds[7].disabled=true;GC.builds[15].disabled=true;
  if(trial&1){teams[0].tech[0]=false;GC.builds[6].tech=GC.builds[14].tech=0;}
  // Exact expected global preference uses only technology, obsolescence,
  // enabled actions and XML value/cost, never the first tile or worker.
  CvPlayer oracle;useful=true;int expected=oracle.getBestRoute(NULL,true,NULL);
  assert(expected>=0&&expected<7);int expectedBuild=oracle.m_eBestRouteBuild;
  for(int reverse=0;reverse<2;++reverse){CvPlayer player;
   for(int index=0;index<4;++index){int p=reverse?3-index:index;useful=(p&1)!=0;
    bool connect=p==3;const CvUnit* builder=p==2?&unit:NULL;
    CvPlayer fresh;fresh.m_eBestRoute=expected;fresh.m_eBestRouteBuild=expectedBuild;
    int want=fresh.getBestRoute(&plots[p],connect,builder);
    int got=player.getBestRoute(&plots[p],connect,builder);
    assert(got==want&&player.m_eBestRoute==expected&&player.m_eBestRouteBuild==expectedBuild);++checks;
   }
  }
  assert(!oracle.isRouteValid(7,7,NULL,NULL));++checks;
  // A later technology change can still force per-call fallback. No negative
  // plot/builder answer is retained by the global preference repair.
  teams[0].tech[1]=false;for(int b=0;b<24;++b)if(GC.builds[b].route==expected)GC.builds[b].tech=1;useful=true;
  int fallback=oracle.getBestRoute(&plots[0],true,NULL);assert(fallback!=expected);++checks;
 }
 // Deterministic reproducer: old preference follows the first legal tile.
 for(int b=0;b<24;++b){GC.builds[b].disabled=false;GC.builds[b].tech=GC.builds[b].obsolete=NO_TECH;}
 for(int t=0;t<5;++t)teams[0].tech[t]=true;
 CvPlot low,high;low.road=low.rail=high.road=high.rail=NO_ROUTE;
 for(int b=0;b<24;++b){low.legal[b]=b%8==0;high.legal[b]=true;}
 Before legacy;CvPlayer repaired;useful=false;
 assert(legacy.getBestRoute(&low,false,NULL)==0);assert(repaired.getBestRoute(&low,false,NULL)==0);
 useful=true;int oldHigh=legacy.getBestRoute(&high,true,NULL);int newHigh=repaired.getBestRoute(&high,true,NULL);
 assert(oldHigh==0&&newHigh==7);
 printf("PASS %u route preference/order contracts; old first-tile poison reproduced (0 vs 7), forward/reverse queries, rail/road, finance, disabled builds, foreign workers, tech fallback. No new retained fields.\n",checks);
}
'''
compile_and_run(code,'route_preference_order')
