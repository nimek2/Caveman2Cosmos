import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','257f1653d:Sources/CvPlot.cpp'],cwd=ROOT).decode('utf-8')
new=(ROOT/'Sources/CvPlot.cpp').read_text(encoding='utf-8')
fixture=r'''
#include <cassert>
#include <cstdio>
#define PROFILE_EXTRA_FUNC()
#define FASSERT_BOUNDS(a,b,c) assert(c>=a&&c<b)
typedef unsigned __int64 uint64_t;typedef int TeamTypes;enum {MAX_TEAMS=64,MAX_PC_TEAMS=40,NO_TEAM=-1};
static long teamQueries=0;
struct Team{bool alive;bool isAlive()const{++teamQueries;return alive;}}teams[MAX_TEAMS];
#define GET_TEAM(t) teams[t]
struct Game{bool isDebugMode()const{return false;}};
struct Globals{Game game;Game& getGame(){return game;}}GC;
struct CvPlot{short* m_aiVisibilityCount;short* m_aiStolenVisibilityCount;uint64_t m_visibilityTeams;
 int getVisibilityCount(int)const;int getStolenVisibilityCount(int)const;bool isVisible(int,bool)const;bool legacy()const;bool updated()const;
};
'''
for signature in ['int CvPlot::getVisibilityCount(', 'int CvPlot::getStolenVisibilityCount(', 'bool CvPlot::isVisible(']:fixture+=function(new,signature)+'\n'
fixture+=function(old,'bool CvPlot::isVisibleToCivTeam(').replace('CvPlot::isVisibleToCivTeam','CvPlot::legacy')+'\n'
fixture+=function(new,'bool CvPlot::isVisibleToCivTeam(').replace('CvPlot::isVisibleToCivTeam','CvPlot::updated')+'\n'
fixture+=r'''
static unsigned state=181;int rnd(int n){state=state*1664525U+1013904223U;return (state>>8)%n;}
int main(){long before=0,after=0;
 for(int trial=0;trial<200000;++trial){short direct[64]={0},stolen[64]={0};CvPlot p;p.m_visibilityTeams=0;p.m_aiVisibilityCount=trial%5?direct:NULL;p.m_aiStolenVisibilityCount=trial%7==0?stolen:NULL;
  for(int t=0;t<64;++t){teams[t].alive=rnd(4)!=0;if(trial%3!=0||t>=MAX_PC_TEAMS)direct[t]=rnd(10)==0?1:0;stolen[t]=rnd(20)==0?1:0;if(p.m_aiVisibilityCount&&direct[t])p.m_visibilityTeams|=uint64_t(1)<<t;}
  teamQueries=0;bool a=p.legacy();before+=teamQueries;teamQueries=0;bool b=p.updated();after+=teamQueries;assert(a==b);
 }
 assert(after<before);printf("PASS 200000 actual visibility queries: live/dead civ teams, NPC-only vision, null arrays and stolen visibility; team checks %ld -> %ld.\n",before,after);
}
'''
compile_and_run(fixture,'civ_visibility_negative')
