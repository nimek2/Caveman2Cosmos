from NativeRegression import ROOT,function,compile_and_run
import subprocess
import re
new=(ROOT/'Sources/CvCityAI.cpp').read_text(encoding='latin1');old=subprocess.check_output(['git','show','6f85f2c6b:Sources/CvCityAI.cpp'],cwd=ROOT).decode('latin1')
def loop(s,start):
 a=s.index(start);b=s.index('{',a);n=1;e=b+1
 while n:n+=(s[e]=='{')-(s[e]=='}');e+=1
 return s[a:e]
# Select the enablement loop in the scorer, not earlier unrelated scans.
f=function(old,'bool CvCityAI::AI_scoreBuildingsFromListThreshold(');legacy=loop(f,'for (int iI = 0; iI < GC.getNumBuildingInfos(); iI++)')
f=function(new,'bool CvCityAI::AI_scoreBuildingsFromListThreshold(');a=f.index('const std::vector<BuildingTypes> enabled=')
body=loop(f,'for(size_t index=0;index<enabled.size();++index)')
optimized=f[a:f.index('for(size_t index=',a)]+body
metadata=function((ROOT/'Sources/CvGlobals.cpp').read_text(encoding='latin1'),'void cvInternalGlobals::cacheAIConstructionBuildings(')
source=r'''
#include <vector>
#include <map>
#include <cassert>
#include <cstdio>
#include <algorithm>
#include "BuildingEnablementCandidates.h"
#define PROFILE(x)
#define AI_PERF_COUNT(x,y)
#define LOG_EVALAI_CITY(x,y)
typedef int BuildingTypes;typedef int PropertyTypes;
enum{NO_BUILDING=-1,PROPERTYSOURCE_CONSTANT=1,BOOLEXPR_CHANGE_BECOMES_TRUE=1};
struct CvGameObjectCity{};struct GOMOverride{int id;};
unsigned rngState,expressions,constructCalls,valueCalls;
unsigned next(){rngState=1664525*rngState+1013904223;return rngState>>8;}
struct BoolExpr{bool result;int evaluateChange(const CvGameObjectCity*,const std::vector<GOMOverride>&)const{++expressions;next();return result?1:0;}};
struct CvPropertySource{int getProperty()const{return 0;}int getType()const{return 1;}};
struct Manipulators{std::vector<CvPropertySource*>sources;const std::vector<CvPropertySource*>&getSources()const{return sources;}};
struct CvBuildingInfo{
 int cost,parent,orParent,value;bool hasCondition,free,capital,construct,owned;BoolExpr condition;std::vector<int>enabled;Manipulators props;
 int getProductionCost()const{return cost;}const BoolExpr*getConstructCondition()const{return hasCondition?&condition:0;}
 bool isPrereqInCityBuilding(int b)const{return parent==b;}bool isPrereqOrBuilding(int b)const{return orParent==b;}
 const std::vector<int>&getEnabledBuildingsList()const{return enabled;}bool EnablesOtherBuildings()const{return !enabled.empty();}
 int getFreeBuilding()const{return free?0:-1;}int getFreeAreaBuilding()const{return -1;}bool isCapital()const{return capital;}
 const Manipulators*getPropertyManipulators()const{return &props;}
};
struct cvInternalGlobals{
 std::vector<CvBuildingInfo>infos;std::vector<int>m_aiConstructionBuildings,m_aiIndirectBuildings,m_aiCapitalBuildings,m_aiConditionalBuildings;std::vector<std::vector<int> >m_aiPropertyBuildings;
 int getNumBuildingInfos()const{return infos.size();}int getNumPropertyInfos()const{return 2;}const CvBuildingInfo&getBuildingInfo(int b)const{return infos[b];}
 const std::vector<int>&getAIConditionalBuildings()const{return m_aiConditionalBuildings;}void cacheAIConstructionBuildings();
}GC;
struct CvCityAI{
 bool hasBuilding(int b)const{return GC.infos[b].owned;}
 bool canConstructInternal(int b,bool,bool,bool,bool,int){++constructCalls;return GC.infos[b].construct;}
 int AI_buildingValueThreshold(int b,int,int,bool,bool){++valueCalls;next();return GC.infos[b].value;}
 long legacy(int eBuilding){const CvBuildingInfo&buildingInfo=GC.getBuildingInfo(eBuilding);int iFocusFlags=17;long iValue=0;CvGameObjectCity obj;const CvGameObjectCity*pObject=&obj;std::vector<GOMOverride>queries;
 LEGACY
 return iValue;}
 long optimized(int eBuilding){const CvBuildingInfo&buildingInfo=GC.getBuildingInfo(eBuilding);int iFocusFlags=17;long iValue=0;CvGameObjectCity obj;const CvGameObjectCity*pObject=&obj;std::vector<GOMOverride>queries;
 OPTIMIZED
 return iValue;}
};
'''.replace('LEGACY',legacy).replace('OPTIMIZED',optimized)+metadata+r'''
unsigned seed=81293;unsigned rnd(unsigned n){seed=1664525*seed+1013904223;return(seed>>8)%n;}
int main(){CvCityAI city;unsigned long oldVisits=0,newVisits=0;int cases=0;
 for(int world=0;world<400;++world){int n=10+rnd(120);GC.infos.assign(n,CvBuildingInfo());
  for(int b=0;b<n;++b){CvBuildingInfo&i=GC.infos[b];i.cost=rnd(7)?100:-1;i.parent=rnd(n);i.orParent=rnd(n);i.value=(int)rnd(1000)-500;i.hasCondition=rnd(9)==0;i.condition.result=rnd(2)!=0;i.free=rnd(5)==0;i.capital=rnd(11)==0;i.owned=rnd(3)==0;i.construct=rnd(3)!=0;}
  for(int b=0;b<n;++b)for(int x=0;x<n;++x)if(GC.infos[x].parent==b||GC.infos[x].orParent==b||rnd(29)==0)GC.infos[b].enabled.push_back(x);
  GC.cacheAIConstructionBuildings();for(int x=0;x<n;++x)assert((std::find(GC.m_aiConditionalBuildings.begin(),GC.m_aiConditionalBuildings.end(),x)!=GC.m_aiConditionalBuildings.end())==GC.infos[x].hasCondition);
  for(int b=0;b<n;++b){unsigned init=1+rnd(999999);rngState=init;expressions=constructCalls=valueCalls=0;long a=city.legacy(b);unsigned ra=rngState,ea=expressions,ca=constructCalls,va=valueCalls;
   rngState=init;expressions=constructCalls=valueCalls=0;long z=city.optimized(b);assert(a==z&&rngState==ra&&expressions==ea&&constructCalls==ca&&valueCalls==va);++cases;
   oldVisits+=n;newVisits+=buildingEnablementCandidates(GC.infos[b].enabled,GC.getAIConditionalBuildings()).size();
  }
  // Same-count XML refresh must replace, not append, the condition list.
  for(int x=0;x<n;++x)GC.infos[x].hasCondition=false;GC.cacheAIConstructionBuildings();assert(GC.m_aiConditionalBuildings.empty());
 }
 assert(newVisits<oldVisits);printf("PASS%d actual enablement loop comparisons: scores, expression/RNG order, construct/value calls, auto definitions and XML refresh; visits%lu->%lu.\n",cases,oldVisits,newVisits);
}
'''
serial=[0]
def foreach(m):
 serial[0]+=1;t,n,r=m.groups();i='fi%d'%serial[0]
 return 'for(size_t %s=0;%s<(%s).size();++%s){%s %s=(%s)[%s];'%(i,i,r,i,t,n,r,i)
source=re.sub(r'foreach_\((.+?)\s+(\w+), (.+?)\)\s*\{',foreach,source)
assert 'foreach_('not in source
compile_and_run(source,'hotspot_building_enablement')
