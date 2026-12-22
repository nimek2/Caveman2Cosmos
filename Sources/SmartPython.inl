// Included by CvGame.cpp. The dispatch mask and settings live for one round at most.
namespace SmartPython
{
	bool enabled = false;
	int mask = 0, font = -1;
	static bool loaded = false;

	void invalidate()
	{
		mask = 0;
		loaded = false;
		font = -1;
		clearOptions();
	}

	void reset()
	{
		enabled = false;
		invalidate();
	}

	void beginRound(bool on)
	{
		invalidate();
		enabled = on;
		int result = 0;
		if (on && Cy::call_optional(PYGameModule, "smartPythonMask", result) && result >= 0 && result < 5*128)
		{
			mask = result & MAX_MASK;
			font = (result >> 7) - 1;
		}
	}

	static int wonders[3];
	bool cityNeedsEvent(const CvCity& city)
	{
		if (!(mask & CITY) || city.getOwner() == GC.getGame().getActivePlayer()
			|| GET_PLAYER(city.getOwner()).isHumanPlayer(true)) return true;
		if (!loaded)
		{
			wonders[0] = GC.getInfoTypeForString("BUILDING_KINGS_CRUSADE", true);
			wonders[1] = GC.getInfoTypeForString("BUILDING_GREAT_ZIMBABWE", true);
			wonders[2] = GC.getInfoTypeForString("BUILDING_MONTREAL_BIODOME", true);
			loaded = true;
		}
		for (int i=0; i<3; ++i)
			if (wonders[i] < 0 || city.hasBuilding((BuildingTypes)wonders[i])) return true;
		return false;
	}

	// -1 retains the original Python callback and its ordering.
	int cityTest(const CvCity& city, const char* callback)
	{
		if (!(mask & TRIGGERS)) return -1;
		if (!strcmp(callback, "canTriggerImpeachmentCity") || !strcmp(callback, "canTriggerRubiconCity"))
			return city.isCapital();
		if (!strcmp(callback, "canTriggerGeneralsPutschCity")) return city.isGovernmentCenter();
		if (!strcmp(callback, "canTriggerControversialPhilosopherCity"))
			return city.isCapital() && city.getCommerceRateTimes100(COMMERCE_RESEARCH) >= 3500;
		if (!strcmp(callback, "canDoTriggerCityIndustrialAction") || !strcmp(callback, "canTriggerCitySyntheticFuels"))
			return !city.isGovernmentCenter();
		// These stock tests are read-only. Check all the XML prerequisites first.
		if (!strcmp(callback, "canTriggerSailingFounded") || !strcmp(callback, "canTriggerChariotryFounded")
			|| !strcmp(callback, "canTriggerHurricaneCity") || !strcmp(callback, "canTriggerCycloneCity")
			|| !strcmp(callback, "canTriggerTsunamiCity") || !strcmp(callback, "canTriggerMonsoonCity")
			|| !strcmp(callback, "canTriggerImmigrantCity") || !strcmp(callback, "canTriggerDissidentPriestCity"))
			return -2;
		if (!strcmp(callback, "canTriggerPreachingResearcherCity"))
		{
			const int building = GC.getInfoTypeForString("BUILDING_UNIVERSITY", true);
			if (building >= 0) return city.isActiveBuilding((BuildingTypes)building);
		}
		return -1;
	}
	int unitTest(const CvUnit& unit, const char* callback)
	{
		if (!(mask & TRIGGERS)) return -1;
		if (!strcmp(callback, "canTriggerCarnationUnit"))
			return unit.getExperience() >= 50 && !GC.getGame().isNetworkMultiPlayer();
		const bool champion = !strcmp(callback, "canTriggerChampionUnit");
		if (!champion && strcmp(callback, "canTriggerRubiconUnit")) return -1;
		if (champion ? (!unit.canFight() || unit.getDamage() > 0 || unit.getLevel() < 5) : unit.getExperience() < 25)
			return 0;
		const int promo = GC.getInfoTypeForString(champion ? "PROMOTION_LEADERSHIP" : "PROMOTION_MORALE", true);
		if (promo < 0) return -1;
		return !unit.isHasPromotion((PromotionTypes)promo);
	}
}
