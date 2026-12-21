"""Test real lazy transport filter; the rest of AI_load remains unchanged."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

helper=function((ROOT/'Sources/LoadTransportCandidate.h').read_text(), 'inline bool reachableLoadTransport(')
fixture=r'''
#include <cassert>
#include <cstdio>
#include <vector>
typedef int UnitAITypes;
namespace MoveCheck {enum {IgnoreLocation=1};}
static int floods=0,lookups=0,loadChecks=0;
struct CvPlot {bool reachable;};
struct CvUnit {CvPlot tile;bool loadable;int role;const CvPlot* plot()const{return &tile;}
 int AI_getUnitAIType()const{return role;}
 bool atPlot(const CvPlot*)const{return false;}
 bool canEnterPlot(const CvPlot*,int)const{return true;}
 bool canLoadOntoUnit(const CvUnit* other,const CvPlot*)const{++loadChecks;return other->loadable;}};
struct CvReachablePlotSet {bool ready;CvReachablePlotSet():ready(false){}void Populate(int){ready=true;++floods;}
 int find(const CvPlot* p){assert(ready);++lookups;return p->reachable?0:1;}int end()const{return 1;}};
'''+helper+r'''
static unsigned rng=31;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
int main(){
 CvUnit passenger;long oldFloods=0,newFloods=0,oldLookups=0,newLookups=0;
 for(int trial=0;trial<12000;++trial){
  std::vector<CvUnit> transports(64);for(int i=0;i<64;++i){transports[i].loadable=rnd(trial%2?100:2)==0;transports[i].tile.reachable=rnd(3)!=0;transports[i].role=trial%4?rnd(5):9;}
  floods=lookups=0;CvReachablePlotSet old;old.Populate(3);std::vector<int> before;
  for(int i=0;i<64;++i)if(old.find(transports[i].plot())!=old.end()&&passenger.canLoadOntoUnit(&transports[i],transports[i].plot())&&transports[i].role==2)before.push_back(i);
  oldFloods+=floods;oldLookups+=lookups;
  floods=lookups=0;CvReachablePlotSet updated;bool ready=false;std::vector<int> after;
  for(int i=0;i<64;++i)if(reachableLoadTransport(&passenger,&transports[i],updated,3,ready,2))after.push_back(i);
  newFloods+=floods;newLookups+=lookups;assert(before==after);
 }
 CvUnit empty;empty.loadable=false;empty.role=2;CvReachablePlotSet none;bool ready=false;floods=lookups=0;
 assert(!reachableLoadTransport(&passenger,&empty,none,3,ready,2)&&floods==0&&lookups==0&&!ready);
 empty.loadable=true;empty.role=9;loadChecks=0;
 assert(!reachableLoadTransport(&passenger,&empty,none,3,ready,2)&&loadChecks==0&&floods==0&&!ready);
 printf("PASS 768000 actual candidate checks, same order and reachable load options; no flood without a transport\n");
 printf("Floods %ld -> %ld; membership queries %ld -> %ld; no persistent cache\n",oldFloods,newFloods,oldLookups,newLookups);
}
'''

if __name__=='__main__':
    source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
    current=function(source,'bool CvUnitAI::AI_load(')
    # Normalize the separately tested cargo-gate and strict-score preflight before
    # checking that the original reachability-helper transformation is intact.
    if 'const int cargoPenalty' in current:
        a=current.index('const int cargoPenalty')
        b=current.index('{',a)
        current=current[:a]+'if (atPlot(pLoopUnit->plot()) || generatePath(pLoopUnit->plot(), iFlags, true, &iPathTurns, iMaxPath))\n'+'\t'*13+current[b:]
        current=current.replace('if (pLoopUnit->AI_getUnitAIType() == eUnitAI && canLoadOntoUnit(pLoopUnit, pLoopUnit->plot()))',
            'if (reachableLoadTransport(this, pLoopUnit, plotSet, iMaxPath, reachabilityReady, eUnitAI))',1)
        current=current.replace('const int score = cargoPenalty + iPathTurns;',
            'const int score = std::max(0, iCurrentGroupSize - iCargoSpaceAvailable) * 5 + iPathTurns;',1)
    current=current.replace('GET_PLAYER(getOwner()).getUnitsByAIRole(eUnitAI)', 'GET_PLAYER(getOwner()).units()')
    current=current.replace('\n\t\t\t// Scores are non-negative and ties keep the first transport. Once\n\t\t\t// a zero-score rendezvous exists, no remaining ship can improve it.\n\t\t\tif (bestTransportUnitScore == 0) continue;\n', '')
    current=current.replace('\tLoadReservationCounts loadReservations(GET_PLAYER(getOwner()), getGroup(), aeLoadMissionAI, iLoadMissionAICount, GC.getGame().isOption(GAMEOPTION_COMBAT_SIZE_MATTERS));\n\n', '')
    current=current.replace('loadReservations.reservedSpace(pLoopUnit)', 'GET_PLAYER(getOwner()).AI_unitTargetMissionAIs(pLoopUnit, aeLoadMissionAI, iLoadMissionAICount, getGroup(), -1, true)', 1)
    current=current.replace('loadReservations.reservedSpace(pLoopUnit)', 'GET_PLAYER(getOwner()).AI_unitTargetMissionAIs(pLoopUnit, aeLoadMissionAI, iLoadMissionAICount, getGroup())', 1)
    restored=current.replace('CvReachablePlotSet plotSet(getGroup(), iFlags);\n\t\tbool reachabilityReady = false;',
                             'CvReachablePlotSet plotSet(getGroup(), iFlags, iMaxPath);')
    restored=restored.replace('reachableLoadTransport(this, pLoopUnit, plotSet, iMaxPath, reachabilityReady, eUnitAI)',
        'plotSet.find(pLoopUnit->plot()) != plotSet.end()\n\t\t\t\t&& canLoadOntoUnit(pLoopUnit, pLoopUnit->plot())')
    # The separately tested mission-completion contract intentionally changes
    # the dispatch tail, not candidate ranking or reachability selection.
    if '// Reaching a transport' in restored:
        a=restored.index('\t\t\t\t// Reaching a transport')
        b=restored.index('\t\t\t\tif (!bMoved && pOtherGroup != NULL)',a)
        restored=restored[:a]+restored[b:]
    old=subprocess.check_output(['git','show','2e6b9b7e0:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
    assert restored==function(old,'bool CvUnitAI::AI_load('), 'Only reachability preflight may change'
    compile_and_run(fixture,'load_transport_candidate')
