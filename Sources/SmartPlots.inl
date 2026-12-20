// Included once by CvPlot.cpp. IDs refer only to the active single-player map.
#include <map>
#include <algorithm>
namespace SmartPlots
{
	bool enabled = false, flagsReady = false;
	std::set<int> flags;
	static int indexOf(const CvPlot& p) { return GC.getMap().plotNum(p.getX(),p.getY()); }

	// Start with all slots awake. A plot may put itself to sleep only when
	// its turn cannot mutate anything or draw RNG. Writes wake it immediately.
	static TurnIndexes::Mask active;
	const TurnIndexes::Mask* turnMask(int size)
	{
		if (!enabled) return NULL;
		if (active.words.size() != (size_t)((size+31)/32))
			active.words.assign((size+31)/32,~0u);
		return &active;
	}
	void wake(const CvPlot& p) { active.mark(indexOf(p),true); }
	void sleepPlot(const CvPlot& p) { active.mark(indexOf(p),false); }

	void flag(const CvPlot& p)
	{
		if (!flagsReady) return;
		const int id = indexOf(p);
		if (id >= 0 && id < GC.getMap().numPlots()) flags.insert(id);
	}

	struct Counts
	{
		std::map<int,int> terrain, features;
	};
	struct Region
	{
		IDs plots;
		int coastal;
		std::map<int,Counts> seen;
		Region() : coastal(0) {}
	};
	static std::map<int,Region> regionsByID;
	static IDs coastline;
	static bool ready = false;
	static void build()
	{
		if (ready) return;
		for (int i=0; i<GC.getMap().numPlots(); ++i)
		{
			const CvPlot& p = *GC.getMap().plotByIndex(i);
			Region& region = regionsByID[p.getArea()];
			region.plots.push_back(i);
			// Default isCoastalLand accepts any adjacent water, including lakes.
			if (!p.isWater())
			{
				foreach_(const CvPlot* q, p.adjacent())
				{
					if (!q->isWater()) continue;
					coastline.push_back(i);
					++region.coastal;
					break;
				}
			}
		}
		ready = true;
	}
	const IDs& areaPlots(int area) { build(); return regionsByID[area].plots; }
	const IDs& coast() { build(); return coastline; }
	int coastalCount(int area) { build(); return regionsByID[area].coastal; }

	// Terrain and feature edits affect both plot turns and regional counts.
	// Revealing a tile only changes the observing team's counts.
	void landscape(const CvPlot& p, int team)
	{
		if (team < 0 && enabled) wake(p);
		if (!ready) return;
		Region& r = regionsByID[p.getArea()];
		if (team < 0) r.seen.clear();
		else r.seen.erase(team);
	}
	int revealed(int area, int team, int type, bool terrain)
	{
		build();
		Region& r = regionsByID[area];
		if (!r.seen.count(team))
		{
			Counts& counts = r.seen[team];
			for (size_t i=0; i<r.plots.size(); ++i)
			{
				const CvPlot& p = *GC.getMap().plotByIndex(r.plots[i]);
				if (!p.isRevealed((TeamTypes)team,false)) continue;
				++counts.terrain[p.getTerrainType()];
				++counts.features[p.getFeatureType()];
			}
		}
		Counts& counts = r.seen[team];
		return terrain ? counts.terrain[type] : counts.features[type];
	}

