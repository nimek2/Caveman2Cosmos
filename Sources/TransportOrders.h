#pragma once

namespace TransportOrders
{
	inline bool boarding(MissionAITypes m)
	{
		return m==MISSIONAI_LOAD_SETTLER || m==MISSIONAI_LOAD_ASSAULT || m==MISSIONAI_LOAD_SPECIAL;
	}

	inline bool liveShip(const CvUnit* ship, PlayerTypes owner)
	{
		return ship && ship->getOwner()==owner && ship->getDomainType()==DOMAIN_SEA
			&& !ship->isDelayedDeath() && !ship->isDead() && ship->plot();
	}

	inline bool committed(const CvUnit* unit)
	{
		if (!unit || !Support::use(unit->getOwner()) || !unit->getGroup() || unit->isAutomated()) return false;
		if (unit->isCargo()) return true;
		const CvSelectionGroup* group = unit->getGroup();
		return boarding(group->AI_getMissionAIType()) && liveShip(group->AI_getMissionAIUnit(),unit->getOwner());
	}
}
