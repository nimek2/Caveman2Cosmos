// Included once by CvUnit.cpp after the SDK declarations.
namespace UnitProgress
{
	bool use(const CvUnit& unit)
	{
		const int owner = unit.getOwner();
		return SmartUnits::enabled && owner >= 0 && owner < MAX_PC_PLAYERS && !unit.isNPC()
			&& unit.getTeam() != NO_TEAM && !GET_PLAYER((PlayerTypes)owner).isHumanPlayer(true) && !unit.isTempUnit();
	}

	// Reverse XML index, built after module loading. Keep the same descending
	// order as checkFreetoCombatClass, even for modded class grants.
	static std::map<int, IDs> classGrants;
	static bool grantsBuilt = false;
	static inline const IDs& grants(int combat)
	{
		if (!grantsBuilt)
		{
			for (int i = GC.getNumPromotionInfos() - 1; i >= 0; --i)
			{
				const CvPromotionInfo& info = GC.getPromotionInfo((PromotionTypes)i);
				for (int j = 0; j < info.getNumFreetoUnitCombats(); ++j)
				{
					IDs& ids = classGrants[info.getFreetoUnitCombat(j)];
					if (ids.empty() || ids.back() != i) ids.push_back(i);
				}
			}
			grantsBuilt = true;
		}
		static const IDs empty;
		std::map<int, IDs>::const_iterator it = classGrants.find(combat);
		return it == classGrants.end() ? empty : it->second;
	}

	static IDs passive;
	static bool passiveBuilt = false;
	bool passiveXP(const CvUnit& unit)
	{
		if (!passiveBuilt)
		{
			const char* names[] = {"PROMOTIONLINE_BUILD_UP_TEACH", "PROMOTIONLINE_BUILD_UP_DISEASE_CONTROL",
				"PROMOTIONLINE_BUILD_UP_PATRIOTISM"};
			for (int i = 0; i < 3; ++i)
			{
				const int line = GC.getInfoTypeForString(names[i]);
				if (line == NO_PROMOTIONLINE) continue;
				const CvPromotionLineInfo& info = GC.getPromotionLineInfo((PromotionLineTypes)line);
				for (int j = 0; j < info.getNumPromotions(); ++j) passive.push_back(info.getPromotion(j));
			}
			passiveBuilt = true;
		}
		for (size_t i = 0; i < passive.size(); ++i)
			if (unit.isHasPromotion((PromotionTypes)passive[i])) return true;
		return false;
	}

	struct Nearest
	{
		int origin, team, result;
		bool sea;
		Nearest() : origin(-1) {}
	};
	static Nearest nearest[512];
	void citiesChanged()
	{
		for (int i = 0; i < 512; ++i) nearest[i].origin = -1;
	}

	CvCity* closest(const CvUnit& u, bool coastal)
	{
		// Match findCity(..., NO_PLAYER, team, true, coastal), including
		// free-list order on ties. Training is checked by the caller.
		const int x = u.getX(), y = u.getY(), origin = GC.getMap().plotNum(x, y);
		Nearest& slot = nearest[(origin * 31u + 17u * u.getTeam() + coastal) % 512];
		if (TurnIndexes::mapEnabled && slot.origin == origin && slot.team == u.getTeam() && slot.sea == coastal)
			return slot.result < 0 ? NULL : GC.getMap().plotByIndex(slot.result)->getPlotCity();

		int best = MAX_INT, result = -1;
		CvCity* winner = NULL;
		for (int i = 0; i < MAX_PLAYERS; ++i)
		{
			if (!GET_PLAYER((PlayerTypes)i).isAliveAndTeam(u.getTeam())) continue;
			Dispatch::Search search;
			search.start(SmartPath::citiesOf(i), x, y, NULL, best == MAX_INT ? -1 : best);
			for (int id = search.next(); id >= 0; id = search.next())
			{
				CvPlot* p = GC.getMap().plotByIndex(id);
				if (stepDistance(x, y, p->getX(), p->getY()) > best) break;
				CvCity* city = p->getPlotCity();
				if (!city || city->getOwner() != i) continue;
				if (city->area() != u.area() && !(coastal && city->waterArea() == u.area())) continue;
				if (coastal && !city->isCoastal(GC.getWorldInfo(GC.getMap().getWorldSize()).getOceanMinAreaSize())) continue;
				const int d = plotDistance(x, y, p->getX(), p->getY());
				if (d < best || (d == best && winner && winner->getOwner() == i && city->getIndex() < winner->getIndex()))
				{
					winner = city;
					result = id;
					best = d;
				}
			}
		}
		if (TurnIndexes::mapEnabled)
		{
			slot.origin = origin;
			slot.team = u.getTeam();
			slot.sea = coastal;
			slot.result = result;
		}
		return winner;
	}

