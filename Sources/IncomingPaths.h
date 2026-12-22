#pragma once

#include <vector>

// One read-only AI_cityTargetUnitsByPath scan, one owner, flags == 0.
// A successful route proves reachability, not optimality. Never publish it as
// getLastPath(), or use a different group's failure to reject a candidate.
class IncomingPaths
{
	struct Step
	{
		const CvPlot* plot;
		int cost;
	};
	struct Route
	{
		const UnitMovementProfile* profile;
		const CvPlot* origin;
		const CvPlot* target;
		int remaining, limit;
		const CvUnit* representative;
		std::vector<Step> steps;
	};
	std::vector<Route> m_routes;

	static bool validate(Route& route, const CvSelectionGroup* group, PathWorkBudget* budget)
	{
		bool war = false;
		if (!NewPathDestValid(group, route.target->getX(), route.target->getY(), 0, war) || war)
			return false;

		// Do not read another group's cached plot validity. Recheck each edge
		// and stop with the candidate's own combat, transport and danger rules.
		CvPlot::NextCachePathEpoch();
		const bool checkStop = NewPathTurnEndValidityCheckRequired(group, 0);
		const CvUnit* single = group->getNumUnits() == 1 ? group->getHeadUnit() : NULL;
		const bool shareCosts = single && single->maxMoves() == route.representative->maxMoves()
			&& single->hasSamePathCostTraits(*route.representative);
		const CvPlot* from = route.origin;
		int remaining = route.remaining, turns = 0;
		for (size_t i = 0; i < route.steps.size(); ++i)
		{
			if (budget)
			{
				if (!budget->available()) return false;
				budget->consume(1, 1);
			}
			Step& step = route.steps[i];
			const CvPlot* to = step.plot;
			const bool last = to == route.target;
			bool invalid = false;
			if (remaining == 0 && ++turns > route.limit) return false;
			if (!NewPathValidFunc(group, from->getX(), from->getY(), to->getX(), to->getY(),
				0, last, false, turns, invalid)) return false;
			int left = MAX_INT;
			// Costs on a rail link may depend on individual access permissions.
			if (shareCosts && (from->getRailRouteType() == NO_ROUTE || to->getRailRouteType() == NO_ROUTE))
			{
				const int available = remaining > 0 ? remaining : single->maxMoves();
				if (available <= 0) return false;
				if (step.cost < 0) step.cost = to->movementCost(single, from);
				left = std::max(0, available - step.cost);
			}
			else
			{
				foreach_(const CvUnit* unit, group->units())
				{
					const int available = remaining > 0 ? remaining : unit->maxMoves();
					if (available <= 0) return false;
					left = std::min(left, std::max(0, available - to->movementCost(unit, from)));
				}
			}
			if (left == 0 && checkStop && !NewPathValidFunc(group, from->getX(), from->getY(),
				to->getX(), to->getY(), 0, last, true, turns, invalid)) return false;
			remaining = left;
			from = to;
		}
		return from == route.target;
	}

public:
	bool reaches(const CvSelectionGroup* group, const CvPlot* target, int limit, PathWorkBudget* budget)
	{
		const CvPlot* origin = group->plot();
		const UnitMovementProfile* profile = NULL;
		int remaining = 0;
		if (origin != target && origin->getNumUnits() > group->getNumUnits()
			&& group->getDomainType() == DOMAIN_LAND && !group->isHuman())
		{
			profile = group->uniformMovementProfile();
			if (profile)
			{
				remaining = group->movesLeft();
				for (size_t i = 0; i < m_routes.size(); ++i)
				{
					Route& route = m_routes[i];
					if (route.origin == origin && route.target == target && route.profile == profile
						&& route.remaining == remaining && route.limit == limit)
					{
						if (validate(route, group, budget)) return true;
						if (budget && !budget->available()) return false;
						break;
					}
				}
			}
		}
		int turns = MAX_INT;
		if (!group->generatePath(origin, target, 0, true, &turns, limit, -1, budget) || turns > limit)
			return false;

		// Copy plots before the next search recycles the generator's nodes.
		if (profile && m_routes.size() < 32)
		{
			const CvPath& path = group->getPath();
			CvPath::const_iterator it = path.begin();
			if (it != path.end() && it.plot() == origin && path.lastPlot() == target)
			{
				Route route;
				route.origin = origin;
				route.target = target;
				route.profile = profile;
				route.remaining = remaining;
				route.limit = limit;
				route.representative = group->getHeadUnit();
				for (++it; it != path.end(); ++it)
				{
					const Step step = {it.plot(), -1};
					route.steps.push_back(step);
				}
				m_routes.push_back(route);
			}
		}
		return true;
	}
};
