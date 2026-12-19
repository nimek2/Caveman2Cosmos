#pragma once
#include "TurnIndexes.h"
#include <set>

namespace SmartPlots
{
	typedef std::vector<int> IDs;
	extern bool enabled;
	inline bool regions() { return TurnIndexes::mapEnabled || TurnIndexes::sites; }
	void reset();
	void beginRound(bool on);
	const TurnIndexes::Mask* turnMask(int size);
	void wake(const CvPlot& p);
	void sleepPlot(const CvPlot& p);
	void topology();
	void borders();
	void ownerChanged(const CvPlot& p, int oldOwner);
	void landscape(const CvPlot& p, int team = -1);
	void featureChanged(const CvPlot& p);
	int revealed(int area, int team, int type, bool terrain);
	const IDs& areaPlots(int area);
	const IDs& coast();
	int coastalCount(int area);
	int sharedLand(int owner, int neighbor, bool teams);
	const IDs& frontier(int player);
	const IDs& growth(const CvPlot& p);
	bool canDiscover(int improvement);
	void flag(const CvPlot& p);
	extern std::set<int> flags;
	extern bool flagsReady;
}
