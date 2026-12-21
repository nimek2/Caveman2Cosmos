"""Production optimistic arrival bound; physical inventory is mocked, engine-tested separately."""
from pathlib import Path
import argparse
import subprocess
from NativeRegression import ROOT, compile_and_run, function

travel = (ROOT / 'Sources/ContractTravel.cpp').read_text(encoding='latin1')
fixture = r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include <vector>
#include "ContractTravel.h"
#define MAX_INT INT_MAX
#define foreach_(decl,range) for(size_t index=0;index<(range).size();++index) \
 for(bool once=true;once;once=false) for(decl=(range)[index];once;once=false)
typedef int PlayerTypes;
enum RouteTypes { NO_ROUTE=-1, ROAD, RAIL, TUNNEL };
enum { DOMAIN_LAND, DOMAIN_SEA };
unsigned inventoryQueries=0, sharedQueries=0, combinedQueries=0;
std::vector<RouteTypes> inventory;
struct CvPlot { int x;int getX()const{return x;}int getY()const{return 0;} };
struct CvMap {
 CvPlot plots[120];
 const CvPlot* plot(int x,int y)const{return y==0&&x>=0&&x<120?&plots[x]:NULL;}
};
struct CvRouteInfo {
 int movement,flat;bool rail;
 int getMovementCost()const{return movement;}
 int getFlatMovementCost()const{return flat;}
 bool isRailInfrastructure()const{return rail;}
};
struct CvTeam {int adjustment[3];int getRouteChange(RouteTypes route)const{return adjustment[route];}} testTeam;
#define GET_TEAM(x) testTeam
int sharedAdjustment[3];
namespace TradeNetworkViews {
 const std::vector<RouteTypes>& existingLandRouteTypes(){++inventoryQueries;++combinedQueries;return inventory;}
 const std::vector<RouteTypes>& existingRoadRouteTypes(){++inventoryQueries;static std::vector<RouteTypes> roads;roads.clear();for(size_t i=0;i<inventory.size();++i)if(inventory[i]!=RAIL)roads.push_back(inventory[i]);return roads;}
 int sharedRouteChange(PlayerTypes owner,RouteTypes route){assert(owner==0);++sharedQueries;return sharedAdjustment[route];}
}
struct CvPlotGroup {
 static const std::vector<RouteTypes>& getExistingLandRouteTypes(){return TradeNetworkViews::existingLandRouteTypes();}
};
struct Globals {
 CvMap first,second;CvMap* active;CvRouteInfo routes[3];
 CvMap& getMap(){return *active;}int getMOVE_DENOMINATOR()const{return 60;}
 const CvRouteInfo& getRouteInfo(RouteTypes route)const{return routes[route];}
} GC;
int stepDistance(int a,int,int b,int){int difference=a>b?a-b:b-a;return std::min(difference,120-difference);}
struct CvSelectionGroup {
 std::vector<const CvUnit*> members;bool allTerrain;
 CvSelectionGroup():allTerrain(false){}
 bool canMoveAllTerrain()const{return allTerrain;}
 const std::vector<const CvUnit*>& units()const{return members;}
};
struct CvUnit {
 CvSelectionGroup* group;const CvPlot* origin;
 int base,maximum,current,domain;bool human,cargo,hidden;
 CvUnit():group(NULL),origin(NULL),base(1),maximum(60),current(1),domain(DOMAIN_LAND),human(false),cargo(false),hidden(false){}
 const CvPlot* plot()const{return origin;}CvSelectionGroup* getGroup()const{return group;}
 bool isHuman()const{return human;}bool isCargo()const{return cargo;}bool isHiddenNationality()const{return hidden;}
 int getDomainType()const{return domain;}int getTeam()const{return 0;}PlayerTypes getOwner()const{return 0;}
 int baseMoves()const{return base;}int maxMoves()const{return maximum;}int movesLeft()const{return current;}
};
''' + function(travel,'bool ContractTravel::mayArrive(') + r'''
unsigned state=8437261;
unsigned rnd(unsigned n){state=1664525u*state+1013904223u;return(state>>8)%n;}
// Independent oracle spends movement one edge at a time, including the native
// rule that any positive remainder can buy a final edge before clipping to zero.
int capacity(int first,int maximum,int edge,int turns){
 int total=0;
 for(int round=0;round<=turns;++round){
  int remaining=round?maximum:first;
  while(remaining>0){remaining-=edge;++total;}
 }
 return total;
}
int individualRouteCost(const CvRouteInfo& info,int adjustment,int base){
 // This oracle enumerates each member's two possible route prices, rather
 // than copying routeCostFloor's least/most-base aggregate implementation.
 return std::min(std::max(1,info.movement+adjustment),info.flat*base);
}
int optimisticEdge(const CvUnit& head){
 int cheapest=60;
 for(size_t i=0;i<head.group->members.size();++i){
  const CvUnit& member=*head.group->members[i];
  cheapest=std::min(cheapest,member.maximum);
  for(size_t r=0;r<inventory.size();++r){
   RouteTypes route=inventory[r];const CvRouteInfo& info=GC.routes[route];
   if(head.hidden&&info.rail)continue;
   int adjustment=testTeam.adjustment[route];
   cheapest=std::min(cheapest,individualRouteCost(info,adjustment,member.base));
  }
 }
 return cheapest;
}
void init(){
 for(int i=0;i<120;++i){GC.first.plots[i].x=i;GC.second.plots[i].x=i;}
 GC.active=&GC.first;
 for(int route=0;route<3;++route){testTeam.adjustment[route]=sharedAdjustment[route]=0;GC.routes[route].rail=route==RAIL;}
 GC.routes[ROAD].movement=50;GC.routes[ROAD].flat=50;
 GC.routes[RAIL].movement=20;GC.routes[RAIL].flat=10;
 GC.routes[TUNNEL].movement=40;GC.routes[TUNNEL].flat=30;
 inventory.clear();inventoryQueries=sharedQueries=0;
}
int main(){
 init();CvSelectionGroup group;CvUnit unit;unit.group=&group;unit.origin=GC.first.plot(0,0);group.members.push_back(&unit);
 const CvPlot* far=GC.first.plot(25,0);
 assert(ContractTravel::limit(false,INT_MAX)==8&&ContractTravel::limit(true,INT_MAX)==10);
 assert(ContractTravel::limit(true,-1)==10&&ContractTravel::limit(false,0)==0&&ContractTravel::limit(true,3)==3);
 // Terrain/wrapped-distance acceptance must not ask for an inventory or profile.
 inventory.push_back(RAIL);
 assert(ContractTravel::mayArrive(&unit,GC.first.plot(111,0),8));
 assert(inventoryQueries==0&&sharedQueries==0);
 assert(ContractTravel::mayArrive(NULL,far,8)&&ContractTravel::mayArrive(&unit,NULL,8));
 unit.human=true;assert(ContractTravel::mayArrive(&unit,far,8));unit.human=false;
 unit.cargo=true;assert(ContractTravel::mayArrive(&unit,far,8));unit.cargo=false;
 unit.domain=DOMAIN_SEA;assert(ContractTravel::mayArrive(&unit,far,8));unit.domain=DOMAIN_LAND;
 group.allTerrain=true;assert(ContractTravel::mayArrive(&unit,far,8));group.allTerrain=false;
 unit.group=NULL;assert(ContractTravel::mayArrive(&unit,far,8));unit.group=&group;
 unit.origin=NULL;assert(ContractTravel::mayArrive(&unit,far,8));unit.origin=GC.first.plot(0,0);
 assert(ContractTravel::mayArrive(&unit,far,-1)&&ContractTravel::mayArrive(&unit,far,INT_MAX));
 assert(ContractTravel::mayArrive(&unit,GC.second.plot(25,0),8));
 unit.origin=GC.second.plot(0,0);assert(ContractTravel::mayArrive(&unit,far,8));unit.origin=GC.first.plot(0,0);
 assert(inventoryQueries==0&&sharedQueries==0);
 // A route anywhere in the mocked physical inventory is an optimistic option;
 // accessibility/real inventory mutation semantics belong to the engine fixture.
 inventory.clear();assert(!ContractTravel::mayArrive(&unit,far,8));
 inventory.push_back(ROAD);assert(!ContractTravel::mayArrive(&unit,far,8));
 sharedAdjustment[ROAD]=-35;
 assert(!ContractTravel::mayArrive(&unit,far,8)); // Borrowed speed does not apply to units.
 unit.hidden=true;unsigned before=sharedQueries;
 assert(!ContractTravel::mayArrive(&unit,far,8)&&sharedQueries==before);
 testTeam.adjustment[ROAD]=-35;
 assert(ContractTravel::mayArrive(&unit,far,8)); // Native speed still available.
 unit.hidden=false;sharedAdjustment[ROAD]=20;
 assert(ContractTravel::mayArrive(&unit,far,8)); // Worse shared profile cannot erase native speed.
 testTeam.adjustment[ROAD]=sharedAdjustment[ROAD]=0;
 inventory[0]=RAIL;
 assert(ContractTravel::mayArrive(&unit,far,8));
 unit.hidden=true;before=sharedQueries;
 unsigned combinedBefore=combinedQueries;
 assert(!ContractTravel::mayArrive(&unit,far,8)&&sharedQueries==before); // Rail-only inventory is unusable to HN.
 assert(combinedQueries==combinedBefore); // Cold HN preflight never requests the combined catalog.
 unit.hidden=false;
 // Partial moves and the minimum remainder across group members matter.
 inventory.clear();unit.current=0;
 assert(ContractTravel::mayArrive(&unit,GC.first.plot(8,0),8));
 assert(!ContractTravel::mayArrive(&unit,GC.first.plot(9,0),8));
 unit.current=1;assert(ContractTravel::mayArrive(&unit,GC.first.plot(9,0),8));
 CvUnit second;second.group=&group;second.origin=unit.origin;second.base=2;second.maximum=120;second.current=1;
 group.members.push_back(&second);unit.current=60;inventory.push_back(ROAD);
 assert(!ContractTravel::mayArrive(&unit,GC.first.plot(5,0),1)); // min remainder=1, not60.
 assert(ContractTravel::mayArrive(&unit,GC.first.plot(4,0),1)); // max future movement is intentionally optimistic.
 assert(ContractTravel::routeCostFloor(INT_MAX,1,1,1,1)==1);
 assert(ContractTravel::routeCostFloor(50,-50,10,1,1)==1);
 assert(ContractTravel::routeCostFloor(50,0,INT_MAX,1,2)==1);
 assert(ContractTravel::withinBudget(INT_MAX,INT_MAX,INT_MAX,1,INT_MAX));
 unsigned checked=0;
 for(int trial=0;trial<50000;++trial){
  int first=rnd(181),maximum=1+rnd(180),edge=1+rnd(150),turns=rnd(11);
  int reachable=capacity(first,maximum,edge,turns);
  assert(ContractTravel::withinBudget(reachable,first,maximum,edge,turns));
  assert(!ContractTravel::withinBudget(reachable+1,first,maximum,edge,turns));++checked;
 }
 for(int trial=0;trial<25000;++trial){
  int a=1+rnd(90),b=1+rnd(90),af=1+rnd(40),bf=1+rnd(40),base=1+rnd(4);
  int floor=std::min(60,std::min(ContractTravel::routeCostFloor(a,0,af,1,base),ContractTravel::routeCostFloor(b,0,bf,1,base)));
  int actual=std::min(60,std::min(std::max(a,b),std::max(af,bf)*base));
  assert(floor<=actual);++checked;
 }
 CvUnit members[4];
 for(int trial=0;trial<25000;++trial){
  group.members.clear();int count=1+rnd(4),origin=rnd(120),target=rnd(120),turns=rnd(11);
  int first=INT_MAX,maximum=0,terrain=60;
  for(int i=0;i<count;++i){
   CvUnit& member=members[i];member.group=&group;member.origin=GC.first.plot(origin,0);
   member.base=1+rnd(4);member.maximum=30+rnd(211);member.current=rnd(member.maximum+1);
   member.hidden=rnd(4)==0;group.members.push_back(&member);
   first=std::min(first,member.current);maximum=std::max(maximum,member.maximum);terrain=std::min(terrain,member.maximum);
  }
  inventory.clear();
  for(int route=0;route<3;++route){
   GC.routes[route].movement=10+rnd(81);GC.routes[route].flat=1+rnd(50);
   testTeam.adjustment[route]=(int)rnd(66)-45;sharedAdjustment[route]=(int)rnd(76)-55;
   if(rnd(2))inventory.push_back((RouteTypes)route);
  }
  CvUnit& head=members[0];int distance=stepDistance(origin,0,target,0);
  bool expected=distance<=1||distance<=capacity(first,maximum,optimisticEdge(head),turns);
  unsigned callsBefore=inventoryQueries;
  bool actual=ContractTravel::mayArrive(&head,GC.first.plot(target,0),turns);
  assert(actual==expected);
  bool terrainAccept=distance<=1||distance<=capacity(first,maximum,terrain,turns);
  assert(inventoryQueries-callsBefore==(terrainAccept?0u:1u));++checked;
 }
 printf("PASS production mayArrive: native modifiers, HN rail exclusion, zero-query terrain acceptance, group partial moves; %u independent randomized trials.\n",checked);
}
'''


def edge_range(source, name):
    start = source.index('int iMaxMovesLeft = 0;', source.index('int\tNewPathCostFunc('))
    end = source.index('iInitialMovementRemaining = iMinMovesLeft;', start)
    return (f'void {name}(const Group* pSelectionGroup,int iMovementRemaining,int iSmallestBaseCost,\n'
            'int iLargestBaseCost,int& minOut,int& maxOut,bool& bEndsTurn,bool& bDoesntEndTurn){\n'
            'const Unit* pLoopUnit;int iMax;\n' + source[start:end]
            + '\nminOut=iMinMovesLeft;maxOut=iMaxMovesLeft;if(bEndsTurn)bDoesntEndTurn=false;\n}\n')


base = subprocess.check_output(['git', 'show', '9061ddcda:Sources/CvGameCoreUtils.cpp'], cwd=ROOT).decode('latin1')
current = (ROOT / 'Sources/CvGameCoreUtils.cpp').read_text(encoding='latin1')
edge_fixture = r'''
#include <cassert>
#include <cstdio>
#include <algorithm>
#include <limits.h>
#include <vector>
#include "PathHeuristicCache.h"
#define MAX_INT INT_MAX
#define foreach_(var, range) for(size_t n=0;n<(range).size()&&(var=(range)[n]);++n)
int reads=0;
struct Unit{int moves;int maxMoves()const{++reads;return moves;}};
struct Group{std::vector<const Unit*> members;const std::vector<const Unit*>& units()const{return members;}};
''' + edge_range(base, 'before') + edge_range(current, 'after') + r'''
int main(){
 Group g;Unit units[40];for(int j=0;j<40;++j){units[j].moves=80+j;g.members.push_back(&units[j]);}
 int beforeReads=0,afterReads=0;
 for(int search=0;search<1000;++search){
  units[0].moves=search%125;
  PathHeuristicContext context(&g);
  for(int edge=0;edge<100;++edge){
   int a,b,c,d;bool x=false,y=true,z=false,w=true;
   const int remainder=edge%3?0:50,lo=edge,hi=edge+30;
   reads=0;before(&g,remainder,lo,hi,a,b,x,y);beforeReads+=reads;
   reads=0;after(&g,remainder,lo,hi,c,d,z,w);afterReads+=reads;
   assert(a==c&&b==d&&x==z&&y==w);
  }
 }
 assert(afterReads==40000&&beforeReads==2640000);
 printf("PASS 100000 actual A* cached-edge outcomes, maxMoves reads %d -> %d.\n",beforeReads,afterReads);
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--emit-only', type=Path, help='Write generated C++ fixtures without a compiler or executable')
    args = parser.parse_args()
    if args.emit_only:
        args.emit_only.mkdir(parents=True, exist_ok=True)
        (args.emit_only / 'contract_travel.cpp').write_text(fixture, encoding='ascii')
        (args.emit_only / 'contract_path_edge_range.cpp').write_text(edge_fixture, encoding='ascii')
        print('Generated both fixtures only; no compiler, test executable or game ran.')
        return
    compile_and_run(fixture, 'contract_travel')
    compile_and_run(edge_fixture, 'contract_path_edge_range')


if __name__ == '__main__':
    main()
