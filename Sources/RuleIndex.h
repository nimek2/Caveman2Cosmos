#pragma once
#include <cstddef>
#include <vector>

// XML candidates only. Callers still apply game rules in original ID order.
namespace RuleIndex
{
	typedef std::vector<int> IDs;
	enum Relation
	{
		TECH_BUILDINGS, TECH_BUILDING_VALUE, TECH_BUILDING_EFFECTS, TECH_UNITS,
		TECH_PROJECTS, TECH_PROCESSES, TECH_BUILDS, TECH_FEATURES, TECH_IMPROVEMENTS,
		TECH_IMPROVEMENT_YIELDS, TECH_CIVICS, TECH_RELIGIONS, TECH_CORPORATIONS,
		TECH_OBSOLETE_CORPORATIONS, TECH_OBSOLETE_PROMOTIONS, TECH_SPECIAL_BUILDINGS,
		BONUS_UNITS, BONUS_PROJECTS, BONUS_ROUTES, RELIGION_BUILDINGS, PROPERTY_BUILDINGS,
		AMOUNT_REQUIRED, AMOUNT_DEPENDENTS, BUILDING_CIVICS, SETTLERS,
		BUILDING_UNITS, REQUIRED_BONUS_UNITS, ENABLED_UNITS, CONDITIONALLY_ENABLED_UNITS, SEA_UNITS, AIR_POWER, MISSIONARIES, INQUISITORS,
		RELIGION_UNITS, CORPORATION_UNITS, RELATIONS
	};

	const IDs& related(Relation kind, int key);
	const IDs& role(int ai, int domain);
	const IDs& revealed(int tech);

	class Scan
	{
		const IDs* ids;
		int remaining, position, step;
	public:
		Scan(const IDs* row, int count, bool reverse = false)
			: ids(row), remaining(row ? (int)row->size() : count),
			  position(reverse ? remaining-1 : 0), step(reverse ? -1 : 1) {}
		int next()
		{
			if (!remaining) return -1;
			--remaining;
			const int id = ids ? (*ids)[position] : position;
			position += step;
			return id;
		}
	};

	// Fall back to the full scan on special queries such as NO_TECH.
	inline Scan candidates(bool active, Relation kind, int key, int count, bool reverse = false)
	{
		return Scan(active && key >= 0 ? &related(kind, key) : NULL, count, reverse);
	}

	void resetTeam(int team);
	void techChanged(int team, int tech);
	void obsoleteChanged(int team, int building);
}
