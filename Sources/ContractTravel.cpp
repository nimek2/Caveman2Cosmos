#include "CvGameCoreDLL.h"
#include "ContractTravel.h"
#include "CvGameCoreUtils.h"
#include "CvGlobals.h"
#include "CvInfos.h"
#include "CvMap.h"
#include "CvPlot.h"
#include "CvPlotGroup.h"
#include "TradeNetworkViews.h"
#include "CvSelectionGroup.h"
#include "CvTeamAI.h"
#include "CvUnit.h"

bool ContractTravel::mayArrive(const CvUnit* unit, const CvPlot* target, int turns)
{
    if (!unit || !target || !unit->plot() || unit->isHuman() || unit->isCargo()
        || unit->getDomainType() != DOMAIN_LAND || !unit->getGroup()
        || unit->getGroup()->canMoveAllTerrain() || turns < 0 || turns == MAX_INT)
        return true;

    const CvPlot* origin = unit->plot();
    const CvMap& map = GC.getMap();
    if (map.plot(origin->getX(), origin->getY()) != origin || map.plot(target->getX(), target->getY()) != target)
        return true;
    const int steps = stepDistance(origin->getX(), origin->getY(), target->getX(), target->getY());
    if (steps <= 1) return true;

    int cost = std::min(90, GC.getMOVE_DENOMINATOR());
    int leastBase = MAX_INT, mostBase = 0, maximum = 0, initial = MAX_INT;
    foreach_(const CvUnit* member, unit->getGroup()->units())
    {
        const int base = member->baseMoves();
        const int moves = member->maxMoves();
        cost = std::min(cost, moves);
        leastBase = std::min(leastBase, base);
        mostBase = std::max(mostBase, base);
        maximum = std::max(maximum, moves);
        initial = std::min(initial, member->movesLeft());
    }
    // If even the slower terrain-only floor allows the trip, roads cannot
    // turn that answer into a rejection. Do not touch the tier inventory.
    if (withinBudget(steps, initial, maximum, cost, turns)) return true;

    const CvTeam& team = GET_TEAM(unit->getTeam());
    const bool hidden = unit->isHiddenNationality();
    const std::vector<RouteTypes>& routes = hidden ? TradeNetworkViews::existingRoadRouteTypes()
        : CvPlotGroup::getExistingLandRouteTypes();
    for (size_t i = 0; i < routes.size(); ++i)
    {
        const RouteTypes route = routes[i];
        const CvRouteInfo& info = GC.getRouteInfo(route);
        if (hidden && info.isRailInfrastructure()) continue;
        // This is a lower bound for any legal trip, including direct partners'
        // transport. Using only native costs could reject an actually reachable
        // contract after borrowing a faster transport capability.
        const int adjustment = hidden ? team.getRouteChange(route)
            : std::min(team.getRouteChange(route), TradeNetworkViews::sharedRouteChange(unit->getOwner(), route));
        cost = std::min(cost, routeCostFloor(info.getMovementCost(), adjustment,
            info.getFlatMovementCost(), leastBase, mostBase));
    }
    return withinBudget(steps, initial, maximum, cost, turns);
}
