#pragma once

class CvPlot;
namespace TurnRules
{
	// Shared with CvGameInterface.turnRuleMask. Only stock callbacks are eligible.
	enum Rule { BUILD = 1, PROCESS = 2, SCORE = 4, UPDATE = 8 };
	extern int flags;
	void invalidate(int mask);
	void reset();
	void beginRound();
	int build(const CvPlot& plot, int buildID, int player);
	bool superseded(int team, int process);
	void techChanged(int team);
	bool minimizeSlices();
}
