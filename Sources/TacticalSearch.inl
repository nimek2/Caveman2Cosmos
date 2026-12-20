// Included by CvUnitAI.cpp. Only plot numbers survive a decision.
namespace Tactical
{
	static CvCity* nearestHome(const CvPlot& origin, PlayerTypes owner)
	{
		Dispatch::Search search;
		search.start(SmartPath::citiesOf(owner), origin.getX(), origin.getY());
		int best = MAX_INT;
		CvCity* result = NULL;
		for (int id = search.next(); id >= 0; id = search.next())
		{
			CvPlot* p = GC.getMap().plotByIndex(id);
			if (stepDistance(origin.getX(), origin.getY(), p->getX(), p->getY()) > best) break;
			CvCity* city = p->getPlotCity();
			if (!city || city->getOwner() != owner || city->area() != origin.area()) continue;
			const int d = plotDistance(origin.getX(), origin.getY(), p->getX(), p->getY());
			if (d < best || (d == best && result && city->getIndex() < result->getIndex()))
			{
				best = d;
				result = city;
			}
		}
		return result;
	}

	// The caller still checks ownership, detection, odds and exact movement.
	// The legacy iterator is constructed only when its set was populated.
	class Targets
	{
		CvReachablePlotSet reachable;
		bst::optional<CvReachablePlotSet::const_iterator> cursor;
		std::vector<std::pair<int,int> > nearby;
		size_t position;
	public:
		Targets(const CvUnit& u, int range, bool coast, bool indexed)
			: reachable(u.getGroup(), coast ? MOVE_AVOID_ENEMY_WEIGHT_3 | MOVE_ALLOW_ADJACENT_COASTAL : 0), position(0)
		{
			if (!indexed)
			{
				reachable.Populate(range);
				cursor = reachable.begin();
				return;
			}
			if (coast)
			{
				const SmartPlots::IDs& ids = SmartPlots::coast();
				for (size_t i = 0; i < ids.size(); ++i)
				{
					const CvPlot* p = GC.getMap().plotByIndex(ids[i]);
					if (p->isOwned() && p->getTeam() != u.getTeam())
						nearby.push_back(std::make_pair(stepDistance(u.getX(), u.getY(), p->getX(), p->getY()), ids[i]));
				}
			}
			else
			{
				const int count = GC.getMap().numPlots();
				TurnIndexes::Plots visible(TurnIndexes::VISIBLE_UNITS, u.getTeam(), count);
				// Restrict mask reads to the local rows. A wrapping seam may
				// split the square, so use the wrapped distance there.
				const int w = GC.getMap().getGridWidth(), h = GC.getMap().getGridHeight();
				const int left = GC.getMap().isWrapX() ? 0 : std::max(0, u.getX() - range);
				const int right = GC.getMap().isWrapX() ? w-1 : std::min(w-1, u.getX() + range);
				const int low = GC.getMap().isWrapY() ? 0 : std::max(0, u.getY() - range);
				const int high = GC.getMap().isWrapY() ? h-1 : std::min(h-1, u.getY() + range);
				for (int id = visible.next(low*w + left); id <= high*w + right; )
				{
					const int x = id % w;
					if (x < left || x > right)
					{
						id = visible.next(id - x + left + (x > right ? w : 0));
						continue;
					}
					const CvPlot* p = GC.getMap().plotByIndex(id);
					const int d = stepDistance(u.getX(), u.getY(), p->getX(), p->getY());
					if (d <= range && p->area() == u.area())
						nearby.push_back(std::make_pair(d, id));
					id = visible.next(id + 1);
				}
			}
			std::sort(nearby.begin(), nearby.end());
		}
		CvPlot* next()
		{
			if (!cursor) return position < nearby.size() ? GC.getMap().plotByIndex(nearby[position++].second) : NULL;
			if (*cursor == reachable.end()) return NULL;
			CvPlot* p = cursor->plot();
			++(*cursor);
			return p;
		}
	};

	// Soft reservations only. A surviving group must still be at the step it
	// committed to. An immediate attack never waits for a distant responder.
	struct Response { int group, head, step; };
	typedef std::multimap<std::pair<int,int>, Response> Responses;
	static Responses& responses()
	{
		static Responses records;
		static int turn = -1;
		static unsigned version = 0;
		if (turn != GC.getGame().getGameTurn() || version != Staging::revision)
		{
			turn = GC.getGame().getGameTurn();
			version = Staging::revision;
			records.clear();
		}
		return records;
	}
	static bool covered(const CvUnit& u, const CvPlot& target, int enemies)
	{
		if (!Support::use(u.getOwner()) || stepDistance(u.getX(), u.getY(), target.getX(), target.getY()) <= 1) return false;
		const std::pair<int,int> key(u.getOwner(), Staging::number(target));
		Responses& records = responses();
		for (Responses::iterator i = records.lower_bound(key); i != records.end() && i->first == key; ++i)
		{
			const Response& r = i->second;
			const CvSelectionGroup* g = GET_PLAYER(u.getOwner()).getSelectionGroup(r.group);
			if (g && g != u.getGroup() && g->getHeadUnit() && g->getHeadUnit()->getID() == r.head
				&& g->plot() && Staging::number(*g->plot()) == r.step && !g->canAllMove())
			{
				enemies -= g->getNumUnits();
				if (enemies <= 0) return true;
			}
		}
		return false;
	}
	static bool respond(CvUnit& u, CvPlot* step, CvPlot* target)
	{
		if (!target || !Support::use(u.getOwner()))
			return u.getGroup()->pushMissionInternal(MISSION_MOVE_TO, step->getX(), step->getY());
		const std::pair<int,int> key(u.getOwner(), Staging::number(*target));
		const Response r = {u.getGroup()->getID(), u.getID(), Staging::number(*step)};
		// Executing the mission can kill the unit.
		if (!u.getGroup()->pushMissionInternal(MISSION_MOVE_TO, step->getX(), step->getY())) return false;
		responses().insert(std::make_pair(key, r));
		return true;
	}
}

