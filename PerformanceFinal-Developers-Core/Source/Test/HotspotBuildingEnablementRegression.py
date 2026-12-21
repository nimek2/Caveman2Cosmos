from pathlib import Path
from NativeRegression import ROOT,function,compile_and_run
SOURCE = Path(__file__).resolve().parents[1] / "Sources"
import subprocess
import re
new=(SOURCE/'CvCityAI.cpp').read_text(encoding='latin1');old=subprocess.check_output(['git','show','6f85f2c6b:Sources/CvCityAI.cpp'],cwd=ROOT).decode('latin1')
def loop(s,start):
 a=s.index(start);b=s.index('{',a);n=1;e=b+1
 while n:n+=(s[e]=='{')-(s[e]=='}');e+=1
 return s[a:e]
# Select the enablement loop in the scorer, not earlier unrelated scans.
f=function(old,'bool CvCityAI::AI_scoreBuildingsFromListThreshold(');legacy=loop(f,'for (int iI = 0; iI < GC.getNumBuildingInfos(); iI++)')
before=subprocess.check_output(['git','show','fc7faf157:Sources/CvCityAI.cpp'],cwd=ROOT).decode('latin1')
f=function(before,'bool CvCityAI::AI_scoreBuildingsFromListThreshold(');a=f.index('const std::vector<BuildingTypes> enabled=')
materialized=f[a:f.index('for(size_t index=',a)]+loop(f,'for(size_t index=0;index<enabled.size();++index)')
f=function(new,'bool CvCityAI::AI_scoreBuildingsFromListThreshold(');a=f.index('BuildingEnablementCandidates<BuildingTypes> enabled(')
optimized=f[a:f.index('while (enabled.next(iI))',a)]+loop(f,'while (enabled.next(iI))')
metadata=function((SOURCE/'CvGlobals.cpp').read_text(encoding='latin1'),'void cvInternalGlobals::cacheAIConstructionBuildings(')
source=r'''
#include <vector>
#include <map>
#include <cassert>
#include <cstdio>
#include <algorithm>
#include <iterator>
INDEX_HELPER
template<class Building> std::vector<Building> buildingEnablementCandidates(
    const std::vector<Building>& enabled,const std::vector<Building>& conditional){
    std::vector<Building> result;result.reserve(enabled.size()+conditional.size());
    std::set_union(enabled.begin(),enabled.end(),conditional.begin(),conditional.end(),std::back_inserter(result));
    return result;
}
#define PROFILE(x)
#define AI_PERF_COUNT(x,y)
#define LOG_EVALAI_CITY(x,y)
typedef int BuildingTypes;typedef int PropertyTypes;
enum{NO_BUILDING=-1,PROPERTYSOURCE_CONSTANT=1,BOOLEXPR_CHANGE_BECOMES_TRUE=1};
struct CvGameObjectCity{};struct GOMOverride{int id;};
unsigned rngState,expressions,constructCalls,valueCalls;
unsigned next(){rngState=1664525*rngState+1013904223;return rngState>>8;}
struct BoolExpr{
 bool result,indexed,legacyIndexed;int dependency;
 bool canUseBuildingEnablementIndex(bool legacyOnly) const { return legacyOnly?legacyIndexed:indexed; }
 int evaluateChange(const CvGameObjectCity*,const std::vector<GOMOverride>& queries)const{
  ++expressions;
  if(indexed)return result&&dependency==queries[0].id;
  next();return result?1:0;
 }
};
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
 struct Replacements {bool active;bool hasActiveReplacements()const{return active;}} m_BuildingInfoReplacements;
 int getNumBuildingInfos()const{return infos.size();}int getNumPropertyInfos()const{return 2;}const CvBuildingInfo&getBuildingInfo(int b)const{return infos[b];}
 const std::vector<int>&getAIConditionalBuildings()const{return m_aiConditionalBuildings;}void cacheAIConstructionBuildings();
}GC;
struct CvCityAI{
 bool hasBuilding(int b)const{return GC.infos[b].owned;}
 bool canConstructInternal(int b,bool,bool,bool,bool,int){++constructCalls;return GC.infos[b].construct;}
 int AI_buildingValueThreshold(int b,int,int,bool,bool){++valueCalls;next();return GC.infos[b].value;}
 long legacy(int eBuilding){const CvBuildingInfo&buildingInfo=GC.getBuildingInfo(eBuilding);int iFocusFlags=17;long iValue=0;CvGameObjectCity obj;const CvGameObjectCity*pObject=&obj;std::vector<GOMOverride>queries;GOMOverride query={eBuilding};queries.push_back(query);
 LEGACY
 return iValue;}
 long optimized(int eBuilding){const CvBuildingInfo&buildingInfo=GC.getBuildingInfo(eBuilding);int iFocusFlags=17;long iValue=0;CvGameObjectCity obj;const CvGameObjectCity*pObject=&obj;std::vector<GOMOverride>queries;GOMOverride query={eBuilding};queries.push_back(query);
 OPTIMIZED
 return iValue;}
 long materialized(int eBuilding){const CvBuildingInfo&buildingInfo=GC.getBuildingInfo(eBuilding);int iFocusFlags=17;long iValue=0;CvGameObjectCity obj;const CvGameObjectCity*pObject=&obj;std::vector<GOMOverride>queries;GOMOverride query={eBuilding};queries.push_back(query);
 MATERIALIZED
 return iValue;}
};
'''.replace('LEGACY',legacy).replace('OPTIMIZED',optimized).replace('MATERIALIZED',materialized)+metadata+r'''
unsigned seed=81293;unsigned rnd(unsigned n){seed=1664525*seed+1013904223;return(seed>>8)%n;}
int main(){CvCityAI city;unsigned long oldVisits=0,previousVisits=0,newVisits=0,temporaryBuffers=0;int cases=0;
 for(int world=0;world<400;++world){int n=10+rnd(120);GC.infos.assign(n,CvBuildingInfo());
  for(int b=0;b<n;++b){CvBuildingInfo&i=GC.infos[b];i.cost=rnd(7)?100:-1;i.parent=rnd(n);i.orParent=rnd(n);i.value=(int)rnd(1000)-500;i.hasCondition=rnd(9)==0;i.condition.result=rnd(2)!=0;i.condition.indexed=rnd(3)!=0;i.condition.legacyIndexed=i.condition.indexed&&rnd(2)!=0;i.condition.dependency=rnd(n);i.free=rnd(5)==0;i.capital=rnd(11)==0;i.owned=rnd(3)==0;i.construct=rnd(3)!=0;}
  for(int b=0;b<n;++b)for(int x=0;x<n;++x)if(GC.infos[x].parent==b||GC.infos[x].orParent==b||GC.infos[x].hasCondition&&GC.infos[x].condition.indexed&&GC.infos[x].condition.dependency==b||rnd(29)==0)GC.infos[b].enabled.push_back(x);
  GC.m_BuildingInfoReplacements.active=true;
  GC.cacheAIConstructionBuildings();
  const std::vector<int> previous=GC.getAIConditionalBuildings();
  for(int x=0;x<n;++x)assert((std::find(previous.begin(),previous.end(),x)!=previous.end())==(GC.infos[x].hasCondition&&!GC.infos[x].condition.legacyIndexed));
  GC.m_BuildingInfoReplacements.active=false;
  GC.cacheAIConstructionBuildings();for(int x=0;x<n;++x)assert((std::find(GC.m_aiConditionalBuildings.begin(),GC.m_aiConditionalBuildings.end(),x)!=GC.m_aiConditionalBuildings.end())==(GC.infos[x].hasCondition&&!GC.infos[x].condition.indexed));
  for(int b=0;b<n;++b){unsigned init=1+rnd(999999);rngState=init;expressions=constructCalls=valueCalls=0;long a=city.legacy(b);unsigned ra=rngState,ea=expressions,ca=constructCalls,va=valueCalls;
   rngState=init;expressions=constructCalls=valueCalls=0;long z=city.optimized(b);assert(a==z&&rngState==ra&&expressions<=ea&&constructCalls==ca&&valueCalls==va);++cases;
   const unsigned exactExpressions=expressions;
   rngState=init;expressions=constructCalls=valueCalls=0;long prior=city.materialized(b);
   assert(prior==z&&rngState==ra&&expressions==exactExpressions&&constructCalls==ca&&valueCalls==va);
   oldVisits+=n;
   previousVisits+=buildingEnablementCandidates(GC.infos[b].enabled,previous).size();
   const std::vector<int> list=buildingEnablementCandidates(GC.infos[b].enabled,GC.getAIConditionalBuildings());
   BuildingEnablementCandidates<int> cursor(GC.infos[b].enabled,GC.getAIConditionalBuildings());
   int candidate;size_t index=0;
   while(cursor.next(candidate)){assert(index<list.size()&&candidate==list[index]);++index;}
   assert(index==list.size()&&cursor.visited()==(int)index);
   newVisits+=index;temporaryBuffers+=list.capacity()!=0;
  }
  // Same-count XML refresh must replace, not append, the condition list.
  for(int x=0;x<n;++x)GC.infos[x].hasCondition=false;GC.cacheAIConstructionBuildings();assert(GC.m_aiConditionalBuildings.empty());
 }
 assert(newVisits<previousVisits&&previousVisits<oldVisits);
 printf("PASS %d actual enablement loop comparisons: scores, RNG, construct/value calls, automatic definitions and XML replacement fallback; index visits %lu -> %lu.\n",cases,previousVisits,newVisits);
 printf("PASS ordered streaming union, temporary candidate buffers %lu -> 0.\n",temporaryBuffers);
}
'''
serial=[0]
def foreach(m):
 serial[0]+=1;t,n,r=m.groups();i='fi%d'%serial[0]
 return 'for(size_t %s=0;%s<(%s).size();++%s){%s %s=(%s)[%s];'%(i,i,r,i,t,n,r,i)
