// Included once from CvPlayerAI.cpp. No saved fields or retained game pointers.
namespace TurnIndexes
{
	bool units = false, sites = false;
	static int plotID(const CvPlot& p) { return GC.getMap().plotNum(p.getX(), p.getY()); }
	static bool valid(int id) { return id >= 0 && id < MAX_PLAYERS; }

	// Ordered by free-list slot, with a generation check at lookup. A query
	// takes an ID snapshot before pathfinding can re-enter game code.
	typedef std::pair<int, int> UnitKey;
	typedef std::map<int, int> IDs;
	struct Target
	{
		int type, plot;
		UnitKey unit;
		explicit Target(const CvSelectionGroup& g) : type(g.AI_getMissionAIType()), plot(-1), unit(-1,-1)
		{
			const CvPlot* p = g.AI_getMissionAIPlot();
			if (p) plot = plotID(*p);
			const CvUnit* u = g.AI_getMissionAIUnit();
			if (u) unit = UnitKey(u->getOwner(), u->getID());
		}
	};
	struct Missions
	{
		unsigned int queries;
		bool ready;
		std::map<int, Target> prior;
		std::map<int, IDs> byType, byPlot;
		std::map<UnitKey, IDs> byUnit;
		Missions() : queries(0), ready(false) {}
		void clear()
		{
			queries = 0;
			ready = false;
			prior.clear(); byType.clear(); byPlot.clear(); byUnit.clear();
		}
		template<class Key>
		static void unlink(std::map<Key, IDs>& index, const Key& key, int slot)
		{
			typename std::map<Key, IDs>::iterator it = index.find(key);
			if (it != index.end())
			{
				it->second.erase(slot);
				if (it->second.empty()) index.erase(it);
			}
		}
		void erase(int id)
		{
			std::map<int, Target>::iterator it = prior.find(id);
			if (it == prior.end()) return;
			const int slot = id & FLTA_INDEX_MASK;
			const Target& t = it->second;
			if (t.plot >= 0)
			{
				unlink(byType, t.type, slot);
				unlink(byPlot, t.plot, slot);
			}
			if (t.unit.first >= 0) unlink(byUnit, t.unit, slot);
			prior.erase(it);
		}
		void insert(const CvSelectionGroup& g)
		{
			const int id = g.getID(), slot = id & FLTA_INDEX_MASK;
			const Target t(g);
			if (t.plot < 0 && t.unit.first < 0) return;
			prior.insert(std::make_pair(id, t));
			if (t.plot >= 0)
			{
				byType[t.type][slot] = id;
				byPlot[t.plot][slot] = id;
			}
			if (t.unit.first >= 0) byUnit[t.unit][slot] = id;
		}
		bool use(const CvPlayer& player)
		{
			if (ready) return true;
			// Avoid constructing three maps for a handful of questions.
			const int size = player.getNumSelectionGroups();
			if (size < 32 || ++queries < 32 || queries * (unsigned int)size < 8192u) return false;
			foreach_(const CvSelectionGroup* group, player.groups()) insert(*group);
			ready = true;
			return true;
		}
	};
	static Missions indexes[MAX_PLAYERS];

	void mission(const CvSelectionGroup& g)
	{
		if (!units || !valid(g.getOwner())) return;
		Missions& m = indexes[g.getOwner()];
		if (!m.ready) return;
		m.erase(g.getID());
		m.insert(g);
	}
	void removed(int owner, int id)
	{
		if (units && valid(owner) && indexes[owner].ready) indexes[owner].erase(id);
	}

	class Candidates
	{
		const CvPlayer& player;
		bool indexed;
		int cursor;
		std::vector<int> ids;

