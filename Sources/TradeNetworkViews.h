#pragma once

#include "CvEnums.h"
#include <vector>

class CvPlot;
class CvPlotGroup;

// Ephemeral, observer-specific connectivity. Native saved plot-group records
// are not consulted and these views are never serialized.
namespace TradeNetworkViews
{
    const CvPlot* component(PlayerTypes observer, const CvPlot* plot);
    bool connected(PlayerTypes observer, const CvPlot* from, const CvPlot* to);
    bool nodeAllowed(PlayerTypes observer, const CvPlot& plot);
    bool edgeAllowed(PlayerTypes observer, const CvPlot& from, const CvPlot& to);
    bool directPartner(TeamTypes observer, TeamTypes partner);
    CvPlotGroup* logicalGroup(PlayerTypes observer, const CvPlot* plot);
    bool isLogicalGroup(const CvPlotGroup* group);
    int logicalBonus(const CvPlotGroup* group, BonusTypes bonus);
    int logicalNumCities(const CvPlotGroup* group);
    int logicalNumPlots(const CvPlotGroup* group);
    void nativeBonuses(PlayerTypes observer, const CvPlot* plot, std::vector<int>& result);
    // Borrowed only until the next network query/edit; copy changed rows before callbacks.
    const std::vector<int>& nativeBonusView(PlayerTypes observer, const CvPlot* plot);
    // Owned snapshot for repeated availability reads. Survives unchanged turns;
    // observer resource edits, a different source plot and map reset expire it.
    int availableBonus(PlayerTypes observer, const CvPlot* plot, BonusTypes bonus);
    void invalidateRevealedPlot(const CvPlot& plot, TeamTypes team);
    void refreshTeamEconomicViews(TeamTypes team);

    bool landConnectionAtTier(PlayerTypes observer, const CvPlot& from, const CvPlot& to, int tier);
    // Identity/change stamp of the existing observer/map/tier topology.
    // Resource payload edits and unchanged policy round-trips do not change it.
    unsigned __int64 landConnectionRevision(PlayerTypes observer, int tier = 1);
    int connectionTier(PlayerTypes observer, const CvPlot& from, const CvPlot& to, int maximumTier = 11);
    const CvPlot* connectedCity(PlayerTypes observer, const CvPlot& from, int tier = 1);

    // Profiles borrow only native capabilities of direct, peaceful partners.
    bool nativeRouteSupported(TeamTypes team, RouteTypes route);
    bool sharedRouteSupported(PlayerTypes observer, RouteTypes route);
    bool sharedRiverTrade(PlayerTypes observer);
    bool sharedTerrainTrade(PlayerTypes observer, TerrainTypes terrain);

    // Local changes expire complete affected components and their neighbors.
    // Broad policy changes expire labels but retain existing wrapper addresses.
    void invalidatePlot(const CvPlot& plot);
    void invalidateTeamPlot(const CvPlot& plot, TeamTypes team);
    // After a layer edit: retain native resources when a physical route remains;
    // expire only land thresholds crossed by either supported route layer.
    void invalidateRouteTiers(const CvPlot& plot, RouteTypes oldRoad, RouteTypes oldRail);
    void invalidateGroup(const CvPlotGroup* group);
    void invalidate(MapTypes map);
    void invalidateObserver(PlayerTypes observer);
    void invalidateAll();
    void invalidateBonuses(MapTypes map);
    void invalidateBonusPlot(const CvPlot& plot);
    unsigned __int64 bonusRevision(MapTypes map);
    unsigned __int64 observerBonusRevision(MapTypes map, PlayerTypes observer);
    // Technology/minting affect availability on every map, independently of connectivity.
    unsigned __int64 bonusAccessRevision(PlayerTypes observer);
    void invalidateBonusAccess(PlayerTypes observer);
    // Zero means no completed validation at the current map/change stamp.
    unsigned __int64 validatedEconomicRevision(PlayerTypes observer);
    // Cheap global change stamp; includes edits/resets on every map.
    unsigned __int64 economicRevision();
    // Only map/game teardown may release logical wrappers.
    void resetMap(MapTypes map);
    void resetAll();
    bool hasRailInfrastructure();
    const std::vector<RouteTypes>& existingLandRouteTypes();
    const std::vector<RouteTypes>& existingRoadRouteTypes();
    void routeLayersChanged(const CvPlot& plot, RouteTypes oldRoad, RouteTypes oldRail);

