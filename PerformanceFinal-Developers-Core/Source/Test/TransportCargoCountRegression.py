"""Compare direct cargo counts on shared tiles, including several carriers."""
from NativeRegression import ROOT, compile_and_run, function

units = (ROOT / 'Sources/CvUnit.cpp').read_text(encoding='latin1')
count = function(units, 'int CvUnit::getUnitAICargo(')
fixture = r'''
#include <cassert>
#include <cstdio>
#include <vector>
#define foreach_(decl, values) for (size_t i=0; i<(values).size(); ++i) for (bool once=true; once;) for (decl=(values)[i]; once; once=false)
typedef int UnitAITypes;
struct CvUnit;
struct CvPlot {
    std::vector<const CvUnit*> occupants;
    const std::vector<const CvUnit*>& units() const { return occupants; }
};
struct CvUnit {
    const CvPlot* tile;
    const CvUnit* transport;
    int role;
    bool carrying;
    const CvPlot* plot() const { return tile; }
    bool hasCargo() const { return carrying; }
    int AI_getUnitAIType() const { return role; }
    const CvUnit* getTransportUnit() const { return transport; }
    int getUnitAICargo(UnitAITypes) const;
};
PRODUCTION
int main() {
    CvPlot plot;
    CvUnit units[64] = {};
    int expected[5][7] = {};
    for (int i = 0; i < 64; ++i) {
        units[i].tile = &plot;
        units[i].role = i % 7;
        if (i > 5 && i % 5 < 4) {
            int ship = i % 5;
            units[i].transport = &units[ship];
            units[ship].carrying = true;
            ++expected[ship][units[i].role];
        }
        plot.occupants.push_back(&units[i]);
    }
    for (int ship = 0; ship < 5; ++ship)
        for (int role = 0; role < 7; ++role)
            assert(units[ship].getUnitAICargo(role) == expected[ship][role]);
    units[10].transport = &units[4];
    units[4].carrying = true;
    assert(units[0].getUnitAICargo(units[10].role) == expected[0][units[10].role] - 1);
    assert(units[4].getUnitAICargo(units[10].role) == 1);
    puts("PASS exact cargo counts by AI role, empty ships, mixed stacks and transfer");
}
'''
compile_and_run(fixture.replace('PRODUCTION', count), 'transport_cargo_count')
