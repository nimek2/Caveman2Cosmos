#pragma once

class CvPlot;
class CvSelectionGroup;

// Transient data scoped to the current single-player Earth map.
namespace TurnIndexes
{
	extern bool units, sites;
	void beginRound(bool processUnits, bool manageSites);
	void reset();
	void forget(int owner);
	void mission(const CvSelectionGroup& group);
	void removed(int owner, int id);
	void occupancy(const CvPlot& plot);
	void danger(const CvPlot& plot, int owner, bool present);
	void landscape(const CvPlot& plot, int team);

	// A null mask is the ordinary full-map walk.
	class Plots
	{
		const unsigned int* mask;
		int count;
	public:
		Plots(int owner, int size);
		int next(int index) const
		{
			if (!mask) return index;
			while (index < count)
			{
				const unsigned int word = mask[index >> 5] >> (index & 31);
				if (word & 1u) return index;
				if (!word) index = (index | 31) + 1;
				else ++index;
			}
			return count;
		}
	};
}
