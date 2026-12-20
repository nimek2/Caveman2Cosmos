#pragma once
#include <vector>
class CvCity;
class CvUnit;

// Transient indexes on the simulation thread. IDs only, never saved.
namespace UnitProgress
{
	typedef std::vector<int> IDs;
	bool use(const CvUnit& unit);
	void reset();
	void citiesChanged();
	void techChanged(int team);
	void unitChanged(const CvUnit& unit);
	void freeChanged(int player);
	bool canAttempt(const CvUnit& unit);
	bool passiveXP(const CvUnit& unit);
	CvCity* closest(const CvUnit& unit, bool coastal);
	const IDs& choices(const CvUnit& unit, int role = -1);
	const IDs& promotions(const CvUnit& unit);
	bool amphibious(int type);
}
