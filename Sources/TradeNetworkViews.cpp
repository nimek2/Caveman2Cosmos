#include "CvGameCoreDLL.h"
#include "TradeNetworkViews.h"
#include "CvBonusInfo.h"
#include "CvCity.h"
#include "CvGameAI.h"
#include "CvGlobals.h"
#include "CvInfos.h"
#include "CvMap.h"
#include "CvPlayerAI.h"
#include "CvPlot.h"
#include "CvPlotGroup.h"
#include "CvTeamAI.h"
#include <algorithm>
#include <map>
#include <set>

namespace
{
    typedef unsigned __int64 Revision;
    const int NoLabel = -1;
    const int PageSize = 32;

    struct CapabilityProfile
    {
        TeamTypes team;
        bool valid, river;
        std::vector<bool> providers, terrain, routes;
        std::vector<RouteTypes> roadFallback;
        CapabilityProfile() : team(NO_TEAM), valid(false), river(false) {}
    };
    struct NativeRouteProfile
    {
        std::vector<bool> routes;
    };
    struct LabelPage
    {
        std::vector<int> labels;
        int used;
        LabelPage() : labels(PageSize * PageSize, NoLabel), used(0) {}
    };
    struct ComponentData
    {
        typedef std::vector<std::pair<int, int> > Contribution;
        std::vector<int> members;
        std::vector<int> bonuses;
        std::map<int, Contribution> sources;
        std::set<int> dirtySources;
        Revision resources;
        int ownCities;
        const CvPlot* firstCity;
        const CvPlot* secondCity;
        ComponentData() : resources(0), ownCities(0), firstCity(NULL), secondCity(NULL) {}
    };
    struct ComponentCache
    {
        struct CityConnection
        {
            int from, to;
            Revision revision;
            CityConnection() : from(-1), to(-1), revision(0) {}
        };
        std::map<int, LabelPage> pages;
        std::map<int, ComponentData> components;
        std::set<int> pendingRoots;
        std::vector<CityConnection> cityConnections;
        Revision topologyRevision;
        ComponentCache() : topologyRevision(0) {}
    };
    struct ObserverCache
    {
        CapabilityProfile profile;
        // 0 is complete physical trade; 1..11 are land threshold views.
        std::map<int, ComponentCache> thresholds;
    };
    bool sameProfile(const CapabilityProfile& a, const CapabilityProfile& b)
    {
        return a.valid && b.valid && a.team == b.team && a.river == b.river
            && a.providers == b.providers && a.terrain == b.terrain && a.routes == b.routes;
    }
    void swapView(ObserverCache& a, ObserverCache& b)
    {
        std::swap(a.profile.team, b.profile.team);
        std::swap(a.profile.valid, b.profile.valid);
        std::swap(a.profile.river, b.profile.river);
        a.profile.providers.swap(b.profile.providers);
        a.profile.terrain.swap(b.profile.terrain);
        a.profile.routes.swap(b.profile.routes);
        a.profile.roadFallback.swap(b.profile.roadFallback);
        a.thresholds.swap(b.thresholds);
    }
    struct WrapperKey
    {
        int observer, seed;
        WrapperKey(int player, int root) : observer(player), seed(root) {}
        bool operator<(const WrapperKey& other) const
        {
            return observer < other.observer || (observer == other.observer && seed < other.seed);
        }
    };
    struct MapCache
    {
        struct Availability
        {
            const CvPlot* plot;
            Revision revision;
            std::vector<int> bonuses;
            Availability() : plot(NULL), revision(0) {}
        };
        std::map<int, ObserverCache> observers;
        // Keep one alternate political connectivity result per observer.
        // Relation changes switch profiles; real plot edits invalidate the
        // affected components in active, parked and alternate views alike.
        std::map<int, ObserverCache> alternate, policyPrevious;
        std::map<WrapperKey, CvPlotGroup*> wrappers;
        Revision resources;
        bool inventoryReady, inventoryDirty, roadInventoryReady, roadInventoryDirty, hasRails;
        Revision observerResources[MAX_PLAYERS];
        Availability availability[MAX_PLAYERS];
        std::vector<int> routeCounts, roadCounts;
        std::vector<RouteTypes> existingRoutes, existingRoads;
        MapCache() : resources(0), inventoryReady(false), inventoryDirty(false),
            roadInventoryReady(false), roadInventoryDirty(false), hasRails(false)
        { std::fill_n(observerResources, MAX_PLAYERS, (Revision)0); }
    };
    struct WrapperDescription
    {
        MapTypes map;
        PlayerTypes observer;
        int seed;
        WrapperDescription(MapTypes whichMap, PlayerTypes player, int root)
            : map(whichMap), observer(player), seed(root) {}
    };
    struct ViewStore
    {
        std::map<int, MapCache> maps;
        std::map<const CvPlotGroup*, WrapperDescription> descriptions;
        std::map<int, NativeRouteProfile> nativeRoutes;
        Revision nextRevision, nextTopologyRevision;
        int nextWrapper;
        ViewStore() : nextRevision(0), nextTopologyRevision(0), nextWrapper(-2) {}
    };

