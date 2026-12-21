"""Compile the production attack path cache and test its decision boundary."""
from NativeRegression import ROOT, function, compile_and_run

source = (ROOT / "Sources/CvUnitAI.cpp").read_text(encoding="latin1")
memo = function(source, "struct AssaultAttackPaths")
fixture = r'''
#include <cassert>
#include <cstdio>
#include <map>
#include "StagingPathSearch.h"

struct CvPlot {
    int x, y;
    int getX() const { return x; }
    int getY() const { return y; }
};
struct CvSelectionGroup {
    int moves, units;
    mutable int calls;
    mutable bool success, exhaust;
    CvPlot* end;
    int movesLeft() const { return moves; }
    int getNumUnits() const { return units; }
    CvPlot* getPathEndTurnPlot() const { return end; }
    bool generatePath(const CvPlot*, const CvPlot*, int flags, bool reuse, int*,
                      int range, int, PathWorkBudget* budget) const {
        assert(flags == 0 && reuse && (range == 1 || range == 2));
        ++calls;
        if (exhaust) {
            assert(budget->stop(budget->nodes, 0));
            return false;
        }
        budget->consume(10, 20);
        return success;
    }
};
struct CvUnit {
    CvPlot* tile;
    CvSelectionGroup* group;
    const CvPlot* plot() const { return tile; }
    const CvSelectionGroup* getGroup() const { return group; }
};
struct Map { int plotNum(int x, int y) const { return x + 10*y; } };
struct Game { int slice; int getTurnSlice() const { return slice; } };
struct Globals {
    Game game;
    Map map;
    const Game& getGame() const { return game; }
    const Map& getMap() const { return map; }
} GC;
namespace UnitTravelConnectivity {
    bool connected = true;
    bool landUnitCanReach(const CvUnit*, const CvPlot*, bool) { return connected; }
}
namespace ContractTravel {
    bool reachable = true;
    bool mayArrive(const CvUnit*, const CvPlot*, int) { return reachable; }
}
PRODUCTION;

int main() {
    CvPlot origin = {0, 0}, target = {1, 0}, other = {1, 1}, third = {2, 0};
    CvSelectionGroup group = {100, 2, 0, true, false, &target};
    CvUnit unit = {&origin, &group};
    GC.game.slice = 1;
    AssaultAttackPaths memo;
    assert(memo.endTurnPlot(&unit, &target, 1) == &target);
    assert(memo.endTurnPlot(&unit, &target, 1) == &target && group.calls == 1);
    group.success = false;
    assert(memo.endTurnPlot(&unit, &other, 1) == NULL);
    assert(memo.endTurnPlot(&unit, &other, 1) == NULL && group.calls == 2);
    assert(memo.endTurnPlot(&unit, &other, 2) == NULL && group.calls == 3);
    UnitTravelConnectivity::connected = false;
    assert(memo.endTurnPlot(&unit, &third, 1) == NULL && group.calls == 3);
    UnitTravelConnectivity::connected = true;
    ContractTravel::reachable = false;
    assert(memo.endTurnPlot(&unit, &third, 2) == NULL && group.calls == 3);
    ContractTravel::reachable = true;
    group.success = true;
    ++GC.game.slice;
    assert(memo.endTurnPlot(&unit, &other, 1) == &target && group.calls == 4);
    --group.moves;
    assert(memo.endTurnPlot(&unit, &other, 1) == &target && group.calls == 5);
    ++group.units;
    assert(memo.endTurnPlot(&unit, &other, 1) == &target && group.calls == 6);
    unit.tile = &target;
    assert(memo.endTurnPlot(&unit, &other, 1) == &target && group.calls == 7);
    group.exhaust = true;
    assert(memo.endTurnPlot(&unit, &third, 1) == NULL && group.calls == 8);
    group.exhaust = false;
    assert(memo.endTurnPlot(&unit, &third, 1) == NULL && group.calls == 8);
    assert(memo.endTurnPlot(&unit, &other, 1) == &target && group.calls == 8);
    assert(memo.endTurnPlot(&unit, &third, 2) == &target && group.calls == 9);
    AssaultAttackPaths nextDecision;
    assert(nextDecision.endTurnPlot(&unit, &third, 1) == &target && group.calls == 10);
    puts("PASS native local attack memo, physical and ETA filters, separate defense budget and retry");
}
'''.replace("PRODUCTION", memo)
compile_and_run(fixture, "assault_routes")
