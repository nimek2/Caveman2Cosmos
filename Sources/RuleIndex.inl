// Included once in CvCityAI.cpp. Only integer IDs and immutable rule data
// survive a game. Team masks are reset on load, team reuse and option changes.
#include "RuleIndex.h"
#include "BonusQueries.h"

namespace RuleIndex
{
	typedef std::map<int, IDs> Rows;
	struct Catalogue
	{
		Rows links[RELATIONS];
		IDs conditioned;
		void add(Relation kind, int key, int id)
		{
			if (key < 0 || id < 0) return;
			IDs& row = links[kind][key];
			if (row.empty() || row.back() != id) row.push_back(id);
		}

		void prerequisite(int tech, int building)
		{
			add(TECH_BUILDINGS, tech, building);
			add(TECH_BUILDING_VALUE, tech, building);
		}

		Catalogue()
		{
			IDs indirect;
			for (int i = 0; i < GC.getNumBuildingInfos(); ++i)
			{
				const CvBuildingInfo& b = GC.getBuildingInfo((BuildingTypes)i);
				prerequisite(b.getPrereqAndTech(), i);
				foreach_(const TechTypes t, b.getPrereqAndTechs()) prerequisite(t, i);
				add(TECH_BUILDING_EFFECTS, b.getObsoleteTech(), i);
				if (b.getSpecialBuilding() != NO_SPECIALBUILDING)
				{
					prerequisite(GC.getSpecialBuildingInfo(b.getSpecialBuilding()).getTechPrereq(), i);
					add(TECH_BUILDING_EFFECTS, GC.getSpecialBuildingInfo(b.getSpecialBuilding()).getObsoleteTech(), i);
				}
				foreach_(const TechTypes t, b.getTechYieldChanges100() | map_keys) add(TECH_BUILDING_VALUE, t, i);
				foreach_(const TechTypes t, b.getTechYieldModifiers() | map_keys) add(TECH_BUILDING_VALUE, t, i);
				foreach_(const TechTypes t, b.getTechCommerceChanges100() | map_keys) add(TECH_BUILDING_VALUE, t, i);
				foreach_(const TechTypes t, b.getTechCommerceModifiers() | map_keys) add(TECH_BUILDING_VALUE, t, i);
				if (b.isAnyTechSpecialistChanges())
					for (int t = 0; t < GC.getNumTechInfos(); ++t)
						if (b.getTechSpecialistChangeArray(t))
						{
							add(TECH_BUILDING_VALUE, t, i);
							add(TECH_BUILDING_EFFECTS, t, i);
						}
				foreach_(const BuildingTypes required, b.getPrereqNumOfBuildings() | map_keys)
				{
					add(AMOUNT_REQUIRED, i, required);
					add(AMOUNT_DEPENDENTS, required, i);
				}
				add(RELIGION_BUILDINGS, b.getReligionType(), i);
				// Even a building without a direct source can score through
				// a dependent building or a free building across its area.
				if (b.EnablesOtherBuildings() || b.getFreeAreaBuilding() != NO_BUILDING)
					indirect.push_back(i);
				else
					foreach_(const CvPropertySource* source, b.getPropertyManipulators()->getSources())
						if (source->getType() == PROPERTYSOURCE_CONSTANT)
							add(PROPERTY_BUILDINGS, source->getProperty(), i);
			}
			for (int p = 0; p < GC.getNumPropertyInfos(); ++p)
			{
				IDs& row = links[PROPERTY_BUILDINGS][p];
				row.insert(row.end(), indirect.begin(), indirect.end());
				std::sort(row.begin(), row.end());
			}
			for (Rows::iterator it = links[AMOUNT_REQUIRED].begin(); it != links[AMOUNT_REQUIRED].end(); ++it)
			{
				IDs& row = it->second;
				std::sort(row.begin(), row.end());
				row.erase(std::unique(row.begin(), row.end()), row.end());
			}

			for (int i = 0; i < GC.getNumUnitInfos(); ++i)
			{
				const CvUnitInfo& u = GC.getUnitInfo((UnitTypes)i);
				if (u.getTrainCondition()) conditioned.push_back(i);
				add(REQUIRED_BONUS_UNITS, u.getPrereqAndBonus(), i);
				foreach_(const BonusTypes bonus, u.getPrereqAndBonuses()) add(REQUIRED_BONUS_UNITS, bonus, i);
				foreach_(const BonusTypes bonus, u.getPrereqOrBonuses()) add(REQUIRED_BONUS_UNITS, bonus, i);
				add(TECH_UNITS, u.getPrereqAndTech(), i);
				foreach_(const TechTypes t, u.getPrereqAndTechs()) add(TECH_UNITS, t, i);
				if (u.getDefaultUnitAIType() == UNITAI_SETTLE) add(SETTLERS, 0, i);
				for (int j = 0; j < u.getNumPrereqAndBuildings(); ++j)
					add(BUILDING_UNITS, u.getPrereqAndBuilding(j), i);
				if (u.getDomainType() == DOMAIN_SEA) add(SEA_UNITS, 0, i);
				if (u.getDomainType() == DOMAIN_AIR && u.getAirCombat() > 0) add(AIR_POWER, 0, i);
				if (u.getDefaultUnitAIType() == UNITAI_MISSIONARY && u.getAdvisorType() == 1)
					add(MISSIONARIES, 0, i);
				if (u.isInquisitor()) add(INQUISITORS, 0, i);
			}
			for (int i = 0; i < GC.getNumBuildInfos(); ++i)
			{
				const CvBuildInfo& build = GC.getBuildInfo((BuildTypes)i);
				add(TECH_BUILDS, build.getTechPrereq(), i);
				const RouteTypes route = (RouteTypes)build.getRoute();
				if (route == NO_ROUTE) continue;
				add(BONUS_ROUTES, GC.getRouteInfo(route).getPrereqBonus(), i);
				foreach_(const BonusTypes b, GC.getRouteInfo(route).getPrereqOrBonuses()) add(BONUS_ROUTES, b, i);
			}
			// The legacy nested search awards each feature once, even if
			// several worker actions use that tech on the same feature.
			for (int f = 0; f < GC.getNumFeatureInfos(); ++f)
				for (int i = 0; i < GC.getNumBuildInfos(); ++i)
					add(TECH_FEATURES, GC.getBuildInfo((BuildTypes)i).getFeatureTech((FeatureTypes)f), f);
			for (int i = 0; i < GC.getNumImprovementInfos(); ++i)
				add(TECH_IMPROVEMENTS, GC.getImprovementInfo((ImprovementTypes)i).getPrereqTech(), i);
			for (int i = 0; i < GC.getNumProjectInfos(); ++i)
				add(TECH_PROJECTS, GC.getProjectInfo((ProjectTypes)i).getTechPrereq(), i);
			for (int i = 0; i < GC.getNumProcessInfos(); ++i)
				add(TECH_PROCESSES, GC.getProcessInfo((ProcessTypes)i).getTechPrereq(), i);
			for (int i = 0; i < GC.getNumCivicInfos(); ++i)
				add(TECH_CIVICS, GC.getCivicInfo((CivicTypes)i).getTechPrereq(), i);
			for (int i = 0; i < GC.getNumReligionInfos(); ++i)
				add(TECH_RELIGIONS, GC.getReligionInfo((ReligionTypes)i).getTechPrereq(), i);
			for (int i = 0; i < GC.getNumCorporationInfos(); ++i)
			{
				add(TECH_CORPORATIONS, GC.getCorporationInfo((CorporationTypes)i).getTechPrereq(), i);
				add(TECH_OBSOLETE_CORPORATIONS, GC.getCorporationInfo((CorporationTypes)i).getObsoleteTech(), i);
			}
			for (int i = 0; i < GC.getNumPromotionInfos(); ++i)
				add(TECH_OBSOLETE_PROMOTIONS, GC.getPromotionInfo((PromotionTypes)i).getObsoleteTech(), i);
			for (int i = 0; i < GC.getNumSpecialBuildingInfos(); ++i)
				add(TECH_SPECIAL_BUILDINGS, GC.getSpecialBuildingInfo((SpecialBuildingTypes)i).getTechPrereqAnyone(), i);
		}
	};

