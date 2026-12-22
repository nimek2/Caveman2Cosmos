// The shared part depends on the cities and their road network, not the
// worker approaching either end. Keep the first gap from the isolated city.
namespace {
enum { CITY_GAP_DISCONNECTED = -2, CITY_GAP_UNKNOWN = -1 };

// MOVE_OUR_TERRITORY permits teammate tiles. Allow every potential land
// step, including tunnels and water cities, even where a road cannot be
// built. Only an exhausted component proves that the second leg is impossible.
bool cityRoadStep(const CvPlot* plot, TeamTypes team)
{
    return plot->getTeam() == team && (!plot->isWater() || plot->isSeaTunnel() || plot->getPlotCity());
}

bool citiesSeparated(TeamTypes team, int source, int target)
{
    std::vector<int> queue(1, source);
    std::set<int> seen;
    seen.insert(source);
    for (size_t head = 0; head < queue.size(); ++head)
    {
        foreach_(const CvPlot* next, GC.getMap().plotByIndex(queue[head])->adjacent())
        {
            if (!cityRoadStep(next, team)) continue;
            const int tile = index(next);
            if (tile == target) return false;
            if (seen.insert(tile).second)
            {
                if (queue.size() >= 1024) return false;
                queue.push_back(tile);
            }
        }
    }
    return true;
}

int planCityGap(PlayerTypes owner, int source, int target)
{
    const CvPlayer& player = GET_PLAYER(owner);
    const TeamTypes team = player.getTeam();
    std::priority_queue<RoadStep> open;
    std::set<int> seen;
    open.push(RoadStep(source, -1, 0, 0));
    seen.insert(source);
    // The ordinary two-leg order remains available for long or mixed routes.
    for (int left = 1024; left > 0 && !open.empty(); --left)
    {
        const RoadStep step = open.top();
        open.pop();
        if (step.plot == target) return step.gap;
        foreach_(const CvPlot* next, GC.getMap().plotByIndex(step.plot)->adjacent())
        {
            if (next->isWater() || next->getOwner() != owner) continue;
            const int tile = index(next);
            if (!seen.insert(tile).second || next->isImpassable(team) || next->getBlockadedCount(team)) continue;
            const bool gap = !next->isRoute() && !next->getPlotCity();
            if (gap && player.getBestRoute(next) == NO_ROUTE) continue;
            // All incoming edges cost the same at this tile. Minimize new
            // builds first and distance second, as for a resource connection.
            open.push(RoadStep(tile, gap && step.gap < 0 ? tile : step.gap,
                               step.builds + (gap ? 1 : 0), step.steps + 1));
        }
    }
    if (!open.empty()) return CITY_GAP_UNKNOWN;
    return citiesSeparated(team, source, target) ? CITY_GAP_DISCONNECTED : CITY_GAP_UNKNOWN;
}

int cityGapForWorker(CvUnitAI& worker, Pending& job, int flags)
{
    const PlayerTypes owner = worker.getOwner();
    const int turn = GC.getGame().getGameTurn();
    const unsigned __int64 roads = TradeNetworkViews::landConnectionRevision(owner, 1);
    if (job.gapTurn != turn || job.gapRevision != state().emptyRevision || job.gapRoads != roads)
    {
        job.gapTurn = turn;
        job.gapRevision = state().emptyRevision;
        job.gapRoads = roads;
        job.gap = planCityGap(owner, job.from, job.to);
    }
    const int gap = job.gap;
    if (gap == CITY_GAP_DISCONNECTED)
    {
        // pathValidInternal exempts the group's actual tile even when
        // generating a hypothetical path between two other plots.
        if ((flags & MOVE_OUR_TERRITORY) && CvWorkerService::UsesCityJobs(worker)
            && !worker.canMoveAllTerrain() && cityRoadStep(worker.plot(), worker.getTeam()))
            return CITY_GAP_DISCONNECTED;
        return CITY_GAP_UNKNOWN;
    }
    if (gap < 0) return CITY_GAP_UNKNOWN;
    const CvPlot* work = GC.getMap().plotByIndex(gap);
    CvSelectionGroup* group = worker.getGroup();
    if (work->getOwner() != owner || work->isRoute() || work->getPlotCity()
        || (worker.getUnitInfo().isNoRevealMap() && worker.willRevealByMove(work))
        || work->isVisibleEnemyUnit(&worker)
        || GET_PLAYER(owner).AI_plotTargetMissionAIs(work, MISSIONAI_BUILD, group)
        || !UnitTravelConnectivity::landUnitCanReach(&worker, work)
        || group->getBestBuildRoute(work) == NO_ROUTE) return -1;
    if (worker.atPlot(work)) return gap;
    if (!ContractTravel::mayArrive(&worker, work, 6)) return -1;
    // A failed shortcut must not spend the ordinary fallback's search budget.
    PathWorkBudget approach(1200, 8000);
    return group->generatePath(worker.plot(), work, flags, true, NULL, 6, -1, &approach) ? gap : -1;
}
}
