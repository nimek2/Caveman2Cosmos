// Included once by CvReachablePlotSet.cpp. Share the expansion order, never
// iterators, unit pointers, or a previous group's attack/exploration notes.
namespace ReachReuse
{
	typedef stdext::hash_map<CvPlot*, CvReachablePlotInfo> Plots;
	typedef unsigned long long Stamp;
	enum { SLOTS = 48, LIMIT = 1024, MAX_PLOTS = 4096 };
	enum Result { BLOCKED, TERMINAL, THROUGH };

	static int number(const CvPlot& p) { return GC.getMap().plotNum(p.getX(), p.getY()); }

	static Result evaluate(const CvSelectionGroup* group, const CvPlot& from, const CvPlot& to, int flags)
	{
		bool terminal = false;
		const bool valid = ContextFreeNewPathValidFunc(group, from.getX(), from.getY(),
			to.getX(), to.getY(), flags, false, false, 0, NULL, &terminal);
		if (!valid)
		{
			bool war;
			terminal |= NewPathDestValid(group, to.getX(), to.getY(), flags, war);
			return terminal ? TERMINAL : BLOCKED;
		}
		return to.isRevealed(group->getTeam(), false) ? THROUGH : TERMINAL;
	}

	struct Profile
	{
		int owner, team, origin, flags, border, range, type, domain, role, movement, abilities;
		bool operator==(const Profile& p) const
		{
			return origin == p.origin && owner == p.owner && team == p.team && flags == p.flags
				&& range == p.range && border == p.border && type == p.type && domain == p.domain && role == p.role
				&& movement == p.movement && abilities == p.abilities;
		}
	};

	static Profile profile(const CvUnit* u, int team, int id, int flags, int border, int range)
	{
		// The movement hash alone omits e.g. ZoC and city-entry rights.
		const int abilities = u->canMoveAllTerrain() | (u->canMoveImpassable()<<1)
			| (u->isCanMovePeaks()<<2) | (u->canIgnoreZoneofControl()<<3) | (u->canIgnoreNoEntryLevel()<<4)
			| (u->isRivalTerritory()<<5) | (u->isPassage()<<6) | (u->isHiddenNationality()<<7)
			| (u->alwaysInvisible()<<8) | (u->isMadeAttack()<<9) | (u->isBlitz()<<10);
		const Profile key = { u->getOwner(), team, id, flags, border, range,
			u->getUnitType(), u->getDomainType(), u->AI_getUnitAIType(), u->getMovementCharacteristicsHash(), abilities };
		return key;
	}

	// Include failed approaches. An edge becoming legal may open an entirely
	// new branch, even if every plot in the old result is still reachable.
	struct Step
	{
		int from, to;
		unsigned char result, plain;
	};
	struct Entry
	{
		Profile key;
		Stamp policy, tactical, used;
		unsigned geography;
		std::vector<Step> steps;
		bst::shared_ptr<Plots> plots;
		Entry() : key(), policy(0), tactical(0), used(0), geography(0) {}
	};
	static Entry entries[SLOTS];
	static size_t retained = 0;
	static Stamp sequence = 0;
	static bool busy = false;
	static unsigned recent[256];

	static bool verify()
	{
		static const bool enabled = getenv("C2C_REACH_VERIFY") != NULL;
		return enabled;
	}

	static bool equal(const Plots& a, const Plots& b)
	{
		if (a.size() != b.size()) return false;
		Plots::const_iterator j = b.begin();
		for (Plots::const_iterator i = a.begin(); i != a.end(); ++i, ++j)
		{
			if (i->first != j->first || i->second.iStepDistance != j->second.iStepDistance
				|| i->second.iOutsideOwnedDistance != j->second.iOutsideOwnedDistance
				|| i->second.bCanExpand != j->second.bCanExpand) return false;
		}
		return true;
	}

	struct Record
	{
		Entry* slot;
		bool active;
		Record() : slot(NULL), active(false) {}
		~Record() { if (active) busy = false; }

