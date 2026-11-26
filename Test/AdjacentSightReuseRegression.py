"""Compare actual sight code with the previous implementation and callback order."""
from NativeRegression import ROOT, compile_and_run, function
import subprocess

current = function((ROOT/'Sources/CvPlot.cpp').read_text('latin1'), 'void CvPlot::changeAdjacentSight(')
previous = function(subprocess.check_output(['git','show','564079ccd2efca6e6bc9ee0c01b0044ea0cc9d9c:Sources/CvPlot.cpp'],cwd=ROOT).decode('latin1'), 'void CvPlot::changeAdjacentSight(')
fixture = r'''
#include <vector>
#include <tuple>
#include <algorithm>
#include <cassert>
#include <cstdlib>
#include <cstdio>
using std::size_t;
typedef int TeamTypes;typedef int InvisibleTypes;
const int NO_INVISIBLE=-1,DOMAIN_AIR=1,GAMEOPTION_COMBAT_HIDE_SEEK=0;
#define PROFILE_EXTRA_FUNC()
#define foreach_(decl,range) for(decl:range)
typedef std::tuple<int,int,int,int,bool,int,int> Event;
std::vector<Event> events;int geometry=0;long rays=0,intensityReads=0;bool mutate=false,wrapX=false,wrapY=false;
struct Game{bool hide;bool isOption(int)const{return hide;}}game;
struct Globals{int types;Game&getGame(){return game;}int getNumInvisibleInfos()const{return types;}}GC;
struct CvUnit{int id,domain;std::vector<int> types;
 int getID()const{return id;}int getDomainType()const{return domain;}int getNumSeeInvisibleTypes()const{return (int)types.size();}
 int getSeeInvisibleType(int i)const{return types[i];}
 int visibilityIntensityRangeTotal(int t)const{++intensityReads;return(t+id)%4;}
 int visibilityIntensityTotal(int t)const{++intensityReads;return t*3+id;}
 int visibilityIntensitySameTileTotal(int t)const{++intensityReads;return 2-t;}};
struct CvPlot{int x,y,id;int getX()const{return x;}int getY()const{return y;}
 bool canSeePlot(const CvPlot*p,int team)const{++rays;return((id*7+p->id*3+team+geometry)%5)!=0;}
 void changeVisibilityCount(int team,int delta,int type,bool update,int strength,int unit){
  events.push_back(Event(id,team,delta,type,update,strength,unit));
  if(mutate&&type==NO_INVISIBLE&&(id%7)==0)++geometry;
 }
 void changeAdjacentSight(TeamTypes,int,bool,CvUnit*,bool);
};
struct OriginalPlot: CvPlot{void changeAdjacentSight(TeamTypes,int,bool,CvUnit*,bool);};
CvPlot plots[35];
CvPlot*plotXY(int x,int y,int dx,int dy){x+=dx;y+=dy;if(wrapX)x=(x%7+7)%7;if(wrapY)y=(y%5+5)%5;
 return x<0||x>=7||y<0||y>=5?0:&plots[y*7+x];}
'''
fixture += previous.replace('CvPlot::changeAdjacentSight','OriginalPlot::changeAdjacentSight')+'\n'+current
fixture += r'''
unsigned state=17;int rnd(int n){state=state*1664525U+1013904223U;return(state>>8)%n;}
int main(){for(int i=0;i<35;++i){plots[i].id=i;plots[i].x=i%7;plots[i].y=i/7;}
 long oldRays=0,newRays=0,oldIntensity=0,newIntensity=0;
 for(int test=0;test<20000;++test){
  int origin=rnd(35),range=rnd(7),team=rnd(4),initial=rnd(19);bool increment=rnd(2)!=0,update=rnd(2)!=0;
  game.hide=rnd(2)!=0;GC.types=rnd(8);mutate=rnd(2)!=0;wrapX=rnd(2)!=0;wrapY=rnd(2)!=0;
  CvUnit unit;unit.id=rnd(91);unit.domain=rnd(3)==0?DOMAIN_AIR:0;
  for(int t=0;t<GC.types;++t)if(rnd(2))unit.types.push_back(t);
  CvUnit*pUnit=rnd(7)==0?0:&unit;OriginalPlot old;static_cast<CvPlot&>(old)=plots[origin];
  events.clear();geometry=initial;rays=intensityReads=0;old.changeAdjacentSight(team,range,increment,pUnit,update);
  std::vector<Event> expected=events;int finalGeometry=geometry;long referenceRays=rays,referenceIntensity=intensityReads;
  events.clear();geometry=initial;rays=intensityReads=0;plots[origin].changeAdjacentSight(team,range,increment,pUnit,update);
  assert(events==expected);assert(geometry==finalGeometry);assert(rays<=referenceRays);assert(intensityReads<=referenceIntensity);
  oldRays+=referenceRays;newRays+=rays;oldIntensity+=referenceIntensity;newIntensity+=intensityReads;
 }
 assert(newRays<oldRays);assert(newIntensity<oldIntensity);
 printf("PASS sight: 20000 actual-function comparisons, exact event order/intensity, live NO_INVISIBLE terrain callbacks, wrapping, edges, aircraft, no-unit, hide/normal and decrement. Rays %ld -> %ld, intensity reads %ld -> %ld\n",oldRays,newRays,oldIntensity,newIntensity);
}
'''
if __name__ == '__main__':
    compile_and_run(fixture, 'adjacent_sight_reuse')
