
	// Search backwards from a dry city plot. Only the first buildable link at
	// the wet end is a job; the next turn can publish the next link.
	const int IrrigationRelayDepth = 3;

	int irrigationBenefit(const CvCity& city, const CvPlot& plot)
	{
		if (plot.getOwner() != city.getOwner() || plot.getWorkingCity() != &city
			|| plot.isWater() || plot.isCity() || plot.isIrrigationAvailable()) return 0;

		const int slot = city.getCityPlotIndex(&plot);
		if (slot < 0) return 0;
		const BuildTypes best = city.AI_getBestBuild(slot);
		const ImprovementTypes planned = best != NO_BUILD && city.AI_getBestBuildValue(slot) > 0
			? (ImprovementTypes)GC.getBuildInfo(best).getImprovement() : NO_IMPROVEMENT;
		const ImprovementTypes choices[] = {plot.getImprovementType(), planned};
		int benefit = 0;
		for (int choice = 0; choice < 2; ++choice)
		{
			if (choices[choice] == NO_IMPROVEMENT) continue;
			const CvImprovementInfo& info = GC.getImprovementInfo(choices[choice]);
			int yieldGain = choice == 1 && info.isRequiresIrrigation() ? 1 : 0;
			for (int yield = 0; yield < NUM_YIELD_TYPES; ++yield)
				yieldGain += info.getIrrigatedYieldChange(yield);
			benefit = std::max(benefit, yieldGain);
		}
		return benefit * (plot.isBeingWorked() ? 2 : 1);
	}

	bool canPlanIrrigationRelay(const CvPlot& plot, const CvPlayerAI& player, BuildTypes build, bool potential)
	{
		const CvBuildInfo& info = GC.getBuildInfo(build);
		const ImprovementTypes improvement = (ImprovementTypes)info.getImprovement();
		if (improvement == NO_IMPROVEMENT || !GC.getImprovementInfo(improvement).isCarriesIrrigation()) return false;
		const BonusTypes bonus = plot.getNonObsoleteBonusType(player.getTeam());
		if (bonus != NO_BONUS && !GC.getImprovementInfo(improvement).isImprovementBonusTrade(bonus)) return false;
		const FeatureTypes feature = plot.getFeatureType();
		if (player.isOption(PLAYEROPTION_LEAVE_FORESTS) && feature != NO_FEATURE
			&& info.isFeatureRemove(feature) && GC.getFeatureInfo(feature).getYieldChange(YIELD_PRODUCTION) > 0) return false;
		return player.canBuild(&plot, build, potential, false);
	}

	struct IrrigationRelay
	{
		const CvPlot* plot;
		BuildTypes build;
		int distance;
	};

	class IrrigationRelayPlanner
	{
		const CvPlayerAI& m_player;
		std::vector<BuildTypes> m_builds;
		std::map<const CvPlot*, BuildTypes> m_choices;

		BuildTypes chooseBuild(const CvPlot& plot) const
		{
			const ImprovementTypes current = plot.getImprovementType();
			if (current != NO_IMPROVEMENT && current != GC.getIMPROVEMENT_CITY_RUINS()) return NO_BUILD;
			const bool potential = !plot.isIrrigationAvailable(true);
			const CvCity* city = plot.getWorkingCity();
			if (city)
			{
				// Let the regular city job do this work if its own plan carries water.
				const int slot = city->getCityPlotIndex(&plot);
				const BuildTypes build = slot >= 0 ? city->AI_getBestBuild(slot) : NO_BUILD;
				return build != NO_BUILD && city->AI_getBestBuildValue(slot) > 0
					&& canPlanIrrigationRelay(plot, m_player, build, potential) ? build : NO_BUILD;
			}
			BuildTypes best = NO_BUILD;
			int time = MAX_INT;
			for (size_t i = 0; i < m_builds.size(); ++i)
			{
				const BuildTypes build = m_builds[i];
				const int buildTime = GC.getBuildInfo(build).getTime();
				if (buildTime < time && canPlanIrrigationRelay(plot, m_player, build, potential))
				{
					best = build;
					time = buildTime;
				}
			}
			return best;
		}

	public:
		explicit IrrigationRelayPlanner(const CvPlayerAI& player) : m_player(player)
		{
			const CvTeam& team = GET_TEAM(player.getTeam());
			if (!team.isIrrigation()) return;
			for (int i = 0; i < GC.getNumBuildInfos(); ++i)
			{
				const CvBuildInfo& info = GC.getBuildInfo((BuildTypes)i);
				if (info.getImprovement() != NO_IMPROVEMENT
					&& GC.getImprovementInfo((ImprovementTypes)info.getImprovement()).isCarriesIrrigation()
					&& !info.isDisabled() && info.getTime() >= 0
					&& (info.getTechPrereq() == NO_TECH || team.isHasTech(info.getTechPrereq()))
					&& (info.getObsoleteTech() == NO_TECH || !team.isHasTech(info.getObsoleteTech())))
					m_builds.push_back((BuildTypes)i);
			}
		}

		bool available() const { return !m_builds.empty(); }

		bool find(const CvPlot& target, IrrigationRelay& result)
		{
			std::vector<const CvPlot*> queue(1, &target);
			std::set<const CvPlot*> seen;
			seen.insert(&target);
			size_t next = 0;
			for (int depth = 1; depth <= IrrigationRelayDepth && next < queue.size(); ++depth)
			{
				const size_t end = queue.size();
				for (; next < end; ++next)
				{
					foreach_(const CvPlot* plot, queue[next]->adjacent())
					{
						if (plot->getOwner() != m_player.getID() || plot->isWater() || !seen.insert(plot).second) continue;
						if (plot->isPotentialIrrigation())
						{
							queue.push_back(plot);
							continue;
						}
						std::map<const CvPlot*, BuildTypes>::iterator known = m_choices.find(plot);
						if (known == m_choices.end()) known = m_choices.insert(std::make_pair(plot, chooseBuild(*plot))).first;
						if (known->second == NO_BUILD) continue;
						if (plot->isIrrigationAvailable(true))
						{
							result.plot = plot;
							result.build = known->second;
							result.distance = depth;
							return true;
						}
						queue.push_back(plot);
					}
				}
			}
			return false;
		}
	};
