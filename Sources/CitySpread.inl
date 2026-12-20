// Included by CvGame.cpp after the game types are defined.
namespace CitySpread
{
	static unsigned int version = 1;
	static std::vector<int> techs;
	static std::vector<TechTypes> prerequisites;
	static std::vector<std::vector<CorporationTypes> > competition;
	static std::vector<unsigned char> table;

	static bool indexed = false;
	static std::vector<ReligionTypes> religions;
	static std::vector<CorporationTypes> corporations;

	static void indexEffects()
	{
		if (indexed) return;
		indexed = true;
		for (int i = 0; i < GC.getNumReligionInfos(); ++i)
			if (!GC.getReligionInfo((ReligionTypes)i).getPropertyManipulators()->empty())
				religions.push_back((ReligionTypes)i);
		for (int i = 0; i < GC.getNumCorporationInfos(); ++i)
			if (!GC.getCorporationInfo((CorporationTypes)i).getPropertyManipulators()->empty())
				corporations.push_back((CorporationTypes)i);
	}

	const std::vector<ReligionTypes>& religionEffects() { indexEffects(); return religions; }
	const std::vector<CorporationTypes>& corporationEffects() { indexEffects(); return corporations; }

	void reset()
	{
		indexed = false;
		religions.clear();
		corporations.clear();
		++version;
		techs.clear();
		prerequisites.clear();
		competition.clear();
		table.clear();
	}

	void techChanged(int team)
	{
		++version;
		if (team >= 0 && team < (int)techs.size()) techs[team] = -1;
	}

	void mintChanged() { ++version; }

	int techCount(TeamTypes team)
	{
		if (techs.empty()) techs.assign(MAX_TEAMS, -1);
		int& n = techs[team];
		if (n < 0)
		{
			n = 0;
			for (int i = 0; i < GC.getNumTechInfos(); ++i)
				if (GET_TEAM(team).isHasTech((TechTypes)i)) ++n;
		}
		return n;
	}

	TechTypes prerequisite(CorporationTypes corp)
	{
		if (prerequisites.empty())
		{
			const int count = GC.getNumCorporationInfos();
			prerequisites.assign(count, NO_TECH);
			for (int i = 0; i < GC.getNumBuildingInfos(); ++i)
			{
				const CvBuildingInfo& building = GC.getBuildingInfo((BuildingTypes)i);
				const int id = building.getGlobalCorporationCommerce();
				if (id >= 0 && id < count && prerequisites[id] == NO_TECH)
					prerequisites[id] = (TechTypes)building.getPrereqAndTech();
			}
		}
		return prerequisites[corp];
	}

	int& Resources::entry(int ownerTeam, CorporationTypes corp)
	{
		const int resourceBase = GC.getCORPORATION_RESOURCE_BASE_INFLUENCE();
		if (values.empty() || version != CitySpread::version || team != ownerTeam || base != resourceBase)
		{
			version = CitySpread::version;
			team = ownerTeam;
			base = resourceBase;
			values.assign(GC.getNumCorporationInfos(), INT_MIN);
		}
		return values[corp];
	}

	static bool compete(CorporationTypes a, CorporationTypes b)
	{
		if (GC.getCorporationInfo(a).isCompetingCorporation(b) || GC.getCorporationInfo(b).isCompetingCorporation(a))
			return true;

		foreach_(const BonusTypes bonus, GC.getCorporationInfo(a).getPrereqBonuses())
			if (algo::any_of_equal(GC.getCorporationInfo(b).getPrereqBonuses(), bonus)) return true;

		return false;
	}

	static void buildCompetition()
	{
		const int count = GC.getNumCorporationInfos();
		competition.resize(count);
		table.assign(count * count, 0);
		for (int a = 0; a < count; ++a)
		{
			for (int b = a; b < count; ++b)
			{
				if (!compete((CorporationTypes)a, (CorporationTypes)b)) continue;
				table[a * count + b] = table[b * count + a] = 1;
				if (a == b) continue;
				competition[a].push_back((CorporationTypes)b);
				competition[b].push_back((CorporationTypes)a);
			}
		}
	}

	static bool competing(CorporationTypes a, CorporationTypes b)
	{
		if (table.empty()) buildCompetition();
		return table[a * GC.getNumCorporationInfos() + b] != 0;
	}

	const std::vector<CorporationTypes>& rivals(CorporationTypes corp)
	{
		if (competition.empty()) buildCompetition();
		return competition[corp];
	}

	const Links& Network::connected(PlayerTypes owner)
	{
		if (rows.empty()) rows.resize(MAX_PLAYERS);
		Row& row = rows[owner];
		if (!row.ready)
		{
			row.ready = true;
			foreach_(const CvCity* city, GET_PLAYER(owner).cities())
			{
				if (city->isConnectedTo(target))
					row.sources.push_back(Link(city, plotDistance(target->getX(), target->getY(), city->getX(), city->getY())));
			}
		}
		return row.sources;
	}

	int Network::corporationMax(PlayerTypes owner, CorporationTypes corp, int spread, int divisor, bool trade, int best)
	{
		const int limit = GC.getMap().maxPlotDistance();
		foreach_(const Link& link, connected(owner))
		{
			int value = link.city->getCorporationInfluence(corp) * spread / 100;
			if (trade) value = value * (100 + GC.getFREE_TRADE_CORPORATION_SPREAD_MOD()) / 100;
			if (value > 0) best = std::max(best, value / std::max(1, divisor * link.distance / limit - 5));
		}
		return best;
	}
}
