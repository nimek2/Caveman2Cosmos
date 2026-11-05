#pragma once

#include <algorithm>

struct PathWorkBudget
{
	int nodes, edges;
	bool exhausted;

	PathWorkBudget(int nodeLimit, int edgeLimit) : nodes(nodeLimit), edges(edgeLimit), exhausted(false) {}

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
	inline int maximumTurns(int value, int bestScore, bool canWinTie)
	{
		const int score = std::max(1, bestScore + (canWinTie ? 0 : 1));
		return value / score - 5;
	}
}
