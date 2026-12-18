#pragma once
#include <vector>
#if defined(_MSC_VER) && _MSC_VER >= 1400
#include <intrin.h>
#endif

class CvPlot;
namespace TurnIndexes
{
	extern bool mapEnabled;
	extern unsigned long long tacticalEpoch;
	inline void tacticalChange() { if (mapEnabled) ++tacticalEpoch; }

	void visibility(const CvPlot& p, int team, bool visible);
	void clearSight(const CvPlot& p);
	void revealed(const CvPlot& p, int team, bool known);
	void ownership(const CvPlot& p, int oldOwner);
	void bonus(const CvPlot& p);
	void radius(const CvPlot& p, int player);
	void teamsChanged();
	void dropMap();

	struct Mask
	{
		std::vector<unsigned int> words;
		void mark(int id, bool present)
		{
			if (id < 0 || (size_t)(id >> 5) >= words.size()) return;
			const unsigned int bit = 1u << (id & 31);
			if (present) words[id >> 5] |= bit;
			else words[id >> 5] &= ~bit;
		}
	};

	inline int firstBit(unsigned int word)
	{
#if defined(_MSC_VER) && _MSC_VER >= 1400
		unsigned long index;
		_BitScanForward(&index, word);
		return (int)index;
#elif defined(__GNUC__) || defined(__clang__)
		return __builtin_ctz(word);
#else
		int index = 0;
		while (!(word & 1u)) { ++index; word >>= 1; }
		return index;
#endif
	}

	enum Filter { ALL_PLOTS, VISIBLE_UNITS, VISIBLE_TILES, REVEALED_TILES, OWNED_TILES,
		OWNED_BONUSES, TEAM_BONUSES, ALL_BONUSES, FOREIGN_RADIUS };

	// Read the current word on every call. Callbacks may add work to the
	// remaining slots or drop an index. In that case continue the full scan.
	class Plots
	{
		const Mask* left;
		const Mask* right;
		int count;
	public:
		Plots(int owner, int size);
		Plots(Filter filter, int id, int size, int second = -1);
		int next(int index) const
		{
			if (!left) return index;
			while (index < count)
			{
				const size_t slot = index >> 5;
				if (slot >= left->words.size() || (right && slot >= right->words.size())) return index;
				unsigned int word = left->words[slot];
				if (right) word &= right->words[slot];
				word &= ~0u << (index & 31);
				if (word) return (index & ~31) + firstBit(word);
				index = (index | 31) + 1;
			}
			return count;
		}
	};

	// A negative force balance does not prove safety. Only reuse radii
	// with no units and no foreign territory, even across area boundaries.
	inline bool emptyTile(int unitsHere, int tileTeam, int team)
	{
		return !unitsHere && (tileTeam == -1 || tileTeam == team);
	}
}
