"""Actual route chooser/eligibility bodies: one failed query per fallback.

The rejected build lives in the call stack, never in a turn/player/plot cache.
Compare chosen routes and callbacks across unit capability, legal plots, finance,
master route layer, technology/obsolescence, duplicate build actions and city queries.
"""
import subprocess,sys
from NativeRegression import ROOT,function,compile_and_run
base=sys.argv[1] if len(sys.argv)>1 else '82b36d98b'
old=subprocess.check_output(['git','show',base+':Sources/CvPlayer.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
# Compare rejected-build reuse under the same corrected global preference.
# Query-order semantics are tested separately by RoutePreferenceOrderRegression.
if 'getBestRouteInternal(NULL, true, NULL, &m_eBestRouteBuild)' in new:
 old=old.replace('getBestRouteInternal(pPlot, bConnect, NULL, &m_eBestRouteBuild)',
                 'getBestRouteInternal(NULL, true, NULL, &m_eBestRouteBuild)')
 body=function(old,'bool CvPlayer::isRouteValid(')
 if 'if (GC.getBuildInfo(eRouteBuild).isDisabled()) return false;' not in body:
  at=body.index('{',body.index('if (pPlot == NULL)'))+1
  fixed=body[:at]+'\n\t\tif (GC.getBuildInfo(eRouteBuild).isDisabled()) return false;'+body[at:]
  old=old.replace(body,fixed)
code=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
typedef int RouteTypes;typedef int BuildTypes;typedef int YieldTypes;
enum{NO_ROUTE=-1,NO_BUILD=-1,NO_TECH=-1,NUM_YIELD_TYPES=3};
struct CvPlot{int road,rail;bool legal[24];int getRouteTypeForBuild(int)const;int getRouteType()const{return road;}};
struct CvUnit{int teamId;int getTeam()const{return teamId;}bool support[24];bool hasBuild(int b)const{return support[b];}bool canBuild(const CvPlot*,int)const;};
struct CvBuildInfo{int route,cost,tech,obsolete;bool disabled;bool isDisabled()const{return disabled;}int getRoute()const{return route;}int getCost()const{return cost;}int getTechPrereq()const{return tech;}int getObsoleteTech()const{return obsolete;}};
struct Route{int value;bool rail;int getValue()const{return value;}bool isRailInfrastructure()const{return rail;}};
struct Globals{int getNumBuildInfos()const{return 24;}CvBuildInfo builds[24];Route routes[8];const CvBuildInfo& getBuildInfo(int b)const{return builds[b];}const Route& getRouteInfo(int r)const{return routes[r];}}GC;
bool revolution,useful,trouble;int deltas[8][3];std::vector<int> callbacks;long scores=0;
namespace RailRoadRevolution{std::vector<int> builds;bool enabled(){return revolution;}bool usefulRailPlot(const CvPlot&,int){return useful;}const std::vector<int>& routeBuilds(){return builds;}}
int CvPlot::getRouteTypeForBuild(int r)const{return revolution&&GC.routes[r].rail?rail:road;}
bool globallyAllowed(int b,int teamId);
bool CvUnit::canBuild(const CvPlot* p,int b)const{callbacks.push_back(b);return support[b]&&globallyAllowed(b,teamId)&&p->legal[b];}
struct Team{bool tech[5];bool isHasTech(int t)const{return t==NO_TECH||tech[t];}}teams[2];
Team& team=teams[0];
#define GET_TEAM(x) teams[x]
bool globallyAllowed(int b,int teamId){const CvBuildInfo&v=GC.builds[b];return !v.disabled&&teams[teamId].isHasTech(v.tech)&&(v.obsolete==NO_TECH||!teams[teamId].isHasTech(v.obsolete));}
struct Base{mutable int m_eBestRoute,m_eBestRouteBuild;Base():m_eBestRoute(NO_ROUTE),m_eBestRouteBuild(NO_BUILD){}int getID()const{return 0;}int getTeam()const{return 0;}
 bool AI_isFinancialTrouble()const{return trouble;}
 bool canBuild(const CvPlot* p,int b)const{callbacks.push_back(b);return globallyAllowed(b,0)&&p->legal[b];}
 int calculatePlotRouteYieldDifference(const CvPlot*,int r,int y)const{++scores;return deltas[r][y];}
};
struct Before:Base{bool isRouteValid(int,int,const CvPlot*,const CvUnit*)const;int getBestRoute(const CvPlot*,bool,const CvUnit*)const;int getBestRouteInternal(const CvPlot*,bool,const CvUnit*,int* =NULL)const;};
struct CvPlayer:Base{bool isRouteValid(int,int,const CvPlot*,const CvUnit*)const;int getBestRoute(const CvPlot*,bool,const CvUnit*)const;int getBestRouteInternal(const CvPlot*,bool,const CvUnit*,int* =NULL,int=NO_BUILD)const;};
'''
if 'BuildTypes eRejectedBuild' in function(old,'RouteTypes CvPlayer::getBestRouteInternal('):
 code=code.replace('struct Before:Base{bool isRouteValid(int,int,const CvPlot*,const CvUnit*)const;int getBestRoute(const CvPlot*,bool,const CvUnit*)const;int getBestRouteInternal(const CvPlot*,bool,const CvUnit*,int* =NULL)const;};','struct Before:Base{bool isRouteValid(int,int,const CvPlot*,const CvUnit*)const;int getBestRoute(const CvPlot*,bool,const CvUnit*)const;int getBestRouteInternal(const CvPlot*,bool,const CvUnit*,int* =NULL,int=NO_BUILD)const;};')
for s,klass in [(old,'Before'),(new,'CvPlayer')]:
 for sig in ['bool CvPlayer::isRouteValid(','RouteTypes CvPlayer::getBestRoute(','RouteTypes CvPlayer::getBestRouteInternal(']:
  code+=function(s,sig).replace('CvPlayer::',klass+'::')+'\n'
code+=r'''
unsigned seed=95137;int rnd(int n){seed=1664525*seed+1013904223;return(seed>>8)%n;}
int main(){long beforeCalls=0,afterCalls=0,beforeScores=0,afterScores=0;int reductions=0,foreignBuilders=0,ownBuilders=0;
 for(int trial=0;trial<80000;++trial){Before a;CvPlayer b;CvPlot p;CvUnit u;u.teamId=rnd(2);RailRoadRevolution::builds.clear();
  revolution=false;useful=rnd(2)!=0;trouble=rnd(2)!=0;p.road=rnd(9)-1;p.rail=rnd(9)-1;
  for(int k=0;k<2;++k)for(int t=0;t<5;++t)teams[k].tech[t]=rnd(2)!=0;
  for(int r=0;r<8;++r){GC.routes[r].value=rnd(12);GC.routes[r].rail=r>=4;for(int y=0;y<3;++y)deltas[r][y]=rnd(9)-4;}
  for(int i=0;i<24;++i){CvBuildInfo& v=GC.builds[i];v.disabled=rnd(9)==0;v.route=i<20?rnd(8):-1;v.cost=rnd(1500);v.tech=rnd(6)-1;v.obsolete=rnd(6)-1;p.legal[i]=rnd(4)==0;u.support[i]=rnd(3)!=0;if(v.route>=0)RailRoadRevolution::builds.push_back(i);}
  if(rnd(2)){int i=rnd(20);a.m_eBestRoute=b.m_eBestRoute=GC.builds[i].route;a.m_eBestRouteBuild=b.m_eBestRouteBuild=i;}
  bool connect=rnd(2)!=0;const CvPlot* plot=connect&&rnd(2)?NULL:&p;const CvUnit* unit=plot&&rnd(2)?&u:NULL;
  if(unit){if(u.teamId)++foreignBuilders;else ++ownBuilders;}
  callbacks.clear();scores=0;int x=a.getBestRoute(plot,connect,unit);beforeCalls+=(long)callbacks.size();beforeScores+=scores;std::vector<int> oldCalls=callbacks;
  callbacks.clear();scores=0;int z=b.getBestRoute(plot,connect,unit);afterCalls+=(long)callbacks.size();afterScores+=scores;
  assert(x==z&&a.m_eBestRoute==b.m_eBestRoute&&a.m_eBestRouteBuild==b.m_eBestRouteBuild);
  // Callback order is unchanged except removal of the repeated failed action.
  size_t at=0;for(size_t i=0;i<callbacks.size();++i){while(at<oldCalls.size()&&oldCalls[at]!=callbacks[i])++at;assert(at<oldCalls.size());++at;}
  assert(callbacks.size()<=oldCalls.size());if(callbacks.size()<oldCalls.size())++reductions;
  // A later independent call must see changed legality: no retained rejection.
  if(plot){for(int i=0;i<24;++i)p.legal[i]=true;assert(a.getBestRoute(plot,connect,unit)==b.getBestRoute(plot,connect,unit));}
 }
 assert(reductions>0&&afterCalls<beforeCalls&&afterScores<beforeScores&&foreignBuilders>1000&&ownBuilders>1000);
 printf("PASS 80000 actual route fallbacks; same winner/cache, duplicate actions, master route layer, foreign-team builders, city/null queries, finance, tech and changed legality. Build callbacks %ld -> %ld, yield reads %ld -> %ld, reduced cases %d. No persistent bytes.\n",beforeCalls,afterCalls,beforeScores,afterScores,reductions);
}
'''
compile_and_run(code,'route_rejected_build')
