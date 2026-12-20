#pragma once
#include <vector>
class CvPlot;
namespace TravelCache
{
	// Keys describe the effective movement rule, never a plot pointer or an
	// owner's hash. Domain, route permission and bridge access are live checks.
	struct CostKey
	{
		int kind, from, to, modifier, other, moves, denominator;
		bool operator==(const CostKey& rhs) const
		{
			return kind == rhs.kind && from == rhs.from && to == rhs.to
				&& modifier == rhs.modifier && other == rhs.other
				&& moves == rhs.moves && denominator == rhs.denominator;
		}
	};
	struct CostSlot
	{
		CostKey key;
		int value;
		CostSlot() : key(), value(0) {}
	};
	extern std::vector<CostSlot> costs;
	inline CostSlot& slot(const CostKey& key)
	{
		const unsigned count = 2048;
		if (costs.empty()) costs.resize(count);
		const unsigned hash = (((((unsigned)key.kind * 31 + key.from) * 31 + key.to)
			* 31 + key.modifier) * 31 + key.other) * 31 + key.moves;
		return costs[(hash * 2654435761u) >> 21];
	}
	// Read-only versions for bounded reachable sets. No path nodes escape.
	const std::vector<unsigned>& geography();
	unsigned long long policy(int team);
	void reset();
	void changed(const CvPlot& plot);
	void diplomacy();
	void teamChanged(int team);
}
