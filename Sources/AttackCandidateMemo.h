#pragma once
#include <cstddef>

// One AI_anyAttack call fixes the attacker, group, city policy and minimum stack.
// Never memoize combat odds, path lengths, fort claims or a final target.
class AttackCandidateMemo
{
public:
	enum Result { Unknown, Ineligible, Blocked, Allowed };
	explicit AttackCandidateMemo(bool enabled) : active(enabled), occupied(0) {}

	void remember(const void* plot, Result result)
	{
		if (!active) return;
		const unsigned i = index(plot);
		occupied |= 1u << i;
		plots[i] = plot;
		results[i] = result;
	}
	Result lookup(const void* plot) const
	{
		if (!active) return Unknown;
		const unsigned i = index(plot);
		return (occupied & (1u << i)) && plots[i] == plot ? results[i] : Unknown;
	}

private:
	static unsigned index(const void* plot)
	{
		const size_t id = reinterpret_cast<size_t>(plot);
		return ((id >> 4) ^ (id >> 11)) & 31;
	}
	bool active;
	unsigned occupied;
	const void* plots[32];
	Result results[32];
};