	static const IDs empty;
	const IDs& related(Relation kind, int key)
	{
		static Catalogue catalogue;
		Rows& rows = catalogue.links[kind];
		Rows::const_iterator it = rows.find(key);
		if (it != rows.end()) return it->second;
		// Dense XML arrays expose only indexed getters. Build these rows
		// on demand instead of scanning the full Cartesian product at load.
		if (kind == BUILDING_CIVICS)
		{
			static std::vector<unsigned char> checked(GC.getNumBuildingInfos(), 0);
			if (checked[key]) return empty;
			const CvBuildingInfo& b = GC.getBuildingInfo((BuildingTypes)key);
			for (int i = 0; i < GC.getNumCivicInfos(); ++i)
				if (b.isPrereqOrCivics(i) || b.isPrereqAndCivics(i)) catalogue.add(kind, key, i);
			checked[key] = 1;
			it = rows.find(key);
			return it == rows.end() ? empty : it->second;
		}
		if (kind == RELIGION_UNITS || kind == CORPORATION_UNITS)
		{
			IDs& row = rows[key];
			for (int i = 0; i < GC.getNumUnitInfos(); ++i)
			{
				const CvUnitInfo& u = GC.getUnitInfo((UnitTypes)i);
				if (kind == RELIGION_UNITS ? u.getReligionSpreads((ReligionTypes)key) > 0
					: u.getCorporationSpreads((CorporationTypes)key) > 0) row.push_back(i);
			}
			return row;
		}
		if (kind == ENABLED_UNITS || kind == CONDITIONALLY_ENABLED_UNITS)
		{
			// Only the bulk evaluator asks arbitrary TrainCondition expressions
			// about a hypothetical building. Keep every such unit in that pass.
			IDs& row = rows[key];
			if (kind == CONDITIONALLY_ENABLED_UNITS)
			{
				row = related(ENABLED_UNITS, key);
				row.insert(row.end(), catalogue.conditioned.begin(), catalogue.conditioned.end());
			}
			else
			{
				row = related(BUILDING_UNITS, key);
				const CvBuildingInfo& building = GC.getBuildingInfo((BuildingTypes)key);
				foreach_(const BonusTypes bonus, building.getFreeBonuses() | map_keys)
				{
					const IDs& units = related(REQUIRED_BONUS_UNITS, bonus);
					row.insert(row.end(), units.begin(), units.end());
				}
			}
			std::sort(row.begin(), row.end());
			row.erase(std::unique(row.begin(), row.end()), row.end());
			return row;
		}
		if (kind == BONUS_UNITS)
		{
			IDs& row = rows[key];
			for (int i = 0; i < GC.getNumUnitInfos(); ++i)
			{
				const CvUnitInfo& u = GC.getUnitInfo((UnitTypes)i);
				if (u.getPrereqAndBonus() == key || algo::any_of_equal(u.getPrereqAndBonuses(), (BonusTypes)key) || u.getBonusProductionModifier(key) != 0
					|| algo::any_of_equal(u.getPrereqOrBonuses(), (BonusTypes)key)) row.push_back(i);
			}
			return row;
		}
		if (kind == BONUS_PROJECTS)
		{
			IDs& row = rows[key];
			for (int i = 0; i < GC.getNumProjectInfos(); ++i)
				if (GC.getProjectInfo((ProjectTypes)i).getBonusProductionModifier(key) > 0) row.push_back(i);
			return row;
		}
		if (kind == TECH_IMPROVEMENT_YIELDS)
		{
			IDs& row = rows[key];
			for (int i = 0; i < GC.getNumImprovementInfos(); ++i)
				for (int j = 0; j < NUM_YIELD_TYPES; ++j)
					if (GC.getImprovementInfo((ImprovementTypes)i).getTechYieldChanges(key, j))
					{
						row.push_back(i);
						break;
					}
			return row;
		}
		return empty;
	}

