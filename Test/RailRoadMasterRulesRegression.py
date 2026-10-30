"""Compare production road permissions and route yields with local master."""
import re
import subprocess
import xml.etree.ElementTree as ET
from NativeRegression import ROOT, function, compile_and_run


def master(path):
    return subprocess.check_output(['git', 'show', 'master:' + path], cwd=ROOT).decode('latin1')


plot = (ROOT / 'Sources/CvPlot.cpp').read_text(encoding='latin1')
player = (ROOT / 'Sources/CvPlayer.cpp').read_text(encoding='latin1')
infos = (ROOT / 'Sources/CvInfos.cpp').read_text(encoding='latin1')
improvements = (ROOT / 'Sources/CvImprovementInfo.cpp').read_text(encoding='latin1')
master_plot = master('Sources/CvPlot.cpp')
master_player = master('Sources/CvPlayer.cpp')

# The scalar and array APIs must expose the authored values exactly as master.
getters = []
for path, text, signatures in [
    ('Sources/CvInfos.cpp', infos, ['int CvRouteInfo::getYieldChange(', 'int* CvRouteInfo::getYieldChangeArray(']),
    ('Sources/CvImprovementInfo.cpp', improvements,
     ['int CvImprovementInfo::getRouteYieldChanges(', 'int* CvImprovementInfo::getRouteYieldChangesArray(']),
]:
    original = master(path)
    for sig in signatures:
        body = function(text, sig)
        assert re.sub(r'\s+', '', body) == re.sub(r'\s+', '', function(original, sig)), sig
        getters.append(body)

# Actual and displayed yields select the same route as master, including fog memory.
for sig in ['int CvPlot::calculateImprovementYieldChange(', 'int CvPlot::calculateYield(']:
    body = function(plot, sig)
    assert 'getRoadRouteType' not in body and 'getRevealedRoadRouteType' not in body
    assert 'RailRoadRevolution' not in body

# All XML route bonuses and improvement/route combinations remain authored as master.
for path, tag in [('Assets/XML/Misc/CIV4RouteInfos.xml', 'Yields'),
                  ('Assets/XML/Terrain/CIV4ImprovementInfos.xml', 'RouteYieldChanges')]:
    def census(data):
        root = ET.fromstring(data)
        for node in root.iter():
            node.tag = node.tag.rsplit('}', 1)[-1]
        return [(info.findtext('Type'), ET.tostring(n)) for info in root.iter()
                for n in info.findall(tag)]
    assert census((ROOT / path).read_bytes()) == census(master(path).encode('latin1')), path

code = r'''
#include <cassert>
#include <cstdio>
#include "RailRoadRules.h"
typedef int RouteTypes;typedef int TeamTypes;typedef int YieldTypes;typedef int BuildTypes;typedef int ImprovementTypes;
enum {NO_ROUTE=-1,NO_TEAM=-1,NO_IMPROVEMENT=-1,DOMAIN_LAND=0,DOMAIN_SEA=1,NUM_YIELD_TYPES=3};
#define FASSERT_BOUNDS(a,b,c) assert((c)>=(a)&&(c)<(b))
bool option=true;
namespace RailRoadRevolution {bool enabled(){return option;}}
struct CvRouteInfo {
 bool rail,tunnel;int movement,flat;int* m_piYieldChange;
 bool isRailInfrastructure()const{return rail;}bool isSeaTunnel()const{return tunnel;}
 int getMovementCost()const{return movement;}int getFlatMovementCost()const{return flat;}
 int getYieldChange(int)const;int* getYieldChangeArray()const;
};
struct CvImprovementInfo {int** m_ppiRouteYieldChanges;int getRouteYieldChanges(int,int)const;int* getRouteYieldChangesArray(int)const;};
struct Build {int route;int getRoute()const{return route;}};
struct Globals {
 CvRouteInfo routes[5];CvImprovementInfo improvement;Build builds[5];
 const CvRouteInfo& getRouteInfo(int r)const{assert(r>=0&&r<5);return routes[r];}
 const CvImprovementInfo& getImprovementInfo(int i)const{assert(i==0);return improvement;}
 const Build& getBuildInfo(int i)const{return builds[i];}
 int getNumRouteInfos()const{return 5;}int getMOVE_DENOMINATOR()const{return 60;}
}GC;
struct Team {bool friendly[3],open[3];bool isFriendlyTerritory(int t)const{return friendly[t];}bool isOpenBorders(int t)const{return open[t];}int getRouteChange(int)const{return 0;}}teams[3];
#define GET_TEAM(t) teams[t]
struct CvUnit {int team,domain;bool enemy;int getTeam()const{return team;}int getDomainType()const{return domain;}bool isEnemyRoute()const{return enemy;}int baseMoves()const{return 2;}};
struct CvPlot {
 short m_eRouteType,m_eUnderlyingRoadType;int team,improvement;
 int getTeam()const{return team;}int getRouteType()const{return m_eRouteType;}
 int getRoadRouteType()const;int getRailRouteType()const;
 bool isRoute()const{return m_eRouteType>=0;}
 bool isSeaTunnel()const{return isRoute()&&GC.routes[m_eRouteType].tunnel;}
 int getImprovementType()const{return improvement;}
 bool isValidRoute(const CvUnit*)const;bool masterValidRoute(const CvUnit*)const;
 int getRailRoadMovementCost(const CvUnit*,const CvPlot*)const;
 int forecast(BuildTypes eBuild,YieldTypes eYield)const;
};
struct CvPlayer {int calculatePlotRouteYieldDifference(const CvPlot*,int,int)const;int masterRouteDifference(const CvPlot*,int,int)const;};
'''
code += '\n'.join(getters)
for sig in ['RouteTypes CvPlot::getRoadRouteType() const', 'RouteTypes CvPlot::getRailRouteType() const',
            'bool CvPlot::isValidRoute(', 'int CvPlot::getRailRoadMovementCost(']:
    code += '\n' + function(plot, sig)
