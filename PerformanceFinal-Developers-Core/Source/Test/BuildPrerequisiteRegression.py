"""Execute actual old/new CvPlayer::canBuild against identical deterministic inputs."""
from pathlib import Path
import os,subprocess
R=Path(__file__).resolve().parents[1]
def function(s,sig):
 a=s.index(sig);b=s.index('{',a)+1;d=1
 while d:d+=(s[b]=='{')-(s[b]=='}');b+=1
 return s[a:b]
sig='bool CvPlayer::canBuild(const CvPlot* pPlot, BuildTypes eBuild,'
old=function(subprocess.check_output(['git','show','6c631cac8:Sources/CvPlayer.cpp'],cwd=R).decode('latin1'),sig).replace('CvPlayer::canBuild(','CvPlayer::reference(',1)
new=function((R/'Sources/CvPlayer.cpp').read_text(encoding='latin1'),sig)
pre=r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <vector>
#include <boost155/foreach.hpp>
#define foreach_(d,r) BOOST_155_FOREACH(d,r)
#define PROFILE_FUNC()
typedef __int64 int64_t;
typedef int BuildTypes;typedef int TechTypes;typedef int FeatureTypes;typedef int TerrainTypes;typedef int ImprovementTypes;typedef int RouteTypes;
const int NO_TECH=-1,NO_ROUTE=-1,NO_FEATURE=-1,NO_IMPROVEMENT=-1,GAMEOPTION_ADVANCED_ROUTES=1;
struct TerrainStructs{int eTerrain,ePrereqTech;};
struct World{bool disabled,tech[8],routeOption,seaTunnel,water,hills,peak,national,global,plotOK,python;
 int obsolete,prereq,feature,terrain,featureTech,route,improvement,gold,cost,era,techEra,nationalCount,globalCount;
 std::vector<TerrainStructs> terrains; }w;
int plotCalls=0;
struct CvPlot{bool canBuild(int,int,bool,bool python)const{++plotCalls;return w.plotOK || python && w.python;}
 int getFeatureType()const{return w.feature;}int getTerrainType()const{return w.terrain;}
 bool isAsPeak()const{return w.peak;}bool isHills()const{return w.hills;}bool isWater()const{return w.water;}};
struct CvBuildInfo{bool isDisabled()const{return w.disabled;}int getObsoleteTech()const{return w.obsolete;}
 int getTechPrereq()const{return w.prereq;}int getRoute()const{return w.route;}int getFeatureTech(int)const{return w.featureTech;}
 const std::vector<TerrainStructs>& getTerrainStructs()const{return w.terrains;}int getImprovement()const{return w.improvement;}}build;
struct Team{bool isHasTech(int t)const{return t==NO_TECH || w.tech[t];}}team;
#define GET_TEAM(x) team
struct Info{bool isSeaTunnel()const{return w.seaTunnel;}int getEra()const{return w.techEra;}
 bool isNational()const{return w.national;}bool isGlobal()const{return w.global;}}info;
struct Game{bool isOption(int)const{return w.routeOption;}int getImprovementCount(int)const{return w.globalCount;}}game;
struct Globals{const CvBuildInfo& getBuildInfo(int)const{return build;}const Info& getRouteInfo(int)const{return info;}
 const Info& getImprovementInfo(int)const{return info;}const Info& getTechInfo(int)const{return info;}
 const Game& getGame()const{return game;}int getTERRAIN_PEAK()const{return 3;}int getTERRAIN_HILL()const{return 2;}}GC;
struct CvPlayer{int getID()const{return 0;}int getTeam()const{return 0;}int getCurrentEra()const{return w.era;}
 int64_t getGold()const{return w.gold;}int getBuildCost(const CvPlot*,int)const{return w.cost;}
 int getImprovementCount(int)const{return w.nationalCount;}
 bool canBuild(const CvPlot*,int,bool,bool)const;bool reference(const CvPlot*,int,bool,bool)const;};
unsigned int seed=1;
unsigned int rnd(){seed=1664525*seed+1013904223;return seed;}
int value(){return (rnd()>>16)&7;}
bool bit(){return (rnd()>>16)&1;}
'''
post=r'''
int main(){CvPlayer player;CvPlot plot;int avoided=0;
 for(int n=0;n<100000;++n){
  w.disabled=bit();for(int k=0;k<8;++k)w.tech[k]=bit();w.routeOption=bit();w.seaTunnel=bit();w.water=bit();w.hills=bit();w.peak=bit();w.national=bit();w.global=bit();w.plotOK=bit();w.python=bit();
  w.obsolete=value()-1;w.prereq=value()-1;w.feature=value()-1;w.terrain=value();w.featureTech=value()-1;w.route=value()-1;w.improvement=value()-1;w.gold=value()-2;w.cost=value();w.era=value();w.techEra=value();w.nationalCount=value();w.globalCount=value();
  w.terrains.clear();for(int k=0;k<4;++k){TerrainStructs t={value(),value()-1};w.terrains.push_back(t);}
  const CvPlot* p=bit()?&plot:0;bool visible=bit(),python=bit();plotCalls=0;
  const bool expected=player.reference(p,0,visible,python);int before=plotCalls;plotCalls=0;
  assert(expected==player.canBuild(p,0,visible,python));assert(plotCalls<=before);avoided+=before-plotCalls;
 }
 assert(avoided>10000);printf("PASS: 100000 actual old/new canBuild evaluations, %d unnecessary plot checks avoided; visible/Python/null plot/terrain/gold/unique requirements preserved\n",avoided);
}
'''
out=R/'Build/BuildPrerequisiteRegression';out.mkdir(parents=True,exist_ok=True);(out/'check.cpp').write_text(pre+'\n'+old+'\n'+new+'\n'+post,encoding='ascii')
sdk=R.parents[1]/'Build/deps/Microsoft Visual C++ Toolkit 2003';env=dict(os.environ);env['PATH']=str(sdk/'bin')+os.pathsep+env['PATH']
subprocess.run([str(sdk/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/I'+str(sdk/'include'),'/I'+str(R.parents[1]/'Build/deps/Boost-1.55.0/include'),'/Fecheck.exe','check.cpp','/link','/LIBPATH:'+str(sdk/'lib')],cwd=out,env=env,check=True)
subprocess.run([str(out/'check.exe')],cwd=out,env=env,check=True)
