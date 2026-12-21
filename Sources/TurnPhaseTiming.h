#pragma once

// The simulation owns the clock. UI markers are recorded only before handoff
// or while the simulation is parked. No timing data is saved in the game.
namespace TurnPhaseTiming
{
	enum Phase
	{
		MOVES, ROUTES, DEALS, TEAMS, PROPERTIES, MAPS, SPAWNS, WORLD,
		ACTIVATION, ECONOMY, POLICY, DIPLOMACY, FINALIZE, UNITS, TAIL, PUBLISH, COUNT
	};

	struct Sample
	{
		typedef long long Tick;
		Tick elapsed[COUNT], start, previous, planning, preview;
		int turn;
		Phase phase;
		bool active;
		Sample() : start(0), previous(0), planning(-1), preview(-1), turn(-1), phase(MOVES), active(false) {}
		void begin(int round, Tick now)
		{
			for (int i = 0; i < COUNT; ++i) elapsed[i] = 0;
			turn = round;
			start = previous = now;
			phase = MOVES;
			planning = preview = -1;
			active = true;
		}
		void change(Phase next, Tick now)
		{
			if (!active) return;
			elapsed[phase] += now - previous;
			previous = now;
			phase = next;
		}
	};

	void begin(int turn);
	void phase(Phase next);
	void ready();
	void firstPreview();
	void finish(bool phased);
	void reset();
}
