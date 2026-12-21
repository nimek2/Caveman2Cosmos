#pragma once
#include "CvGameCoreUtils.h"
#include "CvGlobals.h"
#include "CvInfos.h"
#include "CvMap.h"
#include "CvPlot.h"
#include "CvTeamAI.h"
#include "RoadConnectivity.h"
#include "TenderLandHops.h"
#include "WorkerRoadHopCache.h"

class TenderRoadGeometry
{
    CvMap& m_map;
    TeamTypes m_team;
    int m_denominator, m_baseMoves;
    bool m_bridge;

    int routeCost(RouteTypes a, RouteTypes b) const
    {
        if (a == NO_ROUTE || b == NO_ROUTE) return 0;
        const CvRouteInfo& first = GC.getRouteInfo(a);
        const CvRouteInfo& second = GC.getRouteInfo(b);
        const CvTeam& team = GET_TEAM(m_team);
        const int movement = std::max(first.getMovementCost() + team.getRouteChange(a),
            second.getMovementCost() + team.getRouteChange(b));
        const int flat = std::max(first.getFlatMovementCost(), second.getFlatMovementCost()) * m_baseMoves;
        return std::max(1, std::min(m_denominator, std::min(movement, flat)));
    }
public:
    explicit TenderRoadGeometry(TeamTypes team, int baseMoves = 1)
        : m_map(GC.getMap()), m_team(team), m_denominator(GC.getMOVE_DENOMINATOR()),
          m_baseMoves(baseMoves), m_bridge(GET_TEAM(team).isBridgeBuilding()) {}

    int id(const CvPlot* plot) const { return m_map.plotNum(plot->getX(), plot->getY()); }
    const TenderLandHops& workerHops(int origin, int budget = 96) const;
    int localCost() const { return m_denominator; }
    bool land(int index) const
    {
        const CvPlot* plot = m_map.plotByIndex(index);
        const TeamTypes owner = plot->getTeam();
        return (!plot->isWater() || plot->isSeaTunnel()) && plot->isRevealed(m_team, false)
            && (owner == NO_TEAM || GET_TEAM(m_team).isFriendlyTerritory(owner)
                || GET_TEAM(m_team).isOpenBorders(owner));
    }
    int neighbor(int index, int direction) const
    {
        const CvPlot* plot = m_map.pathAdjacentPlot(m_map.plotByIndex(index), direction);
        return plot ? id(plot) : -1;
    }
    int distance(int from, int to) const
    {
        const CvPlot* a = m_map.plotByIndex(from);
        const CvPlot* b = m_map.plotByIndex(to);
        return stepDistance(a->getX(), a->getY(), b->getX(), b->getY());
    }
    int roadCost(int from, int to) const
    {
        const CvPlot* a = m_map.plotByIndex(from);
        const CvPlot* b = m_map.plotByIndex(to);
        if (!m_bridge && a->isRiverCrossing(directionXY(a, b))) return 0;
        return routeCost(a->getRouteType(), b->getRouteType());
    }
    int estimate(const CvPlot* city, int target, const TenderLandHops* hops, int directLimit, int& anchor) const
    {
        const int origin = id(city);
        const int direct = distance(origin, target);
        const int local = TenderLandHops::LOCAL_STEPS;
        // The land guide permits short gaps at its ends. Naval/air bids
        // use a geographic guide and are still checked by native rules.
        int best = direct <= directLimit ? direct * m_denominator : MAX_INT;
        anchor = -1;
        if (!hops) return best;
        const int atOrigin = hops->cost(origin);
        if (atOrigin < best) { best = atOrigin; anchor = origin; }
        if (atOrigin != MAX_INT) return best;
        for (int dx = -local; dx <= local; ++dx)
            for (int dy = -local; dy <= local; ++dy)
            {
                const CvPlot* plot = m_map.plot(city->getX()+dx, city->getY()+dy);
                if (!plot) continue;
                const int candidate = id(plot);
                const int road = hops->cost(candidate);
                if (road == MAX_INT) continue;
                const int cost = road + distance(origin, candidate) * m_denominator;
                if (cost < best) { best = cost; anchor = candidate; }
            }
        return best;
    }
};

inline const TenderLandHops& TenderRoadGeometry::workerHops(int origin, int budget) const
{
    return WorkerRoadHops::shared().get(*this, m_map.getType(), m_team, origin, m_baseMoves,
        RoadConnectivity::generation(), budget);
}
