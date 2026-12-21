"""Movement-only tech effects must not rebuild economic connectivity."""
from NativeRegression import ROOT, compile_and_run, function

team = (ROOT/'Sources/CvTeam.cpp').read_text(encoding='utf-8-sig')
predicate = function(team, 'bool techChangesTransport(')
change = function(team, 'void CvTeam::changeRouteChange(')

fixture = r'''
#include <cassert>
#include <cstdio>
#include <vector>
typedef int TechTypes; typedef int RouteTypes; typedef int BuildTypes;
const int NO_TECH=-1;
#define FASSERT_BOUNDS(a,b,c) assert((c)>=(a)&&(c)<(b))
int economicRefreshes=0, movementInvalidations=0;
namespace TradeNetworkViews {
 struct PolicyChange {
  bool enabled;
  PolicyChange(bool value=true):enabled(value){}
  ~PolicyChange(){if(enabled)++economicRefreshes;}
 };
}
namespace WorkerRoadHops {void invalidate(){++movementInvalidations;}}
struct CvTechInfo {
 bool river,bridge,terrain[2];
 bool isRiverTrade()const{return river;}
 bool isBridgeBuilding()const{return bridge;}
 bool isTerrainTrade(int i)const{return terrain[i];}
};
struct CvBuildInfo {int tech;int getTechPrereq()const{return tech;}};
struct CvRouteInfo {int speed;int getTechMovementChange(int)const{return speed;}};
struct Globals {
 CvTechInfo tech; CvBuildInfo builds[2]; CvRouteInfo routes[2];std::vector<int> buildTypes;
 Globals(){buildTypes.push_back(0);buildTypes.push_back(1);}
 int getNumRouteInfos()const{return 2;}int getNumTerrainInfos()const{return 2;}
 const CvTechInfo& getTechInfo(int)const{return tech;}
 const CvBuildInfo& getBuildInfo(int i)const{return builds[i];}
 const CvRouteInfo& getRouteInfo(int i)const{return routes[i];}
 const std::vector<int>& getRouteBuildTypes()const{return buildTypes;}
} GC;
struct CvTeam {int m_paiRouteChange[2];void changeRouteChange(RouteTypes,int);};
'''+predicate+'\n'+change+r'''
int main(){
 CvTeam team;team.m_paiRouteChange[0]=team.m_paiRouteChange[1]=0;
 team.changeRouteChange(0,-10);
 assert(team.m_paiRouteChange[0]==-10&&economicRefreshes==0&&movementInvalidations==1);
 team.changeRouteChange(1,5);
 assert(team.m_paiRouteChange[1]==5&&economicRefreshes==0&&movementInvalidations==2);
 team.changeRouteChange(0,0);
 assert(team.m_paiRouteChange[0]==-10&&economicRefreshes==0&&movementInvalidations==2);
 team.changeRouteChange(0,10);
 assert(team.m_paiRouteChange[0]==0&&economicRefreshes==0&&movementInvalidations==3);
 for(int mask=0;mask<64;++mask){
  GC.tech.river=(mask&1)!=0;GC.tech.bridge=(mask&2)!=0;
  GC.tech.terrain[0]=(mask&4)!=0;GC.tech.terrain[1]=(mask&8)!=0;
  GC.builds[0].tech=(mask&16)?7:NO_TECH;GC.builds[1].tech=6;
  GC.routes[0].speed=(mask&32)?-10:0;GC.routes[1].speed=0;
  const bool affectsTrade=(mask&31)!=0;
  assert(techChangesTransport(7)==affectsTrade);
 }
 printf("PASS native movement modifiers/cache invalidation; no economic refresh; 64 tech combinations preserve trade-affecting effects.\n");
}
'''

if __name__ == '__main__':
    compile_and_run(fixture, 'TradeMovementPolicyRegression')
