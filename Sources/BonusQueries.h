#pragma once
#include <map>
#include "SmartMap.h"

namespace TurnIndexes
{
	// XML rules are common to all teams. Store only techs with resource
	// effects, and include each resource once even if two rules coincide.
	struct BonusRules
	{
		typedef std::vector<int> Types;
		typedef std::map<int, Types> Links;
		Links reveal, affected;
		Types objectives;

		BonusRules()
		{
			for (int i = 0; i < GC.getNumBonusInfos(); ++i)
			{
				const CvBonusInfo& info = GC.getBonusInfo((BonusTypes)i);
				const int see = info.getTechReveal(), trade = info.getTechCityTrade(), obsolete = info.getTechObsolete();
				if (see >= 0)
				{
					reveal[see].push_back(i);
					affected[see].push_back(i);
				}
				if (trade >= 0 && trade != see) affected[trade].push_back(i);
				if (obsolete >= 0 && obsolete != see && obsolete != trade) affected[obsolete].push_back(i);
				if (info.getAIObjective()) objectives.push_back(i);
			}
		}
	};

	inline const BonusRules& bonusRules()
	{
		static const BonusRules rules;
		return rules;
	}

	// NO_TEAM selects all owners. Keep discovery separate from current
	// sight. Trade, obsolescence and movement have their own live rules.
	inline int knownDeposits(const CvTeam& observer, BonusTypes type, TeamTypes ownerTeam,
		BonusSight sight, std::vector<int>* ids = NULL)
	{
		if (ids) ids->clear();
		if (type == NO_BONUS) return 0;
		const TechTypes tech = (TechTypes)GC.getBonusInfo(type).getTechReveal();
		if (!observer.isHasTech(tech) && !observer.isForceRevealedBonus(type)) return 0;
		return matchingDeposits(type, ownerTeam, observer.getID(), sight, GC.getMap().numPlots(), ids);
	}

	enum BonusQuery { SINGLE_BONUS, TECH_REVEALS, TECH_AFFECTS };

	class BonusPlots
	{
		int single, team, count;
		const BonusRules::Types* types;
	public:
		BonusPlots(BonusQuery query, int key, int ownerTeam, int size)
			: single(-1), team(ownerTeam), count(size), types(NULL)
		{
			if (!mapEnabled) return;
			if (query == SINGLE_BONUS) { single = key; return; }
			const BonusRules::Links& links = query == TECH_REVEALS ? bonusRules().reveal : bonusRules().affected;
			BonusRules::Links::const_iterator found = links.find(key);
			if (found != links.end()) types = &found->second;
		}

		int next(int start) const
		{
			if (!mapEnabled) return start;
			if (single >= 0) return nextBonusPlot(single, start, team, count);
			// Merge in map order so messages and plot-group callbacks keep
			// their original sequence, including after a deposit changes.
			int best = count;
			if (types)
				for (size_t i = 0; i < types->size() && best > start; ++i)
					best = std::min(best, nextBonusPlot((*types)[i], start, team, count));
			return best;
		}
	};
}