code += '\n' + function(master_plot, 'bool CvPlot::isValidRoute(').replace('::isValidRoute', '::masterValidRoute')
code += '\n' + function(player, 'int CvPlayer::calculatePlotRouteYieldDifference(')
code += '\n' + function(master_player, 'int CvPlayer::calculatePlotRouteYieldDifference(').replace('::calculatePlotRouteYieldDifference', '::masterRouteDifference')
forecast = function(plot, 'int CvPlot::getYieldWithBuild(')
forecast = forecast[forecast.index('\tRouteTypes eRoute = (RouteTypes)GC.getBuildInfo(eBuild).getRoute();'):]
code += '\nint CvPlot::forecast(BuildTypes eBuild,YieldTypes eYield)const { int iYield=0;ImprovementTypes eImprovement;\n' + forecast
code += r'''
int main(){
 int routeYields[5][3],improvementYields[5][3];int* rows[5];
 for(int r=0;r<5;++r){
  GC.routes[r].rail=r>=3;GC.routes[r].tunnel=r==2;GC.routes[r].movement=40-r*6;GC.routes[r].flat=20-r*3;
  GC.routes[r].m_piYieldChange=routeYields[r];rows[r]=improvementYields[r];GC.builds[r].route=r;
  for(int y=0;y<3;++y){routeYields[r][y]=r+y;improvementYields[r][y]=2*r-y;}
 }
 GC.improvement.m_ppiRouteYieldChanges=rows;
 for(int t=0;t<3;++t)for(int u=0;u<3;++u){teams[t].friendly[u]=u==t;teams[t].open[u]=false;}
 CvPlayer player;unsigned checks=0;
 for(int enabled=0;enabled<2;++enabled){option=enabled!=0;
  for(int r=0;r<5;++r)for(int y=0;y<3;++y){
   assert(GC.routes[r].getYieldChange(y)==routeYields[r][y]);
   assert(GC.routes[r].getYieldChangeArray()==routeYields[r]);
   assert(GC.improvement.getRouteYieldChanges(r,y)==improvementYields[r][y]);
   assert(GC.improvement.getRouteYieldChangesArray(r)==rows[r]);
  }
  for(int old=-1;old<5;++old)for(int imp=-1;imp<1;++imp)for(int r=0;r<5;++r)for(int y=0;y<3;++y){
   CvPlot p={(short)old,0,0,imp};
   bool underRail=option&&old>=3&&r<3;
   int expected=underRail?0:player.masterRouteDifference(&p,r,y);
   assert(player.calculatePlotRouteYieldDifference(&p,r,y)==expected);
   int buildDelta=imp<0?0:improvementYields[r][y]-(old<0?0:improvementYields[old][y]);
   assert(p.forecast(r,y)==(underRail?0:buildDelta));++checks;
  }
 }
 option=true;
 for(int relation=0;relation<3;++relation){
  teams[0].friendly[1]=relation==1;teams[0].open[1]=relation==2;
  for(int a=-1;a<5;++a)for(int b=-1;b<5;++b)
  for(int at=-1;at<3;++at)for(int bt=-1;bt<3;++bt)
  for(int enemy=0;enemy<2;++enemy)for(int domain=0;domain<2;++domain){
   CvUnit u={0,domain,enemy!=0};CvPlot from={(short)a,0,at,0},to={(short)b,1,bt,0};
   if(a<3)assert(from.isValidRoute(&u)==from.masterValidRoute(&u));
   CvPlot roadFrom=from,roadTo=to;
   roadFrom.m_eRouteType=(short)from.getRoadRouteType();roadTo.m_eRouteType=(short)to.getRoadRouteType();
   int expected=-1;
   if(roadFrom.masterValidRoute(&u)&&roadTo.masterValidRoute(&u)){
    const CvRouteInfo& x=GC.routes[roadFrom.m_eRouteType];const CvRouteInfo& y=GC.routes[roadTo.m_eRouteType];
    expected=RailRoadRules::edgeCost(x.movement,x.flat,y.movement,y.flat,2,60);
   }
   if(a>=3&&b>=3&&at==0&&bt==0){
    const CvRouteInfo& x=GC.routes[a];const CvRouteInfo& y=GC.routes[b];
    int rail=RailRoadRules::edgeCost(x.movement,x.flat,y.movement,y.flat,2,60);
    expected=expected<0?rail:std::min(expected,rail);
   }
   assert(to.getRailRoadMovementCost(&u,&from)==expected);++checks;
  }
 }
 puts("PASS: authored scalar/array route yields, rail build forecasts, master road permissions at both endpoints, treaties, Commando, tunnels and team-only rail");
 printf("PASS: %u differential cases\n",checks);
}
'''
compile_and_run(code, 'RailRoadMasterRulesRegression')

assert 'PROMOTION_COMMANDO' not in function((ROOT / 'Sources/CvUnit.cpp').read_text(encoding='latin1'),
                                          'bool CvUnit::canAcquirePromotion(')
for file in ['Sources/CvPlayerAI.cpp', 'Sources/CvGameTextMgr.cpp']:
    text = (ROOT / file).read_text(encoding='latin1')
    assert not re.search(r'isEnemyRoute\(\)\s*&&\s*!RailRoadRevolution::enabled', text)
print('PASS: master route XML bonuses, actual/display yield selection, Commando availability, AI value and help')
