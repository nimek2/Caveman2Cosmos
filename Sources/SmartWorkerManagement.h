#pragma once
#include <vector>
class CvPlot;
class CvUnitAI;
class CvCity;

namespace WorkerJobs
{
	extern bool enabled;
	void beginRound(bool on);
	void reset();
	void changed(const CvPlot& p);
	void changedCity(const CvCity& city);
	bool use(const CvUnitAI& worker);
	enum Kind { ROAD, YIELD_ROAD, IRRIGATION, CONNECTION, RESOURCE, OUTPOST, LAND_BONUS, KIND_COUNT };
	// A private snapshot survives nested path and mission callbacks.
	struct List
	{
		std::vector<int> plots;
		size_t position, nearby;
		bool active;
		List(const CvUnitAI& worker, Kind kind);
		int next(bool found = false)
		{
			if (position == plots.size() || (found && position >= nearby)) return -1;
			return plots[position++];
		}
	};
	void cityTasks(const CvCity& city, std::vector<int>& tasks);
}
