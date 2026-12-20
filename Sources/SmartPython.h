#pragma once

class CvCity;
class CvUnit;
class CvPlayer;

namespace SmartPython
{
	// Match CvGameInterface.smartPythonMask. Unknown callbacks always go to Python.
	enum { WORK = 1, COLLATERAL = 2, FLANK = 4, CITY = 8, MESSAGES = 16,
		TRIGGERS = 32, MAX_MASK = 63 };
	extern bool enabled, profiling;
	extern int mask, font;
	void reset();
	void invalidate();
	void clearOptions();
	void beginRound(bool on, int turn);
	bool cityNeedsEvent(const CvCity& city);
	int cityTest(const CvCity& city, const char* callback);
	int unitTest(const CvUnit& unit, const char* callback);
	void dirtyScores();
	void dirtyTrade();
	bool tradeLink(const CvPlayer& player, int team, bool reuse);
	void welfareScores(int player, int& own, int& best);
	int option(const char* id, int fallback, bool boolean);

	// Inclusive wall time. Avoid any clock or map access unless logging is on.
	class Timer
	{
		const char* module;
		const char* name;
		long long start;
	public:
		Timer(const char* mod, const char* fn) : module(mod), name(fn), start(0)
		{
			if (profiling) begin();
		}
		~Timer() { if (start) finish(); }
	private:
		void begin();
		void finish();
	};
}
