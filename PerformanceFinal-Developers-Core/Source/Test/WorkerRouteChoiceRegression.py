"""Compile actual old/new route chooser; compare winners, ties and build queries."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run
old=subprocess.check_output(['git','show','e4b0f227d:Sources/CvPlayer.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
sig='RouteTypes CvPlayer::getBestRouteInternal('
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#include <algorithm>
typedef int RouteTypes;typedef int BuildTypes;typedef int YieldTypes;
enum{NO_ROUTE=-1,NUM_YIELD_TYPES=3};
#define PROFILE_EXTRA_FUNC()
struct CvUnit{};
struct CvPlot{int route;int getRouteType()const{return route;}};
struct Build{int route,cost;int getRoute()const{return route;}int getCost()const{return cost;}};
struct Route{int value;int getValue()const{return value;}};
struct Globals{std::vector<Build> builds;std::vector<Route> routes;int delta[16][3];
 int getNumBuildInfos()const{return(int)builds.size();}const Build& getBuildInfo(int b)const{return builds[b];}const Route& getRouteInfo(int r)const{return routes[r];}
}GC;
struct Base{bool trouble;std::vector<int> valid;mutable long queries;
 bool AI_isFinancialTrouble()const{return trouble;}
 bool isRouteValid(int,int b,const CvPlot*,const CvUnit*)const{++queries;return valid[b]!=0;}
 int calculatePlotRouteYieldDifference(const CvPlot*,int r,int y)const{return GC.delta[r][y];}
};
struct OldPlayer:Base{RouteTypes getBestRouteInternal(const CvPlot*,bool,const CvUnit*,BuildTypes*)const;};
struct CvPlayer:Base{RouteTypes getBestRouteInternal(const CvPlot*,bool,const CvUnit*,BuildTypes*)const;};
OLD
NEW
unsigned seed=91737;int rnd(int n){seed=1664525*seed+1013904223;return(seed>>1)%n;}
int main(){long oldCalls=0,newCalls=0;GC.builds.resize(600);GC.routes.resize(16);
 for(int trial=0;trial<12000;++trial){OldPlayer a;CvPlayer b;CvPlot p;p.route=rnd(17)-1;
  a.trouble=b.trouble=rnd(3)==0;a.valid.resize(600);b.valid.resize(600);a.queries=b.queries=0;
  for(int r=0;r<16;++r){GC.routes[r].value=rnd(12);for(int y=0;y<3;++y)GC.delta[r][y]=rnd(11)-5;}
  for(int i=0;i<600;++i){GC.builds[i].route=i<32?rnd(16):-1;GC.builds[i].cost=rnd(3500);a.valid[i]=b.valid[i]=rnd(4)!=0;}
  bool connect=rnd(2)!=0;int oldBuild=-77,newBuild=-77;
  const CvPlot* plot=connect&&rnd(2)?NULL:&p;
  int x=a.getBestRouteInternal(plot,connect,NULL,&oldBuild),z=b.getBestRouteInternal(plot,connect,NULL,&newBuild);
  assert(x==z&&oldBuild==newBuild);assert(b.queries<=a.queries);oldCalls+=a.queries;newCalls+=b.queries;
 }
 printf("PASS: 12000 native old/new chooser comparisons, duplicate builds, ties, negative yields, finance mode, null connection plot; legality calls %ld -> %ld\n",oldCalls,newCalls);
}
'''.replace('OLD',function(old,sig).replace('CvPlayer::','OldPlayer::')).replace('NEW',function(new,sig))
compile_and_run(fixture,'worker_route_choice')
