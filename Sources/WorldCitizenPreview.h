#pragma once
#include <algorithm>
#include <map>
#include <utility>
#include <vector>

namespace WorldTurn
{
// Assignment copies. The real citizen allocator writes these only while the
// worker is parked; production, player totals and simulation caches stay live.
struct CitizenPreviewState
{
	std::vector<int> initialSpecialists, specialists, forced;
	std::vector<bool> initialWorked, worked;
	std::vector<bool> initialEmphasis, emphasis, specialistEmphasis;
	int workingPopulation, specialistPopulation;
	bool automated;
	int specialYield[3];
	CitizenPreviewState() : workingPopulation(0), specialistPopulation(0), automated(false)
	{
		for (int i = 0; i < 3; ++i)
			specialYield[i] = 0;
	}
	void setSpecialist(int index, int value)
	{
		value = std::max(0, value);
		specialistPopulation += value - specialists[index];
		specialists[index] = value;
	}
	void setWorked(int index, bool value)
	{
		if (index != 0)
			workingPopulation += (int)value - (int)worked[index];
		worked[index] = value;
	}
	int specialistDelta(int index) const
	{
		return specialists[index] - initialSpecialists[index];
	}
};
class CitizenPreviews
{
  public:
	typedef std::pair<int, int> Key;
	std::map<Key, CitizenPreviewState> cities;
	std::map<int, Key> workingCities, workingOverrides;
	const CitizenPreviewState *find(int owner, int city) const
	{
		std::map<Key, CitizenPreviewState>::const_iterator i = cities.find(Key(owner, city));
		return i == cities.end() ? NULL : &i->second;
	}
	void clear()
	{
		cities.clear();
		workingCities.clear();
		workingOverrides.clear();
	}
};
} // namespace WorldTurn
