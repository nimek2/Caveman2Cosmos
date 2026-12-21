#pragma once

// Transient single-player work lists. No save fields or retained object pointers.
class CvUnit;
class CvPlot;
class CvPlayer;
class CvPlayerAI;
namespace SmartUnits
{
	bool bestCityDefender(const CvPlot& plot, const CvUnit& candidate);
	extern bool enabled;
	void beginRound(bool on);
	void reset();
	void forget(int owner);
	void changed(int owner, int group, bool composition = false);
	void wake(int owner, int group);
	void removed(int owner, int group);
	void restartMoves(int owner);
	void cycleChanged(int owner);
	void contractWait(int owner);
	bool checkCycle(int owner);
	bool checkWaits(int owner);
	bool timers(const CvPlayer& player, bool deathsOnly);
	bool busy(const CvPlayer& player, bool& result);
	bool resume(CvPlayerAI& player);
}