    // Deliberately not destroyed after the engine globals; resetAll is the
    // explicit lifecycle boundary and resetMap releases its wrapper objects.
    ViewStore& store() { static ViewStore* views = new ViewStore; return *views; }
    void buildRoadFallback(const std::vector<bool>& allowed, std::vector<RouteTypes>& fallback)
    {
        fallback.assign(GC.getNumRouteInfos(), NO_ROUTE);
        for (int physical = 0; physical < GC.getNumRouteInfos(); ++physical)
        {
            if (GC.getRouteInfo((RouteTypes)physical).isRailInfrastructure()) continue;
            if (allowed[physical]) { fallback[physical] = (RouteTypes)physical; continue; }
            int value = -1;
            for (int candidate = 0; candidate < GC.getNumRouteInfos(); ++candidate)
                if (allowed[candidate] && !GC.getRouteInfo((RouteTypes)candidate).isRailInfrastructure()
                    && GC.getRouteInfo((RouteTypes)candidate).getValue() <= GC.getRouteInfo((RouteTypes)physical).getValue()
                    && GC.getRouteInfo((RouteTypes)candidate).getValue() > value)
                {
                    value = GC.getRouteInfo((RouteTypes)candidate).getValue();
                    fallback[physical] = (RouteTypes)candidate;
                }
        }
    }
    NativeRouteProfile& nativeRoutes(TeamTypes team)
    {
        NativeRouteProfile& profile = store().nativeRoutes[(int)team];
        if (profile.routes.size() == (size_t)GC.getNumRouteInfos()) return profile;
        profile.routes.assign(GC.getNumRouteInfos(), false);
        std::vector<bool> defined(GC.getNumRouteInfos(), false);
        const std::vector<BuildTypes>& builds = GC.getRouteBuildTypes();
        for (size_t i = 0; i < builds.size(); ++i)
        {
            const CvBuildInfo& build = GC.getBuildInfo(builds[i]);
            const int route = build.getRoute();
            if (route < 0 || route >= GC.getNumRouteInfos()) continue;
            defined[route] = true;
            if (build.getTechPrereq() == NO_TECH || GET_TEAM(team).isHasTech(build.getTechPrereq())) profile.routes[route] = true;
        }
        for (int route = 0; route < GC.getNumRouteInfos(); ++route)
            if (!defined[route]) profile.routes[route] = true;
        return profile;
    }
    MapCache& mapCache(MapTypes map)
    {
        MapCache& cache = store().maps[(int)map];
        if (!cache.resources) cache.resources = ++store().nextRevision;
        return cache;
    }
    bool validObserver(PlayerTypes observer)
    {
        return observer >= 0 && observer < MAX_PLAYERS && CvPlayerAI::areStaticsInitialized()
            && GET_PLAYER(observer).getTeam() != NO_TEAM;
    }
    bool physicalRoute(const CvPlot& plot)
    {
        return plot.getRoadRouteType() != NO_ROUTE || plot.getRailRouteType() != NO_ROUTE;
    }
    void buildProfile(PlayerTypes observer, CapabilityProfile& profile)
    {
        profile.team = GET_PLAYER(observer).getTeam();
        profile.providers.assign(MAX_TEAMS, false);
        profile.terrain.assign(GC.getNumTerrainInfos(), false);
        profile.routes.assign(GC.getNumRouteInfos(), false);
        profile.river = false;
        for (int t = 0; t < MAX_TEAMS; ++t)
        {
            const TeamTypes provider = (TeamTypes)t;
            if (provider != profile.team && !TradeNetworkViews::directPartner(profile.team, provider)) continue;
            profile.providers[t] = true;
            const CvTeam& team = GET_TEAM(provider);
            profile.river = profile.river || team.isRiverTrade();
            for (int terrain = 0; terrain < GC.getNumTerrainInfos(); ++terrain)
                if (team.isTerrainTrade((TerrainTypes)terrain)) profile.terrain[terrain] = true;
            for (int route = 0; route < GC.getNumRouteInfos(); ++route)
            {
                if (!TradeNetworkViews::nativeRouteSupported(provider, (RouteTypes)route)) continue;
                profile.routes[route] = true;
            }
        }
        buildRoadFallback(profile.routes, profile.roadFallback);
        profile.valid = true;
    }
    ObserverCache& observerCache(PlayerTypes observer)
    {
        ObserverCache& cache = mapCache(GC.getMap().getType()).observers[(int)observer];
        if (!cache.profile.valid) buildProfile(observer, cache.profile);
        return cache;
    }
    bool providerTerritory(const CapabilityProfile& profile, const CvPlot& plot)
    {
        const TeamTypes owner = plot.getTeam();
        return owner != NO_TEAM && owner >= 0 && owner < MAX_TEAMS && profile.providers[owner];
    }
    bool riverNetwork(const CapabilityProfile& profile, const CvPlot& plot)
    {
        return plot.isRiver() && (profile.river || providerTerritory(profile, plot));
    }
    bool terrainNetwork(const CapabilityProfile& profile, const CvPlot& plot)
    {
        const TerrainTypes terrain = plot.getTerrainType();
        return (terrain != NO_TERRAIN && profile.terrain[terrain])
            || (plot.isWater() && providerTerritory(profile, plot));
    }
    bool networkCity(const CapabilityProfile& profile, const CvPlot& plot)
    {
        return plot.getPlotCity() != NULL
            || (providerTerritory(profile, plot) && plot.isCity(true, plot.getTeam()))
            || plot.isCity(true, profile.team);
    }
    bool eligible(const CapabilityProfile& profile, const CvPlot& plot)
    {
        if (::atWar(profile.team, plot.getTeam()) || plot.getBlockadedCount(profile.team) > 0) return false;
        if (plot.isOwned() && !providerTerritory(profile, plot)) return false;
        if (!plot.isOwned() && !plot.isRevealed(profile.team, false)) return false;
        if (plot.isImpassable(profile.team) && !riverNetwork(profile, plot) && !physicalRoute(plot)) return false;
        return physicalRoute(plot) || riverNetwork(profile, plot) || terrainNetwork(profile, plot);
    }
    RouteTypes supportedRoute(const CapabilityProfile& profile, const CvPlot& plot)
    {
        RouteTypes best = NO_ROUTE;
        const RouteTypes road = plot.getRoadRouteType(), rail = plot.getRailRouteType();
        if (road != NO_ROUTE) best = profile.roadFallback[road];
        if (rail != NO_ROUTE && profile.routes[rail]
            && (best == NO_ROUTE || GC.getRouteInfo(rail).getValue() > GC.getRouteInfo(best).getValue())) best = rail;
        return best;
    }
    bool revealedEdge(const CapabilityProfile& profile, const CvPlot& from, const CvPlot& to)
    {
        // Both directional native predicates must accept the edge. Owned plots
        // do not require revelation unless an unowned endpoint is involved.
        return (from.isOwned() && to.isOwned())
            || (from.isRevealed(profile.team, false) && to.isRevealed(profile.team, false));
    }
    bool physicalEdge(const CapabilityProfile& profile, const CvPlot& from, const CvPlot& to)
    {
        if (!eligible(profile, from) || !eligible(profile, to) || !revealedEdge(profile, from, to)) return false;
        if (physicalRoute(from) && physicalRoute(to)) return true;
        const bool aTerrain = terrainNetwork(profile, from), bTerrain = terrainNetwork(profile, to);
        if (networkCity(profile, from) && bTerrain) return true;
        if (aTerrain && (networkCity(profile, to) || bTerrain)) return true;
        const bool aRiver = riverNetwork(profile, from), bRiver = riverNetwork(profile, to);
        if (aTerrain && bRiver && to.isRiverConnection(directionXY(&to, &from))) return true;
        if (aRiver && bTerrain && from.isRiverConnection(directionXY(&from, &to))) return true;
        return aRiver && bRiver
            && (from.isRiverConnection(directionXY(&from, &to)) || to.isRiverConnection(directionXY(&to, &from)));
    }
    int routeLayerTier(const CapabilityProfile& profile, RouteTypes physical, bool rail)
    {
        const RouteTypes route = physical == NO_ROUTE ? NO_ROUTE
            : rail ? (profile.routes[physical] ? physical : NO_ROUTE) : profile.roadFallback[physical];
        return route == NO_ROUTE ? 0 : std::max(1, std::min(11, GC.getRouteInfo(route).getValue()));
    }
    int layerTier(const CapabilityProfile& profile, const CvPlot& plot, bool rail)
    {
        if (networkCity(profile, plot)) return 11;
        return routeLayerTier(profile, rail ? plot.getRailRouteType() : plot.getRoadRouteType(), rail);
    }
    int landEdgeTier(const CapabilityProfile& profile, const CvPlot& from, const CvPlot& to)
    {
        if (from.isWater() || to.isWater() || !eligible(profile, from) || !eligible(profile, to)
            || !revealedEdge(profile, from, to)) return 0;
        // A threshold proof needs a continuous physical layer on this edge.
        // Taking the best endpoint independently could join a fast road to a
        // rail while neither layer actually supports that threshold end-to-end.
        int tier = std::max(std::min(layerTier(profile, from, false), layerTier(profile, to, false)),
            std::min(layerTier(profile, from, true), layerTier(profile, to, true)));
        const bool aTerrain = terrainNetwork(profile, from), bTerrain = terrainNetwork(profile, to);
        if ((networkCity(profile, from) && bTerrain)
            || (aTerrain && (networkCity(profile, to) || bTerrain))) tier = std::max(tier, 1);
        return tier;
    }
    bool thresholdNode(const CapabilityProfile& profile, const CvPlot& plot, int tier)
    {
        if (!eligible(profile, plot)) return false;
        if (!tier) return true;
        if (plot.isWater()) return false;
        if (networkCity(profile, plot)) return true;
        const RouteTypes route = supportedRoute(profile, plot);
        return (route != NO_ROUTE && std::max(1, std::min(11, GC.getRouteInfo(route).getValue())) >= tier)
            || (tier == 1 && terrainNetwork(profile, plot));
    }
    int pageKey(int index)
    {
        const int width = GC.getMap().getGridWidth();
        return (index % width) / PageSize + ((index / width) / PageSize) * ((width + PageSize - 1) / PageSize);
    }
    int pageOffset(int index)
    {
        const int width = GC.getMap().getGridWidth();
        return ((index / width) % PageSize) * PageSize + (index % width) % PageSize;
    }
    int label(const ComponentCache& cache, int index)
    {
        std::map<int, LabelPage>::const_iterator page = cache.pages.find(pageKey(index));
        return page == cache.pages.end() ? NoLabel : page->second.labels[pageOffset(index)];
    }
    void setLabel(ComponentCache& cache, int index, int value)
    {
        const int key = pageKey(index), offset = pageOffset(index);
        std::map<int, LabelPage>::iterator page = cache.pages.find(key);
        if (page == cache.pages.end())
        {
            if (value == NoLabel) return;
            page = cache.pages.insert(std::make_pair(key, LabelPage())).first;
        }
        const int old = page->second.labels[offset];
        if (old == NoLabel && value != NoLabel) ++page->second.used;
        if (old != NoLabel && value == NoLabel) --page->second.used;
        page->second.labels[offset] = value;
        if (!page->second.used) cache.pages.erase(page);
    }
    void eraseComponent(ComponentCache& cache, int root, bool advanceRevision = true)
    {
        std::map<int, ComponentData>::iterator component = cache.components.find(root);
        if (component == cache.components.end()) return;
        for (size_t i = 0; i < component->second.members.size(); ++i)
            setLabel(cache, component->second.members[i], NoLabel);
        cache.components.erase(component);
        if (advanceRevision) cache.topologyRevision = ++store().nextTopologyRevision;
    }
    void settleComponents(ComponentCache& cache)
    {
        // Invalidations revoke proofs immediately, but repeated edits share
        // one physical erase. Every component read settles before using labels.
        for (std::set<int>::const_iterator root = cache.pendingRoots.begin();
            root != cache.pendingRoots.end(); ++root) eraseComponent(cache, *root, false);
        cache.pendingRoots.clear();
    }
    bool eraseNearbyComponents(ObserverCache& view, PlayerTypes observer, const int* nearby, size_t count,
        unsigned int tierMask = ~0U)
    {
        // Geometry is observer/tier-specific. Expire every touched component,
        // but city bonus publication only depends on the complete trade view
        // (threshold 0). An untouched city's payload cannot change when a
        // disconnected component without any of this observer's cities edits.
        // A cold trade view and newly created/captured city stay conservative.
        bool cityBonusesChanged = (tierMask & 1U) && view.thresholds.find(0) == view.thresholds.end();
        for (size_t i = 0; (tierMask & 1U) && i < count; ++i)
        {
            const CvPlot* plot = GC.getMap().plotByIndex(nearby[i]);
            if (plot->getPlotCity() && plot->getOwner() == observer) cityBonusesChanged = true;
        }
        for (std::map<int, ComponentCache>::iterator threshold = view.thresholds.begin();
            threshold != view.thresholds.end(); ++threshold)
        {
            if (!(tierMask & (1U << threshold->first))) continue;
            int roots[NUM_DIRECTION_TYPES + 1];
            size_t rootCount = 0;
            for (size_t i = 0; i < count; ++i)
            {
                const int root = label(threshold->second, nearby[i]);
                if (root != NoLabel) roots[rootCount++] = root;
            }
            std::sort(roots, roots + rootCount);
            for (size_t i = 0; i < rootCount; ++i)
                if (i == 0 || roots[i] != roots[i - 1])
                {
                    std::map<int, ComponentData>::const_iterator component = threshold->second.components.find(roots[i]);
                    if (threshold->first == 0 && component != threshold->second.components.end()
                        && component->second.ownCities != 0) cityBonusesChanged = true;
                    if (threshold->second.pendingRoots.insert(roots[i]).second)
                        threshold->second.topologyRevision = ++store().nextTopologyRevision;
                }
        }
        return cityBonusesChanged;
    }
    void eraseChangedRouteTiers(ObserverCache& view, PlayerTypes observer, const CvPlot& plot,
        RouteTypes oldRoad, RouteTypes oldRail, const int* nearby, size_t count)
    {
        if (view.thresholds.empty() || networkCity(view.profile, plot)) return;
        const int oldRoadTier = routeLayerTier(view.profile, oldRoad, false);
        const int oldRailTier = routeLayerTier(view.profile, oldRail, true);
        const int newRoadTier = layerTier(view.profile, plot, false);
        const int newRailTier = layerTier(view.profile, plot, true);
        unsigned int changed = 0;
        for (int tier = 1; tier <= 11; ++tier)
            if ((oldRoadTier >= tier) != (newRoadTier >= tier)
                || (oldRailTier >= tier) != (newRailTier >= tier)) changed |= 1U << tier;
        if (changed) eraseNearbyComponents(view, observer, nearby, count, changed);
    }
    void expireBonusPayloads(ObserverCache& view)
    {
        std::map<int, ComponentCache>::iterator native = view.thresholds.find(0);
        if (native == view.thresholds.end()) return;
        for (std::map<int, ComponentData>::iterator c = native->second.components.begin(); c != native->second.components.end(); ++c)
            c->second.resources = 0;
    }
    void clearView(ObserverCache& view)
    {
        ObserverCache empty;
        swapView(view, empty);
    }
    ComponentData* ensureComponent(PlayerTypes observer, const CvPlot* start, int tier, int* resultRoot)
    {
        if (resultRoot) *resultRoot = NoLabel;
        if (!validObserver(observer) || !start || tier < 0 || tier > 11) return NULL;
        const CvMap& map = GC.getMap();
        const int index = map.plotIndexIfOwned(start);
        if (index < 0) return NULL;
        ObserverCache& view = observerCache(observer);
        std::map<int, ComponentCache>::iterator existing = view.thresholds.find(tier);
        if (existing != view.thresholds.end()) settleComponents(existing->second);
        if (!thresholdNode(view.profile, *start, tier)) return NULL;
        ComponentCache& cache = view.thresholds[tier];
        const int known = label(cache, index);
        if (known != NoLabel)
        {
            std::map<int, ComponentData>::iterator found = cache.components.find(known);
            if (found != cache.components.end())
            {
                if (resultRoot) *resultRoot = known;
                return &found->second;
            }
        }
        std::vector<int> pending(1, index);
        setLabel(cache, index, index);
        int root = index;
        for (size_t at = 0; at < pending.size(); ++at)
        {
            const CvPlot* plot = map.plotByIndex(pending[at]);
            root = std::min(root, pending[at]);
            foreach_(const CvPlot* next, plot->adjacent())
            {
                const int neighbor = map.plotIndexIfOwned(next);
                if (neighbor < 0) continue;
                const int previous = label(cache, neighbor);
                if (previous == index) continue;
                // This flood already reached a member carrying its seed label.
                // Only unresolved edges need the live topology predicates.
                if (!thresholdNode(view.profile, *next, tier)) continue;
                if (tier ? landEdgeTier(view.profile, *plot, *next) < tier : !physicalEdge(view.profile, *plot, *next)) continue;
                if (previous != NoLabel)
                {
                    // Normally local invalidation has already expired both
                    // sides of a new edge. Absorb a retained complete side too.
                    std::map<int, ComponentData>::iterator old = cache.components.find(previous);
                    if (old != cache.components.end())
                    {
                        std::vector<int> members;
                        members.swap(old->second.members);
                        cache.components.erase(old);
                        for (size_t i = 0; i < members.size(); ++i)
                        {
                            setLabel(cache, members[i], index);
                            pending.push_back(members[i]);
                        }
                        continue;
                    }
                }
                setLabel(cache, neighbor, index);
                pending.push_back(neighbor);
            }
        }
        ComponentData& data = cache.components[root];
        data.members.swap(pending);
        for (size_t i = 0; i < data.members.size(); ++i)
        {
            const int member = data.members[i];
            setLabel(cache, member, root);
            const CvPlot* plot = map.plotByIndex(member);
            if (plot->getPlotCity())
            {
                if (plot->getOwner() == observer) ++data.ownCities;
                if (plot->getTeam() == view.profile.team)
                {
                    if (!data.firstCity) data.firstCity = plot;
                    else if (!data.secondCity) data.secondCity = plot;
                }
            }
        }
        if (resultRoot) *resultRoot = root;
        return &data;
    }
    void changeBonus(ComponentData& data, int bonus, int change)
    {
        if (!change || bonus < 0 || bonus >= GC.getNumBonusInfos()) return;
        if (data.bonuses.empty()) data.bonuses.assign(GC.getNumBonusInfos(), 0);
        data.bonuses[bonus] += change;
    }
    void addContribution(ComponentData::Contribution& result, int bonus, int amount)
    {
        if (!amount) return;
        for (size_t i = 0; i < result.size(); ++i)
            if (result[i].first == bonus)
            {
                result[i].second += amount;
                if (!result[i].second) result.erase(result.begin() + i);
                return;
            }
        result.push_back(std::make_pair(bonus, amount));
    }
    void sourceContribution(PlayerTypes observer, const CvPlot& plot, ComponentData::Contribution& result)
    {
        result.clear();
        if (plot.getOwner() != observer) return;
        const CvPlayer& owner = GET_PLAYER(observer);
        const CvTeam& team = GET_TEAM(owner.getTeam());
        const CvCity* city = plot.getPlotCity();
        if (city)
            for (int bonus = 0; bonus < GC.getNumBonusInfos(); ++bonus)
            {
                if (!team.isBonusObsolete((BonusTypes)bonus)) addContribution(result, bonus, city->getFreeBonus((BonusTypes)bonus));
                if (city->isCapital())
                    addContribution(result, bonus, owner.getBonusImport((BonusTypes)bonus) - owner.getBonusExport((BonusTypes)bonus));
            }
        // Foreign transit never contributes its source payload. Extraction
        // and city trade restrictions remain the native owner's predicates.
        if (plot.isBonusExtracted()) addContribution(result, (int)plot.getBonusType(), 1);
    }
    void applyContribution(ComponentData& data, const ComponentData::Contribution& source, int sign)
    {
        for (size_t i = 0; i < source.size(); ++i) changeBonus(data, source[i].first, source[i].second * sign);
    }
    void ensureBonuses(PlayerTypes observer, ComponentData& data)
    {
        const Revision revision = mapCache(GC.getMap().getType()).resources;
        if (data.resources != 0 && data.dirtySources.empty()) return;
        ComponentData::Contribution contribution;
        if (data.resources == 0)
        {
            data.bonuses.clear();
            data.sources.clear();
            for (size_t i = 0; i < data.members.size(); ++i)
            {
                const CvPlot* plot = GC.getMap().plotByIndex(data.members[i]);
                sourceContribution(observer, *plot, contribution);
                if (!contribution.empty())
                {
                    applyContribution(data, contribution, 1);
                    data.sources.insert(std::make_pair(data.members[i], contribution));
                }
            }
        }
        else
            for (std::set<int>::const_iterator index = data.dirtySources.begin(); index != data.dirtySources.end(); ++index)
            {
                std::map<int, ComponentData::Contribution>::iterator old = data.sources.find(*index);
                if (old != data.sources.end())
                {
                    applyContribution(data, old->second, -1);
                    data.sources.erase(old);
                }
                sourceContribution(observer, *GC.getMap().plotByIndex(*index), contribution);
                if (!contribution.empty())
                {
                    applyContribution(data, contribution, 1);
                    data.sources.insert(std::make_pair(*index, contribution));
                }
            }
        data.dirtySources.clear();
        data.resources = revision;
    }
    ComponentData* wrapperComponent(const CvPlotGroup* group, PlayerTypes* observer)
    {
        std::map<const CvPlotGroup*, WrapperDescription>::const_iterator description = store().descriptions.find(group);
        if (description == store().descriptions.end() || description->second.map != GC.getMap().getType()) return NULL;
        *observer = description->second.observer;
        const int seed = description->second.seed;
        if (seed < 0 || seed >= GC.getMap().numPlots()) return NULL;
        return ensureComponent(*observer, GC.getMap().plotByIndex(seed), 0, NULL);
    }
}

