#pragma once
#include <algorithm>
#include <vector>

// A read-only target-selection helper, never a world/turn cache. Create a new
// instance for each selector and do not use it after issuing any command.
// Combat itself continues to call CvUnit::bestInterceptor with live state.
class AirInterceptionCandidates
{
public:
	explicit AirInterceptionCandidates(const CvUnit& attacker) : m_attacker(attacker), m_ready(false) {}

	CvUnit* bestInterceptor(const CvPlot* target, int* probability = NULL)
	{
		if (!m_ready)
		{
			AI_PERF_SCOPE(AIR_INTERCEPTION_PREPARE);
			m_ready = true;
			for (int i = 0; i < MAX_PLAYERS; ++i)
			{
				const CvPlayer& player = GET_PLAYER((PlayerTypes)i);
				if (!player.isAlive() || m_attacker.isInvisible(player.getTeam(), false, false)) continue;
				foreach_(CvUnit* unit, player.getAirInterceptionCandidates())
				{
					if (unit->canAirDefend() && !unit->isMadeInterception()
						&& m_attacker.isEnemy(player.getTeam(), NULL, unit)
						&& (unit->getDomainType() != DOMAIN_AIR
							|| (!unit->hasMoved() && unit->getGroup()->getActivityType() == ACTIVITY_INTERCEPT)))
					{
						m_units.push_back(Candidate(unit));
					}
				}
			}
		}
		AI_PERF_COUNT(AIR_INTERCEPTION_RANGE_TESTS, m_units.size());
		int bestValue = 0;
		CvUnit* best = NULL;
		for (size_t i = 0; i < m_units.size(); ++i)
		{
			Candidate& candidate = m_units[i];
			CvUnit* unit = candidate.unit;
			if (plotDistance(unit->getX(), unit->getY(), target->getX(), target->getY()) <= candidate.range)
			{
				if (candidate.probability < 0)
				{
					candidate.probability = std::max(0, unit->currInterceptionProbability());
				}
				if (candidate.probability > bestValue)
				{
					bestValue = candidate.probability;
					best = unit;
				}
			}
		}
		if (probability) *probability = bestValue;
		return best;
	}

private:
	struct Candidate
	{
		explicit Candidate(CvUnit* value) : unit(value), range(value->airRange()), probability(-1) {}
		CvUnit* unit;
		int range;
		int probability;
	};

	const CvUnit& m_attacker;
	bool m_ready;
	std::vector<Candidate> m_units;
};
