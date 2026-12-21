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
#include "SightGeometryCache.h"
#define CURRENT_MAP 0
struct Team {bool isExtraWaterSeeFrom()const{return water;}bool water;} teams[4];
#define GET_TEAM(i) teams[i]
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
 bool canSeePlot(const CvPlot*p,int team)const{++rays;return((id*7+p->id*3+teams[team].water+geometry)%5)!=0;}
 void changeVisibilityCount(int team,int delta,int type,bool update,int strength,int unit){
  events.push_back(Event(id,team,delta,type,update,strength,unit));
  if(mutate&&type==NO_INVISIBLE&&(id%7)==0){++geometry;SightGeometryCache::invalidate();}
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
  int origin=rnd(35),range=rnd(11),team=rnd(4),initial=rnd(19);bool increment=rnd(2)!=0,update=rnd(2)!=0;
  game.hide=rnd(2)!=0;GC.types=rnd(8);mutate=rnd(2)!=0;wrapX=rnd(2)!=0;wrapY=rnd(2)!=0;
  for(int t=0;t<4;++t)teams[t].water=rnd(2)!=0;
  CvUnit unit;unit.id=rnd(91);unit.domain=rnd(3)==0?DOMAIN_AIR:0;
  for(int t=0;t<GC.types;++t)if(rnd(2))unit.types.push_back(t);
  CvUnit*pUnit=rnd(7)==0?0:&unit;OriginalPlot old;static_cast<CvPlot&>(old)=plots[origin];
  events.clear();geometry=initial;rays=intensityReads=0;old.changeAdjacentSight(team,range,increment,pUnit,update);
  std::vector<Event> expected=events;int finalGeometry=geometry;long referenceRays=rays,referenceIntensity=intensityReads;
  SightGeometryCache::invalidate();
  events.clear();geometry=initial;rays=intensityReads=0;plots[origin].changeAdjacentSight(team,range,increment,pUnit,update);
  assert(events==expected);assert(geometry==finalGeometry);assert(rays<=referenceRays);assert(intensityReads<=referenceIntensity);
  oldRays+=referenceRays;newRays+=rays;oldIntensity+=referenceIntensity;newIntensity+=intensityReads;
  if(!mutate&&unit.domain!=DOMAIN_AIR&&range<=8){
   // Another unit/group on the same tile: unit ID and spotting types remain live.
   ++unit.id;unit.types.push_back(0);
   events.clear();rays=0;old.changeAdjacentSight(team,range,increment,&unit,update);expected=events;
   events.clear();rays=0;plots[origin].changeAdjacentSight(team,range,increment,&unit,update);
   assert(events==expected&&rays==0);
   const int shorter=std::max(0,range-1);
   events.clear();old.changeAdjacentSight(team,shorter,increment,&unit,update);expected=events;
   events.clear();rays=0;plots[origin].changeAdjacentSight(team,shorter,increment,&unit,update);
   assert(events==expected&&rays==0);
  }
 }
 assert(newRays<oldRays);assert(newIntensity<oldIntensity);
 for(int test=0;test<5000;++test){
  SightGeometryCache::invalidate();int reads=0;auto ray=[&reads](){++reads;return true;};
  SightGeometryCache a(plots,2,0),collision(reinterpret_cast<char*>(plots)+2048,2,0);
  assert(a.visible(0,0,false,ray)&&a.visible(0,0,false,ray)&&reads==1);
  SightGeometryCache longer(plots,4,0),shorter(plots,1,0);
  assert(longer.visible(0,0,false,ray)&&shorter.visible(0,0,false,ray)&&reads==1);
  assert(longer.visible(4,4,false,ray)&&reads==2);
  assert(a.visible(0,0,false,ray)&&reads==2);
  assert(collision.visible(0,0,false,ray)&&reads==3);
  assert(a.visible(0,0,false,ray)&&reads==4);
  assert(a.visible(0,0,true,ray)&&reads==5);
  {SightGeometryCache::Change change;assert(a.visible(0,0,true,ray)&&reads==6);}
  assert(a.visible(0,0,true,ray)&&reads==7);
  SightGeometryCache otherMap(plots,2,1);assert(otherMap.visible(0,0,true,ray)&&reads==8);
 }
 printf("PASS sight: 20000 actual-function comparisons, exact event order/intensity, live NO_INVISIBLE terrain callbacks, wrapping, edges, aircraft, no-unit, hide/normal and decrement. Rays %ld -> %ld, intensity reads %ld -> %ld\n",oldRays,newRays,oldIntensity,newIntensity);
}
'''
if __name__ == '__main__':
    plot=(ROOT/'Sources/CvPlot.cpp').read_text('latin1')
    for signature in ('void CvPlot::reset(', 'void CvPlot::setPlotType(', 'void CvPlot::setTerrainType(',
                      'void CvPlot::setFeatureType(', 'void CvPlot::setImprovementType(',
                      'void CvPlot::read(FDataStreamBase* pStream, unsigned int* sharedFoundValues, bool freshlyConstructed)'):
        assert 'SightGeometryCache::Change' in function(plot,signature)
    globals=(ROOT/'Sources/CvGlobals.cpp').read_text('latin1')
    for signature in ('void cvInternalGlobals::updateReplacements(', 'void cvInternalGlobals::deleteInfoArrays(',
                      'void cvInternalGlobals::infosReset(', 'void cvInternalGlobals::doPostLoadCaching('):
        assert 'SightGeometryCache::Change' in function(globals,signature)
    compile_and_run(fixture, 'adjacent_sight_reuse')
