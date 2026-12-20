#pragma once
#include "SmartMap.h"

class CvPlot;
class CvSelectionGroup;

// Transient data scoped to the current single-player Earth map.
namespace TurnIndexes
{
	extern bool units, sites;
	void beginRound(bool processUnits, bool manageSites, bool processMap = false);
	void reset();
	void forget(int owner);
	void mission(const CvSelectionGroup& group);
	void missionGroups(int owner, int type, std::vector<int>& ids);
	void removed(int owner, int id);
	void occupancy(const CvPlot& plot);
	void danger(const CvPlot& plot, int owner, bool present);
	void landscape(const CvPlot& plot, int team);
}
