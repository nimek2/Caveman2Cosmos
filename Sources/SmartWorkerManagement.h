#pragma once
#include <vector>
#include "SmartDispatch.h"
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
	struct List
	{
		const CvUnitAI& worker;
		Kind kind;
		bool active;
		Dispatch::Search search;
		List(const CvUnitAI& unit, Kind type);
		int next(bool found = false);
	};
	void cityTasks(const CvCity& city, std::vector<int>& tasks);
}
