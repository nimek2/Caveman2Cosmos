"""Real VC71 hash ordering: a false selector must retain its cache-warming effects.

Replay the actual old/bad/current pillage entry prefixes, then a controlled
RNG-using selector on the shared reachable cache. This tests call sequencing,
not merely the first selector's boolean. Terrain/legality/scoring are fixtures.
"""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

def prefix(source):
    method = function(source, 'bool CvUnitAI::AI_pillageRange(')
    # Include the whole prelude, so moving an early return ahead of the
    # constructor cannot evade this sequence regression.
    start = method.index('{') + 1
    end = method.index('\n\tfor (CvReachablePlotSet::const_iterator', start)
    return method[start:end]

old = subprocess.check_output(['git', 'show', 'c609ad9d0:Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')
bad = subprocess.check_output(['git', 'show', 'ccb3ca235:Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')
current = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture = r'''
#include <hash_map>
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include "TargetDecisionDiagnostics.h"
#define PROFILE_FUNC()
struct CvPlot {};
struct Info {int id,depth;Info():id(0),depth(0){}Info(int i,int d):id(i),depth(d){}};
typedef stdext::hash_map<CvPlot*,Info> Map;
Map cache;int cachedRange=-1,side=0,stride=0;unsigned pointerBase=0;
int absolute(int x){return x<0?-x:x;}
void populate(int range){
 for(int depth=cachedRange+1;depth<=range;++depth)
  for(int y=-side;y<=side;++y)for(int x=-side;x<=side;++x)
   if(std::max(absolute(x),absolute(y))==depth){
    int id=(y+side)*(2*side+1)+x+side;
    cache.insert(std::make_pair((CvPlot*)(pointerBase+(id+1)*stride),Info(id,depth)));
   }
 cachedRange=std::max(cachedRange,range);
}
struct CvReachablePlotSet {
 CvReachablePlotSet(int,int,int range=-1){if(range>=0)Populate(range);}
 bool tryPopulateFromCache(int range){return cachedRange>=range;}
 void Populate(int range){populate(range);}
};
struct CvUnitAI {int getGroup()const{return 1;}int AI_searchRange(int r)const{return r;}bool legacy(int,int=0),rejected(int,int=0),updated(int,int=0);};
bool hasPotentialPillageTarget(const CvUnitAI&,int){return false;}
'''
for name, source in [('legacy', old), ('rejected', bad), ('updated', current)]:
    fixture += '\nbool CvUnitAI::%s(int iRange,int iBonusValueThreshold){\n%s\nreturn false;\n}\n' % (name, prefix(source))
fixture += r'''
struct Result {int range,entries,target,draws;unsigned seed;};
Result run(CvUnitAI& unit,int mode,int warm,int request,int safety){
 cache.clear();cachedRange=-1;if(warm>=0)populate(warm);
 bool answer=mode==0?unit.legacy(request):mode==1?unit.rejected(request):unit.updated(request);
 assert(!answer);Result result;result.range=cachedRange;result.entries=(int)cache.size();
 populate(safety);int best=-1;result.target=-1;result.draws=0;result.seed=31337;
 for(Map::const_iterator p=cache.begin();p!=cache.end();++p){
  if(p->second.depth>safety)continue;
  const int base=(p->second.id%9)*16;
  if(base+49<=best)continue;
  result.seed=result.seed*1103515245U+12345U;++result.draws;
  const int value=base+(int)(((result.seed>>16)&65535U)*50U/65536U);
  if(value>best){best=value;result.target=p->second.id;}
 }
 return result;
}
int main(){
 CvUnitAI unit;int checked=0,sideEffectDiffs=0,decisionDiffs=0;
 const int widths[]={8,12,20},strides[]={728,1152,2328},warms[]={-1,0,3,24},requests[]={4,12,24},safeties[]={1,3,5};
 for(int w=0;w<3;++w)for(int st=0;st<3;++st)for(int a=0;a<4;++a)for(int b=0;b<3;++b)for(int c=0;c<3;++c)for(int address=0;address<4;++address){
  side=widths[w];stride=strides[st];pointerBase=0x10002024U+address*4096;
  Result before=run(unit,0,warms[a],requests[b],safeties[c]);
  Result rejected=run(unit,1,warms[a],requests[b],safeties[c]);
  Result after=run(unit,2,warms[a],requests[b],safeties[c]);
  ++checked;if(before.range!=rejected.range||before.entries!=rejected.entries)++sideEffectDiffs;
  if(before.target!=rejected.target||before.seed!=rejected.seed||before.draws!=rejected.draws)++decisionDiffs;
  if(before.range!=after.range||before.entries!=after.entries||before.target!=after.target||before.seed!=after.seed||before.draws!=after.draws){
   printf("FAIL current prefix changes shared cache/later selector: warm=%d request=%d safety=%d oldRange=%d currentRange=%d oldEntries=%d currentEntries=%d\n",warms[a],requests[b],safeties[c],before.range,after.range,before.entries,after.entries);return 1;
  }
 }
 assert(sideEffectDiffs>0&&decisionDiffs>0);
 printf("PASS %d actual pillage-prefix/cache/RNG sequences; withdrawn prefix changes cache in %d and later target/RNG in %d cases; current prefix matches legacy\n",checked,sideEffectDiffs,decisionDiffs);
}
'''
compile_and_run(fixture, 'pillage_cache_sequence')
