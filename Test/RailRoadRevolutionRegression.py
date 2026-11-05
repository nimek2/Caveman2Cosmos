"""Run actual layer/movement functions and the production AI corridor planner."""
from pathlib import Path
import xml.etree.ElementTree as ET
import subprocess
def xml_root(path):
    local=ROOT/path
    if local.exists(): return ET.parse(local).getroot()
    return ET.fromstring(subprocess.check_output(["git","show","HEAD:"+path],cwd=ROOT))
from NativeRegression import ROOT, function, compile_and_run

plot = (ROOT/'Sources/CvPlot.cpp').read_text(encoding='utf-8', errors='replace')
signatures = ['bool CvPlot::isValidRoute(const CvUnit* pUnit) const',
              'RouteTypes CvPlot::getRouteType() const',
              'RouteTypes CvPlot::getRoadRouteType() const',
              'RouteTypes CvPlot::getRailRouteType() const',
              'RouteTypes CvPlot::getRouteTypeForBuild(RouteTypes route) const',
              'int CvPlot::getRailRoadMovementCost(',
              'void CvPlot::setRouteLayers(',
              'void CvPlot::migrateRailRoadRevolution()',
              'void CvPlot::setRouteType(']
native = r'''
namespace RoadConnectivity {int topology=0,upgrades=0;struct Change{explicit Change(bool changed=true){if(changed)++topology;else ++upgrades;}};}
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <queue>
#include "UnitTravelConnectivity.h"
namespace UnitTravelConnectivity{void invalidatePlot(const CvPlot*,int,bool){}bool relevant(const CvPlot*){return true;}bool relevantRoute(int){return true;}}
namespace ConnectionRequests{void invalidate(){}}
#include "RailRoadRules.h"
#include "RailNetworkPlan.h"
typedef int RouteTypes; typedef int TeamTypes; typedef int PlayerTypes;
enum {NO_ROUTE=-1, NO_TEAM=-1, NO_PLAYER=-1, DOMAIN_LAND=0, DOMAIN_SEA=1, MAX_TEAMS=4, MAX_PLAYERS=4,CURRENT_MAP=0,GAMEOPTION_MAP_RAIL_ROAD_REVOLUTION=42};
#define PROFILE_EXTRA_FUNC()
#define foreach_(item,container) for(item=0;false;)
bool option=true,initialized=true;int legacyRoad=2;
namespace RailRoadRevolution {bool enabled(){return option&&initialized;}RouteTypes bestRoad(int){return legacyRoad;}}
struct CvRouteInfo {
 bool rail,sea;int movement,flat;unsigned hash;
 CvRouteInfo():rail(false),sea(false),movement(60),flat(60),hash(0){}
 bool isRailInfrastructure()const{return rail;}bool isSeaTunnel()const{return sea;}
 int getValue()const{return 1;}
 int getMovementCost()const{return movement;}int getFlatMovementCost()const{return flat;}
 unsigned getZobristValue()const{return hash;}
};
struct Team {int id;bool isFriendlyTerritory(int t)const{return t==id;}bool isOpenBorders(int)const{return false;}bool isAlive()const{return true;}int getRouteChange(int)const{return 0;}} teams[MAX_TEAMS];
struct CvPlotGroup {static int getRouteTransportTier(int r,int){return r<0?0:r;}void invalidateLocalTransportCache(int,int){}};
struct CvCity {int getTransportMapID()const{return 0;}CvPlotGroup* plotGroup(int)const{return 0;}int getID()const{return 0;}void refreshTradeResourceAccess(){}};
struct Player {bool isAlive()const{return true;}int getTeam()const{return 0;}CvCity* getCity(int){return 0;}void startDeferredPlotGroupBonusCalculation(){}void endDeferredPlotGroupBonusCalculation(){}} player;
#define GET_TEAM(x) teams[x]
#define GET_PLAYER(x) player
struct Game{bool isOption(int)const{return option;}bool isDebugMode()const{return false;}bool isFinalInitialized()const{return false;}void setSuperCottagesDirty(){}void requestTradeRouteAccessRefresh(){}};
struct MockMap{void invalidateSettlementTransit(int){}};
struct Globals {MockMap map;MockMap& getMap(){return map;}int getNumRouteInfos()const{return 8;}CvRouteInfo routes[8];Game game;const CvRouteInfo& getRouteInfo(int r)const{assert(r>=0&&r<8);return routes[r];}int getMOVE_DENOMINATOR()const{return 60;}Game& getGame(){return game;}} GC;
struct CvUnit{int team,moves,domain;bool enemyRoad;bool isEnemyRoute()const{return enemyRoad;}CvUnit(int t,int m=1):team(t),moves(m),domain(0),enemyRoad(false){}int getTeam()const{return team;}int baseMoves()const{return moves;}int getDomainType()const{return domain;}bool isCargo()const{return false;}bool canMoveAllTerrain()const{return false;}void kill(bool){assert(false);}};
struct CvEventReporter {int last,calls;CvEventReporter():last(-1),calls(0){}static CvEventReporter& getInstance(){static CvEventReporter r;return r;}void routeBuilt(int r,int,int){last=r;++calls;}};
class CvPlot {
public:
 short m_eRouteType,m_eUnderlyingRoadType;bool m_bRailRoadLayerSeparated;unsigned m_movementCharacteristicsHash;int team;
 CvPlot(int t=0):m_eRouteType(-1),m_eUnderlyingRoadType(-1),m_bRailRoadLayerSeparated(false),m_movementCharacteristicsHash(0),team(t){}
 bool isValidRoute(const CvUnit*)const;
 RouteTypes getRouteType()const;RouteTypes getRoadRouteType()const;RouteTypes getRailRouteType()const;RouteTypes getRouteTypeForBuild(RouteTypes)const;
 int getRailRoadMovementCost(const CvUnit*,const CvPlot*)const;
 void migrateRailRoadRevolution();void setRouteType(RouteTypes,bool=true);void setRouteLayers(RouteTypes,RouteTypes,bool=true);bool isRoute()const{return m_eRouteType>=0;}
 bool isOwned()const{return team>=0;}int getOwner()const{return team;}int getTeam()const{return team;}CvPlotGroup* getPlotGroup(int)const{return 0;}
 bool isWater()const{return false;}
 bool isSeaTunnel()const{return m_eRouteType>=0&&GC.routes[m_eRouteType].sea;}
 bool isVisible(int t,bool)const{return t==team;}void setRevealedRouteType(int,int){}
 void updatePlotGroupBonus(bool){}void updateYield(){}void updatePlotGroup(){}void updateRouteSymbol(bool,bool){}
 int getX()const{return 0;}int getY()const{return 0;}
};
'''
native += '\n'.join(function(plot, signature) for signature in signatures)
native += r'''
struct Grid {
 int w,h;std::vector<unsigned char> cells,ends,terms;
 Grid(int x,int y):w(x),h(y),cells(x*y,1),ends(x*y,0),terms(x*y,0){}
 int size()const{return w*h;}bool valid(int p)const{return cells[p]!=0;}
 bool endpoint(int p)const{return ends[p]!=0;}bool terminal(int p)const{return terms[p]!=0;}
 int neighbor(int p,int d)const{static const int dx[]={-1,0,1,-1,1,-1,0,1},dy[]={-1,-1,-1,0,0,1,1,1};int x=p%w+dx[d],y=p/w+dy[d];return x<0||x>=w||y<0||y>=h?-1:y*w+x;}
};
void validate(Grid& g) {
 RailNetworkPlan p,p2;p.build(g);p2.build(g);assert(p.useful==p2.useful);
 std::vector<int> comp(g.size(),-1);int id=0;
 for(int s=0;s<g.size();++s)if(g.valid(s)&&comp[s]<0){
  std::queue<int> q;q.push(s);comp[s]=id;std::vector<int> endpoints;bool terminal=false;
  while(!q.empty()){int u=q.front();q.pop();if(g.endpoint(u))endpoints.push_back(u);terminal|=g.terminal(u);
   for(int d=0;d<8;++d){int v=g.neighbor(u,d);if(v>=0&&g.valid(v)&&comp[v]<0){comp[v]=id;q.push(v);}}}
  if(terminal&&endpoints.size()>1){
   std::vector<char> seen(g.size(),0);q.push(endpoints[0]);seen[endpoints[0]]=1;
   while(!q.empty()){int u=q.front();q.pop();assert(p.useful[u]);for(int d=0;d<8;++d){int v=g.neighbor(u,d);if(v>=0&&p.useful[v]&&!seen[v]){seen[v]=1;q.push(v);}}}
   for(size_t n=0;n<endpoints.size();++n)assert(seen[endpoints[n]]);
  }else for(int n=0;n<g.size();++n)if(comp[n]==id)assert(!p.useful[n]);
  ++id;
 }
 for(int n=0;n<g.size();++n)if(p.useful[n])assert(g.valid(n));
}
int main(){
 for(int t=0;t<MAX_TEAMS;++t)teams[t].id=t;
 for(int i=0;i<8;++i){GC.routes[i].rail=i>=4;GC.routes[i].hash=0x8342ab91u*(i+1);GC.routes[i].movement=60/(i+1);GC.routes[i].flat=60/(i+1);}
 CvPlot a,b;
 a.setRouteLayers(2,4);assert(a.getRoadRouteType()==2&&a.getRailRouteType()==4);
 a.setRouteLayers(-1,5);a.migrateRailRoadRevolution();assert(a.getRoadRouteType()==-1&&a.getRailRouteType()==5);
 initialized=false;a.setRouteLayers(1,4);initialized=true;a.migrateRailRoadRevolution();assert(a.getRoadRouteType()==1&&a.getRailRouteType()==4);
 a.setRouteLayers(6,4);assert(a.getRoadRouteType()==1);a.setRouteLayers(-1,-1);
 a.setRouteType(1);a.setRouteType(4);assert(a.getRoadRouteType()==1&&a.getRailRouteType()==4);
 a.setRouteType(2);assert(a.getRoadRouteType()==2&&a.getRailRouteType()==4);
 assert(CvEventReporter::getInstance().last==2);
 a.setRouteType(5);assert(a.getRoadRouteType()==2&&a.getRailRouteType()==5);
 assert(a.getRouteTypeForBuild(1)==2&&a.getRouteTypeForBuild(4)==5);
 a.setRouteType(-1);assert(a.getRouteType()==2&&a.getRailRouteType()==-1);a.setRouteType(-1);assert(a.getRouteType()==-1&&a.m_movementCharacteristicsHash==0);
 a.setRouteType(4);a.migrateRailRoadRevolution();assert(a.getRoadRouteType()==-1);
 CvPlot legacy;legacy.m_eRouteType=4;legacy.m_movementCharacteristicsHash=GC.routes[4].hash;legacy.migrateRailRoadRevolution();assert(legacy.getRoadRouteType()==2);unsigned hash=legacy.m_movementCharacteristicsHash;legacy.migrateRailRoadRevolution();assert(hash==legacy.m_movementCharacteristicsHash);
 for(int n=0;n<100000;++n){int r=rand()%9-1;a.setRouteType(r);unsigned want=a.m_eRouteType<0?0:GC.routes[a.m_eRouteType].hash;if(a.m_eUnderlyingRoadType>=0)want^=RailRoadRules::roadHash(GC.routes[a.m_eUnderlyingRoadType].hash);assert(want==a.m_movementCharacteristicsHash);}
 a=CvPlot();b=CvPlot();a.setRouteType(1);b.setRouteType(1);a.setRouteType(4);b.setRouteType(4);
 CvUnit friendly(0),enemy(1),neutral(2),fast(0,8);
 assert(b.getRailRoadMovementCost(&friendly,&a)==12);assert(b.getRailRoadMovementCost(&enemy,&a)==-1);
 enemy.enemyRoad=true;assert(b.getRailRoadMovementCost(&enemy,&a)==30);enemy.enemyRoad=false;
 a.team=-1;b.team=-1;assert(b.getRailRoadMovementCost(&neutral,&a)==30);
 a.team=b.team=0;GC.routes[1].movement=1;assert(b.getRailRoadMovementCost(&fast,&a)==1);
 a.setRouteType(-1);assert(b.getRailRoadMovementCost(&friendly,&a)==1);a.setRouteType(-1);assert(b.getRailRoadMovementCost(&friendly,&a)==-1);
 option=false;a.setRouteType(4);a.setRouteType(2);assert(a.getRouteType()==2&&a.getRoadRouteType()==2&&a.getRailRouteType()==-1);option=true;
 for(int trial=0;trial<2000;++trial){Grid g(15,13);for(int n=0;n<g.size();++n){g.cells[n]=rand()%4!=0;g.ends[n]=g.cells[n]&&rand()%11==0;g.terms[n]=g.ends[n]&&rand()%3==0;}validate(g);}
 std::puts("PASS: actual layer setters/getters/migration/movement; 100000 hash mutations; 2000 randomized corridor connectivity/determinism cases");
}
'''
compile_and_run(native, 'RailRoadRevolutionRegression')

