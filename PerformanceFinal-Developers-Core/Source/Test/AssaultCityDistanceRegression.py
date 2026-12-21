"""Exercise the production proximity cache and assault winner loop side by side."""
from NativeRegression import ROOT, compile_and_run, function

map_source = (ROOT / 'Sources/CvMap.cpp').read_text(encoding='latin1')
player_source = (ROOT / 'Sources/CvPlayerAI.cpp').read_text(encoding='latin1')
unit_source = (ROOT / 'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
storage = map_source[map_source.rindex('namespace\n{', 0, map_source.index('CITY_TARGET_DISTANCE_SLOTS')):
                     map_source.index('void CvMap::uninit()')]
score = function(player_source, 'int CvPlayerAI::AI_targetCityValue(')
proximity = score[score.index('int iCityPathDistance;'):score.index('iValue += iPlots + iSpecial;')]
picker = function(unit_source, 'CvCity* CvUnitAI::AI_pickTargetCity(')
winner_loop = function(picker, 'for (std::multimap<int, targetInfo>::const_iterator')

fixture = r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>

typedef int PlayerTypes;
struct CvPlot {
    int x, area, delay, travel;
    int getX() const { return x; }
    int getY() const { return 0; }
    int getNumVisiblePotentialEnemyDefenders(const void*) const { return 1; }
};
struct CvCity {
    const CvPlot* tile;
    const CvPlot* plot() const { return tile; }
    int getX() const { return tile->x; }
    int getY() const { return 0; }
    bool isVisible(int, bool) const { return false; }
};
int hits, searches, stepCalls, nearestCalls;
enum { CITY_TARGET_STEP_HITS, CITY_TARGET_STEP_SEARCHES };
#define AI_PERF_COUNT(kind, amount) ((kind == CITY_TARGET_STEP_HITS ? hits : searches) += amount)
#define PROFILE(name)
struct CvMap {
    CvPlot tiles[4100];
    CvCity cities[2][3];
    int numCities[2];
    CvMap() {
        for (int i = 0; i < 4100; ++i) {
            const CvPlot tile = {i, 0, 0, i % 9}; tiles[i] = tile;
        }
        numCities[0] = numCities[1] = 0;
    }
    const CvPlot* plot(int x, int) const { return &tiles[x]; }
    int plotNum(int x, int) const { return x; }
    int maxStepDistance() const { return 130; }
    const CvCity* findCity(int x, int, PlayerTypes player) const {
        ++nearestCalls;
        int best = 4100;
        const CvCity* nearest = NULL;
        for (int i = 0; i < numCities[player]; ++i) {
            const CvCity& city = cities[player][i];
            const int distance = abs(city.getX() - x);
            if (city.plot()->area == tiles[x].area && distance < best) {
                best = distance; nearest = &city;
            }
        }
        return nearest;
    }
    int calculatePathDistance(const CvPlot* a, const CvPlot* b) const {
        ++stepCalls;
        return b->delay == -1 ? -1 : abs(a->x - b->x) + a->delay + b->delay;
    }
    static void invalidateCityTargetDistances();
    bool cityTargetPathDistance(PlayerTypes, const CvPlot*, int&) const;
};
struct Globals {
    const CvMap* map;
    const CvMap& getMap() const { return *map; }
    int getBBAI_SKIP_BOMBARD_BASE_STACK_RATIO() const { return 100; }
} GC;
STORAGE
METHODS

int oldBonus(int player, const CvCity* city) {
    const CvMap& map = GC.getMap();
    const CvCity* nearest = map.findCity(city->getX(), city->getY(), player);
    if (!nearest) return 0;
    const int distance = map.calculatePathDistance(nearest->plot(), city->plot());
    return 30 * std::max(1, 2 * map.maxStepDistance() - distance)
        / std::max(1, 2 * map.maxStepDistance());
}
struct Scorer {
    int player;
    int getID() const { return player; }
    int bonus(const CvCity* pCity) const {
        int iSpecial = 0;
        PROXIMITY
        return iSpecial;
    }
};
struct PathWorkBudget { bool available() const { return true; } };
struct Group {
    int getNumUnits() const { return 20; }
    bool generatePath(const CvPlot*, const CvPlot* to, int, bool, int* turns,
                      int limit, int, PathWorkBudget*) const {
        *turns = to->travel; return *turns <= limit;
    }
    bool canBombard(const CvPlot*, bool) const { return false; }
};
struct Team { int AI_getOurPlotStrength(const CvPlot*,int,bool,bool,bool) const { return 100; } };
struct Player {
    int AI_getEnemyPlotStrength(const CvPlot*,int,bool,bool) const { return 0; }
    int AI_cityTargetUnitsByPath(const CvCity*,const Group*,int,int,PathWorkBudget*) const { return 0; }
};
Team GET_TEAM(int) { return Team(); }
Player GET_PLAYER(int) { return Player(); }
int stepDistance(int x, int, int y, int) { return abs(x-y); }
struct ReadOnlyUnitPathFilter {
    static bool path(const void*,const CvPlot*,int,int*,int,int&) { assert(false); return false; }
};
struct targetInfo { int iValue; CvCity* pCity; };
struct Army {
    Group group;
    const CvPlot* origin;
    int getX() const { return origin->x; }
    int getY() const { return 0; }
    int getTeam() const { return 0; }
    int getOwner() const { return 0; }
    bool isNPC() const { return false; }
    const CvPlot* plot() const { return origin; }
    const Group* getGroup() const { return &group; }
    CvCity* choose(const std::multimap<int, targetInfo>& possibleTargets) const {
        CvCity* pBestCity = NULL;
        int iBestValue = 0, iProbesLeft = 3, iPathLimit = 8, iFlags = 0, pathFeasibility = 0;
        const bool bBoundAssault = true;
        PathWorkBudget assaultBudget;
        PathWorkBudget* workBudget = &assaultBudget;
        WINNER_LOOP
        return pBestCity;
    }
};

int main() {
    CvMap world, other;
    GC.map = &world;
    world.numCities[0] = 2; world.numCities[1] = 1;
    world.cities[0][0].tile = world.plot(2, 0);
    world.cities[0][1].tile = world.plot(10, 0);
    world.cities[1][0].tile = world.plot(24, 0);
    world.tiles[2].delay = 11;  // Equal geographic distance to tile 6, different step cost.
    const Scorer attackers[2] = {{0}, {1}};
    Army army; army.origin = world.plot(10, 0);
    CvCity targets[24];
    for (int i = 0; i < 24; ++i) targets[i].tile = world.plot(i + 3, 0);

    int baselineSteps = 0, cachedSteps = 0;
    for (int batch = 0; batch < 240; ++batch) {
        // Model a newly founded/captured city, a terrain/feature change and an area split.
        world.numCities[0] = batch % 2 + 2;
        world.cities[0][2].tile = world.plot(7, 0);
        world.tiles[8].delay = batch % 3 ? 1 : -1;
        world.tiles[9].area = batch % 5 == 0 ? 1 : 0;
        world.invalidateCityTargetDistances();
        for (int j = 0; j < 20; ++j) {
            std::multimap<int, targetInfo> baseline, cached;
            const Scorer& attacker = attackers[j % 2];
            for (int i = 0; i < 24; ++i) {
                int before = stepCalls;
                const int distanceBonus = oldBonus(attacker.player, &targets[i]);
                baselineSteps += stepCalls - before;
                before = stepCalls;
                const int cachedBonus = attacker.bonus(&targets[i]);
                cachedSteps += stepCalls - before;
                assert(distanceBonus == cachedBonus);
                const int tactical = (i * 17 + j * 3 + batch) % 9;
                targetInfo old = {tactical + distanceBonus, &targets[i]};
                targetInfo now = {tactical + cachedBonus, &targets[i]};
                baseline.insert(std::make_pair(-old.iValue, old));
                cached.insert(std::make_pair(-now.iValue, now));
            }
            assert(army.choose(baseline) == army.choose(cached));
        }
    }
    assert(cachedSteps == searches && baselineSteps - cachedSteps == hits);
    printf("PASS 4800 assault choices, 115200 scores; step finder %d -> %d, avoided %d\n",
           baselineSteps, cachedSteps, hits);

    int result;
    world.invalidateCityTargetDistances();
    world.tiles[8].delay = -1;
    int before = stepCalls;
    assert(world.cityTargetPathDistance(0, world.plot(8, 0), result) && result == -1);
    assert(world.cityTargetPathDistance(0, world.plot(8, 0), result) && result == -1);
    assert(stepCalls == before + 1);
    // Same slot, distinct plot; also make sure a different active map cannot reuse it.
    world.invalidateCityTargetDistances();
    assert(world.cityTargetPathDistance(0, world.plot(0, 0), result));
    assert(world.cityTargetPathDistance(0, world.plot(4096, 0), result) && result > 4000);
    assert(world.cityTargetPathDistance(0, world.plot(0, 0), result) && result < 20);
    GC.map = &other;
    assert(!other.cityTargetPathDistance(0, other.plot(8, 0), result));
    other.numCities[0] = 1; other.cities[0][0].tile = other.plot(7, 0);
    assert(other.cityTargetPathDistance(0, other.plot(8, 0), result) && result == 1);
    assert(other.cityTargetPathDistance(0, world.plot(8, 0), result) && result == -1);
    puts("PASS failed routes, no friendly city, slot collisions, map identity and uncached foreign plot");
}
'''
methods = '\n'.join(function(map_source, signature) for signature in (
    'void CvMap::invalidateCityTargetDistances()', 'bool CvMap::cityTargetPathDistance('))
fixture = (fixture.replace('STORAGE', storage).replace('METHODS', methods)
           .replace('PROXIMITY', proximity).replace('WINNER_LOOP', winner_loop))
compile_and_run(fixture, 'assault_city_distance')