		template<class Key>
		void take(const std::map<Key, IDs>& index, const Key& key)
		{
			typename std::map<Key, IDs>::const_iterator it = index.find(key);
			if (it != index.end())
				for (IDs::const_iterator i = it->second.begin(); i != it->second.end(); ++i)
					ids.push_back(i->second);
		}
	public:
		Candidates(const CvPlayer& p, int missionType, const CvUnit* unit, const CvPlot* city)
			: player(p), indexed(false), cursor(-1)
		{
			if (!units || !valid(p.getID()) || (!city && !unit && missionType == NO_MISSIONAI)) return;
			Missions& m = indexes[p.getID()];
			if (!m.use(p)) return;
			indexed = true;
			if (unit) take(m.byUnit, UnitKey(unit->getOwner(), unit->getID()));
			else if (!city) take(m.byType, missionType);
			else
			{
				IDs nearby;
				for (int dx = -1; dx <= 1; ++dx)
					for (int dy = -1; dy <= 1; ++dy)
					{
						const CvPlot* q = plotXY(city->getX(), city->getY(), dx, dy);
						if (!q) continue;
						std::map<int, IDs>::const_iterator it = m.byPlot.find(plotID(*q));
						if (it != m.byPlot.end()) nearby.insert(it->second.begin(), it->second.end());
					}
				for (IDs::const_iterator i = nearby.begin(); i != nearby.end(); ++i) ids.push_back(i->second);
			}
		}
		CvSelectionGroup* next()
		{
			if (!indexed) return cursor < 0 ? player.firstSelectionGroup(&cursor) : player.nextSelectionGroup(&cursor);
			while (++cursor < (int)ids.size())
			{
				CvSelectionGroup* g = player.getSelectionGroup(ids[cursor]);
				if (g && g->getID() == ids[cursor] && g->getOwner() == player.getID()
					&& (!g->getHeadUnit() || !player.isTempUnit(g->getHeadUnit()))) return g;
			}
			return NULL;
		}
	};

	// Bitmaps preserve plot order. A plot can leave the history while it
	// decays, then re-enter it during the separate source pass.
	struct Mask
	{
		std::vector<unsigned int> words;
		void mark(int id, bool present)
		{
			if (id < 0 || (size_t)(id >> 5) >= words.size()) return;
			const unsigned int bit = 1u << (id & 31);
			if (present) words[id >> 5] |= bit;
			else words[id >> 5] &= ~bit;
		}
	};
	static Mask occupied, history[MAX_PLAYERS];
	void occupancy(const CvPlot& plot)
	{
		if (!occupied.words.empty()) occupied.mark(plotID(plot), plot.getNumUnits() != 0);
	}
	void danger(const CvPlot& plot, int owner, bool present)
	{
		if (valid(owner) && !history[owner].words.empty()) history[owner].mark(plotID(plot), present);
	}
	Plots::Plots(int owner, int size) : mask(NULL), count(size)
	{
		if (!units || size <= 0 || (owner != NO_PLAYER && !valid(owner))) return;
		Mask& m = owner == NO_PLAYER ? occupied : history[owner];
		if (m.words.size() != (size_t)((size+31)/32))
		{
			m.words.assign((size+31)/32, 0u);
			for (int i = 0; i < size; ++i)
			{
				const CvPlot* p = GC.getMap().plotByIndex(i);
				if (owner == NO_PLAYER ? p->getNumUnits() != 0 : p->getDangerCount(owner) != 0)
					m.mark(i, true);
			}
		}
		mask = &m.words[0];
	}

	struct Settlement
	{
		int team, cities, last, interval;
		std::set<int> dirty;
		Settlement() : team(-1), cities(-1), last(-1), interval(15) {}
	};
	static Settlement settlements[MAX_PC_PLAYERS];

	void landscape(const CvPlot& p, int team)
	{
		if (!sites) return;
		for (int i = 0; i < MAX_PC_PLAYERS; ++i)
		{
			Settlement& s = settlements[i];
			if (s.team < 0 || (team != NO_TEAM && s.team != team) || s.dirty.size() >= 128) continue;
			if (team != NO_TEAM || p.isRevealed((TeamTypes)s.team, false)) s.dirty.insert(plotID(p));
		}
	}

