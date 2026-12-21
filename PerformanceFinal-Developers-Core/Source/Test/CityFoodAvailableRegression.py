"""Check actual before/after citizen food selection and plot lookup counts."""

import subprocess

from NativeRegression import ROOT, compile_and_run, function


BASELINE = '11197d77a'
path = 'Sources/CvCityAI.cpp'
before = subprocess.check_output(['git', 'show', BASELINE + ':' + path], cwd=ROOT).decode('latin1')
after = (ROOT / path).read_text(encoding='latin1')
signature = 'bool CvCityAI::AI_foodAvailable('
potential = 'bool CvCityAI::AI_potentialPlot('
assert function(before, potential) == function(after, potential)

fixture = r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <functional>

#define PROFILE_FUNC()

enum { YIELD_FOOD, YIELD_PRODUCTION, YIELD_COMMERCE, NUM_CITY_PLOTS = 37,
       CITY_HOME_PLOT = 0, SKIP_CITY_HOME_PLOT = 1, SPECIALIST_COUNT = 4 };
typedef int SpecialistTypes;

struct CvCityAI;

struct CvPlot
{
    bool present;
    const CvCityAI* workingCity;
    short yields[3];

    const CvCityAI* getWorkingCity() const { return workingCity; }
    short* getYield() const { return const_cast<short*>(yields); }
    int getYield(int yield) const { return yields[yield]; }
};

struct SpecialistInfo
{
    int food;
    int getYieldChange(int yield) const { assert(yield == YIELD_FOOD); return food; }
};

struct Globals
{
    int foodPerPopulation;
    SpecialistInfo specialist[SPECIALIST_COUNT];

    int getFOOD_CONSUMPTION_PER_POPULATION() const { return foodPerPopulation; }
    int getNumSpecialistInfos() const { return SPECIALIST_COUNT; }
    const SpecialistInfo& getSpecialistInfo(SpecialistTypes type) const { return specialist[type]; }
} GC;

struct CvCityAI
{
    CvPlot plots[NUM_CITY_PLOTS];
    int radius, population, foodNeeded, expectedExtra;
    int freeSpecialistCount[SPECIALIST_COUNT];
    mutable int plotLookups;

    const CvPlot* getCityIndexPlot(int index) const
    {
        assert(index >= 0 && index < NUM_CITY_PLOTS);
        ++plotLookups;
        return plots[index].present ? &plots[index] : NULL;
    }

    int getNumCityPlots() const { return radius; }
    int getPopulation() const { return population; }
    int getFreeSpecialistCount(SpecialistTypes type) const { return freeSpecialistCount[type]; }

    int foodConsumption(bool ignoreAngry, int extra) const
    {
        assert(!ignoreAngry && extra == expectedExtra);
        return foodNeeded;
    }

    bool AI_potentialPlot(short* yields) const;
    bool AI_foodAvailableBefore(int extra) const;
    bool AI_foodAvailable(int extra) const;
};

ACTUAL_METHODS

unsigned seed = 1763521;
int next(int limit)
{
    seed = seed * 1664525u + 1013904223u;
    return (seed >> 8) % limit;
}

int expectedFood(CvCityAI& city, int extra)
{
    const CvPlot& home = city.plots[CITY_HOME_PLOT];
    int food = home.present ? home.yields[YIELD_FOOD] : 0;
    int values[NUM_CITY_PLOTS];
    int count = 0;
    for (int i = SKIP_CITY_HOME_PLOT; i < city.radius; ++i)
    {
        CvPlot& plot = city.plots[i];
        if (plot.present && plot.workingCity == &city && plot.yields[YIELD_FOOD] > 0
            && city.AI_potentialPlot(plot.yields))
        {
            values[count++] = plot.yields[YIELD_FOOD];
        }
    }
    std::sort(values, values + count);
    const int workers = std::min(std::max(0, city.population + extra), count);
    for (int i = count - workers; i < count; ++i) food += values[i];
    for (int i = 0; i < SPECIALIST_COUNT; ++i) food += GC.specialist[i].food * city.freeSpecialistCount[i];
    return food;
}

int main()
{
    const int radii[] = {9, 21, 37};
    int beforeLookups = 0;
    int afterLookups = 0;
    for (int i = 0; i < 12000; ++i)
    {
        CvCityAI city, neighbor;
        city.radius = radii[next(3)];
        city.population = next(55);
        city.expectedExtra = next(23) - 14;
        GC.foodPerPopulation = 1 + next(6);
        for (int p = 0; p < NUM_CITY_PLOTS; ++p)
        {
            CvPlot& plot = city.plots[p];
            plot.present = next(9) != 0;
            const int owner = next(5);
            plot.workingCity = owner < 3 ? &city : owner == 3 ? &neighbor : NULL;
            plot.yields[YIELD_FOOD] = next(12) - 3;
            plot.yields[YIELD_PRODUCTION] = next(5) - 1;
            plot.yields[YIELD_COMMERCE] = next(6) - 1;
        }
        for (int s = 0; s < SPECIALIST_COUNT; ++s)
        {
            city.freeSpecialistCount[s] = next(8);
            GC.specialist[s].food = next(10) - 4;
        }

        const int food = expectedFood(city, city.expectedExtra);
        for (int offset = 0; offset <= 1; ++offset)
        {
            city.foodNeeded = food + offset;
            city.plotLookups = 0;
            assert(city.AI_foodAvailableBefore(city.expectedExtra) == (offset == 0));
            const int oldLookups = city.plotLookups;
            beforeLookups += oldLookups;
            city.plotLookups = 0;
            assert(city.AI_foodAvailable(city.expectedExtra) == (offset == 0));
            assert(city.plotLookups <= oldLookups);
            afterLookups += city.plotLookups;
        }
    }
    assert(afterLookups < beforeLookups);
    printf("24,000 food threshold checks matched. Plot lookups %d -> %d.\n", beforeLookups, afterLookups);
    return 0;
}
'''

methods = '\n\n'.join((
    function(after, potential),
    function(before, signature).replace('AI_foodAvailable(', 'AI_foodAvailableBefore(', 1),
    function(after, signature),
))
compile_and_run(fixture.replace('ACTUAL_METHODS', methods), 'city_food_available')
