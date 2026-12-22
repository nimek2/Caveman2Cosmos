#pragma once

#include <set>
#include <vector>

// Canonical, intrinsic movement rules. The registry owns stable addresses.
// Never serialize a pointer or use its value for ordering gameplay decisions.
// Team bonuses, commanders, points left and permissions are live query inputs.
struct UnitMovementProfile
{
	enum Rule
	{
		Flat = 1, AllTerrain = 2, IgnoreCost = 4, Impassable = 8, Flying = 16,
		IgnoreZone = 32, IgnoreEntry = 64, Peaks = 128, LeadPeaks = 256,
		Hills = 512, IgnoreRiver = 1024, Amphib = 2048, River = 4096
	};

	int domain, moves, discount, rules;
	std::vector<int> restrictions, doubleMoves;

	bool operator<(const UnitMovementProfile& other) const
	{
		if (domain != other.domain) return domain < other.domain;
		if (moves != other.moves) return moves < other.moves;
		if (discount != other.discount) return discount < other.discount;
		if (rules != other.rules) return rules < other.rules;
		if (restrictions != other.restrictions) return restrictions < other.restrictions;
		return doubleMoves < other.doubleMoves;
	}

	const UnitMovementProfile* intern() const
	{
		static std::set<UnitMovementProfile> profiles;
		return &*profiles.insert(*this).first;
	}
};
