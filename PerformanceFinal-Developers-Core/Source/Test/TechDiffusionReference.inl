// Regression oracle: performanceFinal a2cdcb0a4, before the native/cache port.
// Compiled only by TechDiffusionTest.py against the original Python 2.4 score.
int CvPlayer::calculateResearchModifier(TechTypes eTech) const
{
	PROFILE_EXTRA_FUNC();
	if (NO_TECH == eTech)
	{
		return 0;
	}
	int iModifier = 0;

	if (GC.getGame().isOption(GAMEOPTION_TECH_WIN_FOR_LOSING)
	&& (!isHumanPlayer() || !GC.getGame().isOption(GAMEOPTION_TECH_NO_HANDICAPS_FOR_HUMANS)))
	{
		iModifier += GET_TEAM(getTeam()).getWinForLosingResearchModifier();
	}

	if (GC.getGame().isOption(GAMEOPTION_TECH_DIFFUSION)
	&& (!isHumanPlayer() || !GC.getGame().isOption(GAMEOPTION_TECH_NO_HANDICAPS_FOR_HUMANS)))
	{
		double knownExp = 0.0;
		// Tech flows better through open borders
		int iTeams = 0;
		int iMetTeams = 0;
		int iTeamsHaveTech = 0;
		for (int iI = 0; iI < MAX_PC_TEAMS; iI++)
		{
			if (GET_TEAM((TeamTypes)iI).isAlive())
			{
				iTeams++;
				if (GET_TEAM(getTeam()).isHasMet((TeamTypes)iI))
				{
					iMetTeams++;
					if (GET_TEAM((TeamTypes)iI).isHasTech(eTech))
					{
						iTeamsHaveTech++;

						knownExp += 0.5;

						if (GET_TEAM(getTeam()).isOpenBorders((TeamTypes)iI) || GET_TEAM((TeamTypes)iI).isVassal(getTeam()))
						{
							knownExp += 1.5;
						}
						else if (GET_TEAM(getTeam()).isAtWar((TeamTypes)iI) || GET_TEAM(getTeam()).isVassal((TeamTypes)iI))
						{
							knownExp += 0.5;
						}

						// Tech spreads fastest along real trade networks (roads/harbors), not just paper treaties
						for (int iJ = 0; iJ < MAX_PC_PLAYERS; iJ++)
						{
							if (GET_PLAYER((PlayerTypes)iJ).isAlive() && GET_PLAYER((PlayerTypes)iJ).getTeam() == iI
							&& canTradeNetworkWith((PlayerTypes)iJ))
							{
								knownExp += GC.getDefineFLOAT("TECH_DIFFUSION_TRADE_CONNECTED_BONUS");
								break;
							}
						}
					}
				}
			}
		}

		// Raw per-contact weight (open borders/vassalage/war visibility/trade network), before it gets
		// crushed below by how rare the tech is game-wide - welfare needs contact substantiation, not tech rarity.
		const double fRawContactWeight = knownExp;

		if (knownExp > 0.0)
		{
			//If 1/3 the teams don't have the tech, diffusion is slow
			if (iTeamsHaveTech * 3 < iTeams)
			{
				knownExp /= 100;
			}
			//If 2/3 the teams do have the tech, diffusion is fast
			else if (iTeamsHaveTech * 3 > 2 * iTeams)
			{
				knownExp *= 3;
			}
		}

		//Scale diffusion based on the number of teams we know of
		knownExp *= iMetTeams;
		knownExp /= iTeams;

		int techDiffMod = GC.getTECH_DIFFUSION_KNOWN_TEAM_MODIFIER();
		if (knownExp > 0.0)
		{
			//ensure tech diffusion can not hurt research, only help
			int iTechDiffusion = std::max(0, techDiffMod - (int)(techDiffMod * pow(0.85, knownExp) + 0.5));
			iModifier += iTechDiffusion;
			logging::logMsg("C2C.log", "Tech Diffusion base amount for %S: %d\n", getCivilizationDescription(), iTechDiffusion);
		}

		// Tech flows downhill to those who are far behind
		int iTechScorePercent = GET_TEAM(getTeam()).getBestKnownTechScorePercent();
		int iWelfareThreshold = GC.getTECH_DIFFUSION_WELFARE_THRESHOLD();
		if( iTechScorePercent < iWelfareThreshold )
		{
			if( knownExp > 0.0 )
			{
				int iWelfareMod = GC.getTECH_DIFFUSION_WELFARE_MODIFIER();
				//ensure tech diffusion can not hurt research, only help
				int iWelfareTechDiffusion = std::max(0, (iWelfareMod - (int)(iWelfareMod * pow(0.98, iWelfareThreshold - iTechScorePercent) + 0.5)));

				// Welfare should scale with how substantiated our contact actually is, not just fire at full
				// strength off a single incidental sighting (e.g. spotting one distant scout).
				const double fKnownExpNorm = std::min(fRawContactWeight / GC.getDefineFLOAT("TECH_DIFFUSION_WELFARE_KNOWNEXP_NORM"), 1.0);
				iWelfareTechDiffusion = (int)(iWelfareTechDiffusion * fKnownExpNorm);

				int iBestScore = 0;
				int iOurScore = calculateScore(false);
				for (int iI = 0; iI < MAX_PLAYERS; iI++)
				{
					if (GET_PLAYER((PlayerTypes)iI).isAlive() && iI != getID())
					{
						int iScore = GET_PLAYER((PlayerTypes)iI).calculateScore(false);
						if (iScore > iBestScore)
						{
							iBestScore = iScore;
						}
					}
				}
				//If iOurScore > iBestScore we are the best team in the game
				if (iOurScore > 0 && iOurScore < iBestScore)
				{
					float fRatio = std::min(iBestScore / ((float)iOurScore), GC.getDefineFLOAT("TECH_DIFFUSION_WELFARE_RATIO_CAP"));
					logging::logMsg("C2C.log", "Tech Welfare amount: %d, iOurScore: %d, iBestScore: %d, fRatio: %f, knownExpNorm: %f, modified welfare amt: %d for civ: %S\n", iWelfareTechDiffusion, iOurScore, iBestScore, fRatio, fKnownExpNorm, ((int)(fRatio * iWelfareTechDiffusion)), getCivilizationDescription());
					iWelfareTechDiffusion = (int)(iWelfareTechDiffusion * fRatio);
					iModifier += iWelfareTechDiffusion;

				}
			}
		}
	}
	// Cap: diffusion bonus in absolute research points can never exceed your own research output.
	// iModifier is a percentage applied to your base research, so capping at 100 means
	// max diffusion boost = your own research (you can't absorb more help than you can process yourself).
	iModifier = std::min(iModifier, 100);
	return iModifier;
}