	static void around(std::set<int>& result, int index, int radius)
	{
		const CvPlot* center = GC.getMap().plotByIndex(index);
		if (!center) return;
		for (int dx = -radius; dx <= radius; ++dx)
			for (int dy = -radius; dy <= radius; ++dy)
			{
				const CvPlot* p = plotXY(center->getX(), center->getY(), dx, dy);
				if (p) result.insert(plotID(*p));
			}
	}

	// Return true for the original full invalidation. A local update must
	// also undo the exclusion zones left by the previous four selections.
	static bool fullReview(const CvPlayerAI& p, bool& pending, const std::vector<int>& selected)
	{
		if (!sites) return true;
		if (!EmpireAI::plan(p))
		{
			if (p.getID() >= 0 && p.getID() < MAX_PC_PLAYERS && settlements[p.getID()].team >= 0)
				settlements[p.getID()] = Settlement();
			return true;
		}
		Settlement& s = settlements[p.getID()];
		const int turn = GC.getGame().getGameTurn();
		const bool active = p.AI_getNumAIUnits(UNITAI_SETTLE) > 0;
		const bool training = p.AI_getNumTrainAIUnits(UNITAI_SETTLE) > 0;
		const bool changed = s.team != p.getTeam() || s.cities != p.getNumCities();
		const int delay = training ? 3 + p.getID() % 3 : s.interval;
		if (active || !p.getNumCities() || changed || s.last < 0 || turn < s.last
			|| turn - s.last >= delay || s.dirty.size() >= 128)
		{
			s.interval = active || training || changed || !s.dirty.empty() ? 15 : 30;
			s.last = turn;
			s.team = p.getTeam();
			s.cities = p.getNumCities();
			s.dirty.clear();
			return true;
		}
		if (s.dirty.empty()) return false;
		std::set<int> affected;
		for (std::set<int>::const_iterator it = s.dirty.begin(); it != s.dirty.end(); ++it)
			around(affected, *it, 2 * CITY_PLOTS_RADIUS);
		s.dirty.clear();
		if (!pending)
			for (size_t i = 0; i < selected.size(); ++i) around(affected, selected[i], 2 * CITY_PLOTS_RADIUS);
		pending = true;
		for (std::set<int>::const_iterator it = affected.begin(); it != affected.end(); ++it)
		{
			CvPlot* q = GC.getMap().plotByIndex(*it);
			CvArea* area = q->area();
			if (!area || !area->hasBestFoundValue(p.getID()))
			{
				q->clearFoundValue(p.getID());
				continue;
			}
			const int best = area->getBestFoundValue(p.getID());
			const bool revealed = q->isRevealed(p.getTeam(), false);
			const int old = revealed ? q->getFoundValue(p.getID()) : best;
			const int score = revealed ? p.AI_foundValue(q->getX(), q->getY()) : 0;
			q->setFoundValue(p.getID(), score);
			if (score > best) area->setBestFoundValue(p.getID(), score);
			else if (old >= best && score < best) area->setBestFoundValue(p.getID(), -1);
		}
		return false;
	}

	void forget(int owner)
	{
		if (!valid(owner)) return;
		indexes[owner].clear();
		if (owner < MAX_PC_PLAYERS) settlements[owner] = Settlement();
	}

	void beginRound(bool processUnits, bool manageSites)
	{
		if (units)
		{
			for (int i = 0; i < MAX_PLAYERS; ++i) indexes[i].clear();
			if (!processUnits)
			{
				occupied.words.clear();
				for (int i = 0; i < MAX_PLAYERS; ++i) history[i].words.clear();
			}
		}
		if (sites && !manageSites)
			for (int i = 0; i < MAX_PC_PLAYERS; ++i) settlements[i] = Settlement();
		units = processUnits;
		sites = manageSites;
	}

	void reset() { beginRound(false, false); }
}
