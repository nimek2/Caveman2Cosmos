#pragma once

#include <algorithm>
#include <vector>

namespace ProgressiveViewportWork
{
	// Alternate either side of the camera's center: 0, -1, +1, -2, +2, ...
	inline int balancedRank(int offset)
	{
		return offset < 0 ? -2 * offset - 1 : 2 * offset;
	}

	struct Candidate
	{
		int slot, worldX, worldY, priority, crossRank, alongRank;
		bool seam;
		Candidate(int slot, int x, int y, int priority, int dx, int dy, bool vertical, bool seam)
			: slot(slot), worldX(x), worldY(y), priority(priority),
			crossRank(balancedRank(vertical ? dx : dy)),
			alongRank(balancedRank(vertical ? dy : dx)), seam(seam) {}

		bool operator<(const Candidate& other) const
		{
			if (priority != other.priority) return priority > other.priority;
			// An already valid seam can wait for the missing surface beside it.
			if (seam != other.seam) return !seam;
			if (crossRank != other.crossRank) return crossRank < other.crossRank;
			if (alongRank != other.alongRank) return alongRank < other.alongRank;
			return slot < other.slot;
		}
	};

	struct BatchOrder
	{
		int count;
		explicit BatchOrder(int count) : count(count) {}
		bool operator()(const Candidate& a, const Candidate& b) const
		{
			if (a.priority != b.priority) return a.priority > b.priority;
			if (a.seam != b.seam) return !a.seam;
			if (a.crossRank / count != b.crossRank / count) return a.crossRank / count < b.crossRank / count;
			if (a.alongRank != b.alongRank) return a.alongRank < b.alongRank;
			if (a.crossRank != b.crossRank) return a.crossRank < b.crossRank;
			return a.slot < b.slot;
		}
	};

	struct Seam
	{
		int slot, worldX, worldY;
		Seam(int slot, int x, int y) : slot(slot), worldX(x), worldY(y) {}
		bool matches(int x, int y) const { return worldX == x && worldY == y; }
	};

	inline void cancel(std::vector<Seam>& pending, int slot)
	{
		for (std::vector<Seam>::iterator it = pending.begin(); it != pending.end(); ++it)
		{
			if (it->slot == slot) { pending.erase(it); return; }
		}
	}

	inline void enqueue(std::vector<Seam>& pending, int slot, int worldX, int worldY)
	{
		for (std::vector<Seam>::iterator it = pending.begin(); it != pending.end(); ++it)
		{
			if (it->slot == slot) { *it = Seam(slot, worldX, worldY); return; }
		}
		pending.push_back(Seam(slot, worldX, worldY));
	}
}
