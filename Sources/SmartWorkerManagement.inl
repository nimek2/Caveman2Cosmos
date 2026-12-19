// Included once from CvUnitAI.cpp. Only store plot IDs and coarse eligibility.
// Ownership, legality, mission reservations and movement are live decisions.
#include <set>
#include <map>
namespace WorkerJobs
{
	bool enabled = false;
	typedef std::set<int> Ids;
	struct Entry
	{
		int owner;
		unsigned int flags;
		Entry() : owner(MAX_PLAYERS), flags(0) {}
	};
	static std::vector<Entry> entries;
	static Ids board[MAX_PLAYERS+1][KIND_COUNT], dirty;
	struct CityList
	{
		int owner, id, count;
		std::vector<int> tasks;
		CityList() : owner(-1), id(-1), count(-1) {}
	};
	static std::map<int, CityList> cities;
	void reset()
	{
		enabled = false;
		entries.clear(); dirty.clear(); cities.clear();
		for (int p=0; p<=MAX_PLAYERS; ++p)
			for (int k=0; k<KIND_COUNT; ++k) board[p][k].clear();
	}
	void beginRound(bool on)
	{
		if (enabled && !on) reset();
		enabled = on;
		cities.clear();
	}
	bool use(const CvUnitAI& worker)
	{
		return enabled && worker.getOwner() >= 0 && worker.getOwner() < MAX_PC_PLAYERS
			&& !GET_PLAYER(worker.getOwner()).isHumanPlayer(true) && !worker.isNPC()
			&& !worker.isCargo() && !worker.isAutomated();
	}
	void changed(const CvPlot& p)
	{
		if (enabled && !entries.empty())
		{
			const int i = GC.getMap().plotNum(p.getX(),p.getY());
			if (i >= 0 && (size_t)i < entries.size()) dirty.insert(i);
		}
	}
	void changedCity(const CvCity& c)
	{
		if (enabled) cities.erase(GC.getMap().plotNum(c.getX(),c.getY()));
	}
	void cityTasks(const CvCity& c, std::vector<int>& tasks)
	{
		CityList& list = cities[GC.getMap().plotNum(c.getX(),c.getY())];
		if (list.owner != c.getOwner() || list.id != c.getID() || list.count != c.getNumCityPlots())
		{
			list.owner = c.getOwner(); list.id = c.getID(); list.count = c.getNumCityPlots();
			std::vector<std::pair<int,int> > ranked;
			for (int i=1; i<list.count; ++i)
			{
				const int score = c.AI_getBestBuildValue(i);
				if (score > 0 && c.AI_getBestBuild(i) != NO_BUILD) ranked.push_back(std::make_pair(-score,i));
			}
			std::sort(ranked.begin(),ranked.end());
			list.tasks.clear();
			for (size_t i=0; i<ranked.size(); ++i) list.tasks.push_back(ranked[i].second);
		}
		tasks = list.tasks;
	}
	static void refresh(int i)
	{
		const CvPlot& p = *GC.getMap().plotByIndex(i);
		Entry& old = entries[i];
		Entry cur;
		const bool owned = p.getOwner() != NO_PLAYER;
		if (owned) cur.owner = p.getOwner();
		const bool freeLand = p.getWorkingCity() == NULL;
		const bool undeveloped = p.getImprovementType() == NO_IMPROVEMENT;
		if (owned)
		{
			cur.flags |= 1u << ROAD;
			if (!undeveloped) cur.flags |= 1u << YIELD_ROAD;
			if (freeLand) cur.flags |= 1u << IRRIGATION;
		}
		if (p.getBonusType() != NO_BONUS)
		{
			cur.flags |= 1u << RESOURCE;
			if (owned) cur.flags |= 1u << CONNECTION;
			if (freeLand && undeveloped) cur.flags |= 1u << LAND_BONUS;
		}
		if (undeveloped || !p.isCityRadius()) cur.flags |= 1u << OUTPOST;
		if (old.owner == cur.owner && old.flags == cur.flags) return;
		for (int k=0; k<KIND_COUNT; ++k)
		{
			if (old.flags & (1u<<k)) board[old.owner][k].erase(i);
			if (cur.flags & (1u<<k)) board[cur.owner][k].insert(i);
		}
		old = cur;
	}
	List::List(const CvUnitAI& worker, Kind kind) : position(0), nearby(0), active(use(worker))
	{
		if (!active) return;
		const int count = GC.getMap().numPlots();
		if (entries.size() != (size_t)count)
		{
			reset(); enabled = true;
			entries.resize(count);
			for (int i=0; i<count; ++i) refresh(i);
		}
		while (!dirty.empty())
		{
			const int i = *dirty.begin();
			dirty.erase(dirty.begin());
			refresh(i);
		}
		std::vector<int> distant;
		for (int pass=0; pass<2; ++pass)
		{
			const Ids& jobs = board[pass ? MAX_PLAYERS : (int)worker.getOwner()][kind];
			for (Ids::const_iterator it=jobs.begin(); it!=jobs.end(); ++it)
			{
				const CvPlot& p = *GC.getMap().plotByIndex(*it);
				if (pass && !p.isRevealed(worker.getTeam(),false)) continue;
				if (!SmartPath::workArea(worker, p, kind == RESOURCE || p.getArea() == worker.getArea())) continue;
				const int d = stepDistance(worker.getX(),worker.getY(),p.getX(),p.getY());
				if (d <= 4) plots.push_back(*it);
				else distant.push_back(*it);
			}
		}
		nearby = plots.size();
		plots.insert(plots.end(),distant.begin(),distant.end());
	}
}