	// Volatile blockers are cheap to recheck. Never retain a cash, cargo,
	// movement or unit-cap denial after the condition has changed.
	bool canAttempt(const CvUnit& u)
	{
		if (!u.plot() || !u.isReadyForUpgrade() || u.isCargo()) return false;
		const CvPlayer& player = GET_PLAYER(u.getOwner());
		return player.getGold() >= 1 && player.getUpgradeRoundCount() != GC.getUPGRADE_ROUND_LIMIT()
			&& (!u.plot()->getPlotCity() || u.getTeam() == u.plot()->getTeam());
	}

	// Team research is shared across turns. Keep the original chain order
	// because AI_upgrade draws one random number per eligible successor.
	typedef std::map<std::pair<int,int>, IDs> Lists;
	static Lists successors[MAX_TEAMS];
	static std::map<int, IDs> skills[MAX_TEAMS];
	static std::map<int, bool> amphib;

	const IDs& choices(const CvUnit& u, int role)
	{
		const IDs& all = u.getUnitInfo().getUnitUpgradeChain();
		if (all.empty() || !use(u)) return all;
		const TeamTypes team = u.getTeam();
		Lists& lists = successors[team];
		const std::pair<int,int> key(u.getUnitType(), role);
		Lists::iterator found = lists.find(key);
		if (found != lists.end()) return found->second;
		IDs& out = lists[key];
		// The role-independent list also serves travel planning.
		const IDs& source = role < 0 ? all : choices(u, -1);
		for (size_t i = 0; i < source.size(); ++i)
		{
			const CvUnitInfo& info = GC.getUnitInfo((UnitTypes)source[i]);
			if (role >= 0)
			{
				if (!info.getNotUnitAIType((UnitAITypes)role)) out.push_back(source[i]);
				continue;
			}
			if (!GET_TEAM(team).isHasTech((TechTypes)info.getPrereqAndTech())
				|| (info.getObsoleteTech() != NO_TECH && GET_TEAM(team).isHasTech((TechTypes)info.getObsoleteTech()))) continue;
			const std::vector<TechTypes>& techs = info.getPrereqAndTechs();
			size_t j = 0;
			while (j < techs.size() && GET_TEAM(team).isHasTech(techs[j])) ++j;
			if (j == techs.size()) out.push_back(source[i]);
		}
		return out;
	}

	static const IDs& domainSkills(TeamTypes team, int domain)
	{
		std::map<int, IDs>& lists = skills[team];
		std::map<int, IDs>::iterator found = lists.find(domain);
		if (found != lists.end()) return found->second;
		IDs& out = lists[domain];
		for (int i = 0; i < GC.getNumPromotionInfos(); ++i)
		{
			const CvPromotionInfo& p = GC.getPromotionInfo((PromotionTypes)i);
			if (p.getStackSupportKind() || p.isStatus() || p.isEquipment() || p.isForOffset()
#ifdef OUTBREAKS_AND_AFFLICTIONS
				|| p.isAffliction()
#endif
				|| p.isNotOnDomainType(domain)
				|| (p.getObsoleteTech() != NO_TECH && GET_TEAM(team).isHasTech(p.getObsoleteTech()))
				|| !GET_TEAM(team).isHasTech(p.getTechPrereq())) continue;
			if (p.getPromotionLine() != NO_PROMOTIONLINE)
			{
				const CvPromotionLineInfo& line = GC.getPromotionLineInfo(p.getPromotionLine());
				if (line.isBuildUp() || line.isNotOnDomainType(domain) || !GET_TEAM(team).isHasTech(line.getPrereqTech())) continue;
			}
			out.push_back(i);
		}
		return out;
	}

	// Several units can have the same XML type but different acquired
	// classes. Compare the exact active set before reusing a profile.
	struct Profile
	{
		int owner, team, type, domain;
		IDs combat, ids;
		Profile() : owner(-1) {}
	};
	static Profile profiles[128];
	static const IDs& classSkills(const CvUnit& u)
	{
		Profile& p = profiles[(u.getUnitType() * 31u + u.getOwner()) % 128];
		const std::map<UnitCombatTypes, UnitCombatKeyedInfo>& classes = u.getUnitCombatKeyedInfo();
		size_t n = 0;
		bool match = p.owner == u.getOwner() && p.team == u.getTeam()
			&& p.type == u.getUnitType() && p.domain == u.getDomainType();
		for (std::map<UnitCombatTypes, UnitCombatKeyedInfo>::const_iterator it = classes.begin(); it != classes.end(); ++it)
		{
			if (!it->second.m_bHasUnitCombat) continue;
			if (n == p.combat.size()) { p.combat.push_back(it->first); match = false; }
			else if (p.combat[n] != it->first) { p.combat[n] = it->first; match = false; }
			++n;
		}
		if (match && n == p.combat.size()) return p.ids;
		p.combat.resize(n);
		p.owner = u.getOwner(); p.team = u.getTeam(); p.type = u.getUnitType(); p.domain = u.getDomainType();
		p.ids.clear();
		const IDs& all = domainSkills(u.getTeam(), u.getDomainType());
		for (size_t i = 0; i < all.size(); ++i)
		{
			const PromotionTypes id = (PromotionTypes)all[i];
			const CvPromotionInfo& info = GC.getPromotionInfo(id);
			bool qualified = info.isZeroesXP() || u.getUnitInfo().getFreePromotions(id);
			for (int j = 0; !qualified && j < info.getNumQualifiedUnitCombatTypes(); ++j)
				qualified = u.isHasUnitCombat((UnitCombatTypes)info.getQualifiedUnitCombatType(j));
			if (qualified || GET_PLAYER(u.getOwner()).isFreePromotion(u.getUnitType(), id)) p.ids.push_back(id);
		}
		return p.ids;
	}

