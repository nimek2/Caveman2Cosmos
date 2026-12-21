"""Production AutoBuild equivalence, tool-effect fallback, and isolated throughput."""
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET
from CityBuildingStatsRegression import ROOT, function, compile_and_run

BASE = 'acad531a8'
current = (ROOT/'Sources/CvCity.cpp').read_text(encoding='latin1')
old = subprocess.check_output(['git', 'show', BASE+':Sources/CvCity.cpp'], cwd=ROOT).decode('latin1')
globals_cpp = (ROOT/'Sources/CvGlobals.cpp').read_text(encoding='latin1')
assert function(current, 'void CvCity::checkBuildings(') == function(old, 'void CvCity::checkBuildings(')
assert function(current, 'void CvCity::checkPropertyBuildings()') == function(old, 'void CvCity::checkPropertyBuildings()')
assert globals_cpp.count('cacheAutoBuildBuildings();') == 2
for signature in ('void cvInternalGlobals::updateReplacements()', 'void cvInternalGlobals::doPostLoadCaching()'):
    assert 'cacheAutoBuildBuildings();' in function(globals_cpp, signature)

# The benchmark uses the distribution of explicit XML records, not an assertion
# about the game's resolved module set / duplicate or conditional definitions.
flags = []
for directory in ('XML/Buildings', 'Modules'):
    for path in sorted((ROOT/'Assets'/directory).rglob('*BuildingInfos.xml')):
        tree = ET.parse(path)
        for element in tree.iter():
            if element.tag.rsplit('}', 1)[-1] != 'BuildingInfo':
                continue
            data = {c.tag.rsplit('}', 1)[-1]: c.text for c in element}
            flags.append((data.get('bAutoBuild', '0') == '1')
                         + 2*(data.get('bAutoBuildOnTechOnly', '0') == '1')
                         + 4*(int(data.get('MaxGlobalInstances', '-1')) != -1))


def adapt_foreach(text):
    serial = [0]
    def expand(match):
        serial[0] += 1
        index = 'entryIndex%d' % serial[0]
        typ, name, values = match.groups()
        return 'for(size_t %s=0;%s<(%s).size();++%s){%s %s=(%s)[%s];' % (index,index,values,index,typ,name,values,index)
    return re.sub(r'foreach_\((const .+?) (\w+), (.+)\)\s*\{', expand, text)