		bool prepare(const CvSelectionGroup& group, int flags, int range, int border, bst::shared_ptr<Plots>& plots)
		{
			const int supported = MOVE_THROUGH_ENEMY | MOVE_IGNORE_DANGER | MOVE_NO_ENEMY_TERRITORY
				| MOVE_SAFE_TERRITORY | MOVE_OUR_TERRITORY | MOVE_NO_LAND_UNITS_ACROSS_WATER
				| MOVE_ALLOW_ADJACENT_COASTAL | MOVE_DECLARE_WAR;
			if (range <= 0 || range > TurnIndexes::DangerSectors::MAX_REACH || (flags & ~supported)
				|| !SmartUnits::enabled || !TurnIndexes::mapEnabled || !SmartPath::enabled
				|| busy || !UnitWork::current() || group.getNumUnits() != 1) return false;

			// A lone first visitor is unlikely to repay the cost of recording.
			// Admission hints never authorize a hit. Losing one only costs work.
			const CvPlot& origin = *group.plot();
			const int id = number(origin);
			unsigned& hint = recent[(unsigned)id % 256];
			const bool seen = hint == (unsigned)id + 1;
			hint = (unsigned)id + 1;
			if (!seen && origin.getNumUnits() < 2) return false;
			const CvUnit* u = group.getHeadUnit();
			if (!u || UnitWork::current()->actor != u || !SmartPath::use(*u) || u->isTempUnit()
				|| u->hasCargo() || u->isAnimal() || u->isSpy() || u->isExcile() || u->isHominid()
				|| u->getUnitInfo().isNoRevealMap() || (u->getDomainType() != DOMAIN_LAND && u->getDomainType() != DOMAIN_SEA)
				|| (GC.getGame().isOption(GAMEOPTION_UNSUPPORTED_ZONE_OF_CONTROL) && !u->canIgnoreZoneofControl()))
				return false;

			// Nested evaluations may read the world, but cannot overwrite an
			// incomplete trace or evict the entry being replayed.
			active = busy = true;
			const int team = group.getTeam();
			unsigned geography;
			const Stamp tactical = TurnIndexes::sectors.region(origin.getX(), origin.getY(), team, range,
				TravelCache::geography(), geography);
			if (!tactical) return false;
			const Stamp policy = TravelCache::policy(team);
			const Profile key = profile(u, team, id, flags, border, range);
			Entry* oldest = entries;
			for (int i = 0; i < SLOTS; ++i)
			{
				Entry& e = entries[i];
				if (!e.used) { if (oldest->used) oldest = &e; continue; }
				if (e.used < oldest->used) oldest = &e;
				if (!(e.key == key)) continue;
				oldest = &e;
				if (policy == e.policy && geography == e.geography
					&& e.plots->find(group.plot()) != e.plots->end() && validate(group, e, tactical))
				{
					plots = e.plots;
					e.used = ++sequence;
					return true;
				}
				break;
			}
			slot = oldest;
			release(*slot);
			slot->key = key;
			slot->geography = geography;
			slot->policy = policy;
			slot->tactical = tactical;
			slot->steps.clear();
			slot->steps.reserve(LIMIT);
			slot->used = 0;
			if (UnitWork::totals()) ++UnitWork::totals()->reachBuilds;
			return false;
		}

		void add(const CvPlot& from, const CvPlot& to, Result result)
		{
			if (slot->steps.size() == LIMIT) { slot = NULL; return; }
			// Only successful moves across empty, revealed, ordinary home
			// or neutral tiles are determined by geography and the profile.
			const bool plain = result == THROUGH && !to.getNumUnits() && !to.isCity(true)
				&& (to.getTeam() == NO_TEAM || to.getTeam() == slot->key.team)
				&& !to.isImpassable((TeamTypes)slot->key.team);
			Step step = { number(from), number(to),
				(unsigned char)result, (unsigned char)plain };
			slot->steps.push_back(step);
		}

		static void release(Entry& e)
		{
			if (e.plots) retained -= e.plots->size();
			e.plots.reset();
			e.used = 0;
		}

		void finish(const bst::shared_ptr<Plots>& plots)
		{
			if (!slot) return;
			// Bound retained map nodes as well as the edge histories. Live
			// callers keep their own reference when an entry is evicted.
			while (retained + plots->size() > MAX_PLOTS)
			{
				Entry* oldest = NULL;
				for (int i = 0; i < SLOTS; ++i)
					if (entries[i].used && (!oldest || entries[i].used < oldest->used)) oldest = &entries[i];
				if (!oldest) return;
				release(*oldest);
			}
			slot->plots = plots;
			retained += plots->size();
			slot->used = ++sequence;
		}

		static bool validate(const CvSelectionGroup& group, const Entry& e, Stamp tactical)
		{
			const bool changed = tactical != e.tactical;
			int saved = 0;
			for (size_t i = 0; i < e.steps.size(); ++i)
			{
				const Step& s = e.steps[i];
				const CvPlot* to = GC.getMap().plotByIndex(s.to);
				if (s.plain && (!changed || (!to->getNumUnits() && to->isRevealed(group.getTeam(), false))))
				{
					++saved;
					continue;
				}
				if (UnitWork::totals()) ++UnitWork::totals()->reachLive;
				if (evaluate(&group, *GC.getMap().plotByIndex(s.from), *to, e.key.flags) != s.result)
					return false;
			}
			if (UnitWork::totals())
			{
				++UnitWork::totals()->reachHits;
				UnitWork::totals()->reachSaved += saved;
			}
			return true;
		}
	};
}
