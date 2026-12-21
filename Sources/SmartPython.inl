// Included by CvGame.cpp after TurnRules.inl. No state is written to a save.
#include <map>
#include <string>
namespace SmartPython
{
	bool enabled = false, profiling = false;
	static bool logFile = false;
	int mask = 0, font = -1;
	static int roundNumber = -1;
	struct Sample
	{
		unsigned count;
		long long total, longest;
		Sample() : count(0), total(0), longest(0) {}
	};
	typedef std::map<std::string, Sample> Samples;
	static Samples samples;

	void Timer::begin()
	{
		// postEvent times the actual event name separately.
		if (!strcmp(name, "onEvent") && !strcmp(module, PYEventModule)) return;
		LARGE_INTEGER t;
		if (QueryPerformanceCounter(&t)) start = t.QuadPart;
	}
	void Timer::finish()
	{
		LARGE_INTEGER t;
		if (!profiling || !QueryPerformanceCounter(&t)) return;
		const long long elapsed = t.QuadPart - start;
		Sample& s = samples[std::string(module) + "." + name];
		++s.count;
		s.total += elapsed;
		if (elapsed > s.longest) s.longest = elapsed;
	}
	static void report()
	{
		LARGE_INTEGER hz;
		if (profiling && QueryPerformanceFrequency(&hz) && hz.QuadPart)
		{
			const double ms = 1000.0 / hz.QuadPart;
			for (Samples::const_iterator it = samples.begin(); it != samples.end(); ++it)
			{
				const Sample& s = it->second;
				Diagnostics::event(it->first.c_str(),s.count,int(ms*s.total*1000),int(ms*s.longest*1000),roundNumber);
				if(logFile)logging::logMsg("PythonTurns.log", "turn=%d option13=%d %s calls=%u total_ms=%.4f max_ms=%.4f\n",
					roundNumber, int(enabled), it->first.c_str(), s.count, ms*s.total, ms*s.longest);
			}
		}
		samples.clear();
	}

	// A team's members can have different connections to our capital.
	// Cache just this expensive test. Diplomacy and technology stay live.
	static unsigned tradeEpoch = 1, stamps[MAX_PLAYERS][MAX_PC_TEAMS];
	static bool linked[MAX_PLAYERS][MAX_PC_TEAMS];
	void dirtyTrade()
	{
		if (++tradeEpoch == 0)
		{
			memset(stamps, 0, sizeof(stamps));
			tradeEpoch = 1;
		}
	}
	bool tradeLink(const CvPlayer& player, int team, bool reuse)
	{
		const int id = player.getID();
		reuse = reuse && id >= 0 && id < MAX_PLAYERS;
		if (reuse && stamps[id][team] == tradeEpoch) { Diagnostics::count(9,true); return linked[id][team]; }
		Diagnostics::count(9,false);
		bool result = false;
		for (int i=0; i<MAX_PC_PLAYERS; ++i)
		{
			const PlayerTypes other = (PlayerTypes)i;
			if (GET_PLAYER(other).isAlive() && GET_PLAYER(other).getTeam() == team && player.canTradeNetworkWith(other))
			{
				result = true;
				break;
			}
		}
		if (reuse)
		{
			stamps[id][team] = tradeEpoch;
			linked[id][team] = result;
		}
		return result;
	}

	static bool loaded = false;
	static bool scoresReady = false;
	static int scores[MAX_PLAYERS], top;
	void dirtyScores() { scoresReady = false; }
	void welfareScores(int player, int& own, int& best)
	{
		if (!scoresReady)
		{
			top = 0;
			for (int i=0; i<MAX_PLAYERS; ++i)
			{
				scores[i] = TurnRules::score(GET_PLAYER((PlayerTypes)i));
				top = std::max(top, scores[i]);
			}
			scoresReady = true;
		}
		own = scores[player];
		// Caller only applies the bonus if own < best, so including self is equivalent.
		best = top;
	}

	void invalidate()
	{
		mask = 0;
		loaded = false;
		font = -1;
		clearOptions();
		dirtyScores();
		dirtyTrade();
	}
	void reset()
	{
		profiling = enabled = false;
		samples.clear();
		invalidate();
	}
	void beginRound(bool on, int turn)
	{
		report();
		invalidate();
		roundNumber = turn;
		logFile = getBugOptionBOOL("Autolog__ProfilePythonTurns", false);
		profiling = logFile || Diagnostics::detailed();
		enabled = on;
		int result = 0;
		if (on && Cy::call_optional(PYGameModule, "smartPythonMask", result) && result >= 0 && result < 5*64)
		{
			mask = result & MAX_MASK;
			font = (result >> 6) - 1;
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