source = r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
extern "C" __declspec(dllimport) int __stdcall QueryPerformanceCounter(__int64*);
extern "C" __declspec(dllimport) int __stdcall QueryPerformanceFrequency(__int64*);
#pragma comment(lib,"KERNEL_LIBRARY")
#define PROFILE_EXTRA_FUNC()
typedef int BuildingTypes;typedef int TechTypes;typedef int BonusTypes;
typedef int CvWString;typedef std::pair<int,int> BuildingModifier2;
enum{MESSAGE_TYPE_INFO,NO_TECH=-1,NO_BONUS=-1};
struct CvBuildingInfo {
 bool automatic,techOnly,power;int wonder,tech,bonus,amount;
 std::vector<BuildingModifier2> prereqs;std::vector<int> techs,replacements;
 CvBuildingInfo():automatic(false),techOnly(false),power(false),wonder(-1),tech(-1),bonus(-1),amount(1){}
 bool isAutoBuild()const{return automatic;}bool isAutoBuildOnTechOnly()const{return techOnly;}
 int getMaxGlobalInstances()const{return wonder;}const std::vector<BuildingModifier2>& getPrereqNumOfBuildings()const{return prereqs;}
 int getTextKeyWide()const{return 0;}int getPrereqAndTech()const{return tech;}
 const std::vector<int>& getPrereqAndTechs()const{return techs;}bool isPrereqPower()const{return power;}
 int getPrereqAndBonus()const{return bonus;}int getPrereqAndBonusAmount()const{return amount;}
 int getNumReplacementBuilding()const{return replacements.size();}int getReplacementBuilding(int n)const{return replacements[n];}
 static const std::vector<int>& getResourceAccessBuildings();
};
struct cvInternalGlobals {
 std::vector<CvBuildingInfo> buildings;std::vector<int> m_autoBuildBuildings,resourceAccess;
 int getNumBuildingInfos()const{return buildings.size();}const CvBuildingInfo& getBuildingInfo(int b)const{return buildings[b];}
 const std::vector<int>& getAutoBuildBuildings()const{return m_autoBuildBuildings;}
 void cacheAutoBuildBuildings();int getCOLOR_GREEN()const{return 1;}int getCOLOR_RED()const{return 2;}
 void rebuild(){cacheAutoBuildBuildings();resourceAccess.clear();for(int b=0;b<(int)buildings.size();++b)if(buildings[b].techOnly)resourceAccess.push_back(b);}
}GC;
const std::vector<int>& CvBuildingInfo::getResourceAccessBuildings(){return GC.resourceAccess;}
BUILDER
struct Team {
 bool known[8],obsoleteBuildings[32],obsoleteBonuses[8];
 bool isHasTech(int t)const{return known[t];}bool isObsoleteBuilding(int b)const{return obsoleteBuildings[b];}
 bool isBonusObsolete(int b)const{return obsoleteBonuses[b];}
}team;
struct Player {
 bool npc;std::vector<int> count;
 bool isNPC()const{return npc;}int getBuildingCount(int b)const{return count[b];}
 int getBuildingPrereqBuilding(int,int,int)const{return 1;}
}player;
#define GET_PLAYER(x) player
#define GET_TEAM(x) team
struct DLL {int getText(const char*,int,int)const{return 0;}}dll;
DLL* gDLL=&dll;
static int messages=0;
void AddDLLMessage(int,bool,int,int,void*,int,void*,int){++messages;}
static unsigned seed=51;
int rnd(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
struct Name {int GetCString()const{return 0;}};
struct State {
 std::vector<unsigned char> present,allowed;std::vector<int> trace,constructQueries;
 int propertyChecks,calls;bool tracing,powered;int propertyAdds,propertyRemoves;
 int supply[8];
 State():propertyChecks(0),calls(0),tracing(true),powered(false),propertyAdds(-1),propertyRemoves(-1){for(int i=0;i<8;++i)supply[i]=0;}
 int getOwner()const{return 0;}int getTeam()const{return 0;}Name getName()const{return Name();}
 bool hasBuilding(int b)const{return present[b]!=0;}
 bool canConstruct(int b,bool,bool,bool){++calls;if(tracing)constructQueries.push_back(b);
  if(!allowed[b])return false;
  const std::vector<BuildingModifier2>& p=GC.buildings[b].prereqs;
  for(size_t k=0;k<p.size();++k)if(!present[p[k].first])return false;
  return true;}
 void changeHasBuilding(int b,bool value){assert((present[b]!=0)!=value);present[b]=value;
  if(tracing)trace.push_back(value?b+1:-b-1);player.count[b]+=value?1:-1;}
 void checkPropertyBuildings(){++propertyChecks;
  if(propertyAdds>=0 && !present[propertyAdds])changeHasBuilding(propertyAdds,true);
  if(propertyRemoves>=0 && present[propertyRemoves])changeHasBuilding(propertyRemoves,false);}
 bool isPower()const{return powered;}int getNumBonuses(int b)const{return supply[b];}
 bool isResourceAccessEffectQualified(int)const;bool isResourceAccessEffectReplaced(int)const;
 void ensureResourceAccessEffects();
};
struct Before:State{void doAutobuild();};struct After:State{void doAutobuild();};
BEFORE
AFTER
void compare(Before a){
 After b;static_cast<State&>(b)=a;
 const std::vector<int> counts=player.count;messages=0;a.doAutobuild();int ma=messages;
 const std::vector<int> countsAfter=player.count;
 player.count=counts;messages=0;b.doAutobuild();
 assert(a.present==b.present && a.trace==b.trace && a.constructQueries==b.constructQueries);
 assert(a.propertyChecks==b.propertyChecks && a.calls==b.calls && ma==messages && countsAfter==player.count);
}
static volatile unsigned long sink=0;
double milliseconds(){__int64 t,f;QueryPerformanceCounter(&t);QueryPerformanceFrequency(&f);return 1000.0*t/f;}
template<class City> double elapsed(std::vector<City>& cities){
 double start=milliseconds();for(size_t i=0;i<cities.size();++i)cities[i].doAutobuild();double end=milliseconds();
 for(size_t i=0;i<cities.size();++i)sink+=cities[i].calls+cities[i].propertyChecks;
 return end-start;
}
void benchmark(){
 const int flags[]={FLAGS};const int count=sizeof(flags)/sizeof(flags[0]);
 GC.buildings.assign(count,CvBuildingInfo());player.count.assign(count,1);player.npc=false;
 for(int i=0;i<count;++i){GC.buildings[i].automatic=(flags[i]&1)!=0;GC.buildings[i].techOnly=(flags[i]&2)!=0;GC.buildings[i].wonder=(flags[i]&4)?1:-1;}
 GC.rebuild();FILE* csv=fopen("autobuild-benchmark.csv","w");assert(csv);
 fprintf(csv,"cities,mode,definitions,autobuild,before_ms,after_ms,saving_pct\n");
 for(int mode=0;mode<2;++mode)for(int n=1000;n<=10000;n*=10){
  std::vector<Before> before(n);std::vector<After> after(n);
  for(int i=0;i<n;++i){before[i].present.assign(count,mode==0?1:0);before[i].allowed.assign(count,0);before[i].tracing=false;static_cast<State&>(after[i])=before[i];}
  for(int i=0;i<16;++i){before[i].doAutobuild();after[i].doAutobuild();}
  double oldTimes[7],newTimes[7];
  for(int pass=0;pass<7;++pass){
   if(pass&1){newTimes[pass]=elapsed(after);oldTimes[pass]=elapsed(before);}
   else{oldTimes[pass]=elapsed(before);newTimes[pass]=elapsed(after);}
  }
  std::sort(oldTimes,oldTimes+7);std::sort(newTimes,newTimes+7);
  double saving=100.0*(oldTimes[3]-newTimes[3])/oldTimes[3];
  printf("BENCH cities=%d mode=%s definitions=%d autobuild=%u beforeMs=%.6f afterMs=%.6f savingPct=%.3f\n",n,mode==0?"owned":"rejected",count,(unsigned)GC.getAutoBuildBuildings().size(),oldTimes[3],newTimes[3],saving);
  fprintf(csv,"%d,%s,%d,%u,%.6f,%.6f,%.3f\n",n,mode==0?"owned":"rejected",count,(unsigned)GC.getAutoBuildBuildings().size(),oldTimes[3],newTimes[3],saving);
 }
 fclose(csv);
}
int main(){
 int cases=0;
 for(int trial=0;trial<3000;++trial){
  int n=trial%65;GC.buildings.assign(n,CvBuildingInfo());player.count.assign(n,0);player.npc=trial%3==0;
  Before a;a.present.assign(n,0);a.allowed.assign(n,0);
  for(int i=0;i<n;++i){CvBuildingInfo& info=GC.buildings[i];info.automatic=rnd(3)==0;info.techOnly=rnd(7)==0;info.wonder=rnd(9)==0?1:-1;
   a.present[i]=rnd(2);a.allowed[i]=rnd(2);player.count[i]=rnd(3);
   if(i+1<n && rnd(3)==0)info.prereqs.push_back(BuildingModifier2(i+1,1));}
  GC.rebuild();
  int previous=n;for(size_t i=0;i<GC.getAutoBuildBuildings().size();++i){int b=GC.getAutoBuildBuildings()[i];assert(b<previous);previous=b;assert(GC.buildings[b].automatic);}
  if(n>0){a.propertyAdds=rnd(n);a.propertyRemoves=rnd(n);}
  compare(a);++cases;
  // Replace XML flags without changing definition count. Disabled or existing
  // city buildings must not affect the globally cached definition list.
  for(int i=0;i<n;++i){GC.buildings[i].automatic=rnd(2)!=0;GC.buildings[i].techOnly=rnd(4)==0;}
  GC.rebuild();compare(a);++cases;
 }

 printf("PASS: %d old/new AutoBuild state, message and call-order comparisons; XML replacements; Performance ordinary AutoBuild candidates\n",cases);
 benchmark();return 0;
}
'''
source = source.replace('BUILDER', function(globals_cpp, 'void cvInternalGlobals::cacheAutoBuildBuildings()'))
source = source.replace('BEFORE', adapt_foreach(function(old, 'void CvCity::doAutobuild()').replace('CvCity::', 'Before::')))
source = source.replace('AFTER', adapt_foreach(function(current, 'void CvCity::doAutobuild()').replace('CvCity::', 'After::')))
source = source.replace('KERNEL_LIBRARY', (Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip()).resolve().parent/'Build/deps/Microsoft SDKs/Windows/v6.0/Lib/Kernel32.lib').as_posix())
source = source.replace('FLAGS', ','.join(str(v) for v in flags))
compile_and_run(source, 'autobuild')
print('XML record distribution:', len(flags), 'ordinary AutoBuild:', sum((f&3)==1 for f in flags),
      'tech-only:', sum((f&2)!=0 for f in flags))
