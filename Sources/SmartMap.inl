// Included inside TurnIndexes. Allocate only requested layers. The original
// turn indexes and Smart Map Processing share occupancy and danger history.
	bool mapEnabled = false;
	DangerSectors sectors;
	void localChange(const CvPlot& p, int team)
	{
		// The 16-entry group cache is always in use, even without sector indexes.
		if (!mapEnabled) { ++sectors.clock; return; }
		if (!sectors.width)
			sectors.reset(GC.getMap().getGridWidth(), GC.getMap().getGridHeight(), MAX_TEAMS,
				GC.getMap().isWrapX(), GC.getMap().isWrapY());
		sectors.touch(p.getX(), p.getY(), team);
	}
	static Mask occupied, history[MAX_PLAYERS], owned[MAX_PLAYERS], inRadius[MAX_PLAYERS];
	static Mask visible[MAX_TEAMS], known[MAX_TEAMS], teamOwned[MAX_TEAMS], bonuses, unowned;

	// One sorted list per resource on this map. Ownership and technology
	// belong to the querying team and never change these lists.
	typedef std::vector<int> PlotIDs;
	typedef std::map<int, PlotIDs> Deposits;
	static Deposits byBonus;

	static bool initMask(Mask& m, int size)
	{
		if (m.words.size() == (size_t)((size+31)/32)) return false;
		m.words.assign((size+31)/32, 0u);
		return true;
	}

	static bool validTeam(int id) { return id >= 0 && id < MAX_TEAMS; }

	void teamsChanged()
	{
		if (!mapEnabled) return;
		for (int i = 0; i < MAX_TEAMS; ++i) teamOwned[i].words.clear();
		tacticalChange();
	}

	void dropMap()
	{
		sectors.reset(0,0,0,false,false);
		occupied.words.clear();
		bonuses.words.clear();
		byBonus.clear();
		unowned.words.clear();
		for (int i = 0; i < MAX_PLAYERS; ++i)
		{
			history[i].words.clear();
			owned[i].words.clear();
			inRadius[i].words.clear();
		}
		for (int i = 0; i < MAX_TEAMS; ++i)
		{
			visible[i].words.clear();
			known[i].words.clear();
			teamOwned[i].words.clear();
		}
	}

	void visibility(const CvPlot& p, int team, bool value)
	{
		if (mapEnabled && validTeam(team)) visible[team].mark(plotID(p), value);
		localChange(p,team);
	}
	void clearAllSight()
	{
		for (int t=0; t<MAX_TEAMS; ++t)
			std::fill(visible[t].words.begin(),visible[t].words.end(),0u);
		tacticalChange();
	}
	void clearSight(const CvPlot& p)
	{
		if (!mapEnabled) { localChange(p); return; }
		const int id = plotID(p);
		for (int t = 0; t < MAX_TEAMS; ++t) visible[t].mark(id, false);
		localChange(p);
	}
	void revealed(const CvPlot& p, int team, bool value)
	{
		if (mapEnabled && validTeam(team)) known[team].mark(plotID(p), value);
		localChange(p,team);
	}
	void ownership(const CvPlot& p, int oldOwner)
	{
		const int id = plotID(p);
		unowned.mark(id, p.getOwner() == NO_PLAYER);
		if (valid(oldOwner))
		{
			owned[oldOwner].mark(id, false);
			const int team = GET_PLAYER((PlayerTypes)oldOwner).getTeam();
			if (validTeam(team)) teamOwned[team].mark(id, false);
		}
		if (valid(p.getOwner())) owned[p.getOwner()].mark(id, true);
		if (validTeam(p.getTeam())) teamOwned[p.getTeam()].mark(id, true);
		localChange(p);
	}
	void bonus(const CvPlot& p, int oldBonus)
	{
		// Until the first seed the plot itself is the source of truth.
		const int type = p.getBonusType();
		if (bonuses.words.empty() || oldBonus == type) return;
		const int id = plotID(p);
		if (id < 0 || id >= GC.getMap().numPlots() || GC.getMap().plotByIndex(id) != &p) return;
		bonuses.mark(id, type != NO_BONUS);
		if (oldBonus != NO_BONUS)
		{
			PlotIDs& ids = byBonus[oldBonus];
			PlotIDs::iterator pos = std::lower_bound(ids.begin(), ids.end(), id);
			if (pos != ids.end() && *pos == id) ids.erase(pos);
		}
		if (type != NO_BONUS)
		{
			PlotIDs& ids = byBonus[type];
			PlotIDs::iterator pos = std::lower_bound(ids.begin(), ids.end(), id);
			if (pos == ids.end() || *pos != id) ids.insert(pos, id);
		}
	}
	void radius(const CvPlot& p, int owner)
	{
		if (valid(owner)) inRadius[owner].mark(plotID(p), p.isPlayerCityRadius((PlayerTypes)owner));
	}
	void occupancy(const CvPlot& p)
	{
		if (!occupied.words.empty()) occupied.mark(plotID(p), p.getNumUnits() != 0);
	}
	void danger(const CvPlot& p, int owner, bool present)
	{
		if (valid(owner) && !history[owner].words.empty()) history[owner].mark(plotID(p), present);
	}

	static void seedOccupied(int size)
	{
		if (initMask(occupied, size))
			for (int i = 0; i < size; ++i)
				if (GC.getMap().plotByIndex(i)->getNumUnits()) occupied.mark(i, true);
	}
	static void seedLand(int size)
	{
		if (!initMask(bonuses, size)) return;
		byBonus.clear();
		initMask(unowned, size);
		for (int i = 0; i < MAX_PLAYERS; ++i) initMask(owned[i], size);
		for (int i = 0; i < size; ++i)
		{
			const CvPlot& p = *GC.getMap().plotByIndex(i);
			if (valid(p.getOwner())) owned[p.getOwner()].mark(i, true);
			else if (p.getOwner() == NO_PLAYER) unowned.mark(i, true);
			const int type = p.getBonusType();
			if (type != NO_BONUS)
			{
				bonuses.mark(i, true);
				byBonus[type].push_back(i);
			}
		}
	}
	static void seedTeam(int team, int size)
	{
		Mask& m = teamOwned[team];
		if (!initMask(m, size)) return;
		for (int i = 0; i < MAX_PLAYERS; ++i)
			if (GET_PLAYER((PlayerTypes)i).getTeam() == team)
				for (size_t j = 0; j < m.words.size(); ++j) m.words[j] |= owned[i].words[j];
	}

	static bool teamOwns(int team, int id)
	{
		return (teamOwned[team].words[id >> 5] & (1u << (id & 31))) != 0;
	}

	int nextBonusPlot(int type, int start, int team, int size)
	{
		if (!mapEnabled) return start;
		if (type < 0 || start >= size) return size;
		seedLand(size);
		Deposits::const_iterator found = byBonus.find(type);
		if (found == byBonus.end()) return size;
		const PlotIDs& ids = found->second;
		const bool ownedOnly = validTeam(team);
		if (ownedOnly) seedTeam(team, size);
		// A callback can change the next deposit. Do not retain iterators.
		for (PlotIDs::const_iterator i = std::lower_bound(ids.begin(), ids.end(), start); i != ids.end(); ++i)
			if (!ownedOnly || teamOwns(team, *i)) return *i;
		return size;
	}

	// Called after checking the observer's reveal rights. A count-only
	// request without fog restrictions can use just the ownership mask.
	int matchingDeposits(int type, int ownerTeam, int observer, BonusSight sight, int size, std::vector<int>* ids)
	{
		if (size <= 0 || type < 0 || !validTeam(observer)) return 0;
		const PlotIDs* list = NULL;
		const bool ownedOnly = validTeam(ownerTeam);
		if (mapEnabled)
		{
			seedLand(size);
			Deposits::const_iterator found = byBonus.find(type);
			if (found == byBonus.end()) return 0;
			list = &found->second;
			if (ownedOnly) seedTeam(ownerTeam, size);
		}
		int count = 0;
		const int limit = list ? (int)list->size() : size;
		for (int i = 0; i < limit; ++i)
		{
			const int id = list ? (*list)[i] : i;
			if (list && ownedOnly && !teamOwns(ownerTeam, id)) continue;
			if (!list || sight != TECH_ONLY)
			{
				const CvPlot& p = *GC.getMap().plotByIndex(id);
				if (!list && (p.getBonusType() != type || (ownedOnly && p.getTeam() != ownerTeam))) continue;
				if (sight == DISCOVERED_DEPOSITS && !p.isRevealed((TeamTypes)observer, false)) continue;
				if (sight == VISIBLE_DEPOSITS && !p.isVisible((TeamTypes)observer, false)) continue;
			}
			if (ids) ids->push_back(id);
			++count;
		}
		return count;
	}

	Plots::Plots(int owner, int size) : left(NULL), right(NULL), neutral(NULL), count(size)
	{
		if ((!units && !mapEnabled) || size <= 0 || !valid(owner)) return;
		Mask& m = history[owner];
		if (initMask(m, size))
			for (int i = 0; i < size; ++i)
				if (GC.getMap().plotByIndex(i)->getDangerCount(owner)) m.mark(i, true);
		left = &m;
	}

	Plots::Plots(Filter filter, int id, int size, int second) : left(NULL), right(NULL), neutral(NULL), count(size)
	{
		if (size <= 0 || filter == ALL_PLOTS) return;
		if ((filter == VISIBLE_UNITS || filter == OCCUPIED || filter == TEAM_UNITS) && (units || mapEnabled))
		{
			seedOccupied(size);
			left = &occupied;
		}
		if (!mapEnabled || filter == OCCUPIED) return;
		if (filter == VISIBLE_UNITS || filter == VISIBLE_TILES || filter == REVEALED_TILES)
		{
			if (!validTeam(id)) return;
			Mask& m = filter == REVEALED_TILES ? known[id] : visible[id];
			if (initMask(m, size))
				for (int i = 0; i < size; ++i)
				{
					const CvPlot& p = *GC.getMap().plotByIndex(i);
					if (filter == REVEALED_TILES ? p.isRevealed((TeamTypes)id, false) : p.isVisible((TeamTypes)id, false))
						m.mark(i, true);
				}
			if (left) right = &m;
			else left = &m;
			return;
		}
		seedLand(size);
		if (filter == TEAM_UNITS)
		{
			if (validTeam(id)) { seedTeam(id,size); right = &teamOwned[id]; }
			return;
		}
		if (filter == ALL_BONUSES) { left = &bonuses; return; }
		if (filter == TEAM_BONUSES && validTeam(id))
		{
			seedTeam(id, size);
			left = &teamOwned[id]; right = &bonuses;
			return;
		}
		if (!valid(id)) return;
		left = &owned[id];
		if (filter == OWNED_BONUSES || filter == ACCESSIBLE_BONUSES) right = &bonuses;
		if (filter == ACCESSIBLE_BONUSES) neutral = &unowned;
		if (filter == FOREIGN_RADIUS && valid(second))
		{
			Mask& m = inRadius[second];
			if (initMask(m, size))
				for (int i = 0; i < size; ++i)
					if (GC.getMap().plotByIndex(i)->isPlayerCityRadius((PlayerTypes)second)) m.mark(i, true);
			right = &m;
		}
	}
