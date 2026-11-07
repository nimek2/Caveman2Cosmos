namespace
{
	const int RoadUpgradeRadius = 8;
	const int RoadUpgradeTurns = 4;
	const unsigned char RoadUpgrade = 1, RoadYieldUpgrade = 2;

	struct RoadUpgradeBoard
	{
		int turn;
		std::vector<unsigned char> plots;
		RoadUpgradeBoard() : turn(-1) {}

		void refresh(const CvPlayerAI& player, CvMap& map)
		{
			const int now = GC.getGame().getGameTurn();
			if (turn == now && plots.size() == (size_t)map.numPlots()) return;
			turn = now;
			plots.assign(map.numPlots(), 0);
			const CvTeam& team = GET_TEAM(player.getTeam());
			const bool layered = RailRoadRevolution::enabled();
			std::vector<RouteTypes> routes;
			foreach_(const BuildTypes build, RailRoadRevolution::routeBuilds())
			{
				const CvBuildInfo& info = GC.getBuildInfo(build);
				if (!info.isDisabled() && info.getTime() >= 0
					&& (info.getTechPrereq() == NO_TECH || team.isHasTech(info.getTechPrereq()))
					&& (info.getObsoleteTech() == NO_TECH || !team.isHasTech(info.getObsoleteTech())))
					routes.push_back((RouteTypes)info.getRoute());
			}
			const std::vector<int>& owned = player.getOwnedPlotIndices();
			foreach_(const int index, owned)
			{
				const CvPlot* plot = map.plotByIndex(index);
				if (plot->getOwner() != player.getID()) continue;
				const ImprovementTypes improvement = plot->getImprovementType();
				const RouteTypes existing = plot->getRouteType();
				const bool worked = improvement != NO_IMPROVEMENT && plot->isBeingWorked();
				if (!worked && existing == NO_ROUTE) continue;
				unsigned char& flags = plots[index];
				foreach_(const RouteTypes route, routes)
				{
					const CvRouteInfo& info = GC.getRouteInfo(route);
					const RouteTypes layer = plot->getRouteTypeForBuild(route);
					if (layer == route || (layer != NO_ROUTE && GC.getRouteInfo(layer).getValue() > info.getValue())
						|| (layered && info.isRailInfrastructure() && !RailRoadRevolution::usefulRailPlot(*plot, player.getID())))
						continue;
					if (existing != NO_ROUTE) flags |= RoadUpgrade;
					if (worked)
					{
						const CvImprovementInfo& yield = GC.getImprovementInfo(improvement);
						for (int i = 0; i < NUM_YIELD_TYPES; ++i)
							if (yield.getRouteYieldChanges(route, i) > (existing == NO_ROUTE ? 0 : yield.getRouteYieldChanges(existing, i)))
								flags |= RoadYieldUpgrade;
					}
					if (flags == (RoadUpgrade | RoadYieldUpgrade) || (!worked && flags)) break;
				}
			}
		}
	};

	typedef std::map<std::pair<int, int>, RoadUpgradeBoard> RoadUpgradeBoards;
	RoadUpgradeBoards& roadUpgradeBoards() { static RoadUpgradeBoards boards; return boards; }
}

void CvWorkerService::GetRoadUpgradeJobs(const CvUnitAI& worker, bool yieldOnly, std::vector<int>& jobs)
{
	CvMap& map = GC.getMap();
	const CvPlayerAI& player = GET_PLAYER(worker.getOwner());
	RoadUpgradeBoard& board = roadUpgradeBoards()[std::make_pair(map.getType(), worker.getOwner())];
	board.refresh(player, map);
	const unsigned char lane = yieldOnly ? RoadYieldUpgrade : RoadUpgrade;
	for (int dx = -RoadUpgradeRadius; dx <= RoadUpgradeRadius; ++dx)
		for (int dy = -RoadUpgradeRadius; dy <= RoadUpgradeRadius; ++dy)
		{
			const CvPlot* plot = map.plot(worker.getX() + dx, worker.getY() + dy);
			if (!plot) continue;
			const int index = map.plotNum(plot->getX(), plot->getY());
			if ((board.plots[index] & lane) && plot->getOwner() == worker.getOwner()
				&& UnitTravelConnectivity::landUnitCanReach(&worker, plot) && !plot->isVisibleEnemyUnit(&worker)
				&& ContractTravel::mayArrive(&worker, plot, RoadUpgradeTurns))
				jobs.push_back(index);
		}
	if (jobs.size() <= 1) return;
	std::sort(jobs.begin(), jobs.end());
	jobs.erase(std::unique(jobs.begin(), jobs.end()), jobs.end());
	const TenderRoadGeometry geometry(worker.getTeam(), std::max(1, worker.getGroup()->baseMoves()));
	const int origin = geometry.id(worker.plot());
	const TenderLandHops& hops = geometry.workerHops(origin);
	std::vector<std::pair<int, int> > ranked;
	ranked.reserve(jobs.size());
	foreach_(const int index, jobs)
	{
		int anchor;
		const int cost = geometry.estimate(map.plotByIndex(index), origin, &hops, RoadUpgradeRadius, anchor);
		ranked.push_back(std::make_pair(cost, index));
	}
	std::sort(ranked.begin(), ranked.end());
	for (size_t i = 0; i < ranked.size(); ++i) jobs[i] = ranked[i].second;
}
