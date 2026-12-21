// Included by CvGame.cpp after the game headers. The EXE has one live game.
#include "PerformanceOptions.h"
namespace TurnBatch
{
	static Round<MAX_PLAYERS> roundState;
	static bool active = false;
	static bool movement = false;
	static int pendingRoutes[MAX_PLAYERS];
	static bool timed = false;
	static LARGE_INTEGER started;
	static int startTurn, dealScans, routeRebuilds;
	static char timingPath[MAX_PATH] = { 0 };

	static bool requested()
	{
		char value[2] = {0, 0};
		// A/B launchers can pin a mode without changing the player's BUG profile.
		if (GetEnvironmentVariableA("C2C_PHASED_TURNS", value, 2) == 1
			&& (value[0] == '0' || value[0] == '1'))
			return value[0] == '1';

		// Sample BUG once at the boundary. Never switch a partially settled round.
		return getBugOptionBOOL("MainInterface__SmartTurnProcessing", true);
	}

	static void reset()
	{
		roundState.reset();
		active = timed = movement = false;
		std::fill(pendingRoutes, pendingRoutes + MAX_PLAYERS, 0);
		const DWORD length = GetEnvironmentVariableA("C2C_TURN_TIMINGS", timingPath, MAX_PATH);
		if (length == 0 || length >= MAX_PATH) timingPath[0] = 0;
	}

	static bool eligibleGame(const CvGame& game)
	{
		if (!PerformanceOptions::eligible(game) || game.getCurrentMap() != MAP_EARTH || !requested()) return false;
		for (int i = 0; i < MAX_PLAYERS; ++i)
		{
			const CvPlayerAI& player = GET_PLAYER((PlayerTypes)i);
			if (player.isAlive() && player.getAdvancedStartPoints() >= 0) return false;
		}
		return true;
	}

	static void arm(const CvGame& game)
	{
		roundState.reset();
		active = eligibleGame(game);
		roundState.armed = active;
	}

	bool enabled() { return active && GC.getGame().getCurrentMap() == MAP_EARTH; }
	Phase phase() { return roundState.phase; }
	bool pending() { return roundState.armed || roundState.phase != IDLE; }
	void forget(int id)
	{
		if (id >= 0 && id < MAX_PLAYERS) roundState.ready[id] = pendingRoutes[id] = 0;
	}

	// Connectivity and bonus counts are authoritative immediately. Only the
	// assignment of trade partners is coalesced during AI movement.
	bool queueNetworkRoutes(int id)
	{
		if (!movement || !enabled() || id < 0 || id >= MAX_PLAYERS) return false;
		Diagnostics::count(2,pendingRoutes[id]!=0);
		pendingRoutes[id] = 1;
		return true;
	}

	void refreshRoutesNow(int id)
	{
		if (id >= 0 && id < MAX_PLAYERS) pendingRoutes[id] = 0;
	}

	void reconcileRoutes()
	{
		movement = false;
		for (int i = 0; i < MAX_PLAYERS; ++i)
		{
			if (!pendingRoutes[i]) continue;
			pendingRoutes[i] = 0;
			CvPlayerAI& player = GET_PLAYER((PlayerTypes)i);
			if (player.isAlive()) player.updateTradeRoutes();
		}
	}

	void settleDeals()
	{
		// Removing one agreement can invalidate a previously visited import.
		CvGame& game = GC.getGame();
		int before;
		do
		{
			before = game.getNumDeals();
			game.verifyDeals();
		} while (game.getNumDeals() < before);
	}
	bool consume(int id) { return roundState.consume(id); }
	void noteDealScan() { if (timed) ++dealScans; }
	void noteTradeRebuild() { if (timed) ++routeRebuilds; }

	void startClock(int turn)
	{
		if (!timingPath[0]) return;
		timed = QueryPerformanceCounter(&started) != 0;
		startTurn = turn;
		dealScans = routeRebuilds = 0;
	}

	void stopClock(int turn)
	{
		if (!timed) return;
		timed = false;
		LARGE_INTEGER now, frequency;
		if (turn != startTurn + 1 || !QueryPerformanceCounter(&now)
			|| !QueryPerformanceFrequency(&frequency) || !frequency.QuadPart) return;
		FILE* log = fopen(timingPath, "a");
		if (!log) return;
		fprintf(log, "%d\t%d\t%.3f\t%d\t%d\n", startTurn, active ? 1 : 0,
			1000.0 * (now.QuadPart - started.QuadPart) / frequency.QuadPart, dealScans, routeRebuilds);
		fclose(log);
	}

	struct World
	{
		bool alive(int i) const { return GET_PLAYER((PlayerTypes)i).isAlive(); }
		bool eligible(int i) const { return alive(i); }

		void apply(Phase step, int i)
		{
			static const TurnPhaseTiming::Phase phases[] = {
				TurnPhaseTiming::ACTIVATION, TurnPhaseTiming::ECONOMY, TurnPhaseTiming::POLICY,
				TurnPhaseTiming::DIPLOMACY, TurnPhaseTiming::FINALIZE
			};
			TurnPhaseTiming::phase(phases[step]);
			WorldTurn::checkpoint();
			CvPlayerAI& player = GET_PLAYER((PlayerTypes)i);
			switch (step)
			{
			case ECONOMY:
				player.getContractBroker().cleanup();
				player.doTurn();
				break;
			case POLICY: player.AI_reviewTurnPolicy(); break;
			case DIPLOMACY: player.AI_doTurnPost(); break;
			case FINALIZE: player.finishEconomicTurn(); break;
			default: break;
			}
		}

		void finish(Phase step)
		{
			// doDeals() already checked last round. Verify new network and
			// policy changes before trading, then validate the resulting deals.
			if (step == POLICY || step == DIPLOMACY) settleDeals();
		}
	};

	void activate(int id)
	{
		if (roundState.phase != IDLE) return;
		if (roundState.armed)
		{
			// The map and teams have ticked since doDeals().
			settleDeals();
			World world;
			roundState.run(world);
			TurnPhaseTiming::phase(TurnPhaseTiming::ACTIVATION);
		}
		if (id == GC.getGame().getActivePlayer()) reconcileRoutes();
		movement = active && id != GC.getGame().getActivePlayer();
	}
}
