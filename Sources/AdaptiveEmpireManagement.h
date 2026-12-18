#pragma once

class CvPlayer;

// Only transient scheduling data. No city, unit, trade or path pointers.
namespace EmpireAI
{
	struct Review
	{
		int last, next, stable;
		unsigned result;
		Review() : last(-1), next(0), stable(0), result(0) {}
		bool due(int turn) const { return turn < last || turn >= next; }
		void wake() { next = -1; stable = 0; }
		bool urgent() const { return next < 0; }

		// Align each longer period to a player-specific slot. Never push a
		// deadline forward just because a caller checked it again.
		void finish(int turn, int slot, int cap, unsigned value, int floor = 1)
		{
			static const int intervals[] = {1, 3, 5, 10, 15, 20, 25};
			if (last == turn && result == value && !urgent()) return;
			if (last < 0 || turn < last || result != value || urgent()) stable = 0;
			else if (turn != last && stable < 6) ++stable;
			int period = intervals[stable];
			if (period < floor) period = floor;
			if (period > cap) period = cap;
			const int offset = (slot % period + period - turn % period) % period;
			next = turn + (offset ? offset : period);
			last = turn;
			result = value;
		}
	};

	struct Plan
	{
		Review budget, espionage, trade, civics, religion, research, resources;
		Review forces, production, victory, faith;
		int cities, losses, capital, era, contacts, danger, espionageRate;
		bool trouble, golden, preparing, fighting;
		unsigned geography;

		Plan() : cities(-1), losses(0), capital(-1), era(-1), contacts(-1),
			danger(0), espionageRate(0), trouble(false), golden(false),
			preparing(false), fighting(false), geography(0) {}

		// Stable civics already have a 25-turn legacy cooldown. Starting
		// at the short end of the adaptive ladder would *increase* work.
		void reviewedCivics(int now, int id, unsigned policy, bool switched)
		{
			const bool initial = civics.last < 0;
			civics.finish(now, id + 5, 25, policy, 15);
			if (!switched) civics.next = now + 25 - (initial ? id % 6 : 0);
			else if (civics.next < now + 15) civics.next = now + 15;
		}

		void policyChanged()
		{
			budget.wake(); religion.wake(); faith.wake(); victory.wake();
		}

		void militaryChanged()
		{
			++geography;
			forces.wake(); production.wake(); trade.wake(); budget.wake();
			espionage.wake(); research.wake(); resources.wake(); victory.wake();
		}

		void resourceChanged()
		{
			++geography;
			resources.wake(); trade.wake(); budget.wake(); research.wake(); production.wake();
		}

		void observe(int count, int lost, int center, int age, int met, int threat,
			bool crisis, bool goldenAge, bool warPlan, bool war)
		{
			if (cities >= 0)
			{
				if (count != cities || lost != losses || center != capital || age != era)
				{
					militaryChanged();
					policyChanged();
					civics.wake();
				}
				if (warPlan != preparing || war != fighting || (threat > danger && threat - danger > danger / 2))
					militaryChanged();
				if (crisis != trouble)
				{
					budget.wake(); espionage.wake(); trade.wake(); civics.wake();
					research.wake(); production.wake(); resources.wake();
				}
				if (met != contacts) { trade.wake(); espionage.wake(); forces.wake(); }
				if (goldenAge != golden) { civics.wake(); policyChanged(); }
			}
			cities = count; losses = lost; capital = center; era = age; contacts = met;
			danger = threat; trouble = crisis; golden = goldenAge; preparing = warPlan; fighting = war;
		}

		bool reviewTrade(int turn, bool war, bool crisis) const
		{
			return war || crisis || trade.due(turn);
		}
	};

	struct Target
	{
		Review assessment;
		int value, cities;
		unsigned revision;
		Target() : value(0), cities(-1), revision(0) {}
		bool reusable(int turn, int count, unsigned version) const
		{
			return cities == count && revision == version && !assessment.due(turn);
		}
	};

	extern bool enabled;
	extern int turn;
	Plan* plan(const CvPlayer& player);
	Target& target(int team, int rival);
	void forget(int id);
	void forgetTeam(int id);
	void beginRound(int now, bool requested);
	void reset();
}
