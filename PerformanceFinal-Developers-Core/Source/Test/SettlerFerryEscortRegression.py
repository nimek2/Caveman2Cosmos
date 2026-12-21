"""Production port-surplus guard and actual old/new boarding call sites."""
import os, subprocess
from pathlib import Path
from NativeRegression import ROOT, function, compile_and_run
s=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
old=subprocess.check_output(['git','show','938f1f677:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
def boarding(text):
    body=function(text,'void CvUnitAI::AI_cityDefenseMove(')
    start=body.index('if (!bDanger',body.index('AI_travelToUpgradeCity()'))
    return function(body[start:],'if (!bDanger')
fixture=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <boost155/foreach.hpp>
#define foreach_ BOOST_155_FOREACH
enum {UNITAI_SETTLER_SEA=29,UNITAI_SETTLE=2,UNITAI_CITY_DEFENSE=10,MISSIONAI_LOAD_SETTLER=3,
 MOVE_SAFE_TERRITORY=1,GAMEOPTION_COMBAT_SIZE_MATTERS=0,UNITVALUE_FLAGS_DEFENSIVE=2,NO_TEAM=-1,
 PUF_canDefendGroupHead=1,PUF_isCityAIType=2};
struct CvCity;struct CvUnit;
struct Group{int size;int getNumUnits()const{return size;}};
struct Plot {CvCity*city;int owner,defenders;std::vector<CvUnit*>roster;
 CvCity*getPlotCity()const{return city;}int getOwner()const{return owner;}
 const std::vector<CvUnit*>&units()const{return roster;}
 int plotCount(int,int,int,void*,int,int,int){return defenders;}};
struct CvCity {Plot*tile;int owner,needed;bool danger,strong,happy;int scans;mutable int dangerChecks;
 int getOwner()const{return owner;}bool AI_isDanger()const{++dangerChecks;return danger;}Plot*plot()const{return tile;}
 int AI_neededDefenders(){++scans;return needed;}bool AI_isDefended(int delta){assert(delta==-40);return strong;}
 bool AI_isAdequateHappinessMilitary(int delta){assert(delta==-1);return happy;}};
struct CvUnit{Plot*tile;Group group;int owner,role,settlers,guards;bool cargo,military,loadable;
 Plot*plot()const{return tile;}int getOwner()const{return owner;}bool isCargo()const{return cargo;}
 Group*getGroup()const{return const_cast<Group*>(&group);}int AI_genericUnitValueTimes100(int)const{return 4000;}
 bool isMilitaryHappiness()const{return military;}int AI_getUnitAIType()const{return role;}
 int getUnitAICargo(int ai)const{return ai==UNITAI_SETTLE?settlers:guards;}
 bool canLoadOntoUnit(const CvUnit*,const Plot*)const{return loadable;}};
static bool canSpareCityFerryEscort(const CvUnit*);
struct CvUnitAI:CvUnit{int freeSpace,already,attempts,loads;
 int SMCargoVolume(){return 100;}
 bool AI_load(int,int,int,int,int,int maxSpace,int maxOur,int,int){
  ++attempts;bool ok=(maxSpace<0||freeSpace<=maxSpace)&&(maxOur<0||already<=maxOur);
  if(ok)++loads;return ok;
 }
 void before(bool);void after(bool);
};
struct Game {bool size;bool isOption(int){return size;}};
struct Globals {Game game;Game&getGame(){return game;}} GC;
'''
fixture+=function(s,'static bool canSpareCityFerryEscort(')+'\n'
fixture+='void CvUnitAI::before(bool bDanger){'+boarding(old)+'}\n'
fixture+='void CvUnitAI::after(bool bDanger){'+boarding(s)+'}\n'
fixture+=r'''
int main(){int cases=0;
 for(int bits=0;bits<8192;++bits){
  Plot tile;tile.owner=0;tile.defenders=(bits&16)?2:6;
  CvCity city;city.tile=&tile;city.owner=(bits&2)?1:0;city.danger=(bits&4)!=0;city.needed=2;
  city.strong=(bits&32)==0;city.happy=(bits&64)==0;city.scans=city.dangerChecks=0;tile.city=(bits&1)?NULL:&city;
  CvUnit ship;ship.owner=(bits&128)?1:0;ship.role=(bits&256)?28:29;ship.settlers=(bits&512)?0:1;ship.guards=(bits&1024)?1:0;
  if(!(bits&2048))tile.roster.push_back(&ship);
  CvUnitAI u;u.tile=&tile;u.owner=0;u.cargo=(bits&8)!=0;u.group.size=(bits&4096)?2:1;u.military=true;u.loadable=true;
  const bool safe=bits==0;
  assert(canSpareCityFerryEscort(&u)==safe);
  u.loadable=false;assert(!canSpareCityFerryEscort(&u));u.loadable=true;
  bool job=ship.owner==0&&ship.role==29&&ship.settlers&&ship.guards==0&&!tile.roster.empty();
  if(!tile.city||city.owner||city.danger||u.cargo||u.group.size!=1||!job)assert(city.scans==0);
  if(!tile.city||city.owner||u.cargo||u.group.size!=1||!job)assert(city.dangerChecks==0);
  if(safe){
   for(int sm=0;sm<2;++sm)for(int slots=1;slots<=16;++slots)for(int aboard=0;aboard<2;++aboard){
    GC.game.size=sm!=0;u.freeSpace=slots*(sm?100:1);u.already=aboard;u.attempts=u.loads=0;u.before(false);
    int legacy=u.loads;u.loads=u.attempts=0;u.after(false);assert(u.loads==(aboard==0));
    if(!sm&&slots>1&&aboard==0)assert(legacy==0&&u.loads==1);
    u.loads=u.attempts=0;u.after(true);assert(u.loads==0&&u.attempts==0);
   }
  }
  ++cases;
 }
 puts("PASS 8192 production port-surplus decisions and 64 old/new boarding cases: free seats no longer deadlock; one escort maximum, real local settler/capacity, garrison headcount/strength/happiness, danger, mixed groups, no danger or city-defense scan without a job; Size Matters and ordinary cargo");
}
'''
common=Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip())
if not common.is_absolute():common=ROOT/common
os.environ['INCLUDE']=str(common.resolve().parent/'Build/deps/Boost-1.55.0/include')+os.pathsep+os.environ.get('INCLUDE','')
compile_and_run(fixture,'settler_ferry_escort')