	const IDs& revealed(int tech)
	{
		const TurnIndexes::BonusRules::Links& rows = TurnIndexes::bonusRules().reveal;
		TurnIndexes::BonusRules::Links::const_iterator it = rows.find(tech);
		return it == rows.end() ? empty : it->second;
	}

	const IDs& role(int ai, int domain)
	{
		// Only hard exclusions from AI_bestUnitAI and AI_unitValue. Units
		// may qualify through abilities without declaring the role in XML.
		static Rows roles;
		Rows::const_iterator it = roles.find(ai);
		if (it != roles.end()) return it->second;
		IDs& row = roles[ai];
		for (int i = 0; i < GC.getNumUnitInfos(); ++i)
		{
			const CvUnitInfo& u = GC.getUnitInfo((UnitTypes)i);
			if ((ai != UNITAI_ICBM && u.getDomainType() != domain) || u.getNotUnitAIType(ai)
				|| (ai != UNITAI_SETTLE && u.isFound())) continue;
			// Only roles which require the XML flag in AI_unitValue. Keep
			// candidates with dynamic property expressions in evaluation order.
			switch (ai)
			{
				case UNITAI_SETTLE:
				case UNITAI_WORKER:
				case UNITAI_WORKER_SEA:
				case UNITAI_ASSAULT_SEA:
				case UNITAI_SETTLER_SEA:
				case UNITAI_ATTACK:
				case UNITAI_ATTACK_CITY:
				case UNITAI_CITY_DEFENSE:
				case UNITAI_CITY_COUNTER:
				case UNITAI_RESERVE:
				case UNITAI_COLLATERAL:
					if ((!u.getUnitAIType(ai) || (ai == UNITAI_SETTLE && !u.isFound()))
						&& UnitValuation::literalProperties(i)) continue;
					break;
			}
			row.push_back(i);
		}
		return row;
	}

