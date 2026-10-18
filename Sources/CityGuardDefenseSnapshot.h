#pragma once

// Collect the three existing defense counts in one read-only traversal.
// No answer persists across a move, casualty, role change or a new guard call.
struct CityGuardDefenseSnapshot
{
	int all, cityAI, inCity;
	CityGuardDefenseSnapshot(const CvPlot* center, PlayerTypes owner)
		: all(0), cityAI(0), inCity(0)
	{
		bool countedCenter = false;
		foreach_(const CvPlot* tile, center->rect(2, 2))
		{
			const bool countCenter = tile == center && !countedCenter;
			if (countCenter) countedCenter = true;
			foreach_(const CvUnit* unit, tile->units())
			{
				if (unit->isDead() || owner != NO_PLAYER && unit->getOwner() != owner
					|| !PUF_canDefend(unit, -1, -1, NULL)) continue;
				++all;
				if (PUF_isCityAIType(unit, -1, -1, NULL)) ++cityAI;
				if (countCenter) ++inCity;
			}
		}
		// Also retain plotCount's semantics for a clipped/custom plot range.
		if (!countedCenter)
			inCity = center->plotCount(PUF_canDefend, -1, -1, NULL, owner);
	}
};
