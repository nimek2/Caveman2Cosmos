"""Native candidate equivalence and memory/CPU checks; no game benchmark.

Compiles production metadata builder, candidate collector and value-cache classes
with VC71. World/constructibility are controlled fixture inputs. The unchanged
full scorer is source-checked; its positive candidate boundary is modelled here.
"""
from pathlib import Path
import re
import subprocess
from NativeRegression import ROOT, function, compile_and_run

BASE = 'acad531a8'
cpp = (ROOT/'Sources/CvCityAI.cpp').read_text(encoding='latin1')
before = subprocess.check_output(['git','show',BASE+':Sources/CvCityAI.cpp'],cwd=ROOT).decode('latin1')
# Scoring acquired intentional settlement/admin logic after the original
# candidate optimization. Guard that accepted pre-hotspot version separately;
# retain BASE for the original full collector and value-cache comparisons.
guard_before = subprocess.check_output(['git','show','995adba2e:Sources/CvCityAI.cpp'],cwd=ROOT).decode('latin1')
glob = (ROOT/'Sources/CvGlobals.cpp').read_text(encoding='latin1')
for signature in ('bool CvCityAI::AI_scoreBuildingsFromListThreshold(',
                  'int CvCityAI::AI_buildingValueThreshold('):
    current = function(cpp,signature)
    if signature.startswith('bool CvCityAI::AI_score'):
        # CityProductionDeadlineRegression covers the early time and rush gate.
        # Normalize that move here so the historical score formula stays guarded.
        a = current.index('\t\t\t// A time-sensitive request')
        b = current.index('\t\t\tint64_t iValue = 0;', a)
        current = current[:a] + current[b:]
        a = current.index('\t\t\t\tif (iTurnsLeft < 0)')
        b = current.index('scoredBuildings.push_back(ScoredBuilding(eBuilding, iValue));', a)
        b = current.index('\n', b) + 1
        reference = function(guard_before, signature)
        old_a = reference.index('\t\t\t\t// Factor in how many turns')
        old_b = reference.index('scoredBuildings.push_back(ScoredBuilding(eBuilding, iValue));', old_a)
        old_b = reference.index('\n', reference.index('\n', old_b) + 1) + 1
        current = current[:a] + reference[old_a:old_b] + current[b:]
        # The actual replacement loop has its own equivalence fixture. Keep
        # guarding every other byte of the scorer against the original base.
        start = current.index('                const std::vector<BuildingTypes> enabled=')
        end = current.index('                    const int iI=enabled[index];', start)
        end = current.index('\n', end) + 1
        current = current[:start] + ('\t\t\t\t// TODO OPT: convert the masks to vectors so this look is faster\n'
            '\t\t\t\tfor (int iI = 0; iI < GC.getNumBuildingInfos(); iI++)\n\t\t\t\t{\n') + current[end:]
    assert current == function(guard_before,signature), signature
assert glob.count('cacheAIConstructionBuildings();') == 2
for signature in ('void cvInternalGlobals::updateReplacements()', 'void cvInternalGlobals::doPostLoadCaching()'):
    assert 'cacheAIConstructionBuildings();' in function(glob,signature)
assert 'cachedBuildingValues' not in (ROOT/'Sources/CvGlobals.h').read_text(encoding='latin1')
# No new per-city state; existing invalidation and value-cache layout are retained.
old_members = before[before.index('\t//\tOne city is cached at a time'):before.index('\n};',before.index('\t//\tOne city is cached at a time'))]
assert old_members in cpp
assert function(cpp,'void CvCityAI::AI_FlushBuildingValueCache(') == function(before,'void CvCityAI::AI_FlushBuildingValueCache(')
assert '!AI_hasConstructionTech(building, team) || !canConstruct(eBuilding)' in function(cpp,'void CvCityAI::CalculateAllBuildingValues(')

def foreach(text):
    serial=[0]
    def sub(m):
        serial[0]+=1
        typ,name,values=m.groups(); ix='ix%d'%serial[0]
        return 'for(size_t %s=0;%s<(%s).size();++%s){%s %s=(%s)[%s];'%(ix,ix,values,ix,typ,name,values,ix)
    return re.sub(r'foreach_\((const .+?) (\w+), (.+)\)\s*\{',sub,text)