	// Only rule out candidates whose blockers are covered by this key or
	// invalidation hooks. A nonempty list always needs live legality checks.
	struct Shortlist
	{
		int owner, id, team, type, level, religion;
		IDs ids;
		Shortlist() : owner(-1) {}
	};
	static Shortlist slots[1024];
	static Shortlist& slotFor(const CvUnit& u)
	{
		return slots[(u.getID() * 31u + u.getOwner() * 137u) % 1024];
	}
	void unitChanged(const CvUnit& u)
	{
		Shortlist& s = slotFor(u);
		if (s.owner == u.getOwner() && s.id == u.getID()) s.owner = -1;
	}
	void freeChanged(int player)
	{
		for (int i = 0; i < 128; ++i)
			if (profiles[i].owner == player) profiles[i].owner = -1;
		for (int i = 0; i < 1024; ++i)
			if (slots[i].owner == player) slots[i].owner = -1;
	}
	void techChanged(int team)
	{
		if (team < 0 || team >= MAX_TEAMS) return;
		successors[team].clear();
		skills[team].clear();
		for (int i = 0; i < 128; ++i)
			if (profiles[i].owner >= 0 && profiles[i].team == team) profiles[i].owner = -1;
		for (int i = 0; i < 1024; ++i)
			if (slots[i].owner >= 0 && slots[i].team == team) slots[i].owner = -1;
	}

	static bool possible(const CvUnit& u, PromotionTypes id, int religion)
	{
		const CvPromotionInfo& p = GC.getPromotionInfo(id);
		if (p.getLevelPrereq() > u.getLevel() || (p.getStateReligionPrereq() != NO_RELIGION
			&& p.getStateReligionPrereq() != religion) || u.isHasPromotion(id)) return false;
		const PromotionTypes required = p.getPrereqPromotion();
		if (required != NO_PROMOTION && !u.isHasPromotion(required)) return false;
		const PromotionTypes a = p.getPrereqOrPromotion1(), b = p.getPrereqOrPromotion2();
		if ((a != NO_PROMOTION || b != NO_PROMOTION) && (a == NO_PROMOTION || !u.isHasPromotion(a))
			&& (b == NO_PROMOTION || !u.isHasPromotion(b))) return false;

		return true;
	}

	const IDs& promotions(const CvUnit& u)
	{
		const int religion = GET_PLAYER(u.getOwner()).getStateReligion();
		Shortlist& s = slotFor(u);
		if (s.owner == u.getOwner() && s.id == u.getID() && s.team == u.getTeam()
			&& s.type == u.getUnitType() && s.level == u.getLevel() && s.religion == religion) return s.ids;
		const IDs& all = classSkills(u);
		s.owner = -1;
		s.ids.clear();
		for (size_t i = 0; i < all.size(); ++i)
		{
			if (!possible(u, (PromotionTypes)all[i], religion)) continue;
			if (s.ids.size() == 128) return all;
			s.ids.push_back(all[i]);
		}
		s.id = u.getID(); s.team = u.getTeam(); s.type = u.getUnitType();
		s.level = u.getLevel(); s.religion = religion; s.owner = u.getOwner();
		return s.ids;
	}

	bool amphibious(int type)
	{
		std::map<int,bool>::const_iterator it = amphib.find(type);
		if (it != amphib.end()) return it->second;
		const CvUnitInfo& info = GC.getUnitInfo((UnitTypes)type);
		for (int i = 0; i < GC.getNumPromotionInfos(); ++i)
			if (info.getFreePromotions(i) && GC.getPromotionInfo((PromotionTypes)i).isAmphib())
				return amphib[type] = true;
		return amphib[type] = false;
	}

	void reset()
	{
		citiesChanged();
		classGrants.clear();
		grantsBuilt = false;
		passive.clear();
		passiveBuilt = false;
		amphib.clear();
		for (int i = 0; i < 128; ++i) profiles[i].owner = -1;
		for (int i = 0; i < MAX_TEAMS; ++i)
		{
			successors[i].clear();
			skills[i].clear();
		}
		for (int i = 0; i < 1024; ++i) slots[i].owner = -1;
	}
}
