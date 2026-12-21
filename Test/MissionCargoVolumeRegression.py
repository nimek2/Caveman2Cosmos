"""Exercise the DLL's count and volume queries in both cache warm-up orders."""
import os
from pathlib import Path
import subprocess
import tempfile

sources = Path(__file__).resolve().parents[1] / 'Sources'
header = (sources / 'CvPlayerAI.h').read_text(encoding='latin1')
player = (sources / 'CvPlayerAI.cpp').read_text(encoding='latin1')
start = header.index('struct MissionTargetInfo')
info = header[start:header.index('};', start) + 2]
start = player.index('int CvPlayerAI::AI_plotTargetMissionAIsInternal(')
queries = player[start:player.index('void CvPlayerAI::AI_noteMissionAITargetCountChange(', start)]

fixture = r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <vector>
#define foreach_(item, sequence) for (item : sequence)
#define PROFILE_FUNC()
#define FASSERT_NOT_NEGATIVE(n) assert((n) >= 0)
const int MAX_INT = INT_MAX, NO_MISSIONAI = -1;
typedef int MissionAITypes;
int stepDistance(int x, int, int target, int) { return std::abs(x - target); }
struct CvPlot {
    int x;
    int getX() const { return x; }
    int getY() const { return 0; }
};
struct CvSelectionGroup : CvPlot {
    int mission, count, volume;
    CvPlot* target;
    int AI_getMissionAIType() const { return mission; }
    const CvPlot* AI_getMissionAIPlot() const { return target; }
    int getNumUnits() const { return count; }
    int getNumUnitCargoVolumeTotal() const { return volume; }
};
//INFO
struct CvPlayerAI {
    typedef std::map<const CvPlot*, MissionTargetInfo> PlotMissionTargetMap;
    typedef std::map<int, PlotMissionTargetMap> MissionPlotTargetMap;
    mutable MissionPlotTargetMap m_missionTargetCache;
    std::vector<CvSelectionGroup*> roster;
    const std::vector<CvSelectionGroup*>& groups() const { return roster; }
    int AI_plotTargetMissionAIsInternal(const CvPlot*, int, int, int*) const;
    int AI_plotTargetMissionAIsInternalinCargoVolume(const CvPlot*, int, int, int*) const;
    int AI_plotTargetMissionAIs(const CvPlot*, int, const CvSelectionGroup*, int, int*) const;
    int AI_plotTargetMissionAIsinCargoVolume(const CvPlot*, int, const CvSelectionGroup*, int, int*) const;
};
//QUERIES
int main()
{
    int errors = 0;
    for (int first = 0; first < 2; ++first) {
        CvPlot city{10}, nearby{11};
        CvSelectionGroup a{{2}, 1, 2, 150, &city}, b{{7}, 1, 1, 25, &city};
        CvSelectionGroup c{{5}, 1, 1, 80, &nearby}, d{{4}, 2, 1, 60, &city};
        CvPlayerAI ai;
        ai.roster = {&a, &b, &c, &d};
        for (int i = 0; i < 2; ++i) {
            int closest;
            if (i == first)
                errors += ai.AI_plotTargetMissionAIs(&city, 1, NULL, 0, &closest) != 3;
            else
                errors += ai.AI_plotTargetMissionAIsinCargoVolume(&city, 1, NULL, 0, &closest) != 175;
            errors += closest != 3;
        }
        b.volume = 90;
        errors += ai.AI_plotTargetMissionAIsinCargoVolume(&city, 1, &a, 0, NULL) != 90;
        errors += ai.AI_plotTargetMissionAIsinCargoVolume(&city, 1, NULL, 0, NULL) != 240;
        errors += ai.AI_plotTargetMissionAIsinCargoVolume(&city, 1, NULL, 1, NULL) != 320;
        errors += ai.AI_plotTargetMissionAIsinCargoVolume(&city, NO_MISSIONAI, NULL, 0, NULL) != 300;
        b.target = &nearby;
        errors += ai.AI_plotTargetMissionAIsinCargoVolume(&city, 1, NULL, 0, NULL) != 150;
    }
    printf("Mission target mismatches %d / 18\n", errors);
    return errors != 0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    cpp = Path(tmp) / 'test.cpp'
    binary = Path(tmp) / 'test'
    cpp.write_text(fixture.replace('//INFO', info).replace('//QUERIES', queries))
    subprocess.run([os.getenv('CXX', 'g++'), '-std=c++17', '-O2', str(cpp),
                    '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
