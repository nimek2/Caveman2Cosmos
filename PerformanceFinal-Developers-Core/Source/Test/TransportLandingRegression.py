"""Exercise the current targeted assault landing and sailing gates."""
from NativeRegression import ROOT, function, compile_and_run

source = (ROOT / 'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
start = source.index('const int assaultLandingRadius')
end = source.index('std::vector<AssaultLanding> assaultLandings', start)
landing = function(source, 'std::vector<AssaultLanding> assaultLandings(')
sailing = function(source, 'bool assaultShipCanLand(')
for old, new in (
    ('foreach_(const CvPlot* coast, target->rect(assaultLandingRadius, assaultLandingRadius))\n\t\t{',
     'const std::vector<const CvPlot*>& coastPlots = target->rect(assaultLandingRadius, assaultLandingRadius);\n'
     'for (size_t i = 0; i < coastPlots.size(); ++i) { const CvPlot* coast = coastPlots[i];'),
    ('foreach_(const CvPlot* water, coast->adjacent())\n\t\t\t{',
     'for (size_t i = 0; i < coast->adjacent().size(); ++i) { const CvPlot* water = coast->adjacent()[i];'),
    ('foreach_(const Approach& approach, approaches)\n\t\t\tresult.push_back(approach.second);',
     'for (std::map<int, AssaultLanding>::const_iterator i = approaches.begin(); i != approaches.end(); ++i)\n'
     'result.push_back(i->second);'),
):
    assert old in landing
    landing = landing.replace(old, new)
sailing = sailing.replace('foreach_(const AssaultLanding& landing, landings)\n\t\t{',
                          'for (size_t i = 0; i < landings.size(); ++i) { const AssaultLanding& landing = landings[i];')

fixture = r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <vector>
#include "StagingPathSearch.h"

struct CvPlot {
    int x, area, team, turns, movement;
    bool water, coast, visible, seaReachable;
    std::vector<const CvPlot*> surroundings, neighbors;
    int getX() const { return x; }
    int getY() const { return 0; }
    int getTeam() const { return team; }
    bool isCoastalLand() const { return coast; }
    bool isOwned() const { return team >= 0; }
    bool isRevealed(int, bool) const { return visible; }
    bool isWater() const { return water; }
    const std::vector<const CvPlot*>& rect(int x, int y) const {
        assert(x == 5 && y == 5); return surroundings;
    }
    const std::vector<const CvPlot*>& adjacent() const { return neighbors; }
};
int stepDistance(int x, int, int y, int) { return abs(x-y); }
struct Map {
    int plotNum(int x, int) const { return x; }
};
struct Globals {
    Map map;
    const Map& getMap() const { return map; }
} GC;
struct CvSelectionGroup {
    mutable std::vector<const CvPlot*> probes;
    int baseMoves() const { return 2; }
    bool generatePath(const CvPlot*, const CvPlot* dest, int flags, bool reuse, int* turns,
                      int maxTurns, int, PathWorkBudget* budget) const {
        assert(flags == 0 && reuse && maxTurns == 8 && budget->available());
        probes.push_back(dest);
        budget->consume(1, 1);
        *turns = dest->turns;
        return *turns <= maxTurns;
    }
};
struct CvUnit {
    CvSelectionGroup* group;
    const CvPlot* location;
    const CvPlot* plot() const { return location; }
    const CvSelectionGroup* getGroup() const { return group; }
    int getPathMovementRemaining() const { return group->probes.back()->movement; }
    int getTeam() const { return 0; }
    int getOwner() const { return 0; }
    bool isPotentialEnemy(int team, const CvPlot*) const { return team == 1; }
};
typedef CvUnit CvUnitAI;
namespace UnitTravelConnectivity {
    bool land(int, const CvPlot* a, const CvPlot* b, bool potential) {
        assert(potential); return a->area == b->area;
    }
    bool seaUnitCanReach(const CvUnit*, const CvPlot* water, bool potential) {
        assert(potential); return water->seaReachable;
    }
}
PRODUCTION

int main() {
    CvPlot target = {}, beach = {}, nearer = {}, wrongArea = {}, hidden = {}, neutral = {};
    CvPlot origin = {}, home = {}, water = {}, blocked = {}, inland = {};
    target.x = 22; target.area = 2;
    home.area = 1; origin.x = 8; origin.water = true;
    beach.x = 19; beach.area = 2; beach.team = 1; beach.coast = beach.visible = true;
    nearer = beach; nearer.x = 21;
    wrongArea = beach; wrongArea.area = 3;
    hidden = beach; hidden.visible = false;
    neutral = beach; neutral.team = 0;
    water.x = 18; water.water = water.seaReachable = true; water.turns = 8;
    blocked = water; blocked.x = 20; blocked.seaReachable = false;
    beach.neighbors.push_back(&water);
    nearer.neighbors.push_back(&water);
    nearer.neighbors.push_back(&blocked);
    nearer.neighbors.push_back(&inland);
    wrongArea.neighbors.push_back(&origin);
    hidden.neighbors.push_back(&origin);
    neutral.neighbors.push_back(&origin);
    target.surroundings.push_back(&beach);
    target.surroundings.push_back(&nearer);
    target.surroundings.push_back(&wrongArea);
    target.surroundings.push_back(&hidden);
    target.surroundings.push_back(&neutral);
    CvSelectionGroup group;
    const CvUnitAI passenger = {&group, &home};
    const CvUnit ship = {&group, &origin};
    assert(!UnitTravelConnectivity::land(0, &home, &target, true));
    const std::vector<AssaultLanding> landings = assaultLandings(&passenger, &target);
    assert(landings.size() == 2 && landings[0].water == &water && landings[0].march == 1);
    PathWorkBudget budget(10, 10);
    assert(assaultShipCanLand(&ship, landings, budget));
    assert(group.probes.size() == 1 && group.probes[0] == &water);
    water.movement = 1;
    assert(!assaultShipCanLand(&ship, landings, budget));
    water.turns = 7;
    assert(assaultShipCanLand(&ship, landings, budget));
    water.seaReachable = false;
    const size_t calls = group.probes.size();
    assert(!assaultShipCanLand(&ship, landings, budget) && group.probes.size() == calls);
    puts("PASS overseas inland objective, connected hostile coast, unique water approach, sailing reach and arrival checks");
}
'''
fixture = fixture.replace('PRODUCTION', source[start:end] + landing + '\n' + sailing)
compile_and_run(fixture, 'transport_landing')
