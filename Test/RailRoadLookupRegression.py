"""Actual best-road lookup: all team tech combinations, invalidation and hot-loop cost."""
from NativeRegression import ROOT, function, compile_and_run

text = (ROOT/'Sources/RailRoadRevolution.cpp').read_text()
lookup = function(text, 'RouteTypes RailRoadRevolution::bestRoad(')
source = r'''
#include <algorithm>
#include <vector>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <ctime>
typedef int RouteTypes;typedef int TeamTypes;typedef int BuildTypes;
enum{NO_ROUTE=-1,NO_TEAM=-1,NO_TECH=-1,MAX_TEAMS=4};
struct CvBuildInfo{int r,tech;int getRoute()const{return r;}int getTechPrereq()const{return tech;}};
struct CvRouteInfo{bool rail;int value;const char* name;bool isRailInfrastructure()const{return rail;}bool isSeaTunnel()const{return false;}int getValue()const{return value;}const char* getType()const{return name;}};
struct Team{unsigned known;bool isHasTech(int tech)const{return (known&(1<<tech))!=0;}}teams[4];
#define GET_TEAM(t) teams[t]
struct Globals{CvRouteInfo routes[7];CvBuildInfo builds[7];const CvRouteInfo& getRouteInfo(int r)const{return routes[r];}const CvBuildInfo& getBuildInfo(int b)const{return builds[b];}}GC;
std::vector<RouteTypes> roadByTeam;unsigned long roadQueries=0,roadHits=0;
namespace RailRoadRevolution {RouteTypes bestRoad(TeamTypes);const std::vector<BuildTypes>& routeBuilds(){static std::vector<BuildTypes> v;if(v.empty())for(int i=0;i<7;++i)v.push_back(i);return v;}}
'''+lookup+r'''
int fresh(int team){int best=-1,value=-1;for(int i=0;i<7;++i){if(GC.routes[i].rail||GC.routes[i].value<=value)continue;if(team<0){if(strcmp(GC.routes[i].name,"ROUTE_PAVED_ROAD"))continue;}else if(GC.builds[i].tech>=0&&!teams[team].isHasTech(GC.builds[i].tech))continue;best=i;value=GC.routes[i].value;}return best;}
int main(){
 for(int i=0;i<7;++i){GC.routes[i].rail=i>=5;GC.routes[i].value=i+1;GC.routes[i].name=i==3?"ROUTE_PAVED_ROAD":"OTHER";GC.builds[i].r=i;GC.builds[i].tech=i;}
 for(unsigned mask=0;mask<128;++mask){roadByTeam.clear();for(int team=0;team<4;++team)teams[team].known=(mask+team)&127;for(int repeat=0;repeat<4;++repeat)for(int team=-1;team<4;++team)assert(RailRoadRevolution::bestRoad(team)==fresh(team));}
 for(int team=0;team<4;++team)teams[team].known=127;roadByTeam.clear();
 volatile int sum=0;const int rounds=5000000;clock_t begin=clock();for(int n=0;n<rounds;++n)sum+=fresh(n%4);double oldSeconds=double(clock()-begin)/CLOCKS_PER_SEC;
 begin=clock();for(int n=0;n<rounds;++n)sum+=RailRoadRevolution::bestRoad(n%4);double newSeconds=double(clock()-begin)/CLOCKS_PER_SEC;
 assert(sum==rounds*8);std::printf("PASS: 128 technology masks, four teams, no-team migration, repeated hits and invalidation; 5M lookups fresh=%.6fs cached=%.6fs; retained=%lu bytes\n",oldSeconds,newSeconds,(unsigned long)(roadByTeam.capacity()*sizeof(RouteTypes)));
}
'''
compile_and_run(source, 'RailRoadLookupRegression')
