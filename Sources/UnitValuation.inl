// Included once from CvPlayerAI.cpp. These lists contain only immutable XML
// data. Preserve XML order, including the order of rounded escort modifiers.
namespace UnitValuation
{
	typedef RuleIndex::IDs IDs;
	struct Profile
	{
		IDs classes, immune;
		int total;
		bool loaded;
		Profile() : total(0), loaded(false) {}
	};
	static const Profile& profile(int type)
	{
		static std::vector<Profile> profiles(GC.getNumUnitInfos());
		Profile& p = profiles[type];
		if (!p.loaded)
		{
			const CvUnitInfo& u = GC.getUnitInfo((UnitTypes)type);
			for (int i = 0; i < GC.getNumUnitCombatInfos(); ++i)
			{
				// A class with a zero modifier can still grant a targeting bonus.
				const int modifier = u.getUnitCombatModifier(i);
				p.total += modifier;
				if (modifier || u.getTargetUnitCombat(i) || u.getDefenderUnitCombat(i))
					p.classes.push_back(i);
				if (u.getUnitCombatCollateralImmune(i)) p.immune.push_back(i);
			}
			p.loaded = true;
		}
		return p;
	}

	int modifierTotal(int type)
	{
		return profile(type).total;
	}

	// A promotion's sparse row differs from its recipient's class profile.
	// Even zero base modifiers can receive a promotion bonus.
	const IDs& promotionClasses(int promotion)
	{
		static const IDs empty;
		const CvPromotionInfo& p = GC.getPromotionInfo((PromotionTypes)promotion);
		if (!p.isAnyUnitCombatModifierPercent()) return empty;
		static std::map<int, IDs> rows;
		std::map<int, IDs>::const_iterator found = rows.find(promotion);
		if (found != rows.end()) return found->second;
		IDs& ids = rows[promotion];
		for (int i = 0; i < GC.getNumUnitCombatInfos(); ++i)
			if (p.getUnitCombatModifierPercent(i)) ids.push_back(i);
		return ids;
	}

	static RuleIndex::Scan classes(int type, bool indexed)
	{
		return RuleIndex::Scan(indexed ? &profile(type).classes : NULL, GC.getNumUnitCombatInfos());
	}

	// Count each defending type once per predicate. A unit matching both
	// predicates contributed twice in the full scan. Keep both contributions.
	struct Defenders
	{
		IDs units, classes;
		Defenders() : units(GC.getNumUnitInfos(), 0), classes(GC.getNumUnitCombatInfos(), -1)
		{
			IDs last(units.size(), -1);
			for (int i = 0; i < GC.getNumUnitInfos(); ++i)
			{
				const CvUnitInfo& u = GC.getUnitInfo((UnitTypes)i);
				for (int j = 0; j < u.getNumDefendAgainstUnits(); ++j)
				{
					const int target = u.getDefendAgainstUnit(j);
					if (target >= 0 && target < (int)units.size() && last[target] != i)
					{
						++units[target];
						last[target] = i;
					}
				}
			}
		}
	};
	static int defenders(int type)
	{
		static Defenders index;
		const int combat = GC.getUnitInfo((UnitTypes)type).getUnitCombatType();
		if (combat == NO_UNITCOMBAT) return index.units[type];
		int& count = index.classes[combat];
		if (count < 0)
		{
			count = 0;
			for (int i = 0; i < GC.getNumUnitInfos(); ++i)
				if (GC.getUnitInfo((UnitTypes)i).getDefenderUnitCombat(combat)) ++count;
		}
		return index.units[type] + count;
	}

	static int strength(const CvUnitInfo& u, int count)
	{
		// Round the stack's contribution, not a single unit's contribution.
		const int bombard = std::max(0, u.getBombardRate());
		const int breakdown = std::max(0, u.getBreakdownChance() * u.getBreakdownDamage() / 10);
		return bombard * count * (u.isIgnoreBuildingDefense() ? 3 : 2) / 2
			+ breakdown * count * (u.isIgnoreNoEntryLevel() ? 4 : 2) / 2
			+ std::max(0, u.getBombRate()) * count;
	}
	void Army::change(int type, int before, int after)
	{
		const CvUnitInfo& u = GC.getUnitInfo((UnitTypes)type);
		const int delta = after - before;
		// AI_calculateTotalBombard uses a different breakdown formula and
		// rounds per unit. Keep it separate from the siege candidate score.
		if (u.getDomainType() != DOMAIN_LAND && u.getDomainType() != DOMAIN_AIR) return;
		int rate = u.getBombardRate() + (u.getBreakdownChance() + u.getBreakdownDamage() * 10) / 2;
		rate = std::max(0, rate);
		if (u.isIgnoreBuildingDefense()) rate = rate * 3 / 2;
		rate += std::max(0, u.getBombRate());
		if (u.getDomainType() == DOMAIN_AIR)
		{
			airBombard += rate * delta;
			return;
		}
		landBombard += rate * delta;
		bombard += strength(u, after) - strength(u, before);
		if (u.getCollateralDamageMaxUnits() > 0 && u.getCollateralDamage() > 0)
		{
			targets += u.getCollateralDamageMaxUnits() * delta;
			siege += delta;
		}
		else
		{
			const IDs& ids = profile(type).immune;
			for (size_t i = 0; i < ids.size(); ++i) immune[ids[i]] += delta;
		}
	}

