"""Exercise the production preflight, physical route inventory and A* range cache."""
import subprocess
from NativeRegression import ROOT, compile_and_run, function


plot_group = (ROOT / 'Sources/CvPlotGroup.cpp').read_text()
travel = (ROOT / 'Sources/ContractTravel.cpp').read_text()
maps = (ROOT / 'Sources/CvMap.cpp').read_text()
inventory = plot_group[plot_group.index('namespace\n{\n    struct LandRouteInventory'):
                       plot_group.index('const CvPlot* CvPlotGroup::getLandConnectionCity')]
assert '++RoadConnectivity::routeTypesGeneration();' in function(maps, 'void CvMap::uninit(')
read = function(maps, 'void CvMap::read(')
assert read.index('WRAPPER_READ_OBJECT_END(wrapper)') < read.index('++RoadConnectivity::routeTypesGeneration();')
fixture = r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <map>
#include "ContractTravel.h"
#include "RoadConnectivity.h"
#define MAX_INT INT_MAX
#define foreach_(decl,range) for(size_t index=0;index<(range).size();++index) \
 for(bool once=true;once;) for(decl=(range)[index];once;once=false)
enum RouteTypes {NO_ROUTE=-1, ROAD, RAIL, TUNNEL};
enum MapTypes {FIRST_MAP, SECOND_MAP};
enum { DOMAIN_LAND, DOMAIN_SEA };
int plotReads=0;
struct CvPlot {
 int x;RouteTypes route;
 int getX()const{return x;}int getY()const{return 0;}
 RouteTypes getRouteType()const{return route;}
};
struct CvMap {
 CvPlot plots[120];MapTypes type;
 MapTypes getType()const{return type;}
 const CvPlot* plot(int x,int)const{return &plots[x];}
 const CvPlot* plotByIndex(int x)const{++plotReads;return plot(x,0);}
 int numPlots()const{return 120;}
};
struct CvRouteInfo {
 int movement,flat;
 int getMovementCost()const{return movement;}int getFlatMovementCost()const{return flat;}
};
struct CvTeam { int adjustment;int getRouteChange(RouteTypes)const{return adjustment;} } testTeam;
#define GET_TEAM(x) testTeam
struct Globals {
 CvMap first,second;CvMap* map;CvRouteInfo routes[3];
 CvMap& getMap(){return *map;}
 int getNumRouteInfos(){return 3;}int getMOVE_DENOMINATOR(){return 60;}
 const CvRouteInfo& getRouteInfo(RouteTypes type){return routes[type];}
} GC;
int stepDistance(int x,int,int y,int){const int d=x>y?x-y:y-x;return std::min(d,120-d);}
struct CvPlotGroup {static const std::vector<RouteTypes>& getExistingLandRouteTypes();};
struct CvSelectionGroup {
 std::vector<const CvUnit*> members;bool allTerrain;
 bool canMoveAllTerrain()const{return allTerrain;}
 const std::vector<const CvUnit*>& units()const{return members;}
};
struct CvUnit {
 CvSelectionGroup* group;const CvPlot* origin;int base,maximum,current,domain;bool human,cargo;
 const CvPlot* plot()const{return origin;}CvSelectionGroup* getGroup()const{return group;}
 bool isHuman()const{return human;}bool isCargo()const{return cargo;}
 int getDomainType()const{return domain;}int getTeam()const{return 0;}
 int baseMoves()const{return base;}int maxMoves()const{return maximum;}int movesLeft()const{return current;}
};
void initMap(CvMap& map){for(int i=0;i<120;++i){map.plots[i].x=i;map.plots[i].route=NO_ROUTE;}}
'''
fixture += inventory + function(travel, 'bool ContractTravel::mayArrive(') + r'''
int main(){
 initMap(GC.first);initMap(GC.second);GC.first.type=FIRST_MAP;GC.second.type=SECOND_MAP;GC.map=&GC.first;
 GC.routes[ROAD].movement=50;GC.routes[ROAD].flat=50;
 GC.routes[RAIL].movement=20;GC.routes[RAIL].flat=10;
 GC.routes[TUNNEL].movement=40;GC.routes[TUNNEL].flat=30;
 CvSelectionGroup group;group.allTerrain=false;
 CvUnit unit={&group,GC.first.plot(0,0),1,60,1,DOMAIN_LAND,false,false};group.members.push_back(&unit);
 assert(ContractTravel::limit(false,INT_MAX)==8&&ContractTravel::limit(true,INT_MAX)==10);
 assert(ContractTravel::limit(true,-1)==10&&ContractTravel::limit(false,0)==0&&ContractTravel::limit(true,3)==3);
 assert(ContractTravel::mayArrive(&unit,GC.first.plot(111,0),8)&&plotReads==0);
 assert(!ContractTravel::mayArrive(&unit,GC.first.plot(25,0),8)&&plotReads==120);
 assert(!ContractTravel::mayArrive(&unit,GC.first.plot(25,0),8)&&plotReads==120);
 // Adding a physical segment changes the bound even if it is disconnected.
 GC.first.plots[100].route=ROAD;++RoadConnectivity::routeTypesGeneration();
 assert(!ContractTravel::mayArrive(&unit,GC.first.plot(25,0),8)&&plotReads==240);
 testTeam.adjustment=-35;assert(ContractTravel::mayArrive(&unit,GC.first.plot(25,0),8)&&plotReads==240);testTeam.adjustment=0;
 GC.first.plots[100].route=RAIL;++RoadConnectivity::routeTypesGeneration();
 assert(ContractTravel::mayArrive(&unit,GC.first.plot(25,0),8)&&plotReads==360);
 GC.first.plots[100].route=ROAD;++RoadConnectivity::routeTypesGeneration();
 assert(!ContractTravel::mayArrive(&unit,GC.first.plot(25,0),8));
 GC.map=&GC.second;unit.origin=GC.second.plot(0,0);assert(!ContractTravel::mayArrive(&unit,GC.second.plot(25,0),8));
 unit.cargo=true;assert(ContractTravel::mayArrive(&unit,GC.second.plot(25,0),8));unit.cargo=false;
 group.allTerrain=true;assert(ContractTravel::mayArrive(&unit,GC.second.plot(25,0),8));group.allTerrain=false;
 // Distinct map IDs with the same indices and dimensions can have entirely
 // different route inventories. Switching back should retain a warm hit.
 GC.first.plots[100].route=RAIL;++RoadConnectivity::routeTypesGeneration();
 GC.map=&GC.first;unit.origin=GC.first.plot(0,0);
 assert(ContractTravel::mayArrive(&unit,GC.first.plot(25,0),8));
 GC.map=&GC.second;unit.origin=GC.second.plot(0,0);
 assert(!ContractTravel::mayArrive(&unit,GC.second.plot(25,0),8));
 int warmReads=plotReads;
 GC.map=&GC.first;unit.origin=GC.first.plot(0,0);
 assert(ContractTravel::mayArrive(&unit,GC.first.plot(25,0),8)&&plotReads==warmReads);
 // Same-ID reload changes the tagged route contents without setRouteType.
 initMap(GC.first);++RoadConnectivity::routeTypesGeneration();
 assert(!ContractTravel::mayArrive(&unit,GC.first.plot(25,0),8)&&plotReads==warmReads+120);
 // Verify the ceil rule by spending movement one edge at a time.
 int count=0;
 for(int first=0;first<=80;++first)for(int maximum=1;maximum<=80;++maximum)
 for(int cost=1;cost<=40;++cost)for(int limit=0;limit<=10;++limit){
   int moves=first,turn=0,steps=0;
   for(;;){if(moves<=0){if(turn==limit)break;++turn;moves=maximum;}moves-=cost;++steps;}
   assert(ContractTravel::withinBudget(steps,first,maximum,cost,limit));
   assert(!ContractTravel::withinBudget(steps+1,first,maximum,cost,limit));++count;
 }
 // The two endpoint minima never exceed the engine's mixed-edge cost.
 for(int a=1;a<=32;++a)for(int b=1;b<=32;++b)for(int af=1;af<=16;++af)
 for(int bf=1;bf<=16;++bf)for(int base=1;base<=4;++base){
   const int lower=std::min(60,std::min(ContractTravel::routeCostFloor(a,0,af,1,base),ContractTravel::routeCostFloor(b,0,bf,1,base)));
   assert(lower<=std::min(60,std::min(std::max(a,b),std::max(af,bf)*base)));
 }
 printf("PASS production contract deadlines, wrapped distance, map/rail inventory invalidation and %d exact partial-move cases plus 1048576 mixed-road costs.\n",count);
}
'''
compile_and_run(fixture, 'contract_travel')


def edge_range(source, name):
    start = source.index('int iMaxMovesLeft = 0;', source.index('int\tNewPathCostFunc('))
    end = source.index('iInitialMovementRemaining = iMinMovesLeft;', start)
    return (f'void {name}(const Group* pSelectionGroup,int iMovementRemaining,int iSmallestBaseCost,\n'
            'int iLargestBaseCost,int& minOut,int& maxOut,bool& bEndsTurn,bool& bDoesntEndTurn){\n'
            'const Unit* pLoopUnit;int iMax;\n' + source[start:end]
            + '\nminOut=iMinMovesLeft;maxOut=iMaxMovesLeft;if(bEndsTurn)bDoesntEndTurn=false;\n}\n')


base = subprocess.check_output(['git', 'show', '9061ddcda:Sources/CvGameCoreUtils.cpp'], cwd=ROOT).decode('latin1')
current = (ROOT / 'Sources/CvGameCoreUtils.cpp').read_text(encoding='latin1')
compile_and_run(r'''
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
''', 'contract_path_edge_range')
