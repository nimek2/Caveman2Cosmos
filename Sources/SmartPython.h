#pragma once

class CvCity;
class CvUnit;

namespace SmartPython
{
	// Match CvGameInterface.smartPythonMask. Unknown callbacks always go to Python.
	enum { WORK = 1, COLLATERAL = 2, FLANK = 4, CITY = 8, MESSAGES = 16,
		TRIGGERS = 32, UPDATE = 64, MAX_MASK = 127 };
	extern bool enabled;
	extern int mask, font;
	void reset();
	void invalidate();
	void clearOptions();
	void beginRound(bool on);
	bool cityNeedsEvent(const CvCity& city);
	int cityTest(const CvCity& city, const char* callback);
	int unitTest(const CvUnit& unit, const char* callback);
}
