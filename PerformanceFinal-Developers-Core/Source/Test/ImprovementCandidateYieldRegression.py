"""Compare actual candidate yield loops for ordinary single-slot improvements."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

baseline = subprocess.check_output(
    ['git', 'show', 'cd03cc6a9:Sources/CvCityAI.cpp'], cwd=ROOT).decode('latin1')
current = (ROOT / 'Sources/CvCityAI.cpp').read_text(encoding='latin1')

def loop(source, name):
    end = source.index('// subtract existing plot value')
    start = source.rindex('for (int yieldCounter', 0, end)
    block = function(source[start:end], 'for (int yieldCounter')
    return ('void ' + name + '(const CvPlot* pPlot, PlotInfo* plotInfo, '
            'int ePotentialImprovement, bool bIgnoreFeature) {\n' + block + '\n}\n')

fixture = r'''
#include <cassert>
#include <cstdio>
typedef int YieldTypes;
enum { NUM_YIELD_TYPES=3, NO_IMPROVEMENT=-1 };
int getTeam() { return 0; }
int getOwner() { return 0; }
int calls = 0;
struct PlotInfo { int newYields[NUM_YIELD_TYPES]; };
struct CvPlot {
    int terrain, feature;
    int calculateNatureYield(int yield, int, bool ignore) const {
        return terrain - yield + (ignore ? 0 : feature);
    }
    int calculateImprovementYieldChange(int improvement, int yield, int, bool, bool) const {
        ++calls;
        return improvement == NO_IMPROVEMENT ? 0 : (improvement + yield) % 5 - 2;
    }
};
'''
fixture += loop(baseline, 'before') + loop(current, 'after')
fixture += r'''
int main() {
    int oldCalls=0, newCalls=0, cases=0;
    for (int terrain=0; terrain<20; ++terrain)
      for (int feature=-2; feature<8; ++feature)
        for (int improvement=-1; improvement<36; ++improvement)
          for (int ignore=0; ignore<2; ++ignore) {
            CvPlot plot={terrain,feature}; PlotInfo expected, actual;
            calls=0; before(&plot,&expected,improvement,ignore!=0); oldCalls+=calls;
            calls=0; after(&plot,&actual,improvement,ignore!=0); newCalls+=calls;
            for(int i=0;i<NUM_YIELD_TYPES;++i) assert(expected.newYields[i]==actual.newYields[i]);
            ++cases;
          }
    assert(newCalls<oldCalls);
    printf("PASS %d ordinary improvement yield choices; leaf calls %d -> %d\n",cases,oldCalls,newCalls);
}
'''
compile_and_run(fixture, 'improvement_candidate_yield')
