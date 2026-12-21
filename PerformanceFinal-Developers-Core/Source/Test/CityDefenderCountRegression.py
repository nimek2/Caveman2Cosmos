"""Threshold counts preserve both min-defender branches without a stale cache."""
from NativeRegression import ROOT, function, compile_and_run

source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
body=function(source,'bool CvUnitAI::AI_guardCityMinDefender(')
assert body.count('cityDefendersUpTo(')==2
assert 'iCityDefendersNeed + 1' in body
assert 'iDefendersHave < iDefendersNeed' in body
assert 'iDefendersHave += GET_PLAYER' in body
fixture=r'''
#include <vector>
#include <cstdio>
#include <cassert>
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int PlayerTypes;enum {UNITAI_CITY_DEFENSE=10};long visited;
struct CvUnit {bool dead;int owner,role;bool isDead()const{++visited;return dead;}int getOwner()const{return owner;}int AI_getUnitAIType()const{return role;}};
struct CvPlot {std::vector<const CvUnit*> all;const std::vector<const CvUnit*>& units()const{return all;}};
'''+(ROOT/'Sources/CityDefenderCount.h').read_text().replace('#pragma once','')+r'''
unsigned seed=7961;unsigned rnd(unsigned n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
int main(){long full=0,bounded=0;for(int trial=0;trial<50000;++trial){CvUnit units[300];CvPlot plot;int need=rnd(12),exact=0;unsigned n=rnd(300);
 for(unsigned i=0;i<n;++i){units[i].dead=rnd(9)==0;units[i].owner=rnd(3);units[i].role=rnd(3)==0?UNITAI_CITY_DEFENSE:4;plot.all.push_back(&units[i]);if(!units[i].dead&&units[i].owner==0&&units[i].role==UNITAI_CITY_DEFENSE)++exact;}
 visited=0;int current=cityDefendersUpTo(&plot,0,need+1);bounded+=visited;full+=n;assert((current-1<need)==(exact-1<need));
 visited=0;int candidate=cityDefendersUpTo(&plot,0,need);bounded+=visited;full+=n;assert((candidate<need)==(exact<need));if(candidate<need)assert(candidate==exact);
 // Live membership/role/death changes are immediately observed, with no invalidation.
 if(n){units[0].dead=false;units[0].owner=0;units[0].role=UNITAI_CITY_DEFENSE;}int now=0;for(unsigned j=0;j<n;++j)if(!units[j].dead&&units[j].owner==0&&units[j].role==UNITAI_CITY_DEFENSE)++now;assert(cityDefendersUpTo(&plot,0,301)==now);
 }printf("PASS 50000 live min-garrison contracts; visited units %ld -> %ld; no persistent bytes\n",full,bounded);}
'''
# Use the real range macro so that break exits the unit traversal.
fixture=fixture.replace('#include <vector>','#include <vector>\n#include <boost155/foreach.hpp>').replace('#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)','#define foreach_ BOOST_155_FOREACH')
import os,subprocess
from pathlib import Path
boost=ROOT/'Build/deps/Boost-1.55.0/include'
if not boost.exists():
    common=Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip())
    if not common.is_absolute():common=ROOT/common
    boost=common.resolve().parent/'Build/deps/Boost-1.55.0/include'
os.environ['INCLUDE']=str(boost)+os.pathsep+os.environ.get('INCLUDE','')
compile_and_run(fixture,'CityDefenderCountRegression')
