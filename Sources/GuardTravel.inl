// The native mission already records the final post. Revalidate that order
// before starting a fresh search, without keeping pointers between turns.
namespace Garrison
{
	static CvPlot* travellingTo(const CvUnit& unit)
	{
		if (!enabled || !AIPlans::enabled || !unit.getGroup()) return NULL;
		const CvSelectionGroup* group = unit.getGroup();
		const MissionAITypes mission = group->AI_getMissionAIType();
		if (mission!=MISSIONAI_GUARD_CITY && mission!=MISSIONAI_GUARD_BONUS) return NULL;
		const CvUnit* head = group->getHeadUnit();
		if (!head || !head->AI_isCityAIType() || !use(*head) || head->isDelayedDeath() || !head->plot()) return NULL;
		CvPlot* goal = group->AI_getMissionAIPlot();
		if (!goal || goal->getOwner()!=head->getOwner() || head->atPlot(goal)) return NULL;
		if (mission==MISSIONAI_GUARD_CITY) return goal->getPlotCity() ? goal : NULL;
		return fort(*goal) ? goal : NULL;
	}

	static bool resume(CvUnitAI& unit)
	{
		CvPlot* goal = travellingTo(unit);
		if (!goal || unit.getDamage() || !unit.canDefend() || !unit.isGroupHead()) return false;
		CvSelectionGroup* group = unit.getGroup();
		if (group->getLengthMissionQueue() || group->isBusy() || !group->canAllMove()) return false;
		const PlayerTypes owner = unit.getOwner();
		const CvPlayerAI& player = GET_PLAYER(owner);
		const CvPlot* here = unit.plot();
		if (player.AI_getAnyPlotDanger(here, 2) || here->getTotalTurnDamage(group)>0
			|| here->getFeatureTurnDamage()>0 || goal->isVisibleEnemyUnit(&unit)) return false;
		const CvCity* home = here->getPlotCity();
		if (home && home->getOwner()==owner && (home->AI_isDanger()
			|| here->getNumDefenders(owner)-group->getNumUnits()<home->AI_minDefenders()
			|| !CitySupportPolicy::canSpareHappiness(*home,player.getHappyPerMilitaryUnit()*group->getNumUnits()))) return false;

		const MissionAITypes mission = group->AI_getMissionAIType();
		const int incoming = player.AI_plotTargetMissionAIs(goal,mission,group);
		int limit = CitySupportPolicy::ROUTINE;
		if (const CvCity* city = goal->getPlotCity())
		{
			const int missing = city->AI_minDefenders()-goal->plotCount(PUF_isUnitAIType,UNITAI_CITY_DEFENSE,-1,NULL,owner);
			if (missing>incoming) limit = CitySupportPolicy::MINIMUM;
			else if (city->AI_isDefended() || city->AI_neededDefenders()-goal->getNumDefenders(owner)<=incoming)
			{
				if (incoming || !unit.isMilitaryHappiness()
					|| !CitySupportPolicy::needsHappiness(*city,player.getHappyPerMilitaryUnit())) return false;
				limit = CitySupportPolicy::HAPPINESS;
			}
			if (limit!=CitySupportPolicy::HAPPINESS && city->AI_isDanger()) limit = CitySupportPolicy::EMERGENCY;
		}
		else
		{
			if (incoming || goal->plotCount(PUF_isCityAIType,-1,-1,NULL,owner)>0) return false;
			if (player.AI_getPlotDanger(goal,2)>0) limit = CitySupportPolicy::EMERGENCY;
		}
		int turns = 0;
		if (!unit.generatePath(goal,0,true,&turns,limit) || turns>limit) return false;
		const CvPlot* step = unit.getPathEndTurnPlot();
		if (!step || unit.atPlot(step)) return false;
		const int id = unit.getID();
		if (group->pushMissionInternal(MISSION_MOVE_TO,step->getX(),step->getY(),0,false,false,mission,goal)) return true;
		// A rejected mission may still have run callbacks.
		return GET_PLAYER(owner).getUnit(id)!=&unit || unit.isDelayedDeath() || unit.getGroup()!=group;
	}
}
