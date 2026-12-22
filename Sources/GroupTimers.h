#pragma once

class CvPlayer;

namespace GroupTimers
{
	extern bool enabled;
	void beginRound(bool on);
	void forget(int owner);
	void changed(int owner, int group);
	void removed(int owner, int group);
	bool timers(const CvPlayer& player, bool deathsOnly);
}