	// A border counts each land tile once per distinct adjacent player/team.
	// Only the changed owner and the adjacent owners can lose or gain a tile.
	struct Row
	{
		int players[MAX_PLAYERS], teams[MAX_TEAMS];
		IDs outside;
		bool valid;
		Row() : valid(false) {}
	};
	static Row rows[MAX_PLAYERS];
	void borders()
	{
		for (int i=0; i<MAX_PLAYERS; ++i) rows[i].valid = false;
	}
	void ownerChanged(const CvPlot& p, int oldOwner)
	{
		if (enabled) wake(p);
		if (!regions()) return;
		if (TurnIndexes::mapEnabled) TurnIndexes::ownership(p, oldOwner);
		if (oldOwner >= 0) rows[oldOwner].valid = false;
		if (p.isOwned()) rows[p.getOwner()].valid = false;
		foreach_(const CvPlot* q, p.adjacent())
			if (q->isOwned()) rows[q->getOwner()].valid = false;
	}
	static Row& row(int owner)
	{
		Row& r = rows[owner];
		if (r.valid) return r;
		std::fill(r.players,r.players+MAX_PLAYERS,0);
		std::fill(r.teams,r.teams+MAX_TEAMS,0);
		r.outside.clear();
		const int n = GC.getMap().numPlots();
		TurnIndexes::Plots plots(TurnIndexes::OWNED_TILES,owner,n);
		for (int i=plots.next(0); i<n; i=plots.next(i+1))
		{
			const CvPlot& p = *GC.getMap().plotByIndex(i);
			if (p.getOwner()!=owner || p.isWater()) continue;
			bool players[MAX_PLAYERS] = {}, teams[MAX_TEAMS] = {};
			foreach_(const CvPlot* q, p.adjacent())
			{
				if (!q->isOwned()) r.outside.push_back(indexOf(*q));
				else if (!q->isWater())
				{
					const int other=q->getOwner(), team=q->getTeam();
					if (!players[other]) ++r.players[other];
					players[other]=true;
					if (team>=0 && !teams[team]) ++r.teams[team];
					if (team>=0) teams[team]=true;
				}
			}
		}
		std::sort(r.outside.begin(),r.outside.end());
		r.outside.erase(std::unique(r.outside.begin(),r.outside.end()),r.outside.end());
		r.valid=true;
		return r;
	}
	const IDs& frontier(int player) { return row(player).outside; }
	int sharedLand(int owner, int neighbor, bool teams)
	{
		if (!teams) return row(owner).players[neighbor];
		int total=0;
		for (int i=0; i<MAX_PLAYERS; ++i)
			if (GET_PLAYER((PlayerTypes)i).getTeam()==owner) total+=row(i).teams[neighbor];
		return total;
	}

	// Only a cardinal source or a positive autonomous probability can
	// produce a draw. Keep the live feasibility and probability checks.
	struct Growth { IDs types; int terrain; bool valid; Growth() : terrain(-1), valid(false) {} };
	static std::vector<Growth> candidates;
	static IDs autonomous;
	static std::map<int,bool> discovery;
	bool canDiscover(int improvement)
	{
		if (!discovery.count(improvement))
		{
			const CvImprovementInfo& info=GC.getImprovementInfo((ImprovementTypes)improvement);
			bool possible=false;
			for (int i=0; i<GC.getNumMapBonuses(); ++i)
				if (info.getImprovementBonusDiscoverRand(GC.getMapBonus(i))>0) { possible=true; break; }
			discovery[improvement]=possible;
		}
		return discovery[improvement];
	}
	void featureChanged(const CvPlot& p)
	{
		landscape(p);
		if (!enabled) return;
		foreach_(const CvPlot* q, p.cardinalDirectionAdjacent())
		{
			if (!q) continue;
			wake(*q);
			if (!candidates.empty()) candidates[indexOf(*q)].valid=false;
		}
	}
	const IDs& growth(const CvPlot& p)
	{
		if (candidates.empty())
		{
			candidates.resize(GC.getMap().numPlots());
			for (int i=0; i<GC.getNumFeatureInfos(); ++i)
			{
				const CvFeatureInfo& info=GC.getFeatureInfo((FeatureTypes)i);
				if (info.isCanGrowAnywhere() && info.getGrowthProbability()>0) autonomous.push_back(i);
			}
		}
		Growth& g=candidates[indexOf(p)];
		if (!g.valid || g.terrain != p.getTerrainType())
		{
			g.types=autonomous;
			foreach_(const CvPlot* q, p.cardinalDirectionAdjacent())
				if (q && q->getFeatureType()!=NO_FEATURE) g.types.push_back(q->getFeatureType());
			std::sort(g.types.begin(),g.types.end());
			g.types.erase(std::unique(g.types.begin(),g.types.end()),g.types.end());
			g.terrain=p.getTerrainType();
			IDs::iterator keep=g.types.begin();
			for (IDs::iterator i=g.types.begin(); i!=g.types.end(); ++i)
			{
				const CvFeatureInfo& info=GC.getFeatureInfo((FeatureTypes)*i);
				if ((info.getGrowthProbability()>0 || info.getSpreadProbability()>0)
					&& (g.terrain<0 || info.isTerrain(g.terrain))) *keep++=*i;
			}
			g.types.erase(keep,g.types.end());
			g.valid=true;
		}
		return g.types;
	}
	void topology()
	{
		ready=false;
		regionsByID.clear();
		coastline.clear();
		borders();
	}
	void reset()
	{
		topology();
		flags.clear();
		flagsReady=false;
		enabled=false;
		active.words.clear();
		candidates.clear();
		autonomous.clear();
		discovery.clear();
	}
	void beginRound(bool on)
	{
		if (!regions()) topology();
		if (!TurnIndexes::mapEnabled) { flagsReady=false; flags.clear(); }
		if (!on && enabled) reset();
		enabled=on;
	}
}
