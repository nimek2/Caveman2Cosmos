#pragma once
#include <set>
#include <utility>

// Experimental single-player scheduler. Its pending work is not saved: only
// enable it in the no-save benchmark DLL, never in a player distribution.
#if defined(C2C_SERIAL_CIV_PHASES) && !defined(C2C_SERIAL_PHASES_BENCHMARK)
#error C2C_SERIAL_CIV_PHASES requires the no-save test build
#endif

namespace SerialCivPhases
{
enum Phase { Normal, PrepareMoves, SettleEconomy };
inline bool enabled()
{
#ifdef C2C_SERIAL_CIV_PHASES
	return true;
#else
	return false;
#endif
}
struct State
{
	int turn, owner;
	Phase phase;
	bool movementComplete;
	unsigned char work[MAX_PC_PLAYERS];
	bool golden[MAX_PC_PLAYERS];
	std::set<std::pair<int, int> > cities;
	State() : turn(-1), owner(-1), phase(Normal), movementComplete(false)
	{
		for (int i = 0; i < MAX_PC_PLAYERS; ++i) { work[i] = 0; golden[i] = false; }
	}
};
inline State& state() { static State s; return s; }
inline void reset()
{
	State& s = state(); s.turn = -1; s.owner = -1; s.phase = Normal; s.cities.clear();
	s.movementComplete = false;
	for (int i = 0; i < MAX_PC_PLAYERS; ++i) { s.work[i] = 0; s.golden[i] = false; }
}
inline bool queue(int turn, int owner, bool golden)
{
	State& s = state();
	if (s.turn != turn) { reset(); s.turn = turn; }
	if (owner < 0 || owner >= MAX_PC_PLAYERS || s.work[owner] != 0) return false;
	s.work[owner] = 1; s.golden[owner] = golden; return true;
}
inline int take(int turn)
{
	State& s = state(); if (s.turn != turn) return -1;
	for (int i = 0; i < MAX_PC_PLAYERS; ++i)
		if (s.work[i] == 1) { s.work[i] = 2; return i; }
	return -1;
}
inline void finishMoves(int turn) { if (state().turn == turn) state().movementComplete = true; }
inline bool deferAssignments(int turn, int owner)
{
	return enabled() && owner >= 0 && owner < MAX_PC_PLAYERS
		&& state().turn == turn && !state().movementComplete;
}
inline bool preparing(int owner) { return enabled() && state().phase == PrepareMoves && state().owner == owner; }
inline bool settling(int owner) { return enabled() && state().phase == SettleEconomy && state().owner == owner; }
inline bool wasGolden(int owner) { return state().golden[owner]; }
inline void preparedCity(int owner, int city) { state().cities.insert(std::make_pair(owner, city)); }
inline bool cityPrepared(int owner, int city)
{
	return settling(owner) && state().cities.find(std::make_pair(owner, city)) != state().cities.end();
}
class Scope
{
	Phase previousPhase;
	int previousOwner;
	Scope(const Scope&);
	Scope& operator=(const Scope&);
public:
	Scope(Phase phase, int owner) : previousPhase(state().phase), previousOwner(state().owner)
	{ state().phase = phase; state().owner = owner; }
	~Scope() { state().phase = previousPhase; state().owner = previousOwner; }
};
}
