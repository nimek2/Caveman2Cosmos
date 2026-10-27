"""Compare extracted production AI yield loops with their pre-change versions.

Native VC71 test only: no Civ4, DLL build, Python game bindings or save writes.
Engine leaf queries are deterministic substitutes; helper functions and caller
loops are extracted verbatim. Timings describe this isolated workload only.
"""
from pathlib import Path
import argparse
import json
import os
import re
import statistics
import subprocess


def extract(text, signature):
    start = text.index(signature)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--baseline-ref', default='HEAD')
parser.add_argument('--dependency-root', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
out = args.output.resolve()
out.mkdir(parents=True, exist_ok=True)
source = (root / 'Sources/CvCityAI.cpp').read_text(encoding='latin1')
baseline = subprocess.check_output(
    ['git', 'show', args.baseline_ref + ':Sources/CvCityAI.cpp'], cwd=root).decode('latin1')
layers = (root / 'Sources/CvPlotAdditionalImprovements.cpp').read_text(encoding='latin1')
plot = (root / 'Sources/CvPlot.cpp').read_text(encoding='latin1')
capacity = int(re.search(r'CAPACITY\s*=\s*(\d+)',
    (root / 'Sources/CvAdditionalImprovements.h').read_text()).group(1))

prefix = r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <ctime>
typedef int YieldTypes; typedef int TeamTypes; typedef int PlayerTypes;
typedef int ImprovementTypes; typedef int FeatureTypes; typedef int BuildTypes;
typedef int RouteTypes;
typedef int BonusTypes; typedef int CivicTypes;
const int NO_PLAYER=-1,NO_TEAM=-1,NO_IMPROVEMENT=-1,NO_FEATURE=-1,NO_ROUTE=-1;
const int NO_BONUS=-1;
const int NUM_YIELD_TYPES=3,YIELD_FOOD=0,YIELD_COMMERCE=2;
#define PROFILE_EXTRA_FUNC()
#define PROFILE_FUNC()
bool layersOn=false, railOn=false, countCalls=true;
volatile int natureCalls=0, improvementCalls=0, additionalCalls=0, sink=0;
struct CvPlot;
struct Player {
 int getTeam()const{return 2;}
 int getBestRoute(const CvPlot*)const{return 1;}
 int getImprovementYieldChange(int t,int y)const{return (t+y)%3;}
} mockPlayer;
#define GET_PLAYER(x) mockPlayer
#define GET_TEAM(x) mockPlayer
struct FeatureInfo {
 int value;
 int getYieldChange(int y)const{return value*(y+1);}
 int getRiverYieldChange(int y)const{return value-y;}
};
struct ImprovementInfo {
 int type;
 bool isSecondaryLayer()const{return type>=3;}
 int getYieldChange(int y)const{return (type-2)*(y+1);}
 int getRiverSideYieldChange(int y)const{return type-y;}
 int getIrrigatedYieldChange(int y)const{return y;}
 int getTechYieldChanges(int tech,int y)const{return (type+tech+y)%2;}
 int getImprovementBonusYield(int bonus,int y)const{return bonus-y;}
 int getImprovementUpgrade()const{return type<5 ? type+1 : NO_IMPROVEMENT;}
 int getRouteYieldChanges(int r,int y)const{return (type+1)*(r+1)-y;}
};
struct RouteInfo {bool isRailInfrastructure()const{return true;}};
struct BuildInfo {
 int type,feature; bool remove; int route;
 bool isFeatureRemove(int)const{return remove;}
 int getFeatureChange()const{return feature;}
 int getImprovement()const{return type;}
 int getRoute()const{return route;}
};
struct MockMap {const CvPlot* plotSorenINLINE(int,int)const{return 0;}};
struct Civic {int getImprovementYieldChanges(int t,int y)const{return (t+y)%2;}};
struct Globals {
 ImprovementInfo infos[6]; FeatureInfo features[3]; BuildInfo build; RouteInfo route;
 MockMap map; Civic civic;
 struct Game {bool isDebugMode()const{return false;}} game;
 const Game& getGame()const{return game;}
 const ImprovementInfo& getImprovementInfo(int t)const{assert(t>=0&&t<6);return infos[t];}
 const FeatureInfo& getFeatureInfo(int t)const{assert(t>=0&&t<3);return features[t];}
 const BuildInfo& getBuildInfo(int)const{return build;}
 const RouteInfo& getRouteInfo(int)const{return route;}
 const Civic& getCivicInfo(int)const{return civic;}
 const MockMap& getMap()const{return map;}
 int getNumRouteInfos()const{return 3;}
 int getNumTechInfos()const{return 3;}
 int getNumCivicInfos()const{return 3;}
 int getFOOD_CONSUMPTION_PER_POPULATION()const{return 2;}
} GC;
struct RailRoadRevolution {static bool enabled(){return railOn;}static int bestRoad(int){return 1;}};
struct CvCity {
 int getOwner()const{return 0;}
 int getResourceAccessImprovementYield(int t,int y)const{return (t+y)%2;}
} mockCity;
struct CvAdditionalImprovements {
 enum {CAPACITY=CAPACITY_VALUE};
 static bool enabled(){return layersOn;}
 static bool usesSecondaryLayer(int t){return t>=3&&enabled();}
 static bool sameFamily(int a,int b){return a==b||(a>=3&&b>=3&&a/2==b/2);}
};
struct CvPlot {
 struct Layers {int values[CvAdditionalImprovements::CAPACITY];int get(int i)const{return values[i];}int getRevealed(int i,int)const{return values[i];}} m_additionalImprovements;
 int primary,feature,route,modifier;
 bool river;
 int getImprovementType()const{return primary;}
 int getAdditionalImprovementType(int i)const{return layersOn?m_additionalImprovements.get(i):NO_IMPROVEMENT;}
 int getRevealedAdditionalImprovementType(int i,int)const{return getAdditionalImprovementType(i);}
 int getFeatureType()const{return feature;}
 int getRouteType()const{return route;}
 int getRoadRouteType()const{return route;}
 int getOwner()const{return 0;}
 int getTeam()const{return 2;}
 bool isRiver()const{return river;}
 bool isRiverSide()const{return river;}
 bool isIrrigationAvailable()const{return modifier>0;}
 int getX()const{return 0;}int getY()const{return 0;}
 int getBonusType(int)const{return feature;}
 int calculateResourceYieldChange(int y,int,int t)const{return feature==NO_BONUS?0:GC.infos[t].getImprovementBonusYield(feature,y);}
 const CvCity* getWorkingCity()const{return modifier>0?&mockCity:0;}
 __declspec(noinline) int calculateNatureYield(int y,int team,bool ignore=false)const {
  if(countCalls)++natureCalls;
  return 3+y+(team==NO_TEAM?0:team)+(ignore||feature==NO_FEATURE?0:
   GC.features[feature].getYieldChange(y)+(river?GC.features[feature].getRiverYieldChange(y):0));
 }
 int calculateImprovementYieldChange(int,int,int,bool=false,bool=false)const;
 int getYield(int y)const{return modifier+calculateNatureYieldForCurrent(y);}
 // Stored current yield: this accessor does not recalculate nature in the game.
 int calculateNatureYieldForCurrent(int y)const{return 5+y;}
 int calculateAdditionalImprovementYield(int,int,int=NO_IMPROVEMENT,int=NO_TEAM)const;
 int calculateYieldWithImprovement(int,int,int,bool=false)const;
 int getYieldWithBuild(int,int,bool)const;
};
'''.replace('CAPACITY_VALUE', str(capacity))

helpers = extract(plot, 'int CvPlot::calculateImprovementYieldChange(')
helpers = helpers.replace('int CvPlot::', '__declspec(noinline) int CvPlot::', 1)
helpers = helpers.replace('{', '{ if(countCalls)++improvementCalls;', 1) + '\n'
for signature in ('int CvPlot::calculateAdditionalImprovementYield(',
                  'int CvPlot::calculateYieldWithImprovement('):
    function = extract(layers, signature)
    if 'calculateAdditionalImprovementYield(' in signature:
        function = function.replace('{', '{ if(countCalls)++additionalCalls;', 1)
    helpers += function + '\n'
helpers += extract(plot, 'int CvPlot::getYieldWithBuild(') + '\n'

callers = 'struct PlotInfo {int newYields[NUM_YIELD_TYPES];};\n'
callers += 'struct City {int getOwner()const{return 0;}int getTeam()const{return 2;}\n'
for label, text in (('before', baseline), ('after', source)):
    function = extract(text, 'void CvCityAI::AI_findBestImprovementForPlot(')
    signature = 'for (int yieldCounter = 0; yieldCounter < NUM_YIELD_TYPES; yieldCounter++)'
    start = function.rindex(signature, 0, function.index('plotInfo->newYields['))
    loop = extract(function[start:], signature)
    callers += '__declspec(noinline) void %s(const CvPlot*pPlot,PlotInfo*plotInfo,int ePotentialImprovement,int eBestBuild,bool bIgnoreFeature)const{\n%s\n}\n' % (label, loop)
callers += '};\n'

main = r'''
int main(){
 for(int i=0;i<6;++i)GC.infos[i].type=i;
 for(int j=0;j<3;++j)GC.features[j].value=j-1;
 City city;CvPlot p; PlotInfo oldResult,newResult;
 unsigned cases=0;int sampleOld[2]={0,0},sampleNew[2]={0,0};
 for(int on=0;on<2;++on)for(int primary=-1;primary<6;++primary)
 for(int extras=0;extras<(CvAdditionalImprovements::CAPACITY==1?4:16);++extras)
 for(int candidate=-1;candidate<6;++candidate)for(int feature=-1;feature<3;++feature)
 for(int remove=0;remove<2;++remove)for(int placed=-1;placed<3;++placed)
 for(int route=-1;route<2;++route)for(int river=0;river<2;++river)
 for(int mod=0;mod<2;++mod)for(int rail=0;rail<2;++rail){
  layersOn=on!=0;railOn=rail!=0;p.primary=primary;p.feature=feature;
  p.route=route;p.river=river!=0;p.modifier=mod?7:-15;
  int bits=extras;for(int s=0;s<CvAdditionalImprovements::CAPACITY;++s){
   int value=bits%4;p.m_additionalImprovements.values[s]=value?value+2:NO_IMPROVEMENT;bits/=4;
  }
  GC.build.type=candidate;GC.build.feature=placed;GC.build.remove=remove!=0;GC.build.route=route;
  natureCalls=improvementCalls=additionalCalls=0;
  city.before(&p,&oldResult,candidate,0,remove!=0);
  int oldNature=natureCalls,oldImp=improvementCalls;
  natureCalls=improvementCalls=additionalCalls=0;
  city.after(&p,&newResult,candidate,0,remove!=0);
  for(int y=0;y<3;++y)assert(oldResult.newYields[y]==newResult.newYields[y]);
  assert(oldNature-oldImp==(on?15:9));assert(natureCalls-improvementCalls==(on?6:3));
  assert(improvementCalls<=oldImp);
  if(!on)assert(additionalCalls==0);
  sampleOld[on]=oldNature-oldImp;sampleNew[on]=natureCalls-improvementCalls;++cases;
 }
 printf("PASS %u candidate cases / %u yield comparisons; direct nature calls per three yields OFF %d->%d ON %d->%d (excludes calls inside improvement clamping); OFF additional helper calls zero.\n",cases,cases*3,sampleOld[0],sampleNew[0],sampleOld[1],sampleNew[1]);
 // Alternate old/new to reduce ordering bias. Leaf queries remain substitutes;
 // no claim is made about milliseconds per real game turn.
 countCalls=false;p.primary=1;p.feature=2;p.route=1;p.river=true;p.modifier=4;
 for(int s=0;s<CvAdditionalImprovements::CAPACITY;++s)p.m_additionalImprovements.values[s]=3+s;
 GC.build.type=4;GC.build.feature=1;GC.build.remove=true;GC.build.route=-1;
 for(int on=0;on<2;++on){layersOn=on!=0;
  for(int repeat=0;repeat<7;++repeat)for(int slot=0;slot<2;++slot){
   int version=(slot+repeat)%2;int sum=0;clock_t start=clock();
   for(int n=0;n<3000000;++n){
    p.modifier=n&15;p.feature=n%3;
    int candidate=n%7-1;
    if(version)city.after(&p,&newResult,candidate,0,(n&1)!=0);
    else city.before(&p,&newResult,candidate,0,(n&1)!=0);
    sum+=newResult.newYields[n%3];
   }
   double ms=1000.0*(clock()-start)/CLOCKS_PER_SEC;sink=sum;
   printf("TIME %d %d %d %.3f %d\n",on,version,repeat,ms,sum);
  }
 }
}
'''
(out / 'candidate.cpp').write_text(prefix + helpers + callers + main, encoding='ascii')
toolkit = args.dependency_root / 'Microsoft Visual C++ Toolkit 2003'
sdk = args.dependency_root / 'Microsoft SDKs/Windows/v6.0'
env = dict(os.environ)
env['PATH'] = str(toolkit / 'bin') + os.pathsep + env['PATH']
command = [str(toolkit / 'bin/cl.exe'), '/nologo', '/O2', '/MD', '/EHsc',
           '/I' + str(toolkit / 'include'), '/I' + str(sdk / 'Include'),
           'candidate.cpp', '/Fecandidate.exe', '/link',
           '/LIBPATH:' + str(toolkit / 'lib'), '/LIBPATH:' + str(sdk / 'Lib')]
build = subprocess.run(command, cwd=out, env=env, capture_output=True, text=True)
(out / 'compile.log').write_text(build.stdout + build.stderr)
if build.returncode:
    raise RuntimeError(build.stdout + build.stderr)
result = subprocess.check_output([str(out / 'candidate.exe')], cwd=out, env=env, text=True)
(out / 'native-result.txt').write_text(result)
print(result)
samples = {(on, version): [] for on in range(2) for version in range(2)}
checksums = {on: set() for on in range(2)}
for line in result.splitlines():
    if line.startswith('TIME '):
        _, on, version, repeat, ms, checksum = line.split()
        samples[int(on), int(version)].append(float(ms))
        checksums[int(on)].add(int(checksum))
assert all(len(values) == 1 for values in checksums.values())
report = {'baseline': args.baseline_ref,
          'sourceHead': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip(),
          'capacity': capacity, 'result': result.splitlines()[0],
          'timingScope': 'extracted production loops/helpers with deterministic engine leaf substitutes; not whole-turn timing',
          'addedPersistentBytes': 0, 'gameStarted': False}
for on, name in enumerate(('OFF', 'ON')):
    before = statistics.median(samples[on, 0])
    after = statistics.median(samples[on, 1])
    report[name] = {'beforeMs': before, 'afterMs': after,
                    'reductionPercent': 100 * (1 - after / before),
                    'beforeSamplesMs': samples[on, 0], 'afterSamplesMs': samples[on, 1]}
(out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
