#include "UnitWork.h"
// Included once by CvSelectionGroup.cpp. Reuse a mission's remaining steps,
// never its turn numbers, pathfinder nodes, odds or tactical edge costs.
namespace TravelCache
{
	std::vector<CostSlot> costs;
	static unsigned revision = 0, relations = 0;
	static std::vector<unsigned> sectors;
	static unsigned teams[MAX_TEAMS];
	enum { SIDE = 8, SLOTS = 1024, MAX_STEPS = 64, MAX_MEMBERS = 32, MAX_AGE = 3 };

	struct Member
	{
		int id, movement, maximum, damage;
		Member(const CvUnit& u) : id(u.getID()), movement(u.getMovementCharacteristicsHash()),
			maximum(u.maxMoves()), damage(u.getDamagePercent()) {}
		bool operator==(const Member& other) const
		{
			return id == other.id && movement == other.movement
				&& maximum == other.maximum && damage == other.damage;
		}
	};
	struct Route
	{
		int owner, group, team, flags, mission, issued, created, checked;
		unsigned geography, policy, treaties;
		size_t cursor;
		std::vector<Member> members;
		std::vector<int> path;
		Route() : owner(-1), group(0), team(0), flags(0), mission(0), issued(0), created(0),
			checked(0), geography(0), policy(0), treaties(0), cursor(0) {}
	};
	static std::vector<Route> routes;

	void diplomacy() { UnitWork::invalidate(); if (!++relations) routes.clear(); }
	void teamChanged(int team)
	{
		UnitWork::invalidate();
		if (team >= 0 && team < MAX_TEAMS && !++teams[team]) diplomacy();
	}
	void reset()
	{
		UnitWork::invalidate();
		routes.clear();
		costs.clear();
		sectors.clear();
		++relations; // Reused plot numbers on a new map must never match.
		revision = 0;
	}

	static int columns() { return (GC.getMap().getGridWidth() + SIDE - 1) / SIDE; }
	const std::vector<unsigned>& geography()
	{
		if (sectors.empty()) sectors.resize(columns() * ((GC.getMap().getGridHeight()+SIDE-1)/SIDE), 0);
		return sectors;
	}
	unsigned long long policy(int team)
	{
		return ((unsigned long long)relations << 32) | teams[team];
	}

	void changed(const CvPlot& plot)
	{
		UnitWork::invalidate();
		if (sectors.empty() || plot.getX() < 0 || plot.getY() < 0
			|| plot.getX() >= GC.getMap().getGridWidth() || plot.getY() >= GC.getMap().getGridHeight()
			|| GC.getMap().plotByIndex(GC.getMap().plotNum(plot.getX(),plot.getY())) != &plot) return;
		if (!++revision) { reset(); return; }
		sectors[plot.getY()/SIDE * columns() + plot.getX()/SIDE] = revision;
	}

#ifndef USE_OLD_PATH_GENERATOR
	static int id(const CvPlot& p) { return GC.getMap().plotNum(p.getX(), p.getY()); }

	static bool unchanged(const Route& r, const CvPlot& from, const CvPlot& goal)
	{
		if (r.geography == revision) return true;
		// Check the entire corridor, including alternatives off the stored path.
		// A sector center can add at most four steps to each distance. Allow
		// another 16 steps of detour for a new road, tunnel or port.
		const int span = int(r.path.size() - r.cursor - 1) + 3 * SIDE;
		const int width = columns();
		for (int i = 0; i < (int)sectors.size(); ++i)
		{
			if (sectors[i] <= r.geography) continue;
			const int x = std::min(i % width * SIDE + SIDE/2, GC.getMap().getGridWidth()-1);
			const int y = std::min(i / width * SIDE + SIDE/2, GC.getMap().getGridHeight()-1);
			if (stepDistance(from.getX(), from.getY(), x, y)
				+ stepDistance(x, y, goal.getX(), goal.getY()) <= span) return false;
		}
		return true;
	}

