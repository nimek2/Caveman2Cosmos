// Local to one decision. Upgrade variants share routes, never trainability.
struct UpgradeSearch
{
	const CvCity* hint;
	std::map<int, bool> routes;
	explicit UpgradeSearch(const CvCity* city) : hint(city) {}

	CvCity* choose(const CvUnit& unit, UnitTypes type, int* value)
	{
		const bool sea = unit.getDomainType() == DOMAIN_SEA;
		const CvArea* area = sea && !unit.plot()->isWater() ? unit.plot()->waterArea() : unit.area();
		int best = MAX_INT;
		CvCity* winner = NULL;
		for (int i = 0; i < MAX_PLAYERS; ++i)
		{
			if (!GET_PLAYER((PlayerTypes)i).isAliveAndTeam(unit.getTeam())) continue;
			Dispatch::Search cities;
			cities.start(SmartPath::citiesOf(i), unit.getX(), unit.getY(), NULL, best == MAX_INT ? -1 : best);
			const int seed = hint && hint->getOwner() == i ? GC.getMap().plotNum(hint->getX(), hint->getY()) : -1;
			bool first = seed >= 0;
			for (;;)
			{
				const bool planned = first;
				first = false;
				const int id = planned ? seed : cities.next();
				if (id < 0) break;
				if (!planned && id == seed) continue;
				CvPlot* p = GC.getMap().plotByIndex(id);
				// Rings use stepDistance, a lower bound on plotDistance.
				if (!planned && stepDistance(unit.getX(), unit.getY(), p->getX(), p->getY()) > best) break;
				CvCity* city = p->getPlotCity();
				if (!city || city->getOwner() != i || (sea ? city->waterArea() : city->area()) != area) continue;
				int score = plotDistance(unit.getX(), unit.getY(), p->getX(), p->getY());
				// Restore native player and free-list order on ties, even for a seed.
				const bool tie = winner && winner->getOwner() == i && city->getIndex() < winner->getIndex();
				if (score > best || (score == best && !tie)
					|| !city->canTrain(type, false, false, true, false, false, unit.getUnitType())) continue;
				std::map<int, bool>::iterator route = routes.find(id);
				if (route == routes.end())
					route = routes.insert(std::make_pair(id, unit.generatePath(p, 0, true))).first;
				if (!route->second) score *= 16; // Keep airlift candidates.
				if (score < best || (score == best && tie))
				{
					best = score;
					winner = city;
				}
			}
		}
		if (value) *value = best;
		return winner;
	}
};
