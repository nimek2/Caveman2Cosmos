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
    PlayerTypes economicTurnOwner()
    {
        // Diagnostic override for the eager control. Ordinary games use the
        // tested policy: defer broadcasts, but keep explicit reads current.
        static const char* setting = getenv("C2C_ECONOMY_TURN_OWNER");
        static const bool enabled = !setting || atoi(setting) != 0;
        if (!enabled || !CvPlayerAI::areStaticsInitialized()
            || !GC.getGame().isFinalInitialized()
            || GC.getGame().isRecalculatingModifiers()
            || GC.getGame().isNetworkMultiPlayer()
            || GC.getGame().isSimultaneousTeamTurns()
            || GC.getGame().getNumGameTurnActive() != 1) return NO_PLAYER;

        // ActivePlayer is the view owner, not the civ taking its turn.
        static PlayerTypes cached = NO_PLAYER;
        if (cached != NO_PLAYER && GET_PLAYER(cached).isAlive()
            && GET_PLAYER(cached).isTurnActive()) return cached;
        for (int i = 0; i < MAX_PLAYERS; ++i)
        {
            const PlayerTypes owner = (PlayerTypes)i;
            if (GET_PLAYER(owner).isAlive() && GET_PLAYER(owner).isTurnActive())
            {
                cached = owner;
                return owner;
            }
        }
        cached = NO_PLAYER;
        return NO_PLAYER;
    }

    // Applying bonuses can trigger corporation/building effects which query
    // bonuses again. Publish all city counts before processing those effects.
    bool applying = false;
    int economicReadDepth = 0;
    unsigned __int64 economicReadScope = 0;
    int economicUpdateDepth[NUM_MAPS] = {};
    bool economicUpdatePending[NUM_MAPS] = {};
    struct AppliedRevision
    {
        const CvMap* map;
        unsigned __int64 revision;
        unsigned __int64 readScope, readRevision;
        AppliedRevision() : map(NULL), revision(0), readScope(0), readRevision(0) {}
    };
    AppliedRevision applied[NUM_MAPS][MAX_PLAYERS];
    unsigned __int64 accessRevisions[MAX_PLAYERS] = {};

    struct PublicationBuffers
    {
        std::vector<CvCity*> cities, changed;
        std::vector<std::vector<int> > counts;
    };

    PublicationBuffers& publicationBuffers()
    {
        // The applying guard prevents a callback from starting another
        // publication while these snapshots are in use. Keep row capacity
        // across players/maps, but never keep city references after callbacks.
        static PublicationBuffers buffers;
        return buffers;
    }

    void publishAllEconomicViews()
    {
        if (applying || !CvPlayerAI::areStaticsInitialized() || !GC.getGame().isFinalInitialized()) return;
        const PlayerTypes current = economicTurnOwner();
        for (int i = 0; i < MAX_PLAYERS; ++i)
            if ((current == NO_PLAYER || current == (PlayerTypes)i)
                && GET_PLAYER((PlayerTypes)i).isAlive()) refreshEconomicViews((PlayerTypes)i);
    }
}

unsigned __int64 bonusAccessRevision(PlayerTypes observer)
{
    return observer >= 0 && observer < MAX_PLAYERS ? accessRevisions[observer] : 0;
}

void invalidateBonusAccess(PlayerTypes observer)
{
    if (observer >= 0 && observer < MAX_PLAYERS) ++accessRevisions[observer];
}

unsigned __int64 validatedEconomicRevision(PlayerTypes observer)
{
    if (observer < 0 || observer >= MAX_PLAYERS) return 0;
    CvMap& map = GC.getMap();
    const AppliedRevision& previous = applied[map.getType()][observer];
    const unsigned __int64 revision = economicRevision();
    return previous.map == &map && previous.readRevision == revision ? revision : 0;
}

EconomicUpdateBatch::EconomicUpdateBatch(bool enabled) : map((MapTypes)0), active(false)
{
    if (enabled && CvPlayerAI::areStaticsInitialized() && GC.getGame().isFinalInitialized())
    {
        map = GC.getMap().getType();
        ++economicUpdateDepth[map];
        active = true;
    }
}

EconomicUpdateBatch::~EconomicUpdateBatch()
{
    if (active && --economicUpdateDepth[map] == 0 && economicUpdatePending[map])
    {
        // setCurrentMap flushes the old map before changing its identity.
        FAssert(GC.getMap().getType() == map);
        flushEconomicUpdates();
    }
}

void flushEconomicUpdates()
{
    if (applying || !CvPlayerAI::areStaticsInitialized() || !GC.getGame().isFinalInitialized()) return;
    const MapTypes map = GC.getMap().getType();
    if (!economicUpdatePending[map]) return;
    economicUpdatePending[map] = false;
    publishAllEconomicViews();
}

EconomicReadScope::EconomicReadScope()
{
    if (economicReadDepth++ == 0) ++economicReadScope;
}

EconomicReadScope::~EconomicReadScope()
{
    --economicReadDepth;
}