	// A constant source can hold an expression over the player. Index its
	// position only and evaluate it against the current game object each time.
	static const IDs& sources(int type, int property, const CvPropertyManipulators& data)
	{
		typedef std::map<std::pair<int,int>, IDs> Rows;
		static Rows rows;
		const std::pair<int,int> key(type, property);
		Rows::const_iterator it = rows.find(key);
		if (it != rows.end()) return it->second;
		IDs& row = rows[key];
		const std::vector<CvPropertySource*>& all = data.getSources();
		for (size_t i = 0; i < all.size(); ++i)
			if (all[i]->getType() == PROPERTYSOURCE_CONSTANT
				&& (property == NO_PROPERTY || all[i]->getProperty() == property)) row.push_back((int)i);
		return row;
	}

	// A source of type CONSTANT may still execute Python or consume RNG.
	// Only a literal expression can safely lose an evaluation.
	bool literalProperties(int type)
	{
		static std::vector<signed char> known(GC.getNumUnitInfos(), -1);
		if (known[type] < 0)
		{
			const CvPropertyManipulators* data = GC.getUnitInfo((UnitTypes)type).getPropertyManipulators();
			known[type] = 1;
			if (data && !data->getSources().empty())
			{
				const IDs& ids = sources(type, NO_PROPERTY, *data);
				for (size_t i = 0; i < ids.size(); ++i)
				{
					const CvPropertySourceConstant* source = static_cast<const CvPropertySourceConstant*>(data->getSources()[ids[i]]);
					if (!source->getAmountPerTurnExpr() || !source->getAmountPerTurnExpr()->isLiteral())
					{
						known[type] = 0;
						break;
					}
				}
			}
		}
		return known[type] != 0;
	}

	bool negativeProperty(int type, const CvGameObject* object)
	{
		const CvPropertyManipulators* data = GC.getUnitInfo((UnitTypes)type).getPropertyManipulators();
		if (!data || data->getSources().empty()) return false;
		const bool indexed = SmartUnits::enabled || Support::enabled;
		RuleIndex::Scan scan(indexed ? &sources(type, NO_PROPERTY, *data) : NULL, (int)data->getSources().size());
		for (int i = scan.next(); i >= 0; i = scan.next())
		{
			const CvPropertySource* source = data->getSources()[i];
			if ((indexed || source->getType() == PROPERTYSOURCE_CONSTANT)
				&& GC.getPropertyInfo(source->getProperty()).getAIWeight() < 0
				&& static_cast<const CvPropertySourceConstant*>(source)->getAmountPerTurn(object) > 0)
				return true;
		}
		return false;
	}

	// For these roles the only player-dependent part of the score after
	// eligibility is the weighted combat term. Recompute it from live enemy
	// weights, with a division for each class as in the original loop.
	static int weighted(const CvPlayerAI& player, UnitTypes type, int combat, int divisor, bool indexed)
	{
		const CvUnitInfo& u = GC.getUnitInfo(type);
		int value = 0;
		RuleIndex::Scan ids = classes(type, indexed);
		for (int i = ids.next(); i >= 0; i = ids.next())
			value += combat * u.getUnitCombatModifier(i) * player.AI_getUnitCombatWeight((UnitCombatTypes)i) / divisor;
		return value;
	}

	struct Score
	{
		int type, role, combat, rules, weight, value;
		Score() : type(-1), role(-1), combat(0), rules(0), weight(0), value(0) {}
		bool matches(const Score& other) const
		{
			return type == other.type && role == other.role && combat == other.combat
				&& rules == other.rules && weight == other.weight;
		}
	};
	static Score* lookup(Score& key, UnitTypes type, UnitAITypes role, int combat, int weight)
	{
		switch (role)
		{
			case UNITAI_CITY_DEFENSE:
			case UNITAI_CITY_COUNTER:
				if (GC.getGame().isOption(GAMEOPTION_COMBAT_FIGHT_OR_FLIGHT)) key.rules |= 1;
				if (GC.getGame().isOption(GAMEOPTION_COMBAT_HEART_OF_WAR)) key.rules |= 2;
#ifdef BATTLEWORN
				if (GC.getGame().isOption(GAMEOPTION_COMBAT_BATTLEWORN)) key.rules |= 4;
#endif
				// Fall through for the merge bonus.
			case UNITAI_ESCORT:
				if (GC.getGame().isOption(GAMEOPTION_COMBAT_SIZE_MATTERS)) key.rules |= 8;
				break;
			case UNITAI_SETTLE:
			case UNITAI_WORKER:
			case UNITAI_RESERVE:
			case UNITAI_ATTACK_AIR:
			case UNITAI_DEFENSE_AIR:
			case UNITAI_CARRIER_AIR:
			case UNITAI_MISSILE_AIR:
				break;
			default: return NULL;
		}
		key.type = type;
		key.role = role;
		key.combat = combat;
		key.weight = weight;
		static Score scores[512];
		return &scores[((unsigned)type * 31u + (unsigned)role) % 512];
	}
}
