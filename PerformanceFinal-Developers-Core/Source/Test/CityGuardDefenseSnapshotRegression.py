"""Execute real plotCount and the fused guard snapshot on the same unit lists."""
from NativeRegression import ROOT, function, compile_and_run

old=function((ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1'),'int CvPlot::plotCount(')
helper=(ROOT/'Sources/CityGuardDefenseSnapshot.h').read_text().replace('#pragma once','')
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int PlayerTypes;typedef int TeamTypes;enum {NO_PLAYER=-1,NO_TEAM=-1};
static long predicateChecks=0;
struct CvUnit{int owner,team;bool dead,defender,city;
 bool isDead()const{return dead;}int getOwner()const{return owner;}int getTeam()const{return team;}};
typedef bool(*ConstPlotUnitFunc)(const CvUnit*,int,int,const CvUnit*);
bool PUF_canDefend(const CvUnit* u,int,int,const CvUnit*){++predicateChecks;return u->defender;}
bool PUF_isCityAIType(const CvUnit* u,int,int,const CvUnit*){return u->city;}
struct CvPlot{std::vector<const CvPlot*> nearby;std::vector<const CvUnit*> list;
 const std::vector<const CvPlot*>& rect(int,int)const{return nearby;}
 const std::vector<const CvUnit*>& units()const{return list;}
 const void* headUnitNode()const{return list.empty()?NULL:this;}
 int plotCount(ConstPlotUnitFunc,int=-1,int=-1,const CvUnit*=NULL,PlayerTypes=NO_PLAYER,TeamTypes=NO_TEAM,ConstPlotUnitFunc=NULL,int=-1,int=-1,int=0)const;
};
'''.replace('const CvUnit*=','const CvUnit* =')+old+helper+r'''
static unsigned seed=153;int rnd(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
int main(){long cases=0,oldChecks=0,newChecks=0;
 for(int trial=0;trial<10000;++trial){CvPlot plots[25];CvUnit units[200];
  for(int i=0;i<200;++i){CvUnit& u=units[i];u.owner=rnd(3);u.team=rnd(3);u.dead=rnd(8)==0;u.defender=rnd(4)!=0;u.city=rnd(3)==0;plots[rnd(25)].list.push_back(&u);}
  CvPlot& center=plots[0];for(int i=0;i<25;++i)center.nearby.push_back(&plots[i]);
  if(trial%3==0)center.nearby.push_back(&center); // Preserve wrapped/repeated origin semantics.
  if(trial%7==0)center.nearby.erase(center.nearby.begin()); // Fallback for a custom clipped range.
  for(int owner=-1;owner<3;++owner){predicateChecks=0;
   int all=center.plotCount(PUF_canDefend,-1,-1,NULL,owner,NO_TEAM,NULL,-1,-1,2);
   int city=center.plotCount(PUF_canDefend,-1,-1,NULL,owner,NO_TEAM,PUF_isCityAIType,-1,-1,2);
   int local=center.plotCount(PUF_canDefend,-1,-1,NULL,owner);oldChecks+=predicateChecks;predicateChecks=0;
   CityGuardDefenseSnapshot snapshot(&center,owner);newChecks+=predicateChecks;
   assert(snapshot.all==all&&snapshot.cityAI==city&&snapshot.inCity==local);++cases;
  }
 }
 printf("PASS %ld actual snapshots against plotCount; dead/foreign units, city roles, empty plots, wrapped and clipped ranges\n",cases);
 printf("Defense predicate checks %ld -> %ld; 12-byte transient result, no persistent cache\n",oldChecks,newChecks);
}
'''
if __name__=='__main__':compile_and_run(fixture,'city_guard_defense_snapshot')