	struct Access
	{
		TurnIndexes::Mask legal;
		unsigned generation;
		bool active() const
		{
			return !legal.words.empty() && generation == AdaptiveCities::option.generation;
		}
		void update(const CvTeam& team, int id)
		{
			const CvBuildingInfo& b = GC.getBuildingInfo((BuildingTypes)id);
			bool ok = !team.isObsoleteBuilding((BuildingTypes)id)
				&& team.isHasTech((TechTypes)b.getPrereqAndTech());
			if (ok && b.getSpecialBuilding() != NO_SPECIALBUILDING)
				ok = team.isHasTech(GC.getSpecialBuildingInfo(b.getSpecialBuilding()).getTechPrereq());
			if (ok)
			{
				foreach_(const TechTypes t, b.getPrereqAndTechs())
					if (!team.isHasTech(t)) { ok = false; break; }
			}
			legal.mark(id, ok);
		}
	};
	static Access accessByTeam[MAX_TEAMS];

	void resetTeam(int team)
	{
		if (team >= 0 && team < MAX_TEAMS) accessByTeam[team].legal.words.clear();
	}
	void techChanged(int team, int tech)
	{
		if (team < 0 || team >= MAX_TEAMS || !accessByTeam[team].active()) return;
		const IDs& affected = related(TECH_BUILDINGS, tech);
		for (size_t i = 0; i < affected.size(); ++i)
			accessByTeam[team].update(GET_TEAM((TeamTypes)team), affected[i]);
	}
	void obsoleteChanged(int team, int building)
	{
		if (team >= 0 && team < MAX_TEAMS && accessByTeam[team].active())
			accessByTeam[team].update(GET_TEAM((TeamTypes)team), building);
	}

	static const TurnIndexes::Mask* mask(int team, int size)
	{
		if (!AdaptiveCities::option.enabled || team < 0 || team >= MAX_TEAMS) return NULL;
		Access& a = accessByTeam[team];
		if (!a.active() || a.legal.words.size() != (size_t)((size+31)/32))
		{
			a.legal.words.assign((size+31)/32, 0);
			a.generation = AdaptiveCities::option.generation;
			for (int i = 0; i < size; ++i) a.update(GET_TEAM((TeamTypes)team), i);
		}
		return &a.legal;
	}

	// Live, inexpensive city requirements before the canConstruct cache
	// lookup. Leave vicinity and raw vicinity to the normal location checks.
	static bool localRequirements(const CvCity& city, BuildingTypes id)
	{
		if (!AdaptiveCities::option.enabled) return true;
		if (city.hasBuilding(id)) return false;
		const CvBuildingInfo& b = GC.getBuildingInfo(id);
		const int population = std::max(b.getPrereqPopulation(),
			1 + city.getNumPopulationEmployed() + b.getNumPopulationEmployed());
		if (population > 1 && city.getPopulation() < population) return false;
		if (b.getPrereqAndBonus() != NO_BONUS && !city.hasBonus((BonusTypes)b.getPrereqAndBonus())) return false;
		foreach_(const BonusTypes bonus, b.getPrereqAndBonuses())
			if (!city.hasBonus(bonus)) return false;
		const std::vector<BonusTypes>& alternatives = b.getPrereqOrBonuses();
		foreach_(const BonusTypes bonus, alternatives)
			if (city.hasBonus(bonus)) return true;
		return alternatives.empty();
	}

