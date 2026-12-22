#pragma once

#include <algorithm>

struct PathWorkBudget
{
	int nodes, edges;
	bool exhausted;
	bool stagingCity;

	PathWorkBudget(int nodeLimit, int edgeLimit, bool staging = false)
		: nodes(nodeLimit), edges(edgeLimit), exhausted(false), stagingCity(staging) {}

	bool available() const { return !exhausted && nodes > 0 && edges > 0; }

	bool stop(int usedNodes, int usedEdges)
	{
		exhausted = usedNodes >= nodes || usedEdges >= edges;
		return exhausted;
	}

	void consume(int usedNodes, int usedEdges)
	{
		nodes -= usedNodes;
		edges -= usedEdges;
	}
};

namespace StagingPathSearch
{
	enum OrderField
	{
		CITY, CITY_DANGER, CITY_VISIBLE, LAST_PLOT, PROGRESS_TURN,
		MAP, GROUP, MEMBERS, ROLE, AREA_POSTURE, WAR_TARGET, WAR_COUNT,
		WAR_PLAN, AT_WAR, RETURNING_HOME, ORDER_FIELDS
	};

	inline bool stagingOrderStalled(int* order, int plot, int turn)
	{
		if (order[LAST_PLOT] != plot)
		{
			order[LAST_PLOT] = plot;
			order[PROGRESS_TURN] = turn;
		}
		return turn - order[PROGRESS_TURN] > 2;
	}

	inline int maximumTurns(int value, int bestScore, bool canWinTie)
	{
		const int score = std::max(1, bestScore + (canWinTie ? 0 : 1));
		return value / score - 5;
	}
}
