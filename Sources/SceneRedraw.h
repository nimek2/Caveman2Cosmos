#pragma once
#include <vector>
class CvPlot;

// Only repeatable presentation work belongs here. Never retain a plot,
// unit or graphics handle across turn slices or viewport changes.
namespace SceneRedraw
{
	enum Work { FLAGS = 1, COLORS = 2, BLOCKADES = 4, LANDSCAPE = 8, MINIMAP = 16 };

	struct State
	{
		bool sampled, active;
		unsigned int pending;
		std::vector<unsigned char> tiles;
		std::vector<int> dirty;

		State() : sampled(false), active(false), pending(0) {}

		bool defer(Work work)
		{
			if (!active) return false;
			pending |= work;
			return true;
		}
	};

	extern State state;
	bool queue(const CvPlot& plot, bool center);
	bool takeCenter(const CvPlot& plot);
	void sync();
	void finish();
}
