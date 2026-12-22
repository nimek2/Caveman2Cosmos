namespace
{
	// A land unit searching for an airlift city can revisit the same
	// destinations in the next safety pass. Never retain paths across orders.
	struct AirliftRefugePath
	{
		int flags, turns;
		CvPlot* end;
		CvPlot* first;
		AirliftRefugePath() : flags(-1), turns(-1), end(NULL), first(NULL) {}
	};

	struct LandRefugeCandidate
	{
		const CvCity* city;
		int danger;
		int cost;

		bool operator<(const LandRefugeCandidate& other) const
		{
			if ((danger > 0) != (other.danger > 0)) return danger <= 0;
			return cost < other.cost;
		}
	};
}

CvPlot* CvUnitAI::AI_landRetreatStep(const CvPlot* target, int flags, int turns, PathWorkBudget& budget)
{
	CvSelectionGroup* group = getGroup();
	int pathTurns;
	if (!group->generatePath(plot(), target, flags, true, &pathTurns, turns, -1, &budget)
		|| pathTurns > turns) return NULL;
	CvPlot* step = getPathEndTurnPlot();
	if (step && atPlot(step)) step = group->getPathFirstPlot();
	return step && !atPlot(step) && (step == target || !exposedToDanger(step, 60)) ? step : NULL;
}

bool CvUnitAI::AI_issueLandRetreat(const CvPlot* step, int flags)
{
	const PlayerTypes owner = getOwner();
	const int unitId = getID();
	if (getGroup()->pushMissionInternal(MISSION_MOVE_TO, step->getX(), step->getY(), flags)) return true;
	CvUnit* live = GET_PLAYER(owner).getUnit(unitId);
	if (!live || live->isDelayedDeath()) return true;
	int* order = static_cast<CvUnitAI*>(live)->m_aiNavalCommitment;
	if (order[NavalCommitment::KIND] == NavalCommitment::LAND_REFUGE)
		order[NavalCommitment::KIND] = NavalCommitment::NONE;
	return false;
}

bool CvUnitAI::AI_landRetreatToCity(bool primary, int requestedTurns, int currentDanger, const CvCity* currentCity)
{
	const int localTurns = std::min(3, requestedTurns);
	const int regionalTurns = std::min(6, requestedTurns);
	if (regionalTurns < 0) return false;

	CvSelectionGroup* group = getGroup();
	const CvPlayerAI& player = GET_PLAYER(getOwner());
	const CvMap& map = GC.getMap();
	const int position = map.plotNum(getX(), getY());
	const int edgeLimit = std::max(512, 18000 / std::max(1, group->getNumUnits() / 24));
	PathWorkBudget budget(4000, edgeLimit);
	using namespace NavalCommitment;
	int* order = m_aiNavalCommitment;
	const CvPlot* failedTarget = NULL;
	int failedFlags = 0;
	if (order[KIND] == LAND_REFUGE)
	{
		const CvPlot* target = order[MAP] == map.getType() ? map.plot(order[X], order[Y]) : NULL;
		const CvCity* city = target ? target->getPlotCity() : NULL;
		if (compatible(order, map.getType(), AI_getUnitAIType(), getGroupID(), group->getNumUnits(), group->getCargo())
			&& group->AI_getMissionAIType() == NO_MISSIONAI && city && city->getID() == order[TARGET_UNIT]
			&& city->getOwner() == getOwner() && (!primary || player.AI_isPrimaryArea(city->area()))
			&& !atPlot(target) && !target->isVisibleEnemyUnit(this) && player.AI_getPlotDanger(target) <= 0
			&& UnitTravelConnectivity::landUnitCanReach(this, target)
			&& ContractTravel::mayArrive(this, target, regionalTurns)
			&& !stalled(order, position, GC.getGame().getGameTurn()))
		{
			failedTarget = target;
			failedFlags = order[FLAGS];
			if (CvPlot* step = AI_landRetreatStep(target, failedFlags, regionalTurns, budget))
				return AI_issueLandRetreat(step, failedFlags);
			if (!budget.available()) return false;
		}
		order[KIND] = NONE;
	}
	if (!budget.available()) return false;

	std::vector<LandRefugeCandidate> candidates;
	const bool holdOwnCity = currentCity && currentCity->getOwner() == getOwner()
		&& (!primary || player.AI_isPrimaryArea(currentCity->area()))
		&& !plot()->isVisibleEnemyUnit(this);
	{
		PlotDangerCacheScope dangerCache(getOwner());
		foreach_(const CvCity* city, player.cities())
		{
			const CvPlot* target = city->plot();
			if (atPlot(target) || (primary && !player.AI_isPrimaryArea(city->area()))
				|| !ContractTravel::mayArrive(this, target, regionalTurns)
				|| !UnitTravelConnectivity::landUnitCanReach(this, target)
				|| target->isVisibleEnemyUnit(this)) continue;

			const int danger = player.AI_getPlotDanger(target);
			if (danger > 0 && (holdOwnCity || (danger >= currentDanger
				&& danger >= 2 * target->getNumDefenders(getOwner())))) continue;
			const LandRefugeCandidate candidate = {city, danger, 0};
			candidates.push_back(candidate);
		}
	}
	if (candidates.empty()) return false;
	if (candidates.size() > 1)
	{
		// One bounded field for the origin. A missing road hop leaves the
		// geographic estimate available for the native route check.
		const TenderRoadGeometry geometry(getTeam(), std::max(1, group->baseMoves()));
		const TenderLandHops& hops = geometry.workerHops(position, TenderLandHops::SEARCH_BUDGET);
		for (size_t i = 0; i < candidates.size(); ++i)
		{
			int anchor;
			candidates[i].cost = geometry.estimate(candidates[i].city->plot(), position, &hops, MAX_INT, anchor);
		}
		std::stable_sort(candidates.begin(), candidates.end());
	}

	for (int pass = 0; pass < 3 && budget.available(); ++pass)
	{
		if (pass == 1 && regionalTurns == localTurns) continue;
		if (pass == 2 && (holdOwnCity || group->alwaysInvisible())) break;
		const int turns = pass == 0 ? localTurns : regionalTurns;
		const int flags = pass == 2 ? MOVE_IGNORE_DANGER : 0;
		int probes = 0;
		for (size_t i = 0; i < candidates.size() && probes < 2 && budget.available(); ++i)
		{
			const LandRefugeCandidate& candidate = candidates[i];
			const CvPlot* target = candidate.city->plot();
			if (pass < 2 && candidate.danger > 0) break;
			if (target == failedTarget && flags == failedFlags) continue;
			// Every candidate has already passed the regional arrival bound.
			if (turns != regionalTurns && !ContractTravel::mayArrive(this, target, turns)) continue;
			++probes;
			if (CvPlot* step = AI_landRetreatStep(target, flags, turns, budget))
			{
				if (candidate.danger <= 0)
				{
					AI_rememberNavalCommitment(LAND_REFUGE, target, flags);
					if (order[KIND] == LAND_REFUGE) order[TARGET_UNIT] = candidate.city->getID();
				}
				return AI_issueLandRetreat(step, flags);
			}
		}
	}
	return false;
}
