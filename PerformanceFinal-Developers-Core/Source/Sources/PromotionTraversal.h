#pragma once
#include <utility>
#include <vector>

namespace PromotionTraversal
{
	// Sparse XML-only sources for (promotion, combat class). Owner traits,
	// game options and the unit's current classes are still checked live.
	typedef std::vector<std::pair<int, std::vector<int> > > TraitCandidatesForPromotion;
	typedef std::vector<TraitCandidatesForPromotion> TraitCandidates;

	template<class Globals, class Trait>
	void cacheTraitFreePromotions(const Globals& globals, TraitCandidates& byPromotion, Trait)
	{
		byPromotion.assign(globals.getNumPromotionInfos(), TraitCandidatesForPromotion());
		for (int trait = globals.getNumTraitInfos() - 1; trait >= 0; --trait)
		{
			for (int promotion = globals.getNumPromotionInfos() - 1; promotion >= 0; --promotion)
			{
				// Raw XML rows deliberately include traits disabled by Pure Traits.
				// Their runtime eligibility must not be frozen during XML loading.
				const bool* combats = globals.getTraitInfo(static_cast<Trait>(trait)).getFreePromotionUnitCombatRow(promotion);
				if (!combats) continue;
				TraitCandidatesForPromotion& groups = byPromotion[promotion];
				for (int combat = 0; combat < globals.getNumUnitCombatInfos(); ++combat)
				{
					if (!combats[combat]) continue;
					TraitCandidatesForPromotion::iterator found = groups.begin();
					while (found != groups.end() && found->first != combat) ++found;
					if (found == groups.end())
					{
						groups.push_back(std::make_pair(combat, std::vector<int>()));
						found = groups.end() - 1;
					}
					// Preserve the native descending trait priority.
					found->second.push_back(trait);
				}
			}
		}
	}

	inline const std::vector<int>& traitFreePromotionCandidates(const TraitCandidates& byPromotion, int promotion, int combat)
	{
		static const std::vector<int> empty;
		if (promotion < 0 || promotion >= (int)byPromotion.size()) return empty;
		const TraitCandidatesForPromotion& groups = byPromotion[promotion];
		for (TraitCandidatesForPromotion::const_iterator it = groups.begin(); it != groups.end(); ++it)
			if (it->first == combat) return it->second;
		return empty;
	}

	// The unit's sparse map is the authoritative ownership index. Query it live
	// after each callback: removing the current promotion or adding a later one
	// must be visible without another cache, allocation or invalidation scheme.
	template<class Map>
	int owned(Map& promotions, int cursor, int limit, bool descending)
	{
		typename Map::iterator it;
		if (descending)
		{
			it = promotions.lower_bound(static_cast<typename Map::key_type>(cursor == -1 ? limit : cursor));
			while (it != promotions.begin())
			{
				--it;
				if (it->first < 0) break;
				if (it->second.m_bHasPromotion) return it->first;
				if (promotions.size() > 32 && it->second.Empty())
				{
					typename Map::iterator empty = it++;
					promotions.erase(empty);
				}
			}
		}
		else
		{
			it = promotions.upper_bound(static_cast<typename Map::key_type>(cursor));
			while (it != promotions.end())
			{
				if (it->first >= limit) break;
				if (it->second.m_bHasPromotion) return it->first;
				if (promotions.size() > 32 && it->second.Empty()) promotions.erase(it++);
				else ++it;
			}
		}
		return -1;
	}

	// XML-only candidate lists. Preserve descending promotion-ID order and
	// collapse duplicate class entries; eligibility is still checked live.
	template<class Globals, class Promotion>
	void cacheFreeUnitCombat(const Globals& globals, std::vector<std::vector<Promotion> >& byCombat)
	{
		byCombat.assign(globals.getNumUnitCombatInfos(), std::vector<Promotion>());
		for (int id = globals.getNumPromotionInfos() - 1; id >= 0; --id)
		{
			const Promotion promotion = static_cast<Promotion>(id);
			for (int i = 0; i < globals.getPromotionInfo(promotion).getNumFreetoUnitCombats(); ++i)
			{
				const int combat = globals.getPromotionInfo(promotion).getFreetoUnitCombat(i);
				if (combat < 0 || combat >= (int)byCombat.size()) continue;
				std::vector<Promotion>& list = byCombat[combat];
				if (list.empty() || list.back() != promotion) list.push_back(promotion);
			}
		}
	}
}