    // Defined by the economic integration, which owns final-init, deferral,
    // and reentrancy guards and applies city deltas through the native APIs.
    void refreshEconomicViews(PlayerTypes observer);
    void refreshAllEconomicViews();
    void refreshAllTradeRoutes();
    void beginRouteBatch();
    bool queueNetworkRoutes(int player);
    void refreshRoutesNow(int player);
    void reconcileRoutes();
    void resetRoutes();
    void beginPolicyChange();
    void endPolicyChange();
    bool isPolicyChangeInProgress();

    // Batch eager publication while bulk blockade edits keep invalidating
    // normally. Explicit refreshEconomicViews reads remain current.
    class EconomicUpdateBatch
    {
    public:
        explicit EconomicUpdateBatch(bool enabled = true);
        ~EconomicUpdateBatch();
    private:
        MapTypes map;
        bool active;
        EconomicUpdateBatch(const EconomicUpdateBatch&);
        EconomicUpdateBatch& operator=(const EconomicUpdateBatch&);
    };
    void flushEconomicUpdates(); // Before changing the active map.

    // Read-only AI decision scope. First use validates each map/player;
    // subsequent reads reuse that validation until the change stamp advances.
    class EconomicReadScope
    {
    public:
        EconomicReadScope();
        ~EconomicReadScope();
    private:
        EconomicReadScope(const EconomicReadScope&);
        EconomicReadScope& operator=(const EconomicReadScope&);
    };

    // Revelation changes only the observer team's graph. Publish at the same
    // boundary as PlotChange, without expiring other teams or duplicating edits.
    struct RevealedPlotChange
    {
        TeamTypes team;
        bool active;
        explicit RevealedPlotChange(TeamTypes observer) : team(observer), active(false) {}
        void changed(const CvPlot& plot) { invalidateRevealedPlot(plot, team); active = true; }
        ~RevealedPlotChange() { if (active) refreshTeamEconomicViews(team); }
    private:
        RevealedPlotChange(const RevealedPlotChange&);
        RevealedPlotChange& operator=(const RevealedPlotChange&);
    };

    struct PlotChange
    {
        const CvPlot& plot;
        bool active;
        explicit PlotChange(const CvPlot& changed, bool enabled = true) : plot(changed), active(enabled) { if (active) invalidatePlot(plot); }
        ~PlotChange()
        {
            if (active)
            {
                invalidatePlot(plot);
                // City health, yields and buildability also depend on bonus
                // processing; they must not wait for a getNumBonuses query.
                refreshAllEconomicViews();
            }
        }
    private:
        PlotChange(const PlotChange&);
        PlotChange& operator=(const PlotChange&);
    };
    // Blockade membership belongs to one observing team, not every network.
    struct TeamPlotChange
    {
        const CvPlot& plot;
        TeamTypes team;
        bool active;
        TeamPlotChange(const CvPlot& changed, TeamTypes affectedTeam, bool enabled)
            : plot(changed), team(affectedTeam), active(enabled)
        { if (active) invalidateTeamPlot(plot, team); }
        ~TeamPlotChange()
        {
            if (active) { invalidateTeamPlot(plot, team); refreshTeamEconomicViews(team); }
        }
    private:
        TeamPlotChange(const TeamPlotChange&);
        TeamPlotChange& operator=(const TeamPlotChange&);
    };
    struct PolicyChange
    {
        bool active;
        explicit PolicyChange(bool enabled = true) : active(enabled) { if (active) beginPolicyChange(); }
        void finish()
        {
            if (active) { active = false; endPolicyChange(); }
        }
        ~PolicyChange() { finish(); }
    private:
        PolicyChange(const PolicyChange&);
        PolicyChange& operator=(const PolicyChange&);
    };
}
