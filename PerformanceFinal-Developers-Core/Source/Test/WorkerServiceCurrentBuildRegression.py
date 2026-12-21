"""Execute actual ImproveBonus dispatch, including completed routes and consumption."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','dfc1a37cd:Sources/CvWorkerService.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvWorkerService.cpp').read_text(encoding='latin1')
code=r'''
#include <cassert>
#include <cstdio>
#define AI_PERF_COUNT(a,b)
enum{NO_BUILD=-1,MISSION_MOVE_TO=0,MISSION_ROUTE_TO=1,MISSION_BUILD=33,MISSIONAI_BUILD=19};
typedef int MissionTypes;
struct Plot{int x,y;int getX()const{return x;}int getY()const{return y;}}target={9,7};
bool current,routeAvailable,acceptMove,consume,dead;int moves,builds,lastBuild,lastFlags,queue;
int stepDistance(int x,int y,int a,int b){return x==a&&y==b?0:4;}
struct Group{
 bool pushMissionInternal(int,int,int,int flags,bool,bool,int,const Plot*){assert(!dead);++moves;lastFlags=flags;return current?routeAvailable:acceptMove;}
 int getLengthMissionQueue(){assert(!dead);return queue;}
 void pushMission(int m,int b,int,int,bool,bool,int,const Plot*){assert(!dead&&m==MISSION_BUILD);++builds;lastBuild=b;if(consume)dead=true;}
}group;
struct Unit{bool atPlot(const Plot*)const{assert(!dead);return current;}Group*getGroup(){assert(!dead);return &group;}int getX()const{return current?9:1;}int getY()const{return current?7:1;}};
bool before(Unit*unit,int overallBestBuild,int finalNumberOfMoveTurns,int iBasePathFlags);
bool after(Unit*unit,int overallBestBuild,int finalNumberOfMoveTurns,int iBasePathFlags);
'''
for src,name in [(old,'before'),(new,'after')]:
 f=function(src,'bool CvWorkerService::ImproveBonus(');body=f[f.index('\tif (overallBestBuild == NO_BUILD) return false;'):]
 code+='bool '+name+'(Unit*unit,int overallBestBuild,int finalNumberOfMoveTurns,int iBasePathFlags){Plot*bestPlot=&target;\n'+body+'\n'
code+=r'''
int main(){int cases=0;
 for(int at=0;at<2;++at)for(int road=0;road<2;++road)for(int accept=0;accept<2;++accept)for(int die=0;die<2;++die)for(int q=0;q<3;++q){
  current=at;routeAvailable=road;acceptMove=accept;consume=die;queue=q;Unit u;
  moves=builds=0;dead=false;bool a=before(&u,13,4,36354);int oldMoves=moves,oldBuilds=builds,oldFlags=lastFlags;
  moves=builds=0;dead=false;bool b=after(&u,13,4,36354);
  if(at){assert(b&&moves==0&&builds==1&&lastBuild==13&&dead==consume);if(!road)assert(!a&&oldBuilds==0);}
  else assert(a==b&&moves==oldMoves&&builds==oldBuilds&&lastFlags==oldFlags);
  dead=false;moves=builds=0;assert(!after(&u,NO_BUILD,4,36354)&&!moves&&!builds);++cases;
 }
 puts("PASS 96 actual worker-service dispatches: current tile builds without route, remote behavior/flags unchanged, no post-consumption access, no-build rejected.");
}
'''
compile_and_run(code,'worker_service_current_build')