routes = xml_root('Assets/XML/Misc/CIV4RouteInfos.xml')
rail = [node.findtext('{*}Type') for node in routes.findall('.//{*}RouteInfo')
        if node.findtext('{*}bRailInfrastructure') == '1']
assert set(rail) == {'ROUTE_RAILROAD','ROUTE_ELECTRIC_RAILROAD','ROUTE_MAGLEV',
                     'ROUTE_VACTRAIN','ROUTE_GRAVITY_TRAIN','ROUTE_JUMPLANE'}, rail
for path in ['Assets/Config/RailRoadRevolution.xml','Assets/XML/GameText/RailRoadRevolution_CIV4GameText.xml',
             'Assets/XML/GameInfo/CIV4GameOptionInfos.xml','Assets/XML/Schema/C2C_CIV4MiscSchema.xml']:
    xml_root(path)
schema = xml_root('Assets/XML/Schema/C2C_CIV4MiscSchema.xml')
route_schema = next(node for node in schema if node.get('name') == 'RouteInfo')
order = [node.get('type') for node in route_schema if node.tag.endswith('element')]
for route in routes.findall('.//{*}RouteInfo'):
    positions = [order.index(node.tag.rsplit('}',1)[-1]) for node in route]
    assert positions == sorted(positions), route.findtext('{*}Type')
print('PASS: route classification, XML parse and native module metadata')
