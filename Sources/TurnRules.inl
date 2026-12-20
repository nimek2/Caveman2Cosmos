// Included by CvGame.cpp. No saved state or pointers into Python/XML objects.
#include <cstring>
#include <vector>
namespace TurnRules
{
	int flags = 0;
	static int minimize = -1;
	static std::vector<int> bonuses;
	static std::vector<std::vector<int> > replacements;
	static std::vector<signed char> obsolete[MAX_TEAMS];

	void techChanged(int team)
	{
		if (team >= 0 && team < MAX_TEAMS) obsolete[team].clear();
	}

	void invalidate(int mask)
	{
#ifdef CAN_BUILD_VALUE_CACHING
		if (flags & mask & BUILD) CvPlot::ClearCanBuildCache();
#endif
		flags &= ~mask;
	}

	void reset()
	{
		flags = 0;
		minimize = -1;
		bonuses.clear();
		replacements.clear();
		for (int t = 0; t < MAX_TEAMS; ++t) techChanged(t);
	}

	void beginRound()
	{
		minimize = -1;
		flags = 0;
		const int requested = (WorkerJobs::enabled ? BUILD : 0)
			| (AdaptiveCities::option.enabled ? PROCESS : 0)
			| ((EmpireAI::enabled || SmartPython::enabled) ? SCORE : 0)
			| ((TurnBatch::enabled() || SmartPython::enabled) ? UPDATE : 0);
		int mask = 0;
		if (requested && Cy::call_optional(PYGameModule, "turnRuleMask", mask) && mask >= 0)
			flags = requested & mask;
	}

	bool minimizeSlices()
	{
		if (!TurnBatch::enabled()) return getBugOptionBOOL("MainInterface__MinimizeAITurnSlices", false);
		if (minimize < 0) minimize = getBugOptionBOOL("MainInterface__MinimizeAITurnSlices", false);
		return minimize != 0;
	}

	// The Python callback has three results. -1 continues normal plot validation.
	int build(const CvPlot& plot, int buildID, int player)
	{
		if (bonuses.empty())
		{
			bonuses.assign(GC.getNumBuildInfos(), -2);
			for (int i = 0; i < (int)bonuses.size(); ++i)
			{
				const char* name = GC.getBuildInfo((BuildTypes)i).getType();
				if (name && !std::strncmp(name, "BUILD_BONUS_", 12))
					bonuses[i] = GC.getInfoTypeForString(name + 6, true);
			}
		}
		const int id = bonuses[buildID];
		if (id == -2 || plot.getBonusType(NO_TEAM) != NO_BONUS || plot.isWater()) return -1;
		if (id < 0 || id >= GC.getNumBonusInfos()) return 0;
		const BonusTypes bonus = (BonusTypes)id;
		return GET_PLAYER((PlayerTypes)player).getNumAvailableBonuses(bonus) != 0
			&& (GC.getGame().getModderGameOption(MODDERGAMEOPTION_GREATER_GREAT_FARMER)
				|| plot.canHaveBonus(bonus, false));
	}

	bool superseded(int team, int process)
	{
		if (replacements.empty())
		{
			static const char* const tiers[][3] = {
				{"PROCESS_WEALTH_MEAGER", "PROCESS_WEALTH_LESSER", "PROCESS_WEALTH"},
				{"PROCESS_RESEARCH_MEAGER", "PROCESS_RESEARCH_LESSER", "PROCESS_RESEARCH"},
				{"PROCESS_CULTURE_MEAGER", "PROCESS_CULTURE_LESSER", "PROCESS_CULTURE"},
				{"PROCESS_SPY_MEAGER", "PROCESS_SPY_LESSER", "PROCESS_SPY"}
			};
			replacements.resize(GC.getNumProcessInfos());
			for (int f = 0; f < 4; ++f)
				for (int i = 0; i < 2; ++i)
				{
					const int from = GC.getInfoTypeForString(tiers[f][i], true);
					if (from < 0 || from >= (int)replacements.size()) continue;
					for (int j = i + 1; j < 3; ++j)
					{
						const int to = GC.getInfoTypeForString(tiers[f][j], true);
						if (to >= 0 && to < (int)replacements.size())
							replacements[from].push_back(GC.getProcessInfo((ProcessTypes)to).getTechPrereq());
					}
				}
		}
		std::vector<signed char>& row = obsolete[team];
		if (row.empty()) row.assign(replacements.size(), -1);
		if (row[process] < 0)
		{
			const std::vector<int>& techs = replacements[process];
			row[process] = 0;
			for (size_t i = 0; i < techs.size(); ++i)
				if (techs[i] == NO_TECH || GET_TEAM((TeamTypes)team).isHasTech((TechTypes)techs[i]))
				{
					row[process] = 1;
					break;
				}
		}
		return row[process] != 0;
	}

	// Preserve the Python double operations and single final truncation, even on x87.
	static double component(int raw, int maximum, int factor, double percent)
	{
		const volatile double extra = maximum * percent;
		const volatile double divisor = extra + maximum;
		if (!divisor) return factor;
		const volatile double numerator = raw + extra;
		const volatile double fraction = numerator / divisor;
		const volatile double value = factor * fraction;
		return value;
	}

	// Only for ordinary, non-final, non-victory rankings.
	static int score(const CvPlayer& player)
	{
		const CvGame& game = GC.getGame();
		if (!player.isAlive() || !GET_TEAM(player.getTeam()).getNumMembers() || !game.getEstimateEndTurn()) return 0;
		const volatile double percent = GC.getSCORE_FREE_PERCENT() / 100.0;
		volatile double total = component(player.getPopScore(), game.getMaxPopulation(), GC.getSCORE_POPULATION_FACTOR(), percent);
		total += component(player.getLandScore(), game.getMaxLand(), GC.getSCORE_LAND_FACTOR(), percent);
		total += component(player.getTechScore(), game.getMaxTech(), GC.getSCORE_TECH_FACTOR(), percent);
		total += component(player.getWondersScore(), game.getMaxWonders(), GC.getSCORE_WONDER_FACTOR(), percent);
		return (int)total;
	}
}
