"""Actual dispatch suffix: begin work at destination, including consumed boats."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','12e3baead:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
def dispatch(text):
 f=function(text,'bool CvUnitAI::AI_improveBonus(')
 a=f.index('eBestBuild = AI_betterPlotBuild(')
 b=f.index('\n\t\telse if (bBestBuildIsRoute)',a)
 return f[a:b].rsplit('}',1)[0]
fixture=r'''
#include <cassert>
#include <cstdio>
enum {MISSION_BUILD=33,MISSION_MOVE_TO=0,MISSION_ROUTE_TO=1,MISSIONAI_BUILD=19,MOVE_WITH_CAUTION=1024};
struct Plot {int getX()const{return 9;}int getY()const{return 7;}} tile;
static int moves,builds,better,queue,lastBuild,lastFlags;static bool current,human,acceptMove,consume,dead;
struct Group {
 bool pushMissionInternal(int,int,int,int flags,bool,bool,int,const Plot*){assert(!dead);++moves;lastFlags=flags;return acceptMove&&!current;}
 void pushMission(int mission,int build,int,int,bool,bool,int,const Plot*){assert(!dead&&mission==MISSION_BUILD);++builds;lastBuild=build;if(consume)dead=true;}
 int getLengthMissionQueue(){assert(!dead);return queue;}
} group;
struct CvUnitAI {
 Group* getGroup(){assert(!dead);return &group;}bool atPlot(const Plot*){assert(!dead);return current;}
 bool isHuman(){assert(!dead);return human;}int AI_betterPlotBuild(const Plot*,int build){assert(!dead);++better;return build+1;}
 bool before();bool after();
};
'''
for name,text in [('before',old),('after',new)]:
 fixture+='bool CvUnitAI::%s(){const Plot* pBestPlot=&tile;int eBestBuild=11,eBestMission=MISSION_ROUTE_TO;\n'%name+dispatch(text)+'\nreturn false;\n}\n'
fixture+=r'''
int main(){int cases=0;
 for(int at=0;at<2;++at)for(int h=0;h<2;++h)for(int accept=0;accept<2;++accept)for(int die=0;die<2;++die)for(int q=0;q<3;++q){
  current=at;human=h;acceptMove=accept;consume=die;queue=q;
  CvUnitAI u;moves=builds=better=0;dead=false;bool a=u.before();int oldMoves=moves,oldBuilds=builds,oldFlags=lastFlags;
  moves=builds=better=0;dead=false;bool b=u.after();assert(better==1);
  if(current){assert(!a&&b&&moves==0&&builds==1&&lastBuild==12&&dead==consume);}
  else{assert(a==b&&moves==oldMoves&&builds==oldBuilds&&lastFlags==oldFlags);}
  ++cases;
 }
 printf("PASS %d actual bonus-improvement dispatches: current tile builds immediately; no post-consumption access; remote success/failure, human flags and queue append unchanged\n",cases);
}
'''
if __name__=='__main__':compile_and_run(fixture,'improve_bonus_current_tile')
