bool CvSelectionGroup::calculateIsStranded()
{
	PROFILE_FUNC();

	if (getNumUnits() <= 0)
	{
		return false;
	}

	if (plot() == NULL)
	{
		return false;
	}

	if (getDomainType() != DOMAIN_LAND)
	{
		return false;
	}

	if (getActivityType() != ACTIVITY_AWAKE && getActivityType() != ACTIVITY_HOLD)
	{
		return false;
	}

	if (AI_getMissionAIType() != NO_MISSIONAI)
	{
		return false;
	}

	if (getLengthMissionQueue() > 0)
	{
		return false;
	}

	if (!canAllMove())
	{
		return false;
	}

	const CvUnit* headUnit = getHeadUnit();
	if (headUnit->isCargo())
	{
		return false;
	}

	if (plot()->area()->getNumUnrevealedTiles(getTeam()) > 0
	&& (getHeadUnitAI() == UNITAI_ATTACK || getHeadUnitAI() == UNITAI_EXPLORE))
	{
		return false;
	}

	{
		int iBestValue;
		if (getHeadUnitAI() == UNITAI_SETTLE
		&& GET_PLAYER(getOwner()).AI_getNumAreaCitySites(getArea(), iBestValue) > 0)
		{
			return false;
		}

		if (plot()->area()->getCitiesPerPlayer(getOwner()) == 0
		&& plot()->area()->getNumAIUnits(getOwner(), UNITAI_SETTLE) > 0
		&& GET_PLAYER(getOwner()).AI_getNumAreaCitySites(getArea(), iBestValue) > 0)
		{
			return false;
		}
	}

	if (plot()->area()->getNumCities() > 0)
	{
		if (headUnit->AI_getUnitAIType() == UNITAI_SPY)
		{
			return false;
		}

		if (plot()->getMilitaryImprovementType() != NO_IMPROVEMENT
		&& GC.getImprovementInfo(plot()->getMilitaryImprovementType()).isActsAsCity()
		&& canDefend())
		{
			return false;
		}

		if (plot()->isCity() && plot()->getOwner() == getOwner())
		{
			return false;
		}

		if (headUnit->canAttack() || headUnit->isBlendIntoCity())
		{
			//	Since we are considering a reachable enemy city as not stranded it follows
			//	that we expect situations where we can only attack are not considered stranded,
			//	so include the MOVE_THROUGH_ENEMY flag for consistency
			if (isHasPathToAreaPlayerCity(getOwner(), MOVE_THROUGH_ENEMY))
			{
				return false;
			}

			if (isHasPathToAreaEnemyCity(MOVE_IGNORE_DANGER | MOVE_THROUGH_ENEMY))
			{
				return false;
			}
		}
		else if (isHasPathToAreaPlayerCity(getOwner(), MOVE_IGNORE_DANGER | MOVE_NO_ENEMY_TERRITORY))
		{
			return false;
		}
	}
	return true;
}
