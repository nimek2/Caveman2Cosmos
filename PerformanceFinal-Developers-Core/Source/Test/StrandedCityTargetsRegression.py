"""Actual city-path selector: no empty flood, same target/mission and path order."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
signature='bool CvSelectionGroup::isHasPathToAreaPlayerCity('
old=subprocess.check_output(['git','show','25261fb30:Sources/CvSelectionGroup.cpp'],cwd=ROOT).decode('utf-8')
new=(ROOT/'Sources/CvSelectionGroup.cpp').read_text(encoding='utf-8')
code=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#include <climits>
#define foreach_(decl,range) for(size_t index=0;index<(range).size();++index) for(bool once=true;once;) for(decl=(range)[index];once;once=false)
#define PROFILE_FUNC()
#define FErrorMsg(x) ((void)0)
#define GET_PLAYER(x) player
#define MAX_INT INT_MAX
enum{MOVE_IGNORE_DANGER=1,MISSION_MOVE_TO=2};typedef int PlayerTypes;
struct CvPlot{int id;bool connected,reachable,legal;};
struct CvCity{CvPlot* p;int land;int area()const{return land;}CvPlot*plot()const{return p;}int getX()const{return p->id;}int getY()const{return 0;}};
struct CvUnit{CvPlot*p;bool allTerrain,attacker,blend;CvPlot*plot()const{return p;}bool canAttack()const{return attacker;}bool isBlendIntoCity()const{return blend;}};
struct Player{std::vector<CvCity*>list;const std::vector<CvCity*>&cities()const{return list;}}player;
struct CvSelectionGroup{
 CvUnit*u;int land,mission;std::vector<int> paths;
 CvUnit*getHeadUnit()const{return u;}int area()const{return land;}
 bool generatePath(const CvPlot*,const CvPlot*t,int,bool){paths.push_back(t->id);return t->legal;}
 bool pushMissionInternal(int,int x,int,int){mission=x;return true;}
 bool before(PlayerTypes,int,bool);bool isHasPathToAreaPlayerCity(PlayerTypes,int,bool);
};
namespace UnitTravelConnectivity{
 bool landUnitCanReach(const CvUnit*u,const CvPlot*p,bool){return u->allTerrain||p->connected;}
 bool seaUnitCanReach(const CvUnit*,const CvPlot*,bool){return true;}
}
static int fullFloods,targetFloods,targetCount;
struct CvReachablePlotSet{
 std::vector<CvPlot*> targets;bool complete;
 CvReachablePlotSet(const CvSelectionGroup*,int,int range=-1,bool=true):complete(range!=-1){if(complete)++fullFloods;}
 void PopulateForTargets(const std::vector<CvPlot*>&v){++targetFloods;targetCount+=(int)v.size();targets=v;}
 int find(CvPlot*p)const{if(!complete){bool found=false;for(size_t i=0;i<targets.size();++i)if(targets[i]==p)found=true;if(!found)return -1;}return p->reachable?1:-1;}
 int end()const{return -1;}
};
'''
code+=function(old,signature).replace('::isHasPathToAreaPlayerCity(','::before(')+'\n'
code+=function(new,signature)+'\n'
code+=r'''
unsigned seed=6313;unsigned rnd(unsigned n){seed=1664525*seed+1013904223;return(seed>>8)%n;}
int main(){
 CvPlot origin;origin.id=100;CvUnit unit;unit.p=&origin;CvCity cities[24];CvPlot plots[24];
 long empty=0,filtered=0;
 for(int run=0;run<30000;++run){
  player.list.clear();unit.allTerrain=rnd(9)==0;unit.attacker=rnd(2)!=0;unit.blend=rnd(7)==0;
  int count=rnd(25);for(int i=0;i<count;++i){plots[i].id=i;plots[i].connected=rnd(4)!=0;plots[i].reachable=(plots[i].connected||unit.allTerrain)&&rnd(4)!=0;plots[i].legal=plots[i].reachable&&rnd(4)!=0;cities[i].p=&plots[i];cities[i].land=rnd(3);player.list.push_back(&cities[i]);}
  CvSelectionGroup a;a.u=&unit;a.land=run%3;a.mission=-1;CvSelectionGroup b=a;
  int flags=rnd(4);bool go=rnd(2)!=0;fullFloods=targetFloods=targetCount=0;
  bool x=a.before(0,flags,go);assert(fullFloods==1);bool y=b.isHasPathToAreaPlayerCity(0,flags,go);
  assert(x==y&&a.mission==b.mission&&a.paths==b.paths);
  if(targetFloods==0){++empty;assert(b.paths.empty());}filtered+=count-targetCount;
 }
 assert(empty>1000&&filtered>100000);
 printf("PASS 30000 actual selectors: identical results, path order and missions; %ld calls need no flood; %ld impossible city goals filtered; all-terrain fallback and failed-path fallback preserved\n",empty,filtered);
}
'''
compile_and_run(code,'StrandedCityTargetsRegression')
