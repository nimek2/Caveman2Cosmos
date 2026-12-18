// Included once from CvGame.cpp. The toggle is sampled at a world boundary.
namespace EmpireAI
{
	bool enabled = false;
	int turn = -1;
	static Plan plans[MAX_PC_PLAYERS];
	static Target targets[MAX_PC_TEAMS][MAX_PC_TEAMS];

	void forget(int id)
	{
		if (id >= 0 && id < MAX_PC_PLAYERS) plans[id] = Plan();
	}

	void forgetTeam(int id)
	{
		if (id < 0 || id >= MAX_PC_TEAMS) return;
		for (int i = 0; i < MAX_PC_TEAMS; ++i)
			targets[id][i] = targets[i][id] = Target();
	}

	void reset()
	{
		enabled = false;
		turn = -1;
		for (int i = 0; i < MAX_PC_PLAYERS; ++i) forget(i);
		for (int t = 0; t < MAX_PC_TEAMS; ++t)
			for (int r = 0; r < MAX_PC_TEAMS; ++r) targets[t][r] = Target();
	}

	void beginRound(int now, bool requested)
	{
		if (requested != enabled || now < turn) reset();
		turn = now;
		enabled = requested;
	}

	Plan* plan(const CvPlayer& player)
	{
		if (!enabled) return NULL;
		const int id = player.getID();
		if (id < 0 || id >= MAX_PC_PLAYERS || !player.isAlive() || player.isNPC()
			|| player.isMinorCiv() || player.isHumanPlayer(true)) return NULL;
		return &plans[id];
	}

	Target& target(int team, int rival) { return targets[team][rival]; }
}
