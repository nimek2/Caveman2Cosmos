// Former whole-map methods retained as independent regression oracles.
int CvPlayer::countUnimprovedBonuses(const CvArea* pArea, const CvPlot* pFromPlot) const
{
	PROFILE_FUNC();

	if (pFromPlot)
	{
		gDLL->getFAStarIFace()->ForceReset(&GC.getBorderFinder());
	}
	int iCount = 0;

	for (int iI = 0; iI < GC.getMap().numPlots(); iI++)
	{
		const CvPlot* pLoopPlot = GC.getMap().plotByIndex(iI);

		if (pLoopPlot->area() != pArea || pLoopPlot->getOwner() != getID() || pLoopPlot->isCity())
		{
			continue;
		}
		const BonusTypes eNonObsoleteBonus = pLoopPlot->getNonObsoleteBonusType(getTeam());

		if (eNonObsoleteBonus == NO_BONUS)
		{
			// No bonus here, but a feature-only improvement (e.g. harvesting kelp/sea grass)
			// can still be worth sending a worker for - otherwise water tiles that never carry
			// a bonus resource would never register any need for sea workers at all.
			if (pLoopPlot->isWater() && pLoopPlot->getFeatureType() != NO_FEATURE && pLoopPlot->getImprovementType() == NO_IMPROVEMENT
			&& (!pFromPlot || gDLL->getFAStarIFace()->GeneratePath(&GC.getBorderFinder(), pFromPlot->getX(), pFromPlot->getY(), pLoopPlot->getX(), pLoopPlot->getY(), false, getID(), true)))
			{
				for (int iJ = 0; iJ < GC.getNumBuildInfos(); iJ++)
				{
					const BuildTypes eBuild = (BuildTypes) iJ;
					const ImprovementTypes eBuildImprovement = GC.getBuildInfo(eBuild).getImprovement();
					if (eBuildImprovement != NO_IMPROVEMENT
					&& GC.getImprovementInfo(eBuildImprovement).isRequiresFeature()
					&& canBuild(pLoopPlot, eBuild))
					{
						iCount++;
					}
				}
			}
			continue;
		}
		const ImprovementTypes eImprovement = pLoopPlot->getImprovementType();

		if (
			// Already improved correctly?
			eImprovement != NO_IMPROVEMENT
			&&
			GC.getImprovementInfo(eImprovement).isImprovementBonusTrade(eNonObsoleteBonus)
		|| // Unreachable?
			pFromPlot
			&&
			!gDLL->getFAStarIFace()->GeneratePath(&GC.getBorderFinder(), pFromPlot->getX(), pFromPlot->getY(), pLoopPlot->getX(), pLoopPlot->getY(), false, getID(), true))
		{
			continue;
		}
		for (int iJ = 0; iJ < GC.getNumBuildInfos(); iJ++)
		{
			const BuildTypes eBuild = (BuildTypes) iJ;

			if (GC.getBuildInfo(eBuild).getImprovement() != NO_IMPROVEMENT
			&& GC.getImprovementInfo(GC.getBuildInfo(eBuild).getImprovement()).isImprovementBonusTrade(eNonObsoleteBonus)
			&& canBuild(pLoopPlot, eBuild))
			{
				iCount++;
			}
		}
	}
	return iCount;
}

int CvPlayerAI::AI_calculateStolenCityRadiusPlots(PlayerTypes ePlayer) const
{
	PROFILE_FUNC();

	FAssert(ePlayer != getID());

	int iCount = 0;

	for (int iI = 0; iI < GC.getMap().numPlots(); iI++)
	{
		const CvPlot* pLoopPlot = GC.getMap().plotByIndex(iI);

		if (pLoopPlot->getOwner() == ePlayer && pLoopPlot->isPlayerCityRadius(getID()))
		{
			iCount++;
		}
	}

	return iCount;
}
