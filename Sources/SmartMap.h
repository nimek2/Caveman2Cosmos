#pragma once
#include <algorithm>
#include <vector>
#include <map>
#include "DangerSectors.h"
#if defined(_MSC_VER) && _MSC_VER >= 1400
#include <intrin.h>
#endif

class CvPlot;
namespace TurnIndexes
{
	extern bool mapEnabled;
	inline void tacticalChange() { sectors.global = ++sectors.clock; }
	void localChange(const CvPlot& p, int team = -1);
	inline unsigned long long stamp(int x, int y, int team, int range)
	{
		return mapEnabled ? sectors.read(x,y,team,range) : sectors.global;
	}

	void visibility(const CvPlot& p, int team, bool visible);
	void clearSight(const CvPlot& p);
	void clearAllSight();
	void revealed(const CvPlot& p, int team, bool known);
	void ownership(const CvPlot& p, int oldOwner);
	void bonus(const CvPlot& p, int oldBonus);
	int nextBonusPlot(int type, int start, int team, int size);
	enum BonusSight { TECH_ONLY, DISCOVERED_DEPOSITS, VISIBLE_DEPOSITS };
	int matchingDeposits(int type, int ownerTeam, int observer, BonusSight sight, int size, std::vector<int>* ids);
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

	enum Filter { ALL_PLOTS, OCCUPIED, TEAM_UNITS, VISIBLE_UNITS, VISIBLE_TILES, REVEALED_TILES, OWNED_TILES,
		OWNED_BONUSES, TEAM_BONUSES, ALL_BONUSES, ACCESSIBLE_BONUSES, FOREIGN_RADIUS };

	// Read the current word on every call. Callbacks may add work to the
	// remaining slots or drop an index. In that case continue the full scan.
	class Plots
	{
		const Mask* left;
		const Mask* right;
		const Mask* neutral;
		int count;
	public:
		Plots(int owner, int size);
		Plots(const Mask* mask, int size) : left(mask), right(NULL), neutral(NULL), count(size) {}
		Plots(Filter filter, int id, int size, int second = -1);
		bool wordAt(size_t slot, unsigned int& word) const
		{
			if (slot >= left->words.size() || (right && slot >= right->words.size())
				|| (neutral && slot >= neutral->words.size())) return false;
			word = left->words[slot];
			if (neutral) word |= neutral->words[slot];
			if (right) word &= right->words[slot];
			return true;
		}
		int next(int index) const
		{
			if (!left) return index;
			while (index < count)
			{
				const size_t slot = index >> 5;
				unsigned int word;
				if (!wordAt(slot, word)) return index;
				word &= ~0u << (index & 31);
				if (word) return (index & ~31) + firstBit(word);
				index = (index | 31) + 1;
			}
			return count;
		}
		int previous(int index) const
		{
			if (!left) return index;
			while (index >= 0)
			{
				const size_t slot = index >> 5;
				unsigned int word;
				if (!wordAt(slot, word)) return index;
				word &= ~0u >> (31 - (index & 31));
				if (word)
				{
#if defined(_MSC_VER) && _MSC_VER >= 1400
					unsigned long bit;
					_BitScanReverse(&bit, word);
					return (index & ~31) + (int)bit;
#elif defined(__GNUC__) || defined(__clang__)
					return (index & ~31) + 31 - __builtin_clz(word);
#else
					while (word & (word-1)) word &= word-1;
					return (index & ~31) + firstBit(word);
#endif
				}
				index = (index & ~31) - 1;
			}
			return -1;
		}
	};

	// A negative force balance does not prove safety. Only reuse radii
	// with no units and no foreign territory, even across area boundaries.
	inline bool emptyTile(int unitsHere, int tileTeam, int team)
	{
		return !unitsHere && (tileTeam == -1 || tileTeam == team);
	}
}