source=re.sub(r'foreach_\((.+?)\s+(\w+), (.+?)\)\s*\{',foreach,source)
assert 'foreach_('not in source
helper=(SOURCE/'BuildingEnablementCandidates.h').read_text().replace('#pragma once','')
compile_and_run(source.replace('INDEX_HELPER', helper),'hotspot_building_enablement')

classification = function((SOURCE/'BoolExpr.cpp').read_text(encoding='latin1'), 'bool BoolExpr::canUseBuildingEnablementIndex(')
compile_and_run(r'''
#include <cassert>
#include <cstdio>
enum { BOOLEXPR_CONSTANT, BOOLEXPR_HAS, BOOLEXPR_AND, BOOLEXPR_OR, BOOLEXPR_IF,
       BOOLEXPR_NOT, BOOLEXPR_BEQUAL, BOOLEXPR_GREATER };
typedef int GOMTypes;
enum { GOM_BUILDING, GOM_BONUS, GOM_TECH, GOM_CIVIC, GOM_TRAIT, GOM_RELIGION,
       GOM_CORPORATION, GOM_HERITAGE, GOM_OPTION, GOM_GAMESPEED, GOM_HANDICAP, GOM_ROUTE };
struct BoolExpr { virtual int getType() const = 0; bool canUseBuildingEnablementIndex(bool legacyOnly) const; };
struct BoolExprHas : BoolExpr {
 int type; BoolExprHas(int t):type(t){} int getType() const {return BOOLEXPR_HAS;}
 int getGOMType() const {return type;}
};
struct Binary {
 const BoolExpr *first, *second;
 Binary(const BoolExpr& a,const BoolExpr& b):first(&a),second(&b){}
 const BoolExpr* getFirstExpr() const {return first;}
 const BoolExpr* getSecondExpr() const {return second;}
};
struct BoolExprAnd : BoolExpr, Binary {
 BoolExprAnd(const BoolExpr& a,const BoolExpr& b):Binary(a,b){} int getType() const {return BOOLEXPR_AND;}
};
struct BoolExprOr : BoolExpr, Binary {
 BoolExprOr(const BoolExpr& a,const BoolExpr& b):Binary(a,b){} int getType() const {return BOOLEXPR_OR;}
};
struct BoolExprBEqual : BoolExpr, Binary {
 BoolExprBEqual(const BoolExpr& a,const BoolExpr& b):Binary(a,b){} int getType() const {return BOOLEXPR_BEQUAL;}
};
struct BoolExprNot : BoolExpr {
 const BoolExpr* child;
 explicit BoolExprNot(const BoolExpr& a):child(&a){}
 int getType() const {return BOOLEXPR_NOT;}
 const BoolExpr* getExpr() const {return child;}
};
struct BoolExprIf : BoolExpr {
 const BoolExpr *test,*yes,*no;
 BoolExprIf(const BoolExpr& a,const BoolExpr& b,const BoolExpr& c):test(&a),yes(&b),no(&c){}
 int getType() const {return BOOLEXPR_IF;}
 const BoolExpr* getIfExpr() const {return test;}
 const BoolExpr* getThenExpr() const {return yes;}
 const BoolExpr* getElseExpr() const {return no;}
};
struct Dynamic : BoolExpr { int getType() const {return BOOLEXPR_GREATER;} };
CLASSIFY
int main() {
 BoolExprHas building(GOM_BUILDING), bonus(GOM_BONUS), tech(GOM_TECH), route(GOM_ROUTE);
 Dynamic dynamic;
 BoolExprAnd indexed(building,bonus), mixed(indexed,dynamic);
 BoolExprOr mixedWithTech(indexed,tech), nested(indexed,bonus);
 BoolExprNot negated(mixedWithTech);
 BoolExprBEqual equality(bonus,tech);
 BoolExprIf pure(negated,equality,building), dynamicChild(negated,equality,dynamic);
 assert(indexed.canUseBuildingEnablementIndex(true) && nested.canUseBuildingEnablementIndex(true));
 assert(mixedWithTech.canUseBuildingEnablementIndex(false) && pure.canUseBuildingEnablementIndex(false));
 assert(!mixedWithTech.canUseBuildingEnablementIndex(true) && !pure.canUseBuildingEnablementIndex(true));
 assert(!mixed.canUseBuildingEnablementIndex(false) && !dynamicChild.canUseBuildingEnablementIndex(false));
 assert(!route.canUseBuildingEnablementIndex(false));
 puts("PASS actual classifier: fixed leaves and pure mixed expressions indexed; integer and plot-scan children kept");
}
'''.replace('CLASSIFY', classification),'building_condition_classifier')