void refreshEconomicViews(PlayerTypes observer)
{
    if (observer >= 0 && observer < MAX_PLAYERS)
    {
        CvMap& map = GC.getMap();
        const AppliedRevision& previous = applied[map.getType()][observer];
        if (previous.map == &map && (economicReadDepth == 0 || previous.readScope == economicReadScope)
            && previous.readRevision == economicRevision()) return;
    }
    if (applying || isPolicyChangeInProgress() || observer == NO_PLAYER || !CvPlayerAI::areStaticsInitialized()
        || !GC.getGame().isFinalInitialized() || CvPlot::isPlotGroupRecalculationDeferred()) return;
    CvPlayer& player = GET_PLAYER(observer);
    if (player.isPlotGroupCalculationInhibited()) return;
    CvMap& map = GC.getMap();
    AppliedRevision& previous = applied[map.getType()][observer];
    const unsigned __int64 revision = observerBonusRevision(map.getType(), observer);
    const unsigned __int64 readRevision = economicRevision();
    if (previous.map == &map && previous.revision == revision)
    {
        // The observer is current even outside an AI read scope. Remember
        // that proof so subsequent city bonus reads can use their fast path.
        previous.readRevision = readRevision;
        if (economicReadDepth != 0)
        {
            previous.readScope = economicReadScope;
        }
        return;
    }

    applying = true;
    previous.map = &map;
    previous.revision = revision;
    PublicationBuffers& buffers = publicationBuffers();
    std::vector<CvCity*>& cities = buffers.cities;
    std::vector<CvCity*>& changed = buffers.changed;
    std::vector<std::vector<int> >& counts = buffers.counts;
    cities.clear();
    changed.clear();
    const size_t cityCount = player.getNumCities();
    cities.reserve(cityCount);
    changed.reserve(cityCount);
    counts.reserve(cityCount);
    foreach_(CvCity* city, player.cities())
    {
        cities.push_back(city);
        const std::vector<int>& current = nativeBonusView(observer, city->plot());
        if (!city->hasTradeNetworkBonusChanges(current)) continue;
        changed.push_back(city);
        const size_t row = changed.size() - 1;
        if (row == counts.size()) counts.push_back(std::vector<int>());
        // Own the snapshot before the next nativeBonusView or any callbacks.
        // Reuse each row's allocation instead of freeing the bonus array.
        counts[row].assign(current.begin(), current.end());
    }
    if (!changed.empty())
    {
        // A callback can change another, initially unchanged city. Preserve
        // all-city deferral and callback order whenever any counts change.
        for (size_t i = 0; i < cities.size(); ++i)
        {
            cities[i]->startDeferredBonusProcessing();
        }
        for (size_t i = 0; i < changed.size(); ++i)
            changed[i]->applyTradeNetworkBonuses(counts[i]);
        for (size_t i = 0; i < cities.size(); ++i)
            cities[i]->endDeferredBonusProcessing();
    }
    for (size_t i = 0; i < changed.size(); ++i) counts[i].clear();
    cities.clear();
    changed.clear();
    applying = false;
    // Bonus callbacks may mutate the network. Never validate a stale result.
    if (readRevision == economicRevision())
    {
        previous.readRevision = readRevision;
        if (economicReadDepth != 0) previous.readScope = economicReadScope;
    }
}

void refreshTeamEconomicViews(TeamTypes team)
{
    if (applying || !CvPlayerAI::areStaticsInitialized() || !GC.getGame().isFinalInitialized()) return;
    const MapTypes map = GC.getMap().getType();
    if (economicUpdateDepth[map] != 0)
    {
        economicUpdatePending[map] = true;
        return;
    }
    const PlayerTypes current = economicTurnOwner();
    for (int i = 0; i < MAX_PLAYERS; ++i)
        if ((current == NO_PLAYER || current == (PlayerTypes)i)
            && GET_PLAYER((PlayerTypes)i).isAliveAndTeam(team)) refreshEconomicViews((PlayerTypes)i);
}

void refreshAllEconomicViews()
{
    if (applying || !CvPlayerAI::areStaticsInitialized() || !GC.getGame().isFinalInitialized()) return;
    const MapTypes map = GC.getMap().getType();
    if (economicUpdateDepth[map] != 0)
    {
        economicUpdatePending[map] = true;
        return;
    }
    economicUpdatePending[map] = false;
    publishAllEconomicViews();
}

// During AI movement only partner assignment can wait. Connectivity and
// available bonuses still follow the ordinary economic publication rules.
static bool batchingRoutes = false;
static bool pendingRoutes[MAX_PLAYERS];

void beginRouteBatch()
{
    batchingRoutes = true;
}

bool queueNetworkRoutes(int player)
{
    if (!batchingRoutes || player < 0 || player >= MAX_PLAYERS) return false;
    pendingRoutes[player] = true;
    return true;
}

void refreshRoutesNow(int player)
{
    if (player >= 0 && player < MAX_PLAYERS) pendingRoutes[player] = false;
}

void reconcileRoutes()
{
    if (!batchingRoutes) return;
    batchingRoutes = false;
    for (int i = 0; i < MAX_PLAYERS; ++i)
    {
        if (!pendingRoutes[i]) continue;
        pendingRoutes[i] = false;
        CvPlayer& player = GET_PLAYER((PlayerTypes)i);
        if (player.isAlive()) player.updateTradeRoutes();
    }
}

void resetRoutes()
{
    batchingRoutes = false;
    std::fill(pendingRoutes, pendingRoutes + MAX_PLAYERS, false);
}

void refreshAllTradeRoutes()
{
    if (applying || !CvPlayerAI::areStaticsInitialized() || !GC.getGame().isFinalInitialized()
        || CvPlot::isPlotGroupRecalculationDeferred()) return;
    for (int i = 0; i < MAX_PLAYERS; ++i)
        if (GET_PLAYER((PlayerTypes)i).isAlive() && !GET_PLAYER((PlayerTypes)i).isPlotGroupCalculationInhibited())
            if (!queueNetworkRoutes(i)) GET_PLAYER((PlayerTypes)i).updateTradeRoutes();
}
}