namespace Tactical
{
	static void releaseJoiners(const CvUnit& transport)
	{
		const CvPlayer& player = GET_PLAYER(transport.getOwner());
		std::vector<int> ids;
		TurnIndexes::missionGroups(transport.getOwner(), MISSIONAI_GROUP, ids);
		for (size_t i = 0; i < ids.size(); ++i)
		{
			CvSelectionGroup* g = player.getSelectionGroup(ids[i]);
			if (!g || g == transport.getGroup() || g->AI_getMissionAIType() != MISSIONAI_GROUP
				|| g->getHeadUnitAI() != transport.AI_getUnitAIType()) continue;
			const CvUnit* target = g->AI_getMissionAIUnit();
			if (target && target->getGroup() == transport.getGroup()) g->clearMissionQueue();
		}
	}

	static CvCity* landingGoal(const CvUnitAI& ship)
	{
		if (!Staging::managed(ship)) return NULL;
		const Staging::Board& board = Staging::boards[ship.getOwner()];
		Staging::Orders::const_iterator order = board.orders.find(ship.getGroup()->getID());
		for (size_t i = 0; i < board.fronts.size(); ++i)
		{
			const Staging::Front& f = board.fronts[i];
			if (f.naval && (f.city == Staging::number(*ship.plot()) ||
				(order != board.orders.end() && order->second.head == ship.getID() && order->second.goal == f.goal)))
				return Staging::target(f, ship);
		}
		return NULL;
	}

	static int landingTurns(const CvPlot* from, const CvPlot* beach, int moves, bool smart)
	{
		// StepFinder may have no water-to-land path. This estimate only
		// coordinates arrivals. Boarding and the final path remain live.
		int d = GC.getMap().calculatePathDistance(from, beach);
		if (smart && d < 0) d = stepDistance(from->getX(), from->getY(), beach->getX(), beach->getY());
		return (10 * d + 5) / (10 * std::max(1, moves));
	}

	// Cache only empty home/neutral land (zero) and empty visible ocean.
	// Foreign water and land, units, resources and city effects remain live.
	struct AirFootprint
	{
		int base, team, range, turn, ocean;
		unsigned version;
		unsigned long long stamp;
		std::vector<int> live;
		AirFootprint() : base(-1) {}
	};
	class AirScan
	{
		CvPlot::rect_iterator cursor;
		const AirFootprint* entry;
		size_t position;
	public:
		AirScan(const CvPlot& base, TeamTypes team, int range, bool enabled)
			: cursor(base.rect(range, range).begin()), entry(NULL), position(0)
		{
			if (!enabled || range < 0 || range > 15) return;
			static AirFootprint cache[32];
			const int id = Staging::number(base);
			AirFootprint& f = cache[(id + 7 * range + team) % 32];
			entry = &f;
			const unsigned long long stamp = TurnIndexes::stamp(base.getX(), base.getY(), team, range);
			const int turn = GC.getGame().getGameTurn();
			if (f.base == id && f.team == team && f.range == range && f.turn == turn
				&& f.version == Staging::revision && f.stamp == stamp) return;
			f.base = id; f.team = team; f.range = range; f.turn = turn;
			f.version = Staging::revision; f.stamp = stamp;
			f.live.clear();
			f.ocean = 0;
			for (; cursor != CvPlot::endRect(); ++cursor)
			{
				const CvPlot* p = *cursor;
				if (!p->area() || plotDistance(base.getX(), base.getY(), p->getX(), p->getY()) > range) continue;
				if (!p->getNumUnits() && (!p->isOwned() || p->getTeam() == team))
				{
					if (p->isWater() && p->isVisible(team, false) && !p->area()->isLake())
						f.ocean += p->isOwned() ? 2 : 1;
				}
				else f.live.push_back(Staging::number(*p));
			}
		}
		int ocean() const { return entry ? entry->ocean : 0; }
		const CvPlot* next()
		{
			if (entry) return position < entry->live.size() ? GC.getMap().plotByIndex(entry->live[position++]) : NULL;
			if (cursor == CvPlot::endRect()) return NULL;
			const CvPlot* p = *cursor;
			++cursor;
			return p;
		}
	};
}