	static bool matches(const Route& r, const CvSelectionGroup& group)
	{
		if (r.members.size() != (size_t)group.getNumUnits()) return false;
		size_t i = 0;
		foreach_(const CvUnit* u, group.units())
		{
			if (u->isCargo() || u->hasCargo() || !(r.members[i++] == Member(*u))) return false;
		}
		return true;
	}

	static CvPlot* resume(Route& r, CvSelectionGroup& group, const CvPlot& goal, int turn)
	{
		const CvPlot& from = *group.plot();
		if (turn < r.created || turn - r.created > MAX_AGE || r.team != group.getHeadTeam()
			|| r.treaties != relations || r.policy != teams[r.team] || r.cursor + 1 >= r.path.size()
			|| r.path[r.cursor] != id(from) || !unchanged(r, from, goal) || !matches(r, group)) return NULL;
		CvPlot* next = GC.getMap().plotByIndex(r.path[r.cursor+1]);
		bool war = false;
		if (!NewPathDestValid(&group, goal.getX(), goal.getY(), r.flags, war) || war) return NULL;
		// Units and sight can change without altering terrain. Inspect the
		// remaining corridor once per turn and the immediate edge on every move.
		if (turn != r.checked)
		{
			for (size_t i = r.cursor+1; i < r.path.size(); ++i)
			{
				const CvPlot* p = GC.getMap().plotByIndex(r.path[i]);
				if (!p->isRevealed(group.getHeadTeam(), false) || p->isVisibleEnemyUnit(group.getOwner())) return NULL;
			}
		}
		bool invalid = false;
		CvPlot::NextCachePathEpoch();
		if (!next->isRevealed(group.getHeadTeam(), false) || next->isVisibleEnemyUnit(group.getOwner())
			|| !NewPathValidFunc(&group, from.getX(), from.getY(), next->getX(), next->getY(),
				r.flags, next == &goal, false, 0, invalid)
			|| (next == &goal && !moveToValid(&group, next, r.flags))
			|| next->getTotalTurnDamage(&group) > 0
			|| GET_PLAYER(group.getOwner()).AI_getAnyPlotDanger(next)) return NULL;
		r.checked = turn;
		r.geography = revision;
		++r.cursor;
		return next;
	}

	static CvPlot* missionStep(CvSelectionGroup& group, CvPlot& goal, int flags, int issued)
	{
		const int now = GC.getGame().getGameTurn();
		const unsigned bucket = ((unsigned)group.getID() * 2654435761u + (unsigned)group.getOwner() * 2246822519u) >> 22;
		if (routes.empty()) routes.resize(SLOTS);
		Route& r = routes[bucket];
		if (r.owner == group.getOwner() && r.group == group.getID() && r.flags == flags
			&& r.issued == issued && r.mission == group.AI_getMissionAIType() && r.path.back() == id(goal))
		{
			CvPlot* next = resume(r, group, goal, now);
			if (next) return next;
			// A rejected route must not re-enter through the normal same-turn shortcut.
			group.getPathGenerator()->reset();
		}

		r.owner = -1;
		if (!group.generatePath(group.plot(), &goal, flags)) return NULL;
		CvPlot* first = group.getPathFirstPlot();
		if (!first || first == &goal || group.isAmphibPlot(&goal)) return first;
		r.members.clear();
		foreach_(const CvUnit* u, group.units())
		{
			if (u->hasCargo() || u->isCargo()) return first;
			r.members.push_back(Member(*u));
		}
		const CvPath& path = group.getPath();
		r.path.clear();
		for (CvPath::const_iterator it = path.begin(); it != path.end(); ++it)
		{
			if (r.path.size() > MAX_STEPS) return first;
			r.path.push_back(id(*it.plot()));
		}
		if (r.path.size() < 3 || r.path[1] != id(*first) || r.path.back() != id(goal)) return first;
		geography();
		r.owner = group.getOwner();
		r.group = group.getID();
		r.team = group.getHeadTeam();
		r.flags = flags;
		r.mission = group.AI_getMissionAIType();
		r.issued = issued;
		r.created = r.checked = now;
		r.geography = revision;
		r.policy = teams[r.team];
		r.treaties = relations;
		r.cursor = 1;
		return first;
	}
#endif
}
