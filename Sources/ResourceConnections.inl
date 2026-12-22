// Included in ConnectionRequests. The board is per map and player. A job
// describes the next missing road, not a path from a particular worker.
namespace {
struct RoadStep {
    int plot, gap, builds, steps;
    RoadStep(int p, int g, int b, int s) : plot(p), gap(g), builds(b), steps(s) {}
    bool operator<(const RoadStep& other) const {
        if (builds != other.builds) return builds > other.builds;
        if (steps != other.steps) return steps > other.steps;
        return plot > other.plot;
    }
};

void planResource(PlayerTypes owner, CvPlot* source, const CvPlot* capital, std::vector<ResourceJob>& jobs)
{
    const CvPlayer& player = GET_PLAYER(owner);
    const TeamTypes team = player.getTeam();
    const int start = index(source);
    std::priority_queue<RoadStep> open;
    std::set<int> seen;
    const bool needsRoad = !source->isRoute();
    if (needsRoad && player.getBestRoute(source) == NO_ROUTE) return;
    open.push(RoadStep(start, needsRoad ? start : -1, needsRoad ? 1 : 0, 0));
    seen.insert(start);

    // Minimize the number of new road tiles, breaking ties by distance.
    // Existing roads can cross an entire disconnected component at zero
    // construction cost. The destination must belong to the capital's full
    // trade network, including its river and coastal links.
    while (!open.empty())
    {
        const RoadStep step = open.top();
        open.pop();
        CvPlot* plot = GC.getMap().plotByIndex(step.plot);
        if (step.gap >= 0 && TradeNetworkViews::connected(owner, plot, capital))
        {
            jobs.push_back(ResourceJob(start, step.gap, step.builds));
            return;
        }
        foreach_(CvPlot* next, plot->adjacent())
        {
            if (next->isWater() || next->getArea() != source->getArea()) continue;
            const int tile = index(next);
            // All edges entering the same tile have the same added cost,
            // so the first settled predecessor gives its cheapest label.
            if (!seen.insert(tile).second) continue;
            if (next->getOwner() != owner && (next->isOwned() || !next->isRevealed(team, false))) continue;
            if (next->isImpassable(team) || next->getBlockadedCount(team) > 0) continue;
            const bool missing = !next->isRoute();
            if (missing && player.getBestRoute(next) == NO_ROUTE) continue;
            open.push(RoadStep(tile, missing ? tile : step.gap, step.builds + (missing ? 1 : 0), step.steps + 1));
        }
    }
}
}

const std::vector<ResourceJob>& resourceJobs(int player)
{
    const PlayerTypes owner = (PlayerTypes)player;
    Board& b = board(owner);
    const CvMap& map = GC.getMap();
    const CvPlayer& empire = GET_PLAYER(owner);
    const CvCity* city = empire.getCapitalCity();
    const int capital = city ? index(city->plot()) : -1;
    const int turn = GC.getGame().getGameTurn();
    const unsigned __int64 roads = TradeNetworkViews::landConnectionRevision(owner, 1);
    const unsigned __int64 bonuses = TradeNetworkViews::observerBonusRevision(map.getType(), owner);
    const unsigned __int64 access = TradeNetworkViews::bonusAccessRevision(owner);
    if (b.resourceTurn == turn && b.capital == capital && b.resourceRevision == state().revision
        && b.resourceRoads == roads && b.resourceBonuses == bonuses && b.resourceAccess == access)
        return b.resources;

    b.resources.clear();
    b.resourceTurn = turn;
    b.capital = capital;
    b.resourceRevision = state().revision;
    b.resourceRoads = roads;
    b.resourceBonuses = bonuses;
    b.resourceAccess = access;
    if (!city) return b.resources;

    const TeamTypes team = empire.getTeam();
    for (int i = 0; i < GC.getNumBonusInfos(); ++i)
    {
        const std::vector<int>& plots = map.getBonusPlotIndices((BonusTypes)i, team);
        for (size_t j = 0; j < plots.size(); ++j)
        {
            CvPlot* source = map.plotByIndex(plots[j]);
            if (source->getOwner() != owner || source->isWater() || source->isImpassable(team)
                || source->getBlockadedCount(team) > 0 || source->getNonObsoleteBonusType(team) == NO_BONUS
                || source->isConnectedToCapital(owner)) continue;
            planResource(owner, source, city->plot(), b.resources);
        }
    }
    std::sort(b.resources.begin(), b.resources.end());
    return b.resources;
}


bool resourceClaimed(int owner, int resource)
{
    Board& b = board(owner);
    std::map<int, std::pair<int,int> >::iterator claim = b.resourceClaims.find(resource);
    if (claim == b.resourceClaims.end()) return false;
    const CvSelectionGroup* group = GET_PLAYER((PlayerTypes)owner).getSelectionGroup(claim->second.first);
    if (group && group->getLengthMissionQueue() > 0 && group->AI_getMissionAIType() == MISSIONAI_BUILD
        && group->AI_getMissionAIPlot() == GC.getMap().plotByIndex(claim->second.second)) return true;
    b.resourceClaims.erase(claim);
    return false;
}

void claimResource(int owner, const ResourceJob& job, int group)
{
    board(owner).resourceClaims[job.resource] = std::make_pair(group, job.work);
}
