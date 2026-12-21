#pragma once
#include <map>

// One owner, map and movement policy between production orders. Only cache
// hypothetical distances, never a route, city preference or winning score.
class TenderPathCache
{
	struct Key
	{
		int from, to, unit, limit;
		Key(int f, int t, int u, int l) : from(f), to(t), unit(u), limit(l) {}
		bool operator<(const Key& rhs) const
		{
			if (from != rhs.from) return from < rhs.from;
			if (to != rhs.to) return to < rhs.to;
			if (unit != rhs.unit) return unit < rhs.unit;
			return limit < rhs.limit;
		}
	};
	typedef std::map<Key, int> Lengths;
	Lengths lengths;
public:
	// finishMoves leaves zero movement. A non-local first edge costs at
	// least one turn, so the score divisor 1 + intSqrt(turns) is at least 2.
	static bool canBeat(int score, int best, bool local)
	{
		return (local ? score : score / 2) > best;
	}
	bool lookup(int from, int to, int unit, int limit, int& length) const
	{
		Lengths::const_iterator it = lengths.find(Key(from, to, unit, limit));
		if (it == lengths.end()) return false;
		length = it->second;
		return true;
	}
	void remember(int from, int to, int unit, int limit, int length)
	{
		if (lengths.size() < 512) lengths[Key(from, to, unit, limit)] = length;
	}
	void clear() { lengths.clear(); }
};
