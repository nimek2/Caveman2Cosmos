#pragma once

// Transient single-player scheduling. No saved fields or pointers into the map.
namespace AdaptiveCities
{
	class TechUnlocks;
	enum Task { CITIZENS, PRODUCTION, WORKERS };
	enum Profile { EXPOSED, GROWING, NORMAL, DEVELOPED, MATURE };

	inline int interval(Task task, Profile profile, int stable)
	{
		static const int delay[] = { 1, 2, 5, 10, 20, 30 };
		static const int caps[][3] = {
			{ 1,  1,  2 }, { 2,  3,  3 }, { 5,  5,  5 },
			{10, 10, 15 }, {20, 15, 30 }
		};
		const int cap = caps[profile][task];
		return delay[stable] < cap ? delay[stable] : cap;
	}

	struct Review
	{
		int last, stable;
		Review() : last(-1), stable(0) {}
		bool due(int turn, Task task, Profile profile) const
		{
			return last < 0 || turn < last || turn - last >= interval(task, profile, stable);
		}
		void finish(int turn, bool unchanged)
		{
			if (!unchanged || last < 0) stable = 0;
			else if (last != turn && stable < 5) ++stable;
			last = turn;
		}
	};

	struct Switch
	{
		bool enabled;
		unsigned int generation;
		Switch() : enabled(false), generation(0) {}
		void beginRound(bool active)
		{
			if (active != enabled) ++generation;
			enabled = active;
		}
		void reset() { enabled = false; ++generation; }
	};
	extern Switch option;

	struct State
	{
		Review citizens, production, workers;
		unsigned int generation;
		int owner, turn, wars, population, freeSlots, lastGrowth;
		int orderType, orderID, training, deltas;
		bool danger, developed, interior, financial, active;
		Profile profile;

		State() : generation(0), owner(-1), turn(-1), wars(-1), population(-1),
			freeSlots(-1), lastGrowth(-1), orderType(-1), orderID(-1), training(-1), deltas(0),
			danger(false), developed(false), interior(false), financial(false), active(false), profile(NORMAL) {}

		void workerOptionsChanged()
		{
			workers = Review();
			developed = interior = false;
		}

		void compareBuild(int oldBuild, int oldValue, int newBuild, int newValue, int none)
		{
			if (oldBuild != newBuild || (oldBuild != none && oldValue != newValue))
				workerOptionsChanged();
		}

		void plotYieldChanged()
		{
			citizens = Review();
			workerOptionsChanged();
		}

		void invalidate()
		{
			citizens = production = workers = Review();
			developed = interior = false;
		}

		void observe(int now, int warCount, bool threatened, bool trouble)
		{
			if (wars != warCount || danger != threatened || financial != trouble) invalidate();
			wars = warCount;
			danger = threatened;
			financial = trouble;
			turn = now;
		}

		void classify(int age, int held, int size)
		{
			if (population >= 0 && size != population) lastGrowth = turn;
			if (danger || (held < 3 && age > held)) profile = EXPOSED;
			else if (age < 10 || (lastGrowth >= 0 && turn - lastGrowth < 4)) profile = GROWING;
			else if (age >= 50 && developed && interior && wars == 0) profile = MATURE;
			else if (age >= 20 && developed) profile = DEVELOPED;
			else profile = NORMAL;
		}
	};
}
