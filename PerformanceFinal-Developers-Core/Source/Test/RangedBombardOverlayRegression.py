"""Compare bombard legality and verify the overlay refreshes across autoplay."""
from NativeRegression import ROOT, compile_and_run, function

source = (ROOT / 'Sources/CvUnit.cpp').read_text(encoding='latin1')
current = function(source, 'bool CvUnit::canBombardAtRanged(')
original = current.replace('isVisiblePotentialEnemyDefender(this)',
                           'getNumVisiblePotentialEnemyDefenders(this) > 0')
assert original != current

interface = (ROOT / 'Sources/CvGameInterface.cpp').read_text(encoding='latin1')
overlay = function(interface, 'if (GC.isDCM_RANGE_BOMBARD() && !player.isHumanDisabled())')
assert 'getSelectionList()->units()' in overlay
assert 'canBombardAtRanged(' in overlay and 'addColoredPlot(' in overlay
game = (ROOT / 'Sources/CvGame.cpp').read_text(encoding='latin1')
autoplay = function(game, 'void CvGame::setAIAutoPlay(')
refresh = function(autoplay, 'if (iPlayer == getActivePlayer() && bWasHumanDisabled !=')
assert 'setDirty(ColoredPlots_DIRTY_BIT, true)' in refresh

fixture = r'''
#include <cassert>
#include <cstdio>
#include <cstdlib>
struct CvUnit;
struct CvCity {
    bool bombardable;
    bool isBombardable(const CvUnit*) const { return bombardable; }
};
struct CvPlot {
    int x, team, defenders;
    bool owned, improvement, visible;
    mutable int visited;
    CvCity* city;
    int getX() const { return x; }
    int getY() const { return 0; }
    int getTeam() const { return team; }
    bool isOwned() const { return owned; }
    bool isImprovementDestructible() const { return improvement; }
    CvCity* getPlotCity() const { return city; }
    int getNumVisiblePotentialEnemyDefenders(const CvUnit*) const {
        if (!visible) return 0;
        visited += 32;
        return defenders;
    }
    bool isVisiblePotentialEnemyDefender(const CvUnit*) const {
        if (!visible) return false;
        visited += defenders ? 1 : 32;
        return defenders != 0;
    }
};
struct GameMap {
    CvPlot target;
    CvPlot* plot(int, int) { return &target; }
};
struct Globals {
    GameMap map;
    GameMap& getMap() { return map; }
} GC;
bool war;
bool atWar(int, int) { return war; }
int plotDistance(int x, int, int y, int) { return std::abs(x-y); }
struct CvUnit {
    bool ready;
    int range;
    bool canRBombard() const { return ready; }
    int getTeam() const { return 0; }
    int getDCMBombRange() const { return range; }
    bool canBombardAtRanged(const CvPlot*, int, int) const;
    bool reference(const CvPlot*, int, int) const;
};
ORIGINAL
CURRENT
int main() {
    CvCity city;
    CvUnit unit;
    CvPlot from = {0};
    CvPlot& target = GC.map.target;
    long oldVisits = 0, newVisits = 0;
    for (int mask = 0; mask < 1024; ++mask) {
        unit.ready = (mask & 1) != 0;
        unit.range = mask & 2 ? 2 : 1;
        target.x = 2;
        target.owned = (mask & 4) != 0;
        target.team = mask & 8 ? 0 : 1;
        war = (mask & 16) != 0;
        target.improvement = (mask & 32) != 0;
        target.city = mask & 64 ? &city : NULL;
        city.bombardable = (mask & 128) != 0;
        target.visible = (mask & 256) != 0;
        target.defenders = mask & 512 ? 32 : 0;
        target.visited = 0;
        const bool expected = unit.reference(&from, 2, 0);
        oldVisits += target.visited;
        target.visited = 0;
        assert(unit.canBombardAtRanged(&from, 2, 0) == expected);
        newVisits += target.visited;
    }
    assert(newVisits < oldVisits);
    printf("PASS 1024 bombard decisions; defender visits %ld -> %ld; autoplay overlay refresh verified\n",
           oldVisits, newVisits);
}
'''
compile_and_run(fixture.replace('ORIGINAL', original.replace('canBombardAtRanged', 'reference'))
                .replace('CURRENT', current), 'ranged_bombard_overlay')
