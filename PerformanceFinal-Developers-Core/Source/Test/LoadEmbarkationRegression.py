"""Real boarding destination predicate and land-domain movement contract."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
header=(ROOT/'Sources/LoadTransportCandidate.h').read_text()
current=function(header,'inline bool reachableLoadTransport(')
old=function(subprocess.check_output(['git','show','b6ad07da4:Sources/LoadTransportCandidate.h'],cwd=ROOT).decode('latin1'),'inline bool reachableLoadTransport(').replace('reachableLoadTransport(', 'oldReachableLoadTransport(',1)
movement=function((ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1'),'bool CvUnit::canEnterPlot(')
start=movement.index('case DOMAIN_LAND:');end=movement.index('case DOMAIN_IMMOBILE:',start)
land=movement[start:end]
fixture=r'''
#include <cassert>
#include <cstdio>
typedef int UnitAITypes;enum {DOMAIN_LAND,DOMAIN_IMMOBILE};
namespace MoveCheck {enum {IgnoreLocation=1};}
static int floods,lookups,entryChecks,loadChecks;static bool human,allTerrain,waterCity;
struct Area{bool isBorderObstacle(int)const{return false;}};
struct CvPlot{bool water,tunnel,city,reachable;int getTeam()const{return 0;}
 bool isWater()const{return water;}bool isSeaTunnel()const{return tunnel;}bool isCity()const{return city;}};
struct Globals{int getLAND_UNITS_CAN_ATTACK_WATER_CITIES()const{return waterCity;}} GC;
struct CvUnit{const CvPlot* here;int role;bool loadable;
 int AI_getUnitAIType()const{return role;}const CvPlot* plot()const{return here;}
 bool atPlot(const CvPlot* p)const{return here==p;}
 bool canLoadOntoUnit(const CvUnit* t,const CvPlot*)const{++loadChecks;return t->loadable;}
 bool isHuman()const{return human;}bool canMoveAllTerrain()const{return allTerrain;}
 bool canLoad(const CvPlot*)const{return true;}bool isHominid()const{return false;}
 bool canEnterPlot(const CvPlot* pPlot,int flags)const{
  assert(flags==MoveCheck::IgnoreLocation);++entryChecks;const bool bIgnoreLoad=false;
  Area area;const Area* pPlotArea=&area;const int ePlotTeam=0;
  switch(DOMAIN_LAND){@LAND@ default:break;}return true;
 }
};
struct CvReachablePlotSet{bool ready;CvReachablePlotSet():ready(false){}
 void Populate(int){ready=true;++floods;}int find(const CvPlot* p){assert(ready);++lookups;return p->reachable?0:1;}int end()const{return 1;}};
'''.replace('@LAND@',land)+old+current+r'''
int main(){long cases=0,oldBad=0,newBad=0;
 for(int repeat=0;repeat<400;++repeat)for(int bits=0;bits<128;++bits){
  human=(bits&1)!=0;allTerrain=(bits&2)!=0;waterCity=(bits&4)!=0;
  CvPlot start={false,false,true,true};CvPlot target={(bits&8)!=0,(bits&16)!=0,(bits&32)!=0,(bits&64)!=0};
  CvUnit passenger={&start,10,true},ship={&target,28,true};
  const bool entry=!target.water||allTerrain||target.tunnel||(target.city&&waterCity)||human;
  CvReachablePlotSet a,b;bool ar=false,br=false;floods=lookups=entryChecks=0;
  bool before=oldReachableLoadTransport(&passenger,&ship,a,3,ar,28);
  bool after=reachableLoadTransport(&passenger,&ship,b,3,br,28);
  assert(before==target.reachable);assert(after==(entry&&target.reachable));
  oldBad+=before&&!entry;newBad+=after&&!entry;++cases;
  // No path/flood is generated for an impossible boarding tile.
  if(!entry)assert(!br);
  // Already at the ship: no entry check; direct loading is not a movement.
  passenger.here=&target;CvReachablePlotSet c;bool cr=false;entryChecks=0;
  assert(reachableLoadTransport(&passenger,&ship,c,3,cr,28)==target.reachable);
  assert(entryChecks==0);
 }
 human=false;allTerrain=false;waterCity=false;CvPlot home={false,false,true,true},sea={true,false,false,true};
 CvUnit passenger={&home,10,true},ship={&sea,28,true};int dispatchedBefore=0,dispatchedAfter=0;floods=0;
 for(int i=0;i<800;++i){CvReachablePlotSet a,b;bool ar=false,br=false;
  dispatchedBefore+=oldReachableLoadTransport(&passenger,&ship,a,3,ar,28);
  dispatchedAfter+=reachableLoadTransport(&passenger,&ship,b,3,br,28);
 }
 assert(dispatchedBefore==800&&dispatchedAfter==0&&newBad==0&&oldBad>0);
 printf("PASS %ld real land-domain/boarding cases; illegal choices %ld -> %ld; 800 open-water rendezvous dispatches -> 0; ports, tunnels, water cities, all-terrain, human and colocated loading preserved\n",cases,oldBad,newBad);
}
'''
compile_and_run(fixture,'LoadEmbarkationRegression')