	// Only for normal construction. Hypothetical technology, extra-building
	// and exposed queries must continue to use their own eligibility rules.
	class Buildings
	{
		const TurnIndexes::Mask* filter;
		TurnIndexes::Plots allowed;
		const IDs* properties;
		size_t pos;
		int count;
	public:
		Buildings(int team, int size, int property = -1)
			: filter(mask(team, size)), allowed(filter, size),
			  properties(AdaptiveCities::option.enabled && property >= 0 ? &related(PROPERTY_BUILDINGS, property) : NULL),
			  pos(0), count(size) {}
		int next(int start)
		{
			if (!properties) return allowed.next(start);
			while (pos < properties->size())
			{
				const int id = (*properties)[pos++];
				if (id >= start && (!filter || filter->words.empty()
					|| (filter->words[id >> 5] & (1u << (id & 31))))) return id;
			}
			return count;
		}
	};

	// Compute the XML-only parts once. Repel modifiers are conditional
	// on Heart of War, so select their contribution at the point of use.
	static int defenseValue(const CvBuildingInfo& b, bool repel)
	{
		int value = 0;
		for (int i = 0; i < GC.getNumUnitCombatInfos(); ++i)
		{
			if (repel)
			{
				value += b.getUnitCombatRepelModifier(i, true) / 2;
				value += b.getUnitCombatRepelAgainstModifier(i, true) / 2;
			}
			value += b.getUnitCombatDefenseAgainstModifier(i) / 2;
			if (b.isMayDamageAttackingUnitCombatType(i))
				value += (b.getDamageAttackerChance() * b.getDamageToAttacker()) / 4;
		}
		if (b.isDamageAllAttackers()) value += b.getDamageAttackerChance() * b.getDamageToAttacker();
		return value;
	}

	static bool genericYields(const CvBuildingInfo& b)
	{
		if (b.getBonusYieldModifier(NO_BONUS, NO_COMMERCE) > 0
			|| b.getBonusYieldChanges(NO_BONUS, NO_COMMERCE) > 0
			|| b.getVicinityBonusYieldChanges(NO_BONUS, NO_COMMERCE) > 0) return true;
		foreach_(const PlotArray& pair, b.getPlotYieldChanges())
			for (int y = 0; y < NUM_YIELD_TYPES; ++y)
				if (pair.second[y]) return true;
		return false;
	}

	struct Profile
	{
		bool checkedYields, yields, checkedDefense[2];
		int defense[2];
		Profile() : checkedYields(false), yields(false)
		{
			checkedDefense[0] = checkedDefense[1] = false;
			defense[0] = defense[1] = 0;
		}
	};
	static Profile& profile(int id)
	{
		static std::vector<Profile> profiles(GC.getNumBuildingInfos());
		return profiles[id];
	}
	static bool hasGenericYields(int id)
	{
		Profile& p = profile(id);
		if (!p.checkedYields)
		{
			p.yields = genericYields(GC.getBuildingInfo((BuildingTypes)id));
			p.checkedYields = true;
		}
		return p.yields;
	}
	static int defense(int id)
	{
		const bool repel = GC.getGame().isOption(GAMEOPTION_COMBAT_HEART_OF_WAR);
		if (!AdaptiveCities::option.enabled) return defenseValue(GC.getBuildingInfo((BuildingTypes)id), repel);
		Profile& p = profile(id);
		if (!p.checkedDefense[repel])
		{
			p.defense[repel] = defenseValue(GC.getBuildingInfo((BuildingTypes)id), repel);
			p.checkedDefense[repel] = true;
		}
		return p.defense[repel];
	}

	// Cross-turn memoization only for pure score components. A slot
	// collision evicts one entry. Never reuse a final production score.
	struct Score
	{
		int type, a, b, value;
		Score() : type(-1), a(0), b(0), value(0) {}
		bool matches(int id, int x, int y) const { return type == id && a == x && b == y; }
		void store(int id, int x, int y, int result) { type = id; a = x; b = y; value = result; }
	};
	static Score& slot(Score* table, int type, int a, int b)
	{
		return table[((unsigned)type * 31u + (unsigned)a * 17u + (unsigned)b) % 256];
	}
	static int specialistYield(int building, int yield, int population)
	{
		const CvBuildingInfo& b = GC.getBuildingInfo((BuildingTypes)building);
		if (!b.isAnySpecialistYieldChanges()) return 0;
		static Score memo[256];
		Score& entry = slot(memo, building, yield, population);
		if (entry.matches(building, yield, population)) return entry.value;
		int value = 0;
		// Keep integer rounding per specialist.
		for (int i = GC.getNumSpecialistInfos()-1; i >= 0; --i)
			value += b.getSpecialistYieldChange(i, yield) * population / 5;
		entry.store(building, yield, population, value);
		return value;
	}
}