namespace TradeNetworkViews
{
    namespace { int policyDepth = 0; }
    bool isPolicyChangeInProgress() { return policyDepth != 0; }
    void beginPolicyChange()
    {
        if (policyDepth++ != 0) return;
        // Queries inside the mutation must not use the pre-change policy.
        // Park its geometry rather than destroying every player's groups.
        store().nativeRoutes.clear();
        ++store().nextRevision;
        for (std::map<int, MapCache>::iterator m = store().maps.begin(); m != store().maps.end(); ++m)
            for (std::map<int, ObserverCache>::iterator o = m->second.observers.begin(); o != m->second.observers.end(); ++o)
                swapView(o->second, m->second.policyPrevious[o->first]);
    }
    void endPolicyChange()
    {
        if (--policyDepth == 0)
        {
            store().nativeRoutes.clear();
            for (std::map<int, MapCache>::iterator m = store().maps.begin(); m != store().maps.end(); ++m)
            {
                MapCache& cache = m->second;
                // Parked entries are normally also present in observers. A
                // broad invalidation inside the policy can remove both.
                for (std::map<int, ObserverCache>::iterator o = cache.observers.begin(); o != cache.observers.end(); ++o)
                {
                    const PlayerTypes player = (PlayerTypes)o->first;
                    if (!validObserver(player)) { clearView(o->second); continue; }
                    CapabilityProfile finalProfile;
                    buildProfile(player, finalProfile);
                    std::map<int, ObserverCache>::iterator previous = cache.policyPrevious.find(o->first);
                    if (previous != cache.policyPrevious.end() && sameProfile(previous->second.profile, finalProfile))
                    {
                        clearView(o->second);
                        swapView(o->second, previous->second);
                        continue;
                    }
                    ObserverCache& alternate = cache.alternate[o->first];
                    if (sameProfile(alternate.profile, finalProfile))
                    {
                        clearView(o->second);
                        swapView(o->second, alternate);
                        // Connectivity is reusable; supply may have changed
                        // while this political configuration was inactive.
                        expireBonusPayloads(o->second);
                    }
                    else
                    {
                        clearView(o->second);
                        o->second.profile = finalProfile;
                    }
                    clearView(alternate);
                    if (previous != cache.policyPrevious.end()) swapView(alternate, previous->second);
                    cache.resources = ++store().nextRevision;
                    cache.observerResources[o->first] = cache.resources;
                }
                cache.policyPrevious.clear();
            }
            refreshAllEconomicViews();
            refreshAllTradeRoutes();
        }
    }
    bool directPartner(TeamTypes observer, TeamTypes partner)
    {
        if (observer == NO_TEAM || partner == NO_TEAM) return false;
        if (observer == partner) return true;
        const CvTeam& own = GET_TEAM(observer);
        return GET_TEAM(partner).isAlive() && !own.isAtWar(partner)
            && (own.isFreeTrade(partner) || own.isFriendlyTerritory(partner));
    }
    bool nativeRouteSupported(TeamTypes team, RouteTypes route)
    {
        return team != NO_TEAM && route >= 0 && route < GC.getNumRouteInfos() && nativeRoutes(team).routes[route];
    }
    bool sharedRouteSupported(PlayerTypes observer, RouteTypes route)
    {
        return validObserver(observer) && route >= 0 && route < GC.getNumRouteInfos()
            && observerCache(observer).profile.routes[route];
    }
    bool sharedRiverTrade(PlayerTypes observer)
    {
        return validObserver(observer) && observerCache(observer).profile.river;
    }
    bool sharedTerrainTrade(PlayerTypes observer, TerrainTypes terrain)
    {
        return validObserver(observer) && terrain >= 0 && terrain < GC.getNumTerrainInfos()
            && observerCache(observer).profile.terrain[terrain];
    }
    bool nodeAllowed(PlayerTypes observer, const CvPlot& plot)
    {
        return validObserver(observer) && eligible(observerCache(observer).profile, plot);
    }
    bool edgeAllowed(PlayerTypes observer, const CvPlot& from, const CvPlot& to)
    {
        return validObserver(observer) && physicalEdge(observerCache(observer).profile, from, to);
    }
    const CvPlot* component(PlayerTypes observer, const CvPlot* plot)
    {
        int root;
        return ensureComponent(observer, plot, 0, &root) ? GC.getMap().plotByIndex(root) : NULL;
    }
    bool connected(PlayerTypes observer, const CvPlot* from, const CvPlot* to)
    {
        // Religion and trade repeatedly ask the same city pairs. Reuse a
        // positive proof in the existing physical topology cache, across
        // unchanged turns too. Negative queries retain the original path:
        // an isolated previously ineligible node need not have a label to
        // invalidate when it becomes connected.
        ComponentCache* cache = NULL;
        ObserverCache* view = NULL;
        int first = -1, second = -1;
        unsigned int slot = 0;
        if (from && to && from->getPlotCity() && to->getPlotCity()
            && validObserver(observer) && !isPolicyChangeInProgress())
        {
            first = GC.getMap().plotIndexIfOwned(from);
            second = GC.getMap().plotIndexIfOwned(to);
            if (first >= 0 && second >= 0)
            {
                view = &observerCache(observer);
                cache = &view->thresholds[0];
                slot = ((unsigned int)first * 37u ^ (unsigned int)second * 131u
                    ^ ((unsigned int)first >> 5) ^ ((unsigned int)second >> 7)) & 511u;
                if (!cache->cityConnections.empty())
                {
                    const ComponentCache::CityConnection& proof = cache->cityConnections[slot];
                    if (proof.from == first && proof.to == second && proof.revision == cache->topologyRevision)
                        return thresholdNode(view->profile, *from, 0) && thresholdNode(view->profile, *to, 0);
                }
            }
        }
        const CvPlot* a = component(observer, from);
        const bool result = a != NULL && a == component(observer, to);
        if (result && cache)
        {
            if (cache->cityConnections.empty()) cache->cityConnections.resize(512);
            ComponentCache::CityConnection& proof = cache->cityConnections[slot];
            proof.from = first;
            proof.to = second;
            proof.revision = cache->topologyRevision;
        }
        return result;
    }
    CvPlotGroup* logicalGroup(PlayerTypes observer, const CvPlot* plot)
    {
        int root;
        ComponentData* data = ensureComponent(observer, plot, 0, &root);
        if (!data) return NULL;
        MapCache& cache = mapCache(GC.getMap().getType());
        const WrapperKey key((int)observer, root);
        std::map<WrapperKey, CvPlotGroup*>::iterator wrapper = cache.wrappers.find(key);
        if (wrapper == cache.wrappers.end())
        {
            CvPlotGroup* group = new CvPlotGroup;
            group->reset(store().nextWrapper--, observer);
            store().descriptions.insert(std::make_pair(group, WrapperDescription(GC.getMap().getType(), observer, root)));
            wrapper = cache.wrappers.insert(std::make_pair(key, group)).first;
        }
        wrapper->second->m_numPlots = (int)data->members.size();
        wrapper->second->m_numCities = data->ownCities;
        return wrapper->second;
    }
    bool isLogicalGroup(const CvPlotGroup* group)
    {
        return group != NULL && store().descriptions.find(group) != store().descriptions.end();
    }
    int logicalBonus(const CvPlotGroup* group, BonusTypes bonus)
    {
        if (bonus < 0 || bonus >= GC.getNumBonusInfos()) return 0;
        PlayerTypes observer;
        ComponentData* data = wrapperComponent(group, &observer);
        if (!data) return 0;
        ensureBonuses(observer, *data);
        return data->bonuses.empty() ? 0 : data->bonuses[bonus];
    }
    int logicalNumCities(const CvPlotGroup* group)
    {
        PlayerTypes observer;
        ComponentData* data = wrapperComponent(group, &observer);
        return data ? data->ownCities : 0;
    }
    int logicalNumPlots(const CvPlotGroup* group)
    {
        PlayerTypes observer;
        ComponentData* data = wrapperComponent(group, &observer);
        return data ? (int)data->members.size() : 0;
    }
    const std::vector<int>& nativeBonusView(PlayerTypes observer, const CvPlot* plot)
    {
        static const std::vector<int> empty;
        ComponentData* data = ensureComponent(observer, plot, 0, NULL);
        if (!data) return empty;
        ensureBonuses(observer, *data);
        return data->bonuses;
    }
    int availableBonus(PlayerTypes observer, const CvPlot* plot, BonusTypes bonus)
    {
        if (!plot || !validObserver(observer) || bonus < 0 || bonus >= GC.getNumBonusInfos()) return 0;
        // A policy transaction temporarily parks the previous network without
        // publishing its final observer revision. Never cache an interim view.
        if (isPolicyChangeInProgress() || !plot->getPlotCity() || plot->getOwner() != observer)
        {
            const std::vector<int>& current = nativeBonusView(observer, plot);
            return bonus < (int)current.size() ? std::max(0, current[bonus]) : 0;
        }
        const MapTypes map = GC.getMap().getType();
        MapCache& cache = mapCache(map);
        MapCache::Availability& row = cache.availability[observer];
        Revision& revision = cache.observerResources[observer];
        if (!revision) revision = cache.resources;
        if (row.plot != plot || row.revision != revision || row.bonuses.size() != (size_t)GC.getNumBonusInfos())
        {
            // nativeBonusView is borrowed only until another network query.
            // Keep an owned row; other observers may rebuild their components.
            row.bonuses = nativeBonusView(observer, plot);
            row.bonuses.resize(GC.getNumBonusInfos(), 0);
            row.plot = plot;
            row.revision = revision;
        }
        return std::max(0, row.bonuses[bonus]);
    }
    void nativeBonuses(PlayerTypes observer, const CvPlot* plot, std::vector<int>& result)
    {
        ComponentData* data = ensureComponent(observer, plot, 0, NULL);
        if (!data) { result.assign(GC.getNumBonusInfos(), 0); return; }
        ensureBonuses(observer, *data);
        if (data->bonuses.empty()) result.assign(GC.getNumBonusInfos(), 0);
        else result = data->bonuses;
    }
    bool landConnectionAtTier(PlayerTypes observer, const CvPlot& from, const CvPlot& to, int tier)
    {
        if (tier < 1 || tier > 11) return false;
        int a, b;
        return ensureComponent(observer, &from, tier, &a) && ensureComponent(observer, &to, tier, &b) && a == b;
    }
    Revision landConnectionRevision(PlayerTypes observer, int tier)
    {
        if (!validObserver(observer) || tier < 1 || tier > 11) return 0;
        ComponentCache& cache = observerCache(observer).thresholds[tier];
        if (!cache.topologyRevision) cache.topologyRevision = ++store().nextTopologyRevision;
        return cache.topologyRevision;
    }
    int connectionTier(PlayerTypes observer, const CvPlot& from, const CvPlot& to, int maximumTier)
    {
        for (int tier = std::min(11, maximumTier); tier >= 1; --tier)
            if (landConnectionAtTier(observer, from, to, tier)) return tier;
        return 0;
    }
    const CvPlot* connectedCity(PlayerTypes observer, const CvPlot& from, int tier)
    {
        if (tier < 1 || tier > 11) return NULL;
        ComponentData* data = ensureComponent(observer, &from, tier, NULL);
        return !data ? NULL : data->firstCity == &from ? data->secondCity : data->firstCity;
    }
    Revision bonusRevision(MapTypes map) { return mapCache(map).resources; }
    Revision observerBonusRevision(MapTypes map, PlayerTypes observer)
    {
        MapCache& cache = mapCache(map);
        Revision& revision = cache.observerResources[observer];
        if (!revision) revision = cache.resources;
        return revision;
    }
    Revision economicRevision() { return store().nextRevision; }
    void invalidateBonuses(MapTypes map)
    {
        MapCache& cache = mapCache(map);
        for (std::map<int, ObserverCache>::iterator observer = cache.observers.begin(); observer != cache.observers.end(); ++observer)
        {
            std::map<int, ComponentCache>::iterator native = observer->second.thresholds.find(0);
            if (native == observer->second.thresholds.end()) continue;
            for (std::map<int, ComponentData>::iterator component = native->second.components.begin();
                component != native->second.components.end(); ++component) component->second.resources = 0;
        }
        for (std::map<int, ObserverCache>::iterator o = cache.alternate.begin(); o != cache.alternate.end(); ++o) expireBonusPayloads(o->second);
        for (std::map<int, ObserverCache>::iterator o = cache.policyPrevious.begin(); o != cache.policyPrevious.end(); ++o) expireBonusPayloads(o->second);
        cache.resources = ++store().nextRevision;
        std::fill_n(cache.observerResources, MAX_PLAYERS, cache.resources);
    }
    void invalidateBonusPlot(const CvPlot& plot)
    {
        const int index = GC.getMap().plotIndexIfOwned(&plot);
        if (index < 0) return;
        MapCache& cache = mapCache(GC.getMap().getType());
        // A mid-policy query can already have the new source counts. Its
        // equality guard must not hide a change from the parked old view.
        std::map<int, ObserverCache>::iterator parked = cache.policyPrevious.find((int)plot.getOwner());
        const bool parkedDirty = parked != cache.policyPrevious.end();
        if (parkedDirty) expireBonusPayloads(parked->second);
        std::map<int, ObserverCache>::iterator observer = cache.observers.find((int)plot.getOwner());
        if (observer != cache.observers.end())
        {
            std::map<int, ComponentCache>::iterator native = observer->second.thresholds.find(0);
            if (native != observer->second.thresholds.end())
            {
                const int root = label(native->second, index);
                std::map<int, ComponentData>::iterator component = native->second.components.find(root);
                if (component != native->second.components.end() && component->second.resources != 0)
                {
                    ComponentData& data = component->second;
                    if (data.dirtySources.find(index) == data.dirtySources.end())
                    {
                        ComponentData::Contribution current;
                        sourceContribution((PlayerTypes)observer->first, plot, current);
                        ComponentData::Contribution empty;
                        std::map<int, ComponentData::Contribution>::const_iterator old = data.sources.find(index);
                        if (!parkedDirty && current == (old == data.sources.end() ? empty : old->second)) return;
                    }
                    data.dirtySources.insert(index);
                }
            }
        }
        cache.resources = ++store().nextRevision;
        // Only the native owner's payload contributes bonus copies. Foreign
        // transit never supplies resources (sourceContribution).
        const PlayerTypes owner = plot.getOwner();
        if (owner >= 0 && owner < MAX_PLAYERS) cache.observerResources[owner] = cache.resources;
        else std::fill_n(cache.observerResources, MAX_PLAYERS, cache.resources);
    }
    void invalidateRevealedPlot(const CvPlot& plot, TeamTypes team)
    {
        const CvMap& map = GC.getMap();
        const int index = map.plotIndexIfOwned(&plot);
        if (index < 0 || team < 0 || team >= MAX_TEAMS) return;
        // Owned-owned edges ignore revelation, as does owned-node eligibility.
        if (plot.isOwned())
        {
            bool border = false;
            foreach_(const CvPlot* next, plot.adjacent()) if (!next->isOwned()) { border = true; break; }
            if (!border) return;
        }
        MapCache& state = mapCache(map.getType());
        // A plot and its at most eight adjacent plots fit on the stack.
        int nearby[NUM_DIRECTION_TYPES + 1];
        size_t nearbyCount = 1;
        nearby[0] = index;
        foreach_(const CvPlot* next, plot.adjacent())
        {
            const int neighbor = map.plotIndexIfOwned(next);
            if (neighbor >= 0) nearby[nearbyCount++] = neighbor;
        }
        bool changed[MAX_PLAYERS];
        std::fill_n(changed, MAX_PLAYERS, true);
        for (std::map<int, ObserverCache>::iterator observer = state.observers.begin(); observer != state.observers.end(); ++observer)
            if (GET_PLAYER((PlayerTypes)observer->first).getTeam() == team)
                changed[observer->first] = eraseNearbyComponents(observer->second, (PlayerTypes)observer->first, nearby, nearbyCount);
        for (std::map<int, ObserverCache>::iterator o = state.alternate.begin(); o != state.alternate.end(); ++o)
            if (o->second.profile.team == team) eraseNearbyComponents(o->second, (PlayerTypes)o->first, nearby, nearbyCount);
        for (std::map<int, ObserverCache>::iterator o = state.policyPrevious.begin(); o != state.policyPrevious.end(); ++o)
            if (o->second.profile.team == team && eraseNearbyComponents(o->second, (PlayerTypes)o->first, nearby, nearbyCount)) changed[o->first] = true;
        state.resources = ++store().nextRevision;
        for (int i = 0; i < MAX_PLAYERS; ++i)
            if (GET_PLAYER((PlayerTypes)i).getTeam() == team && changed[i]) state.observerResources[i] = state.resources;
    }
    void invalidateAffectedPlot(const CvPlot& plot, TeamTypes affectedTeam)
    {
        const CvMap& map = GC.getMap();
        const int index = map.plotIndexIfOwned(&plot);
        if (index < 0) return;
        MapCache& state = mapCache(map.getType());
        // A plot and its at most eight adjacent plots fit on the stack.
        int nearby[NUM_DIRECTION_TYPES + 1];
        size_t nearbyCount = 1;
        nearby[0] = index;
        foreach_(const CvPlot* next, plot.adjacent())
        {
            const int neighbor = map.plotIndexIfOwned(next);
            if (neighbor >= 0) nearby[nearbyCount++] = neighbor;
        }
        bool changed[MAX_PLAYERS];
        std::fill_n(changed, MAX_PLAYERS, true);
        for (std::map<int, ObserverCache>::iterator observer = state.observers.begin(); observer != state.observers.end(); ++observer)
            if (affectedTeam == NO_TEAM || observer->second.profile.team == affectedTeam)
                changed[observer->first] = eraseNearbyComponents(observer->second, (PlayerTypes)observer->first, nearby, nearbyCount);
        for (std::map<int, ObserverCache>::iterator o = state.alternate.begin(); o != state.alternate.end(); ++o)
            if (affectedTeam == NO_TEAM || o->second.profile.team == affectedTeam)
                eraseNearbyComponents(o->second, (PlayerTypes)o->first, nearby, nearbyCount);
        for (std::map<int, ObserverCache>::iterator o = state.policyPrevious.begin(); o != state.policyPrevious.end(); ++o)
            if ((affectedTeam == NO_TEAM || o->second.profile.team == affectedTeam)
                && eraseNearbyComponents(o->second, (PlayerTypes)o->first, nearby, nearbyCount)) changed[o->first] = true;
        state.resources = ++store().nextRevision;
        for (int i = 0; i < MAX_PLAYERS; ++i)
            if ((affectedTeam == NO_TEAM || GET_PLAYER((PlayerTypes)i).getTeam() == affectedTeam)
                && changed[i]) state.observerResources[i] = state.resources;
    }
    void invalidatePlot(const CvPlot& plot) { invalidateAffectedPlot(plot, NO_TEAM); }
    void invalidateTeamPlot(const CvPlot& plot, TeamTypes team)
    {
        if (team >= 0 && team < MAX_TEAMS) invalidateAffectedPlot(plot, team);
    }
    void invalidateRouteTiers(const CvPlot& plot, RouteTypes oldRoad, RouteTypes oldRail)
    {
        // Native eligibility, edges and extracted resources depend on route
        // presence, not grade or operation technology. Presence changes still
        // take the full path, as do all non-route mutations at their own sites.
        if ((oldRoad == NO_ROUTE && oldRail == NO_ROUTE) || !physicalRoute(plot))
        {
            invalidatePlot(plot);
            return;
        }
        const CvMap& map = GC.getMap();
        const int index = map.plotIndexIfOwned(&plot);
        if (index < 0) return;
        MapCache& state = mapCache(map.getType());
        int nearby[NUM_DIRECTION_TYPES + 1];
        size_t count = 1;
        nearby[0] = index;
        foreach_(const CvPlot* next, plot.adjacent())
        {
            const int neighbor = map.plotIndexIfOwned(next);
            if (neighbor >= 0) nearby[count++] = neighbor;
        }
        for (std::map<int, ObserverCache>::iterator o = state.observers.begin(); o != state.observers.end(); ++o)
            eraseChangedRouteTiers(o->second, (PlayerTypes)o->first, plot, oldRoad, oldRail, nearby, count);
        for (std::map<int, ObserverCache>::iterator o = state.alternate.begin(); o != state.alternate.end(); ++o)
            eraseChangedRouteTiers(o->second, (PlayerTypes)o->first, plot, oldRoad, oldRail, nearby, count);
        for (std::map<int, ObserverCache>::iterator o = state.policyPrevious.begin(); o != state.policyPrevious.end(); ++o)
            eraseChangedRouteTiers(o->second, (PlayerTypes)o->first, plot, oldRoad, oldRail, nearby, count);
    }
    void invalidate(MapTypes map)
    {
        MapCache& cache = mapCache(map);
        cache.observers.clear();
        cache.alternate.clear();
        cache.policyPrevious.clear();
        cache.resources = ++store().nextRevision;
        std::fill_n(cache.observerResources, MAX_PLAYERS, cache.resources);
    }
    void invalidateGroup(const CvPlotGroup* group)
    {
        std::map<const CvPlotGroup*, WrapperDescription>::const_iterator found = store().descriptions.find(group);
        if (found == store().descriptions.end() || found->second.map != GC.getMap().getType()) return;
        if (found->second.seed >= 0 && found->second.seed < GC.getMap().numPlots())
            invalidatePlot(*GC.getMap().plotByIndex(found->second.seed));
    }
    void invalidateObserver(PlayerTypes observer)
    {
        MapCache& cache = mapCache(GC.getMap().getType());
        cache.observers.erase((int)observer);
        cache.alternate.erase((int)observer);
        cache.policyPrevious.erase((int)observer);
        cache.resources = ++store().nextRevision;
        cache.observerResources[observer] = cache.resources;
    }
    void invalidateAll()
    {
        store().nativeRoutes.clear();
        for (std::map<int, MapCache>::iterator map = store().maps.begin(); map != store().maps.end(); ++map)
        {
            map->second.observers.clear();
            map->second.alternate.clear();
            map->second.policyPrevious.clear();
            map->second.resources = ++store().nextRevision;
            std::fill_n(map->second.observerResources, MAX_PLAYERS, map->second.resources);
        }
    }
    void resetMap(MapTypes map)
    {
        std::map<int, MapCache>::iterator found = store().maps.find((int)map);
        if (found == store().maps.end()) return;
        for (std::map<WrapperKey, CvPlotGroup*>::iterator group = found->second.wrappers.begin();
            group != found->second.wrappers.end(); ++group)
        {
            store().descriptions.erase(group->second);
            delete group->second;
        }
        store().maps.erase(found);
        ++store().nextRevision;
    }
    void resetAll()
    {
        while (!store().maps.empty()) resetMap((MapTypes)store().maps.begin()->first);
        store().nativeRoutes.clear();
    }
    const std::vector<RouteTypes>& existingLandRouteTypes()
    {
        MapCache& cache = mapCache(GC.getMap().getType());
        if (!cache.inventoryReady)
        {
            cache.routeCounts.assign(GC.getNumRouteInfos(), 0);
            for (int i = 0; i < GC.getMap().numPlots(); ++i)
            {
                const CvPlot* plot = GC.getMap().plotByIndex(i);
                const RouteTypes road = plot->getRoadRouteType(), rail = plot->getRailRouteType();
                if (road != NO_ROUTE) ++cache.routeCounts[road];
                if (rail != NO_ROUTE) ++cache.routeCounts[rail];
            }
            cache.inventoryReady = true;
            cache.inventoryDirty = true;
        }
        if (cache.inventoryDirty)
        {
            cache.existingRoutes.clear();
            cache.hasRails = false;
            for (int route = 0; route < GC.getNumRouteInfos(); ++route)
                if (cache.routeCounts[route] > 0)
                {
                    cache.existingRoutes.push_back((RouteTypes)route);
                    if (GC.getRouteInfo((RouteTypes)route).isRailInfrastructure()) cache.hasRails = true;
                }
            cache.inventoryDirty = false;
        }
        return cache.existingRoutes;
    }
    bool hasRailInfrastructure()
    {
        MapCache& cache = mapCache(GC.getMap().getType());
        // A path query must not force a map scan. Until the ordinary route
        // inventory has been built, allow normal endpoint checks.
        if (!cache.inventoryReady) return true;
        if (cache.inventoryDirty) existingLandRouteTypes();
        return cache.hasRails;
    }
    const std::vector<RouteTypes>& existingRoadRouteTypes()
    {
        MapCache& cache = mapCache(GC.getMap().getType());
        if (!cache.roadInventoryReady)
        {
            cache.roadCounts.assign(GC.getNumRouteInfos(), 0);
            for (int i = 0; i < GC.getMap().numPlots(); ++i)
            {
                // A hostile/HN preflight never initializes the rail catalog.
                const RouteTypes road = GC.getMap().plotByIndex(i)->getRoadRouteType();
                if (road != NO_ROUTE) ++cache.roadCounts[road];
            }
            cache.roadInventoryReady = true;
            cache.roadInventoryDirty = true;
        }
        if (cache.roadInventoryDirty)
        {
            cache.existingRoads.clear();
            for (int route = 0; route < GC.getNumRouteInfos(); ++route)
                if (cache.roadCounts[route] > 0) cache.existingRoads.push_back((RouteTypes)route);
            cache.roadInventoryDirty = false;
        }
        return cache.existingRoads;
    }
    void routeLayersChanged(const CvPlot& plot, RouteTypes oldRoad, RouteTypes oldRail)
    {
        if (GC.getMap().plotIndexIfOwned(&plot) < 0) return;
        MapCache& cache = mapCache(GC.getMap().getType());
        const RouteTypes newRoad = plot.getRoadRouteType();
        if (cache.roadInventoryReady && oldRoad != newRoad)
        {
            if (oldRoad != NO_ROUTE && cache.roadCounts[oldRoad] > 0) --cache.roadCounts[oldRoad];
            if (newRoad != NO_ROUTE) ++cache.roadCounts[newRoad];
            cache.roadInventoryDirty = true;
        }
        if (!cache.inventoryReady) return;
        if (oldRoad != NO_ROUTE && cache.routeCounts[oldRoad] > 0) --cache.routeCounts[oldRoad];
        if (oldRail != NO_ROUTE && cache.routeCounts[oldRail] > 0) --cache.routeCounts[oldRail];
        if (plot.getRoadRouteType() != NO_ROUTE) ++cache.routeCounts[plot.getRoadRouteType()];
        if (plot.getRailRouteType() != NO_ROUTE) ++cache.routeCounts[plot.getRailRouteType()];
        cache.inventoryDirty = true;
    }
}
