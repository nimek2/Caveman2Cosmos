#include "CvGameCoreDLL.h"
#include "TradeNetworkViews.h"
#include "CvCity.h"
#include "CvGameAI.h"
#include "CvMap.h"
#include "CvPlayerAI.h"
#include "CvPlot.h"

namespace TradeNetworkViews
{
namespace
{
    // Applying bonuses can trigger corporation/building effects which query
    // bonuses again. Publish all city counts before processing those effects.
    bool applying = false;
    struct AppliedRevision
    {
        const CvMap* map;
        unsigned __int64 revision;
        AppliedRevision() : map(NULL), revision(0) {}
    };
    AppliedRevision applied[NUM_MAPS][MAX_PLAYERS];
}

void refreshEconomicViews(PlayerTypes observer)
{
    if (applying || isPolicyChangeInProgress() || observer == NO_PLAYER || !CvPlayerAI::areStaticsInitialized()
        || !GC.getGame().isFinalInitialized() || CvPlot::isPlotGroupRecalculationDeferred()) return;
    CvPlayer& player = GET_PLAYER(observer);
    if (player.isPlotGroupCalculationInhibited()) return;
    CvMap& map = GC.getMap();
    AppliedRevision& previous = applied[map.getType()][observer];
    const unsigned __int64 revision = bonusRevision(map.getType());
    if (previous.map == &map && previous.revision == revision) return;

    applying = true;
    previous.map = &map;
    previous.revision = revision;
    std::vector<CvCity*> cities;
    std::vector<std::vector<int> > counts;
    foreach_(CvCity* city, player.cities())
    {
        cities.push_back(city);
        counts.push_back(std::vector<int>());
        nativeBonuses(observer, city->plot(), counts.back());
        city->startDeferredBonusProcessing();
    }
    for (size_t i = 0; i < cities.size(); ++i)
        cities[i]->applyTradeNetworkBonuses(counts[i]);
    for (size_t i = 0; i < cities.size(); ++i)
        cities[i]->endDeferredBonusProcessing();
    applying = false;
}

void refreshAllEconomicViews()
{
    if (applying || !CvPlayerAI::areStaticsInitialized() || !GC.getGame().isFinalInitialized()) return;
    for (int i = 0; i < MAX_PLAYERS; ++i)
        if (GET_PLAYER((PlayerTypes)i).isAlive()) refreshEconomicViews((PlayerTypes)i);
}

void refreshAllTradeRoutes()
{
    if (applying || !CvPlayerAI::areStaticsInitialized() || !GC.getGame().isFinalInitialized()
        || CvPlot::isPlotGroupRecalculationDeferred()) return;
    for (int i = 0; i < MAX_PLAYERS; ++i)
        if (GET_PLAYER((PlayerTypes)i).isAlive() && !GET_PLAYER((PlayerTypes)i).isPlotGroupCalculationInhibited())
            GET_PLAYER((PlayerTypes)i).updateTradeRoutes();
}
}