defs = cpp[cpp.index('#define BUILDINGFOUCSINDEX_ANY'):cpp.index('\n\nCvCityAI::CvCityAI()')]
header=(ROOT/'Sources/CvCityAI.h').read_text(encoding='latin1')
defs += '\n'+ '\n'.join(line for line in header.splitlines() if line.startswith('#define BUILDINGFOCUS_'))
classes=cpp[cpp.index('class FocusValueSet\n'):cpp.index('// Normal canConstruct still decides')]
old_classes=before[before.index('class FocusValueSet\n'):before.index('\nint CvCityAI::AI_buildingValue(BuildingTypes')]
old_classes=re.sub(r'\b(OneBuildingValueCache|FocusValueSet|BuildingValueCache)\b',lambda m:'Old'+m[0],old_classes)
old_collector=function(before,'const std::vector<CvCity::ScoredBuilding> CvCityAI::AI_bestBuildingsThreshold(')
start=old_collector.index('\tfor (int idx = 0;')
stop=old_collector.index('\n\tAI_scoreBuildingsFromListThreshold')
old_loop=old_collector[start:stop].replace('possibles','candidates')

source=r'''
#include <vector>
#include <map>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstring>
extern "C" __declspec(dllimport) int __stdcall QueryPerformanceCounter(__int64*);
extern "C" __declspec(dllimport) int __stdcall QueryPerformanceFrequency(__int64*);
#pragma comment(lib,"KERNEL_LIBRARY")
#define PROFILE_EXTRA_FUNC()
#define FASSERT_BOUNDS(a,b,c) assert((c)>=(a)&&(c)<(b))
typedef int BuildingTypes;typedef int PropertyTypes;typedef int TechTypes;
enum{NO_BUILDING=-1,NO_TECH=-1,PROPERTYSOURCE_CONSTANT=1};
DEFINES
struct CvPropertySource {int property,type;int getProperty()const{return property;}int getType()const{return type;}};
struct Manipulators {std::vector<CvPropertySource*> sources;const std::vector<CvPropertySource*>& getSources()const{return sources;}};
struct BoolExpr {bool canUseBuildingEnablementIndex(bool)const{return false;}};
struct CvBuildingInfo {
 int cost,tech,freeBuilding,freeArea;bool enabler,capital;std::vector<int> techs;Manipulators properties;
 CvBuildingInfo():cost(100),tech(-1),freeBuilding(-1),freeArea(-1),enabler(false),capital(false){}
 int getProductionCost()const{return cost;}int getPrereqAndTech()const{return tech;}
 const std::vector<int>& getPrereqAndTechs()const{return techs;}
 bool EnablesOtherBuildings()const{return enabler;}int getFreeBuilding()const{return freeBuilding;}
 int getFreeAreaBuilding()const{return freeArea;}bool isCapital()const{return capital;}
 int getExtraPlayerInstances()const{return 0;}const Manipulators* getPropertyManipulators()const{return &properties;}
 const BoolExpr* getConstructCondition()const{return NULL;}
};
struct cvInternalGlobals {
 std::vector<CvBuildingInfo> buildings;
 std::vector<int> m_aiConstructionBuildings,m_aiIndirectBuildings,m_aiCapitalBuildings,m_aiConditionalBuildings;
 struct Replacements {bool hasActiveReplacements()const{return false;}} m_BuildingInfoReplacements;
 std::vector<std::vector<int> > m_aiPropertyBuildings;
 int getNumBuildingInfos()const{return buildings.size();}int getNumPropertyInfos()const{return 16;}
 const CvBuildingInfo& getBuildingInfo(int b)const{return buildings[b];}
 const std::vector<int>& getAIConstructionBuildings()const{return m_aiConstructionBuildings;}
 const std::vector<int>& getAIIndirectBuildings()const{return m_aiIndirectBuildings;}
 const std::vector<int>& getAICapitalBuildings()const{return m_aiCapitalBuildings;}
 const std::vector<int>& getAIPropertyBuildings(int)const;void cacheAIConstructionBuildings();
}GC;
BUILDERS
struct CvTeam {bool tech[16];bool isHasTech(int t)const{assert(t>=0&&t<16);return tech[t];}}team;
struct CvPlayerAI {std::vector<unsigned char> maxed;bool isBuildingMaxedOut(int b,int)const{return maxed[b]!=0;}}player;
#define GET_PLAYER(x) ::player
#define GET_TEAM(x) ::team
typedef CvTeam CvTeamAI;
class BuildingValueCache;
class CvCityAI {
public:
 BuildingValueCache* cachedBuildingValues;std::vector<unsigned char> allowed;std::vector<int> indirectValue,modValue,turns;
 int calls,visits,flushOn;bool expensive,invalidated,retain;
 CvCityAI():cachedBuildingValues(NULL),calls(0),visits(0),flushOn(-1),expensive(false),invalidated(false),retain(false){}
 int getOwner()const{return 0;}int getTeam()const{return 0;}
 bool canConstruct(int b);
 void AI_collectBuildingCandidates(std::vector<int>&,int,int,bool,int);
 void oldCandidates(std::vector<int>& candidates){OLD_LOOP}
};
CLASSES
PREDECESSOR
HELPER
COLLECTOR
static volatile unsigned work=0;
bool CvCityAI::canConstruct(int b){
 ++calls;
 if(b==flushOn){if(retain)cachedBuildingValues->m_bIncomplete=true;else cachedBuildingValues=NULL;invalidated=true;flushOn=-1;}
 if(expensive){unsigned k=unsigned(b+1);for(int n=0;n<32;++n)k=k*1664525U+1013904223U;work+=k;}
 const CvBuildingInfo& info=GC.buildings[b];
 return info.cost!=-1&&AI_hasConstructionTech(info,team)&&allowed[b];
}
static unsigned seed=147;
int rnd(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
static CvPropertySource propertySources[32];
void setup(CvCityAI& city,BuildingValueCache& cache,int count){
 GC.buildings.clear();GC.buildings.resize(count);player.maxed.assign(count,0);
 city.allowed.assign(count,1);city.indirectValue.assign(count,0);city.modValue.assign(count,0);city.turns.assign(count,10);
 for(int t=0;t<16;++t)team.tech[t]=(t<8);
 for(int p=0;p<32;++p){propertySources[p].property=p%16;propertySources[p].type=p<16?1:2;}
 for(int b=0;b<count;++b){CvBuildingInfo& info=GC.buildings[b];
  info.cost=(b%9==0?-1:(b%37==0?0:100));info.tech=b%16;
  if(b%19==0)info.techs.push_back((b+5)%16);
  info.enabler=(b%23==0);info.freeBuilding=(b%79==0?0:-1);info.freeArea=(b%97==0?0:-1);info.capital=(b%503==0);
  if(b%7==0)info.properties.sources.push_back(&propertySources[b%32]);
  if(b%49==0)info.properties.sources.push_back(&propertySources[b%32]); // duplicate source
  if(info.enabler||info.freeBuilding!=-1||info.freeArea!=-1)city.indirectValue[b]=3+b%5;
  city.modValue[b]=b%11==0?9:0;city.allowed[b]=(b%13!=0);player.maxed[b]=(b%43==0);city.turns[b]=2+b%50;
  if(b%4==0){OneBuildingValueCache* one=cache.GetOneBuildingCache(b);
   for(int f=0;f<NUM_ALL_BUILDINGFOCUS_FLAGS;++f){one->SetValue(f,(b+f)%9-3,true);one->SetValue(f,(b+3*f)%11-4,false);}
  }
 }
 GC.cacheAIConstructionBuildings();city.cachedBuildingValues=&cache;cache.m_iCachedFlags=(1<<21)-1;cache.m_bIncomplete=false;
}
// Observe the unchanged scorer's positive boundary: exact cached base values,
// property qualification, extra mod values only where its wrapper permits them,
// and indirect effects even on a zero direct score. Final ranking keeps turns.
std::vector<std::pair<int,int> > finals(CvCityAI& city,BuildingValueCache& cache,const std::vector<int>& candidates,int flags,int threshold,bool maximize,int property){
 std::vector<std::pair<int,int> > out;
 for(size_t k=0;k<candidates.size();++k){int b=candidates[k];const CvBuildingInfo& info=GC.buildings[b];int value=0;
  if(flags&BUILDINGFOCUS_CAPITAL){if(info.capital)out.push_back(std::make_pair(-city.turns[b],b));continue;}
  bool qualifies=!(flags&BUILDINGFOCUS_PROPERTY);
  for(size_t p=0;p<info.properties.sources.size();++p)if(info.properties.sources[p]->type==1&&info.properties.sources[p]->property==property)qualifies=true;
  if(qualifies){value=std::max(0,cache.GetValue(b,flags==0?BUILDINGFOCUS_CONSIDER_ANY:flags,threshold,maximize));
   if(value>0||(threshold==0&&(flags==0||(flags&BUILDINGFOCUS_CONSIDER_ANY))))value+=city.modValue[b];
  }
  value+=city.indirectValue[b];if(value>0)out.push_back(std::make_pair(value*100/(city.turns[b]+3),b));
 }
 std::sort(out.begin(),out.end());return out;
}
static long long frequency;
double clockMs(){__int64 n;QueryPerformanceCounter(&n);return double(n)*1000.0/double(frequency);}
int main(){
 QueryPerformanceFrequency(&frequency);
 int comparisons=0;
 for(int trial=0;trial<1800;++trial){CvCityAI city;BuildingValueCache cache(&city);setup(city,cache,240);
  const int options[]={BUILDINGFOCUS_FOOD,BUILDINGFOCUS_PRODUCTION,BUILDINGFOCUS_GOLD|BUILDINGFOCUS_MAINTENANCE,BUILDINGFOCUS_CAPITAL,BUILDINGFOCUS_PROPERTY,0,BUILDINGFOCUS_CONSIDER_ANY,BUILDINGFOCUS_WONDEROK};
  int flags=options[trial%8],threshold=rnd(12);bool maximize=rnd(2)!=0;int property=rnd(18)-1;
  for(int b=0;b<240;++b){city.allowed[b]=rnd(5)!=0;player.maxed[b]=rnd(21)==0;}
  if(trial%5==0)city.cachedBuildingValues=NULL;
  if(trial%5==1)cache.m_bIncomplete=true;
  if(trial%5==2)cache.m_iCachedFlags=0;
  std::vector<int> oldList,newList;city.oldCandidates(oldList);city.AI_collectBuildingCandidates(newList,flags,threshold,maximize,property);
  if(!(flags&(BUILDINGFOCUS_CAPITAL|BUILDINGFOCUS_PROPERTY))
   &&(flags==0||(flags&BUILDINGFOCUS_CONSIDER_ANY)||!city.cachedBuildingValues||cache.m_bIncomplete||(cache.m_iCachedFlags&flags)!=flags))assert(oldList==newList);
  assert(finals(city,cache,oldList,flags,threshold,maximize,property)==finals(city,cache,newList,flags,threshold,maximize,property));
  assert(std::adjacent_find(newList.begin(),newList.end())==newList.end());assert(std::is_sorted(newList.begin(),newList.end()));++comparisons;
 }
 // Flush during a warm shortlist -> broad fallback, no dangling-cache reads.
 for(int retain=0;retain<2;++retain){CvCityAI city;BuildingValueCache cache(&city);setup(city,cache,240);city.retain=(retain!=0);city.flushOn=GC.m_aiIndirectBuildings[1];
  city.allowed[city.flushOn]=1;team.tech[GC.buildings[city.flushOn].tech]=true;
  std::vector<int>a,b;city.AI_collectBuildingCandidates(a,BUILDINGFOCUS_PRODUCTION,0,false,-1);assert(city.invalidated);city.oldCandidates(b);assert(a==b);}
 // Replacements/module recache: removed sources and new capitals must not survive.
 {CvCityAI city;BuildingValueCache cache(&city);setup(city,cache,240);
  for(int b=0;b<240;++b){GC.buildings[b].cost=-1;GC.buildings[b].properties.sources.clear();}
  GC.cacheAIConstructionBuildings();assert(GC.m_aiConstructionBuildings.empty());assert(GC.m_aiIndirectBuildings.empty());assert(GC.m_aiCapitalBuildings.empty());
  for(int p=0;p<16;++p)assert(GC.getAIPropertyBuildings(p).empty());}
 printf("candidate_equivalence=%d; source_guards=unchanged_scorer_wrapper_invalidation\n",comparisons);
 // Exact old/new arithmetic, including mixed flags, thresholds and absent keys.
 {CvCityAI c;BuildingValueCache now(&c);OldBuildingValueCache old(&c);
  for(int b=0;b<256;++b){OneBuildingValueCache* n=now.GetOneBuildingCache(b);OldOneBuildingValueCache* o=old.GetOneBuildingCache(b);
   for(int f=0;f<NUM_ALL_BUILDINGFOCUS_FLAGS;++f)for(int t=0;t<2;++t){int value=rnd(201)-100;n->SetValue(f,value,t!=0);o->SetValue(f,value,t!=0);}}
  for(int n=0;n<16000;++n){int b=rnd(260),flags=rnd(1<<21),threshold=rnd(180)-30;bool maximize=rnd(2)!=0;
   assert(now.GetValue(b,flags,threshold,maximize)==old.GetValue(b,flags,threshold,maximize));}
  assert(sizeof(now)==sizeof(old));assert(sizeof(OneBuildingValueCache)==sizeof(OldOneBuildingValueCache));
  printf("value_cache_arithmetic_equivalence=16000 cache_layout_unchanged=true\n");}
 CvCityAI city;BuildingValueCache cache(&city);setup(city,cache,5500);
 size_t globalBytes=sizeof(std::vector<int>)*3+sizeof(GC.m_aiPropertyBuildings)+GC.m_aiPropertyBuildings.capacity()*sizeof(std::vector<int>);
 size_t entries=GC.m_aiConstructionBuildings.size()+GC.m_aiIndirectBuildings.size()+GC.m_aiCapitalBuildings.size();
 globalBytes+=4*(GC.m_aiConstructionBuildings.capacity()+GC.m_aiIndirectBuildings.capacity()+GC.m_aiCapitalBuildings.capacity());
 for(int p=0;p<16;++p){entries+=GC.m_aiPropertyBuildings[p].size();globalBytes+=4*GC.m_aiPropertyBuildings[p].capacity();}
 std::vector<int> scratch;cache.appendPositiveBuildings(scratch,BUILDINGFOCUS_PRODUCTION,0,false);
 printf("memory_global_bytes=%u entries=%u per_city_added_bytes=0 scratch_peak_bytes=%u existing_city_cache_header_bytes=%u existing_building_value_bytes=%u\n",unsigned(globalBytes),unsigned(entries),unsigned(scratch.capacity()*sizeof(int)),unsigned(sizeof(cache)),unsigned(sizeof(OneBuildingValueCache)));
 FILE* output=fopen("ai_candidates_results.csv","w");assert(output);fprintf(output,"mode,cities,old_ms,new_ms,old_canConstruct,new_canConstruct\n");
 const int modes[]={BUILDINGFOCUS_PRODUCTION,BUILDINGFOCUS_PROPERTY,BUILDINGFOCUS_CAPITAL,0,BUILDINGFOCUS_PRODUCTION};
 const char* names[]={"warm_production","property","capital","general","warm_cheap_construct"};
 for(int mode=0;mode<5;++mode)for(int scale=0;scale<2;++scale){int cities=scale?10000:1000;double times[2][7];int calls[2]={0,0};city.expensive=(mode!=4);
  for(int rep=0;rep<7;++rep)for(int order=0;order<2;++order){int variant=(order+rep)%2;city.calls=0;double start=clockMs();
   for(int n=0;n<cities;++n){std::vector<int> list;if(variant)city.AI_collectBuildingCandidates(list,modes[mode],0,false,2);else city.oldCandidates(list);work+=list.size();}
   times[variant][rep]=clockMs()-start;calls[variant]=city.calls;
  }
  std::sort(times[0],times[0]+7);std::sort(times[1],times[1]+7);
  printf("%s cities=%d old_ms=%.3f new_ms=%.3f calls=%d->%d\n",names[mode],cities,times[0][3],times[1][3],calls[0],calls[1]);
  fprintf(output,"%s,%d,%.6f,%.6f,%d,%d\n",names[mode],cities,times[0][3],times[1][3],calls[0],calls[1]);
 }
 fclose(output);return 0;
}
'''
# VC71 C++03 lacks is_sorted and the 'long long' spelling in strict headers.
source=source.replace('assert(std::is_sorted(newList.begin(),newList.end()));','assert(std::adjacent_find(newList.begin(),newList.end(),std::greater<int>())==newList.end());')
source=source.replace('static long long frequency;','static __int64 frequency;')
replacements={
    'DEFINES':defs,
    'BUILDERS':foreach(function(glob,'const std::vector<BuildingTypes>& cvInternalGlobals::getAIPropertyBuildings(')+'\n'+function(glob,'void cvInternalGlobals::cacheAIConstructionBuildings(')),
    'CLASSES':classes,
    'PREDECESSOR':old_classes,
    'HELPER':foreach(function(cpp,'static bool AI_hasConstructionTech(')),
    'COLLECTOR':function(cpp,'void CvCityAI::AI_collectBuildingCandidates('),
    'OLD_LOOP':old_loop,
    'KERNEL_LIBRARY':str((ROOT/Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip())).resolve().parent/'Build/deps/Microsoft SDKs/Windows/v6.0/Lib/Kernel32.lib').replace('\\','/'),
}
for key,value in replacements.items():source=source.replace(key,value)
compile_and_run(source,'ai_building_candidates')
print('PASS: native production collector, definition indexes, cache and 1800 comparisons; no game run.')
