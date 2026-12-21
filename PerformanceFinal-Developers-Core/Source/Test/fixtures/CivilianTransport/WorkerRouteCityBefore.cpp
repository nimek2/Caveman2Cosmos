bool CvUnitAI::AI_routeCity()
{
	ROAD_MOVEMENT_CALLER(WORKER_ROUTE);
	PATH_OPP_ELEMENT(WORKER_ROUTE);
	AI_PERF_SCOPE(WORKER_ROUTE);
	PROFILE_FUNC();
	FAssert(canBuildRoute());

	if (!canBuildRoute())
	{
		return false;
	}
	const int iBasePathFlags = MOVE_SAFE_TERRITORY | MOVE_AVOID_ENEMY_UNITS | MOVE_OUR_TERRITORY | MOVE_RECONSIDER_ON_LEAVING_OWNED | MOVE_NO_ENEMY_TERRITORY;

	const CvPlayerAI& player = GET_PLAYER(getOwner());
    WorkerRouteQueryMemo::Scope workerRouteQueries(getOwner(), GC.getMap().getType(), GC.getMap().numPlots());

	foreach_(const CvCity * cityX, player.cities())
	{
		if (!AI_plotValid(cityX->plot())
		|| !UnitTravelConnectivity::landUnitCanReach(this, cityX->plot()))
		{
			continue;
		}

		CvCity* pRouteToCity = cityX->AI_getRouteToCity();

		if (!pRouteToCity
        || !UnitTravelConnectivity::landUnitCanReach(this, pRouteToCity->plot())
		|| cityX->plot()->isVisibleEnemyUnit(this)
		|| pRouteToCity->plot()->isVisibleEnemyUnit(this)
		|| player.AI_plotTargetMissionAIs(pRouteToCity->plot(), MISSIONAI_BUILD, getGroup()) != 0
		|| !generatePath(cityX->plot(), iBasePathFlags, true)
		|| !generatePath(pRouteToCity->plot(), iBasePathFlags, true))
		{
			continue;
		}
        // Orders can execute immediately. End the read-only memo before
        // changing any route, group, ownership, treasury or build legality.
        workerRouteQueries.end();
		if (getGroup()->pushMissionInternal(MISSION_ROUTE_TO, cityX->getX(), cityX->getY(), MOVE_SAFE_TERRITORY | MOVE_WITH_CAUTION | MOVE_NO_ENEMY_TERRITORY, false, false, MISSIONAI_BUILD, pRouteToCity->plot()))
		{
			getGroup()->pushMission(MISSION_ROUTE_TO, pRouteToCity->getX(), pRouteToCity->getY(), MOVE_SAFE_TERRITORY | MOVE_WITH_CAUTION | MOVE_NO_ENEMY_TERRITORY, (getGroup()->getLengthMissionQueue() > 0), false, MISSIONAI_BUILD, pRouteToCity->plot());

			return true;
		}
	}
	return false;
}
