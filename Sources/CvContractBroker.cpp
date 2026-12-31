// unitAI.cpp


#include "UnitTravelConnectivity.h"
#include "FProfiler.h"

#include "CvGameCoreDLL.h"
#include "AIPerf.h"
#include "TenderPathCache.h"
#include "TenderRoadGeometry.h"
#include "RoadConnectivity.h"
#include "AssignmentSearchPerf.h"
#include "ContractCandidateIndex.h"
#include "ReadOnlyPathFailures.h"
#include "ReadOnlyPathFailurePhase.h"
#include "CitySupportSearch.h"
#include "ContractTravel.h"
#include "PeacekeepingMissions.h"
#include "CvCity.h"
#include "CvContractBroker.h"
#include "CvGameAI.h"
#include "CvGlobals.h"
#include "CvInfos.h"
#include "CvMap.h"
#include "CvPathGenerator.h"
#include "CvPlayerAI.h"
#include "CvPlot.h"
#include "CvSelectionGroup.h"
#include "CvTeamAI.h"
#include "CvUnit.h"
#include "CvUnitAI.h"
#include "CvCityAI.h"
#include "CvImprovementInfo.h"
#include "DefenseDemandPerf.h"
#include "OffensiveStackBalance.h"

// A passenger or a unit already walking to its reserved ship is not idle.
// Query the live mission target: a destroyed ship must not pin a unit forever.
bool CvContractBroker::isTransportCommitted(const CvUnit* unit)
{
    if (unit->isCargo()) return true;
    const CvSelectionGroup* group = unit->getGroup();
    if (group == NULL) return false;
    const MissionAITypes mission = group->AI_getMissionAIType();
    if (mission != MISSIONAI_LOAD_SETTLER && mission != MISSIONAI_LOAD_ASSAULT
        && mission != MISSIONAI_LOAD_SPECIAL) return false;
    const CvUnit* ship = group->AI_getMissionAIUnit();
    return ship != NULL && ship->getOwner() == unit->getOwner()
        && ship->getDomainType() == DOMAIN_SEA;
}

CvContractBroker::CvContractBroker() : m_eOwner(NO_PLAYER)
{
	reset();
}

CvContractBroker::~CvContractBroker()
{
}


void CvContractBroker::log(int level, char* format, ...)
{
	static char logString[2048];
	va_list args;
	va_start(args, format);
	_vsnprintf(logString, 2048 - 4, format, args);
	va_end(args);

	logContractBroker(level, "<%S> - %S", m_ownerName, logString);
}

//	Delete all work requests and looking for work records
void CvContractBroker::reset()
{
    m_pathFailurePhase = NULL;
    m_contractPathBudget = ContractPathSearch::Budget();
	//	No need to lock here as this is (currently) always run in a single-threaded context

	m_defenseDemandTurn = -1;
	m_defenseAvailabilityEpoch = 0;
	m_defenseNeedCache.reset();
	m_defenseCommitments.reset();
	m_defenseFortRetries.reset();
	m_defenseCandidatesReady = false;
	m_defenseCandidates.clear();
	m_pendingDefenders.clear();
	m_defenseReservations.clear();
	m_defenseRequirements.clear();
	m_workRequests.clear();
	for (int i = 0; i < 4; ++i)
	{
		boost155::dynamic_bitset<> empty;
		m_dispatchRequestIndices[i].swap(empty);
	}
	m_dispatchRequestIndicesValid = false;
	m_defenseScanned = 0;
	m_defenseRoles.clear();
	m_advertisingUnits.clear();
	m_advertisingTenders.clear();
	m_contractedUnits.clear();

	m_iNextWorkRequestId = 0;
	m_iEmployedUnits = 0;
}

void CvContractBroker::cleanup()
{
	if (m_eOwner == NO_PLAYER || GET_PLAYER(m_eOwner).getName() == NULL) return;

	m_ownerName = GET_PLAYER(m_eOwner).getName();

	int fulfilledContracts = 0;

	logContractBroker(1, "Cleaning Up <%S> ContractBroker Contracted Units: %d Advertising Tenders: %d Advertising Units: %d",
		GET_PLAYER(m_eOwner).getName(),
		m_contractedUnits.size(),
		m_advertisingTenders.size(),
		m_advertisingUnits.size());

	logContractBroker(1, "     <%S>Current Work requests: %d", m_ownerName, m_workRequests.size());
	logContractBroker(1, "     <%S>Tenders posted last turn: %d", m_ownerName, m_advertisingTenders.size());


	m_defenseDemandTurn = -1;
	m_pendingDefenders.clear();
	m_defenseReservations.clear();
	m_defenseRequirements.clear();
	m_contractedUnits.clear();
	m_advertisingTenders.clear();
	m_iEmployedUnits = 0;
	for (unsigned int iI = 0; iI < (int)m_workRequests.size();)
	{
		if (m_workRequests[iI].bFulfilled || m_workRequests[iI].bDefenseDemand)
        {
            if(m_workRequests[iI].bDefenseDemand)
                for(size_t a=0;a<m_advertisingUnits.size();++a)
                    if(m_advertisingUnits[a].iContractedWorkRequest==m_workRequests[iI].iWorkRequestId)
                        m_advertisingUnits[a].iContractedWorkRequest=-1;
			workRequest* wr = &m_workRequests[iI];
			m_workRequests.erase(wr);
			m_dispatchRequestIndicesValid = false;
			fulfilledContracts++;
		}
        else
        {
            iI++;
        }

	}
	logContractBroker(1, "     <%S>Fulfilled Contracts last turn: %d", m_ownerName, fulfilledContracts);


}

//	Initialize
void CvContractBroker::init(PlayerTypes eOwner)
{
	m_eOwner = eOwner;
}


bool CvContractBroker::alreadyLookingForWork(const CvUnit* pUnit)
{
	PROFILE_EXTRA_FUNC();
	for (int iI = 0; iI < (int)m_advertisingUnits.size(); iI++)
	{
		if (m_advertisingUnits[iI].iUnitId == pUnit->getID())
		{

			logContractBroker(1,
				"      Unit %S (%d) at (%d,%d) already exists in worklist",
				pUnit->getDescription().GetCString(),
				pUnit->getID(),
				pUnit->getX(),
				pUnit->getY());

			logContractBroker(1,
				"      Number of units for <%S> Remaining in worklist: [%d]",
				GET_PLAYER(m_eOwner).getName(),
				m_advertisingUnits.size()
			);
			return true;
		}
	}
	return false;
}
//	Note a unit looking for work
void CvContractBroker::lookingForWork(const CvUnit* pUnit, int iMinPriority)
{
	PROFILE_FUNC();

	if (isTransportCommitted(pUnit)) return;

	if (alreadyLookingForWork(pUnit))
	{
		return;
	}

	advertisingUnit	unitDetails;
	unitDetails.eUnitType = pUnit->getUnitType();

	const int iUnitStr = GC.getGame().AI_combatValue(pUnit->getUnitType());

	unitDetails.bIsWorker = (pUnit->AI_getUnitAIType() == UNITAI_WORKER);
	unitDetails.bIsHealer = (pUnit->AI_getUnitAIType() == UNITAI_HEALER);

	//	Combat values are just the crude value of the unit type for now - should add in promotions
	//	here for sure
	if (pUnit->canDefend())
	{
		unitDetails.iDefensiveValue = iUnitStr;
	}
	//TB OOS Debug: Almost certainly a solid fix here
	else
	{
		unitDetails.iDefensiveValue = 0;
	}
	if (pUnit->canAttack())
	{
		unitDetails.iOffensiveValue = iUnitStr;
	}
	else
	{
		unitDetails.iOffensiveValue = 0;
	}

	unitDetails.iUnitId = pUnit->getID();
	unitDetails.iAtX = pUnit->getX();
	unitDetails.iAtY = pUnit->getY();
	unitDetails.iMinPriority = iMinPriority;

	//	Initially not assigned to a contract
	unitDetails.iContractedWorkRequest = -1;
	//	and no attempt has been made yet to match any work requests
	unitDetails.iMatchedToRequestSeqThisPlot = -1;
	unitDetails.iMatchedToRequestSeqAnyPlot = -1;

	m_advertisingUnits.push_back(unitDetails);

	logContractBroker(1,
	"      Unit %S (%d) at (%d,%d) is asking for work",
	pUnit->getDescription().GetCString(),
	pUnit->getID(),
	pUnit->getX(),
	pUnit->getY());

	logContractBroker(1,
	"      Number of units Remaining in worklist: [%d]",
	m_advertisingUnits.size()
	);

}

//	Unit fulfilled its work and is no longer advertising as available
void CvContractBroker::removeUnit(const CvUnit* pUnit, bool bEmployed)
{
	PROFILE_EXTRA_FUNC();

	internalRemoveUnit(pUnit->getID(), bEmployed);

	logContractBroker(1,
		"      Unit %S (%d) at (%d,%d) has been removed from worklist",
		pUnit->getDescription().GetCString(),
		pUnit->getID(),
		pUnit->getX(),
		pUnit->getY());


}

void CvContractBroker::removeUnit(const int iUnitId, bool bEmployed)
{
	PROFILE_EXTRA_FUNC();

	internalRemoveUnit(iUnitId, bEmployed);

	logContractBroker(1, "      Unit (%d) has been removed from worklist", iUnitId);
}



// Make a work request
//	iPriority should be in the range 0-100 ideally
//	eUnitFlags indicate the type(s) of unit sought
//	(iAtX,iAtY) is (roughly) where the work will be
//	pJoinUnit may be NULL but if not it is a request to join that unit's group
void CvContractBroker::advertiseWork(int iPriority, unitCapabilities eUnitFlags, int iAtX, int iAtY, const CvUnit* pJoinUnit, UnitAITypes eAIType, int iUnitStrength, const CvUnitSelectionCriteria* criteria, int iMaxPath, bool bDefenseDemand, int iDefenseCount)
{
	PROFILE_FUNC();
	const CvPlot* supportPlot=GC.getMap().plot(iAtX,iAtY);
	bool routineSupport = false;
	bool routineProperty = false;
	if (pJoinUnit == NULL && eAIType == UNITAI_PROPERTY_CONTROL && criteria
		&& criteria->m_bPropertyBeneficial && criteria->m_eProperty != NO_PROPERTY
		&& supportPlot && supportPlot->getPlotCity() && supportPlot->getOwner() == m_eOwner)
	{
		routineProperty = CitySupportSearch::routine(supportPlot->getPlotCity(), m_eOwner);
		foreach_(workRequest& request, m_workRequests)
		{
			if (request.iUnitId == -1 && request.eAIType == eAIType
				&& request.iAtX == iAtX && request.iAtY == iAtY
				&& request.criteria.m_bPropertyBeneficial
				&& request.criteria.m_eProperty == criteria->m_eProperty)
			{
				if (!request.bFulfilled && request.bRoutineProperty && !routineProperty)
				{
					// The wider emergency radius can admit previously rejected responders.
					foreach_(advertisingUnit& unit, m_advertisingUnits)
						unit.iMatchedToRequestSeqAnyPlot = std::min(unit.iMatchedToRequestSeqAnyPlot, request.iWorkRequestId - 1);
				}
				request.bRoutineProperty = routineProperty;
				return;
			}
		}
	}
	if(pJoinUnit==NULL && eUnitFlags==DEFENSIVE_UNITCAPABILITIES
		&& (eAIType==NO_UNITAI || eAIType==UNITAI_CITY_DEFENSE)
		&& supportPlot && supportPlot->getPlotCity() && supportPlot->getOwner()==m_eOwner)
	{
		routineSupport=CitySupportSearch::routine(supportPlot->getPlotCity(),m_eOwner);
		iPriority=CitySupportSearch::priority(routineSupport,iPriority);
	}

    const CvPlot* demandTarget=GC.getMap().plot(iAtX,iAtY);
    const bool defenseRequest=bDefenseDemand || (DefenseDemandPerf::enabled() && !GET_PLAYER(m_eOwner).isNPC()
        && pJoinUnit==NULL && eUnitFlags==DEFENSIVE_UNITCAPABILITIES
        && (eAIType==NO_UNITAI || eAIType==UNITAI_CITY_DEFENSE)
        && demandTarget && demandTarget->getOwner()==m_eOwner && demandTarget->getPlotCity()!=NULL);

	int iUnitStrengthTimes100 = (iUnitStrength == -1 ? -1 : iUnitStrength * 100);
	if (pJoinUnit != NULL)
	{
		workRequest* wr = findWorkRequestByUnitId(pJoinUnit->getID());
		if (wr != NULL) return;
	}

	//	First check that there are not already units on the way to meet this need
	//	else concurrent builds will get queued while they are in transit
	foreach_(const CvSelectionGroup * pLoopSelectionGroup, GET_PLAYER(m_eOwner).groups())
	{
		// Explicit count demands already deducted incoming defenders centrally.
		if(bDefenseDemand) break;
		const CvPlot* pMissionPlot = pLoopSelectionGroup->AI_getMissionAIPlot();

		if (pMissionPlot == GC.getMap().plot(iAtX, iAtY) && !pLoopSelectionGroup->atPlot(pMissionPlot)
		&& (pLoopSelectionGroup->AI_getMissionAIType() == (pJoinUnit == NULL ? MISSIONAI_CONTRACT : MISSIONAI_CONTRACT_UNIT)
            || (defenseRequest && (pLoopSelectionGroup->AI_getMissionAIType()==MISSIONAI_GUARD_CITY
                || pLoopSelectionGroup->AI_getMissionAIType()==MISSIONAI_GUARD_BONUS)))
		//	Allow for the last unit having died so that this group is about to vanish
		&& pLoopSelectionGroup->getNumUnits() > 0
		&& (eAIType == NO_UNITAI || pLoopSelectionGroup->getHeadUnitAI() == eAIType)
		&& pLoopSelectionGroup->meetsUnitSelectionCriteria(criteria))
		{
			std::map<int, bool>::const_iterator itr = m_contractedUnits.find(pLoopSelectionGroup->getID());

			if (itr == m_contractedUnits.end())
			{
				m_contractedUnits[pLoopSelectionGroup->getID()] = true;
				if (gUnitLogLevel > 2)
				{
					logContractBroker(1,
						"      Unit %S (%d) at (%d,%d) already responding to contract at (%d,%d)",
						pLoopSelectionGroup->getHeadUnit()->getDescription().GetCString(),
						pLoopSelectionGroup->getHeadUnit()->getID(),
						pLoopSelectionGroup->getX(),
						pLoopSelectionGroup->getY(),
						iAtX, iAtY
					);
				}

				if (iUnitStrengthTimes100 == -1)
				{
					// Request already handled by existing mission
					return;
				}
				const int iMissionGroupStrengthTimes100 = pLoopSelectionGroup->AI_getGenericValueTimes100(unitCapabilities2UnitValueFlags(eUnitFlags));
				if (iMissionGroupStrengthTimes100 >= iUnitStrengthTimes100)
				{
					// Request is entirely fulfilled by existing mission
					return;
				}
				//	It's partially fulfilled so lower the priority of the remainder
				iPriority = lowerPartiallyFulfilledRequestPriority(iPriority, iUnitStrengthTimes100, iMissionGroupStrengthTimes100);
				iUnitStrengthTimes100 -= iMissionGroupStrengthTimes100;
			}
		}
	}
	workRequest newRequest;
	newRequest.bDefenseDemand=defenseRequest;
	newRequest.iDefenseCount=iDefenseCount;
	newRequest.iDefenseAttemptEpoch=-1;
	newRequest.iPriority = iPriority;
	newRequest.eUnitFlags = eUnitFlags;
	newRequest.eAIType = eAIType;
	newRequest.iAtX = iAtX;
	newRequest.iAtY = iAtY;
	newRequest.iMaxPath = CitySupportSearch::maxTurns(routineSupport,
		ContractTravel::limit(iPriority >= HIGH_PRIORITY_ESCORT_PRIORITY, iMaxPath));
	newRequest.iWorkRequestId = ++m_iNextWorkRequestId;
	newRequest.bFulfilled = false;
	newRequest.bRoutineProperty = routineProperty;
	newRequest.iRequiredStrengthTimes100 = iUnitStrengthTimes100;
	if (criteria != NULL)
	{
		newRequest.criteria = *criteria;
	}

#ifdef _DEBUG
	OutputDebugString(CvString::format("Adding new work request, index %d with priority %d\n", newRequest.iWorkRequestId, iPriority).c_str());
#endif
	logContractBroker(1, "Adding new work request, index %d with priority %d\n", newRequest.iWorkRequestId, iPriority);

	if (pJoinUnit == NULL)
	{
		newRequest.iUnitId = -1;
	}
	else
	{
		newRequest.iUnitId = pJoinUnit->getID();
	}

	//	Insert in priority order, highest first
	std::vector<workRequest>::iterator insertAt;

	for (insertAt = m_workRequests.begin(); insertAt != m_workRequests.end(); ++insertAt)
	{
		if (iPriority > (*insertAt).iPriority)
		{
			break;
		}
	}
	m_workRequests.insert(insertAt, newRequest);
	m_dispatchRequestIndicesValid = false;
}

//	Advertise a tender to build units
//		iMinPriority indicates the lowest priority request this tender is appropriate for
void CvContractBroker::advertiseTender(const CvCity* pCity, int iMinPriority)
{
	PROFILE_FUNC();

	int iNumTenders = 1; // par d�faut

	iNumTenders = 1 + (pCity->getPopulation() / 10) + (pCity->getYieldRate(YIELD_PRODUCTION) / 100);
	if (pCity->isCapital())
	{
		iNumTenders+=2;
	}

	
	iNumTenders = std::min(iNumTenders, 4); // max 6


	for (int i = 0; i < iNumTenders; i++)
	{
		cityTender newTender;
		newTender.iMinPriority = iMinPriority;
		newTender.iCityId = pCity->getID();
		m_advertisingTenders.push_back(newTender);

		if (gCityLogLevel >= 3)
			logContractBroker(1, "      City %S tenders (slot %d/%d) for unit builds at priority %d",
				pCity->getName().GetCString(), i + 1, iNumTenders, iMinPriority);
	}

}

//	Find out how many requests have already been made for units of a specified AI type
//	This is used by cities requesting globally needed units like settlers to avoid multiple
//	tenders all occurring at once
//	Find out how many requests have already been made for units of a specified AI type
//	This is used by cities requesting globally needed units like settlers to avoid multiple
//	tenders all occurring at once
int CvContractBroker::numRequestsOutstanding(UnitAITypes eUnitAI, bool bAtCityOnly, const CvPlot* pPlot) const
{
	PROFILE_EXTRA_FUNC();
	int iCount = 0;

	for (int iI = 0; iI < (int)m_workRequests.size(); iI++)
	{
		if (!m_workRequests[iI].bFulfilled)
		{
			if (m_workRequests[iI].eAIType == eUnitAI)
			{
				const CvPlot* pDestPlot = GC.getMap().plot(m_workRequests[iI].iAtX, m_workRequests[iI].iAtY);
				const CvCity* targetCity = pDestPlot->getPlotCity();

				if (!bAtCityOnly || (targetCity != NULL && targetCity->getOwner() == m_eOwner))
				{
					if (pPlot == NULL || pPlot == pDestPlot)
					{
						iCount++;
					}
				}
			}
		}
	}

	return iCount;
}

void CvContractBroker::finalizeTenderContracts()
{
	AI_PERF_SCOPE(CONTRACT_TENDERS);
	PROFILE_FUNC();

	std::map<int, int> tenderAllocations;
	TenderPathCache tenderPaths; // No movement/terrain changes while these bids are evaluated.
	std::map<int, TenderLandHops> hopFields;
	unsigned __int64 landRevision = RoadConnectivity::landGeneration();
	unsigned __int64 roadRevision = RoadConnectivity::routeTypesGeneration();

	for (int iI = 0; iI < (int)m_workRequests.size(); iI++)
	{
		if(!m_workRequests[iI].bFulfilled && m_workRequests[iI].bDefenseDemand
			&& !defenseNeedsDefender(GC.getMap().plot(m_workRequests[iI].iAtX,m_workRequests[iI].iAtY)))
		{setWorkRequestFulfilled(iI, true);DefenseDemandPerf::count(DefenseDemandPerf::CANCELLED);}
		if (!m_workRequests[iI].bFulfilled && (!m_workRequests[iI].bDefenseDemand || GC.getMap().plot(m_workRequests[iI].iAtX,m_workRequests[iI].iAtY)->getPlotCity()!=NULL))
		{
			int iBestValue = 0;
			int iBestTravel = MAX_INT;
			int bestAnchor = -1;
			int iBestCityTenderKey = 0;
			UnitTypes eBestUnit = NO_UNIT;
			UnitAITypes eBestAIType = NO_UNITAI;
			CvCity* pBestCity = NULL;

			const CvUnit* pTargetUnit = findUnit(m_workRequests[iI].iUnitId);
			CvPlot* pDestPlot;

			if (pTargetUnit != NULL)
			{
				pDestPlot = pTargetUnit->plot();
			}
			else
			{
				pDestPlot = GC.getMap().plot(m_workRequests[iI].iAtX, m_workRequests[iI].iAtY);
			}
			if (!pDestPlot) continue;
			if (landRevision != RoadConnectivity::landGeneration() || roadRevision != RoadConnectivity::routeTypesGeneration())
			{
				hopFields.clear();
				tenderPaths = TenderPathCache();
				landRevision = RoadConnectivity::landGeneration();
				roadRevision = RoadConnectivity::routeTypesGeneration();
			}
			const TeamTypes team = GET_PLAYER(m_eOwner).getTeam();
			const TenderRoadGeometry geometry(team);
			const int target = geometry.id(pDestPlot);
			const TenderLandHops* landHops = NULL;
			std::set<int> consideredCities;

			if (gCityLogLevel >= 3)
			{
				CvString unitAIType = m_workRequests[iI].eAIType == NO_UNITAI ? "NO_UNITAI" : GC.getUnitAIInfo(m_workRequests[iI].eAIType).getType();

				CvString szCriteriaDescription = m_workRequests[iI].criteria.getDescription();

				if (!szCriteriaDescription.empty())
				{
					szCriteriaDescription.Format(" (%s)", szCriteriaDescription.c_str());
				}
				logContractBroker(1,
					"      Processing bids for tender for unitAI %s at (%d,%d) with priority %d%s",
					unitAIType.c_str(),
					m_workRequests[iI].iAtX, m_workRequests[iI].iAtY,
					m_workRequests[iI].iPriority,
					szCriteriaDescription.c_str()
				);
			}

			for (unsigned int iJ = 0; iJ < m_advertisingTenders.size(); iJ++)
			{
				if (m_advertisingTenders[iJ].iMinPriority <= m_workRequests[iI].iPriority)
				{
					CvCity* pCity = GET_PLAYER(m_eOwner).getCity(m_advertisingTenders[iJ].iCityId);

					if (!pCity || !consideredCities.insert(pCity->getID()).second) continue;
					const bool landConnected = UnitTravelConnectivity::land(m_eOwner,pCity->plot(),pDestPlot);
					const bool sameWater = pDestPlot->getPlotCity() && pCity->waterArea() == pDestPlot->getPlotCity()->waterArea();
					if (landConnected || sameWater)
					{
						int	iTendersAlreadyInProcess = pCity->numQueuedUnits(m_workRequests[iI].eAIType, pTargetUnit == NULL ? pDestPlot : NULL, &m_workRequests[iI].criteria);
						int iTenderAllocationKey = 0;

						CvChecksum xSum;

						xSum.add(pCity->getID());

						if (pTargetUnit != NULL)
						{
							// Units move around, so can't use destination plot
							xSum.add(pTargetUnit->getID());
						}
						else
						{
							xSum.add(GC.getMap().plotNum(m_workRequests[iI].iAtX, m_workRequests[iI].iAtY));
						}
						xSum.add((int)m_workRequests[iI].eAIType);
						if (m_workRequests[iI].criteria.m_bCanCapture) xSum.add(m_workRequests[iI].criteria.getHash());

						iTenderAllocationKey = xSum.get();

						std::map<int, int>::const_iterator itr = tenderAllocations.find(iTenderAllocationKey);
						if (itr != tenderAllocations.end())
						{
							iTendersAlreadyInProcess -= itr->second;
						}
						else
						{
							tenderAllocations[iTenderAllocationKey] = 0;
						}

						FASSERT_NOT_NEGATIVE(iTendersAlreadyInProcess);

						if (iTendersAlreadyInProcess <= 0)
						{
							if (iBestTravel == 0) continue;
							int iValue = 0;
							UnitTypes eUnit = NO_UNIT;
							UnitAITypes eAIType = NO_UNITAI;

							if (m_workRequests[iI].eAIType == NO_UNITAI)
							{
								UnitAITypes* pUnitAIs = NULL;
								int iNumAIs = -1;

								if ((m_workRequests[iI].eUnitFlags & DEFENSIVE_UNITCAPABILITIES) != 0)
								{
									static UnitAITypes defensiveAIs[] = { UNITAI_CITY_DEFENSE, UNITAI_ATTACK, UNITAI_CITY_COUNTER, UNITAI_COUNTER };
									pUnitAIs = defensiveAIs;
									iNumAIs = sizeof(defensiveAIs) / sizeof(UnitAITypes);
								}
								if ((m_workRequests[iI].eUnitFlags & OFFENSIVE_UNITCAPABILITIES) != 0)
								{
									static UnitAITypes offensiveAIs[] = { UNITAI_ATTACK, UNITAI_ATTACK_CITY, UNITAI_COUNTER };
									pUnitAIs = offensiveAIs;
									iNumAIs = sizeof(offensiveAIs) / sizeof(UnitAITypes);
								}
								if ((m_workRequests[iI].eUnitFlags & WORKER_UNITCAPABILITIES) != 0)
								{
									static UnitAITypes workerAIs[] = { UNITAI_WORKER };
									pUnitAIs = workerAIs;
									iNumAIs = sizeof(workerAIs) / sizeof(UnitAITypes);
								}
								if ((m_workRequests[iI].eUnitFlags & HEALER_UNITCAPABILITIES) != 0)
								{
									static UnitAITypes workerAIs[] = { UNITAI_HEALER };
									pUnitAIs = workerAIs;
									iNumAIs = sizeof(workerAIs) / sizeof(UnitAITypes);
								}
								eUnit = pCity->AI_bestUnit(iValue, iNumAIs, pUnitAIs, false, &eAIType, false, true, &m_workRequests[iI].criteria);
							}
							else
							{
								eAIType = m_workRequests[iI].eAIType;

								if (!landConnected && !IS_NAVAL_AITYPE(eAIType) && !IS_AIR_AITYPE(eAIType))
								{
									continue;
								}
								eUnit = pCity->AI_bestUnitAI(eAIType, iValue, false, false, &m_workRequests[iI].criteria);
							}
							if (eUnit != NO_UNIT)
							{
								int iBaseValue = iValue;

								// Adjust value for production time and distance
								// The unit is appended behind the current build only if a unit is already
								// training at the front; otherwise it would be the front item itself
								// (orderIndex 0, so accumulated overflow production applies to it).
								const bool bQueuedBehindUnit = pCity->isProduction() && pCity->getOrderData(0).eOrderType == ORDER_TRAIN;
								const int64_t iUnitTurns = pCity->getProductionTurnsLeft(eUnit, bQueuedBehindUnit ? 1 : 0);
								const int64_t iTurns =
									(
										bQueuedBehindUnit
										?
										pCity->getTotalProductionQueueTurnsLeft() + iUnitTurns
										:
										iUnitTurns
									);
								if (iTurns >= MAX_INT) continue;
								iValue *= GC.getGameSpeedInfo(GC.getGame().getGameSpeedType()).getHammerCostPercent();
								iValue /= static_cast<int>(iTurns);

								//if the nb of turns is too high for a small city, don't consider the unit, unless there are no other options
								if (iTurns > 20 && pCity->getPopulation() < 5 && m_advertisingTenders.size() > 3)
								{
									if (gCityLogLevel >= 3)
									{
										logContractBroker(1,
											"      City %S give up for production of unit %S with base value %d, depreciated value (%d turn production) to %d",
											pCity->getName().GetCString(),
											GC.getUnitInfo(eUnit).getDescription(),
											iBaseValue,
											static_cast<int>(iTurns),
											iValue
										);
									}
									continue;
								}

								const CvUnitInfo& info = GC.getUnitInfo(eUnit);
								const DomainTypes domain = info.getDomainType();
								if (iValue <= 0 || (domain == DOMAIN_LAND && !landConnected)) continue;
								const bool local = pCity->plot() == pDestPlot;
								if (domain == DOMAIN_LAND && !local && !landHops)
								{
									std::map<int, TenderLandHops>::iterator field = hopFields.find(target);
									if (field == hopFields.end())
									{
										if (hopFields.size() >= 8) hopFields.clear();
										TenderLandHops& fresh = hopFields[target];
										fresh.build(geometry, target);
										landHops = &fresh;
									}
									else landHops = &field->second;
								}
								const int moves = info.getMoves() + (domain == DOMAIN_AIR ? 0 : GET_TEAM(team).getExtraMoves(domain));
								if (!local && moves <= 0) continue;
								// Close land cities can still supply units before the road
								// network is built. Bound their straight geographic guide.
								const int directLimit = domain == DOMAIN_LAND
									? (int)std::min((__int64)24, (__int64)moves * m_workRequests[iI].iMaxPath) : 96;
								int anchor = -1;
								const int distance = local ? 0 : geometry.estimate(pCity->plot(), target, domain == DOMAIN_LAND ? landHops : NULL, directLimit, anchor);
								if (distance == MAX_INT) continue;
								const int travel = distance == 0 ? 0 : std::max(1, (int)((__int64)distance * 100 / moves / geometry.localCost()));
								if (travel < iBestTravel || (travel == iBestTravel && iValue > iBestValue))
								{
									iBestTravel = travel;
									iBestValue = iValue;
									bestAnchor = anchor;
									iBestCityTenderKey = iTenderAllocationKey;
									eBestUnit = eUnit;
									eBestAIType = eAIType;
									pBestCity = pCity;
								}
							}
							else if (gCityLogLevel >= 3)
							{
								logContractBroker(1, "      City %S has no suitable units to offer", pCity->getName().GetCString());
							}
						}
						else // Already being built
						{
							setWorkRequestFulfilled(iI, true);
							eBestUnit = NO_UNIT;

							tenderAllocations[iTenderAllocationKey] += 1;

							if (gCityLogLevel >= 3)
							{
								logContractBroker(1, "      City %S is already building a unit", pCity->getName().GetCString());
							}
							break;
						}
					}
				}
			}

			if (eBestUnit != NO_UNIT && pBestCity->plot() != pDestPlot)
			{
				const int origin = geometry.id(pBestCity->plot());
				const int limit = m_workRequests[iI].iMaxPath;
				int length;
				if (!tenderPaths.lookup(origin, target, eBestUnit, limit, length))
				{
					std::vector<int> guide;
					appendTenderLine(geometry, origin, bestAnchor >= 0 ? bestAnchor : target, guide);
					if (bestAnchor >= 0) landHops->appendGuide(bestAnchor, guide);
					AI_PERF_COUNT(TENDER_PATH_CACHE_MISSES, 1);
					CvPathGenerator* generator = CvSelectionGroup::getPathGenerator();
					length = generator->generatePathForHypotheticalUnit(pBestCity->plot(), pDestPlot,
						m_eOwner, eBestUnit, MOVE_NO_ENEMY_TERRITORY, limit, &guide)
						? generator->getLastPath().length() : -1;
					tenderPaths.remember(origin, target, eBestUnit, limit, length);
				}
				else { AI_PERF_COUNT(TENDER_PATH_CACHE_HITS, 1); }
				if (length < 0) continue; // The next pass can reconsider an open request.
			}

			if (eBestUnit != NO_UNIT)
			{
				if (gCityLogLevel >= 2)
				{
					CvString unitAIType = m_workRequests[iI].eAIType == NO_UNITAI ? "NO_UNITAI" : GC.getUnitAIInfo(m_workRequests[iI].eAIType).getType();

					if (pBestCity != NULL)
					{
						logContractBroker(1, "      <%S>City %S wins business for unitAI build %s (training %S)",
								m_ownerName,
								pBestCity->getName().GetCString(),
								unitAIType.c_str(),
								GC.getUnitInfo(eBestUnit).getDescription());
					}
					else
					{
						logContractBroker(1, "      <%S>Problem - no city wins business for unitAI build %s (training %S)",
								m_ownerName,
								unitAIType.c_str(),
								GC.getUnitInfo(eBestUnit).getDescription());
					}
				}
				setWorkRequestFulfilled(iI, true);
				tenderAllocations[iBestCityTenderKey] += 1;

				// Queue up the build. Add to queue head if the current build is not a unit,
				//	implies a local build below the priority of work the city tendered for.
				const bool bDanger = pBestCity->AI_isDanger();
				const int iHammerCostPercent = GC.getGameSpeedInfo(GC.getGame().getGameSpeedType()).getHammerCostPercent();
				//if a production is nearly finished, don't insert a unit, add it to the queue.
				const int iMaxTurntoLeave = (bDanger && pBestCity->getProductionUnit() == NO_UNIT ? 1 + GC.getGame().getGameSpeedType() / 4 : 1 + iHammerCostPercent / 50);
				const int iCurrentTurns = pBestCity->getProductionTurnsLeft();
				// A process has no completion turn. Only compare finite production.
				const bool bNearlyFinished = iCurrentTurns < MAX_INT
					&& (iCurrentTurns <= iMaxTurntoLeave
						|| static_cast<int64_t>(iCurrentTurns) + 3 <= pBestCity->getProductionTurnsLeft(eBestUnit, 1));
				bool bAppend = (pBestCity->isProduction() && pBestCity->getOrderData(0).eOrderType == ORDER_TRAIN) || bNearlyFinished;

				pBestCity->pushOrder(
					ORDER_TRAIN,
					eBestUnit, eBestAIType,
					false, !bAppend, bAppend, false,
					pDestPlot, m_workRequests[iI].eAIType,
					(m_workRequests[iI].iUnitId == -1 ? 0 : AUX_CONTRACT_FLAG_IS_UNIT_CONTRACT)
				);
			}
		}
	}

	if (gUnitLogLevel >= 3)
	{
		int	iIdleUnits = 0;
		int iEmployedUnits = 0;
		int	iSatisfiedContracts = 0;

		for (int iI = 0; iI < (int)m_workRequests.size(); iI++)
		{
			if (m_workRequests[iI].bFulfilled)
			{
				iSatisfiedContracts++;
			}
		}

		logContractBroker(1, "%d out of %d contracts satisfied, %d unit employed, %d left without work", iSatisfiedContracts, m_workRequests.size(), m_iEmployedUnits, m_advertisingUnits.size());
	}
}

// Make a contract
//	This will attempt to make the best contracts between currently advertising units and work,
//	then search the resulting set for the work of the requested unit
//	returns true if a contract is made along with the details of what to do
void CvContractBroker::beginContractSearchTurn()
{
	m_contractPathBudget.beginTurn(GC.getGame().getGameTurn());
}

void CvContractBroker::updateDispatchRequestIndex(int index, bool active)
{
	const workRequest& request = m_workRequests[index];
	if (!request.bDefenseDemand) m_openOrdinaryRequests += active ? 1 : -1;
	for (int i = 0; i < 4; ++i)
	{
		const bool thisPlotOnly = i < 2;
		const bool haveCandidates = (i & 1) != 0;
		if (request.bDefenseDemand ? thisPlotOnly : (!haveCandidates && request.iUnitId == -1)) continue;
		m_dispatchRequestIndices[i].set(index, active);
	}
}

void CvContractBroker::setWorkRequestFulfilled(int index, bool fulfilled)
{
	workRequest& request = m_workRequests[index];
	if (request.bFulfilled == fulfilled) return;
	request.bFulfilled = fulfilled;
	if (m_dispatchRequestIndicesValid) updateDispatchRequestIndex(index, !fulfilled);
}

const boost155::dynamic_bitset<>& CvContractBroker::dispatchRequestIndices(bool thisPlotOnly, bool haveCandidates)
{
	if (!m_dispatchRequestIndicesValid)
	{
		m_openOrdinaryRequests = 0;
		for (int i = 0; i < 4; ++i)
		{
			m_dispatchRequestIndices[i].resize(m_workRequests.size());
			m_dispatchRequestIndices[i].reset();
		}
		// Indices preserve the work list's priority and tie order. Closing or
		// reopening a request updates membership without rebuilding the lists.
		for (size_t i = 0; i < m_workRequests.size(); ++i)
			if (!m_workRequests[i].bFulfilled) updateDispatchRequestIndex((int)i, true);
		m_dispatchRequestIndicesValid = true;
	}
	return m_dispatchRequestIndices[(thisPlotOnly ? 0 : 2) + (haveCandidates ? 1 : 0)];
}

bool CvContractBroker::makeContract(CvUnit* pUnit, int& iAtX, int& iAtY, CvUnit*& pJoinUnit, bool bThisPlotOnly, bool* pDefenseDemand, int* pDefenseMaxTurns)
{
	PROFILE_FUNC();

	if(pDefenseDemand)*pDefenseDemand=false;
	if(pDefenseMaxTurns)*pDefenseMaxTurns=MAX_INT;
	if (isTransportCommitted(pUnit)) return false;
	beginContractSearchTurn();
	m_defenseCandidatesReady = false;
	m_defenseCandidates.clear();
	refreshDefenderRequests();

	// Assignment below changes reservations only, never physical unit state.
	ReadOnlyPathFailures failedPaths;
	ReadOnlyPathFailures* phasePaths = m_pathFailurePhase ? m_pathFailurePhase->paths() : NULL;
	const bool retryPass = !bThisPlotOnly && m_contractPathBudget.retryPassPending();
	ContractCandidateBuckets normalCandidates, retryCandidates;
	const CvMap& map = GC.getMap();
	dispatchRequestIndices(bThisPlotOnly, false);
	// A pass stamps all existing offers together. New offers append -1,
	// erasure preserves order and an emergency lowers every remote stamp.
	// Thus the stamps themselves index the first offer still due a match.
	size_t firstUnmatched = 0;
	size_t end = m_advertisingUnits.size();
	while (firstUnmatched < end)
	{
		const size_t mid = firstUnmatched + (end - firstUnmatched) / 2;
		const advertisingUnit& ad = m_advertisingUnits[mid];
		const int stamp = bThisPlotOnly ? ad.iMatchedToRequestSeqThisPlot : ad.iMatchedToRequestSeqAnyPlot;
		if (stamp < m_iNextWorkRequestId) end = mid;
		else firstUnmatched = mid + 1;
	}
	if (m_openOrdinaryRequests == 0)
	{
		AI_PERF_COUNT(CONTRACT_ADVERTISER_INDEX_SKIPPED, 1);
	}
	else
	{
		AI_PERF_SCOPE(CONTRACT_ADVERTISER_INDEX);
		// Retries can reconsider an offer already matched to this sequence.
		const size_t first = retryPass ? 0 : firstUnmatched;
		AI_PERF_COUNT(CONTRACT_ADVERTISERS_VISITED, m_advertisingUnits.size() - first);
		for (size_t i = first; i < m_advertisingUnits.size(); ++i)
		{
			const advertisingUnit& ad = m_advertisingUnits[i];
			if (ad.iUnitId < 0 || ad.iContractedWorkRequest != -1) continue;
			const int sequence = bThisPlotOnly ? ad.iMatchedToRequestSeqThisPlot : ad.iMatchedToRequestSeqAnyPlot;
			const bool normal = sequence < m_iNextWorkRequestId;
			if (!normal && !retryPass) continue;
			const CvUnit* unit = findUnit(ad.iUnitId);
			if (!unit || !unit->plot() || isTransportCommitted(unit)) continue;
			const int key = bThisPlotOnly ? map.plotNum(unit->getX(), unit->getY()) : (int)unit->AI_getUnitAIType();
			if (normal) normalCandidates.append(key, (int)i, sequence, ad.iMinPriority);
			if (retryPass) retryCandidates.append(key, (int)i, sequence, ad.iMinPriority);
		}
	}

	// Satisfy the highest priority requests first (sort order of m_workRequests)
	const boost155::dynamic_bitset<>& requests = dispatchRequestIndices(bThisPlotOnly, !normalCandidates.empty() || !retryCandidates.empty());
	for (size_t index = requests.find_first(); index != boost155::dynamic_bitset<>::npos; index = requests.find_next(index))
	{
		const int iI = (int)index;
        if(m_workRequests[iI].bDefenseDemand)
        {
            // No new responder can match an unchanged pool. Retrieval below
            // still runs, and execution rechecks the live target and origin.
            if(m_workRequests[iI].bFulfilled || bThisPlotOnly)continue;
            if(m_workRequests[iI].iDefenseAttemptEpoch==m_defenseAvailabilityEpoch)
            {DefenseDemandPerf::count(DefenseDemandPerf::EPOCH_SKIPS);continue;}
            if(!defenseNeedsDefender(GC.getMap().plot(m_workRequests[iI].iAtX,m_workRequests[iI].iAtY)))
            {setWorkRequestFulfilled(iI, true);DefenseDemandPerf::count(DefenseDemandPerf::CANCELLED);continue;}
        }
		if (!m_workRequests[iI].bFulfilled)
		{
			// If this is a request to join a unit check the unit is still in a joinable state
			//	ie - it has not joined someone else!
			const CvUnit* pTargetUnit = NULL;
			if (m_workRequests[iI].iUnitId != -1)
			{
				pTargetUnit = findUnit(m_workRequests[iI].iUnitId);

				if (!pTargetUnit || !pTargetUnit->getGroup() || pTargetUnit->getGroup()->getHeadUnit() != pTargetUnit)
				{
					setWorkRequestFulfilled(iI, true);
					continue;
				}
			}
			// Do not send reinforcements to merge with cargo or a boarding group.
			if (pTargetUnit != NULL && isTransportCommitted(pTargetUnit)) continue;
			const workRequest& request = m_workRequests[iI];
			const bool retry = retryPass && m_contractPathBudget.retryPending(request.iWorkRequestId);
			const ContractCandidateBuckets& bucket = retry ? retryCandidates : normalCandidates;
			int key = request.eAIType == NO_UNITAI ? request.criteria.m_eUnitAI : request.eAIType;
			if (bThisPlotOnly)
			{
				const CvPlot* target = pTargetUnit ? pTargetUnit->plot() : map.plot(request.iAtX, request.iAtY);
				if (!target) continue;
				key = map.plotNum(target->getX(), target->getY());
			}
			bool bFound;
			bool defenseNeedChecked = request.bDefenseDemand;
			do
			{
				bFound = false;
				const std::vector<int>& candidates = bucket.candidates(key, request.iWorkRequestId, request.iPriority, retry);
				advertisingUnit* suitableUnit = findBestUnit(request, bThisPlotOnly, candidates, phasePaths ? *phasePaths : failedPaths, defenseNeedChecked);
				defenseNeedChecked = false;

				if (NULL != suitableUnit)
				{
					CvUnit* unitX = findUnit(suitableUnit->iUnitId);

					if (unitX != NULL)
					{
						bFound = true;

						suitableUnit->iContractedWorkRequest = m_workRequests[iI].iWorkRequestId;
                    if(m_workRequests[iI].bDefenseDemand)
                    {m_pendingDefenders.insert(unitX->getID());m_workRequests[iI].iDefenseAttemptEpoch=-1;DefenseDemandPerf::count(DefenseDemandPerf::ASSIGNED);}

						const int iUnitStrengthTimes100 = std::max(1, unitX->AI_genericUnitValueTimes100(unitCapabilities2UnitValueFlags(m_workRequests[iI].eUnitFlags)));
						if(m_workRequests[iI].bDefenseDemand)
							m_defenseReservations[unitX->getID()]=std::make_pair(m_workRequests[iI].iWorkRequestId,
								m_workRequests[iI].iRequiredStrengthTimes100<0?-1:std::min(iUnitStrengthTimes100,m_workRequests[iI].iRequiredStrengthTimes100));
						if(m_workRequests[iI].bDefenseDemand && m_workRequests[iI].iDefenseCount>0)
						{
							--m_workRequests[iI].iDefenseCount;
							setWorkRequestFulfilled(iI, m_workRequests[iI].iDefenseCount == 0);
						}
						else if (m_workRequests[iI].iRequiredStrengthTimes100 == -1 || iUnitStrengthTimes100 >= m_workRequests[iI].iRequiredStrengthTimes100)
						{
							//	Request is entirely fulfilled by this unit
							setWorkRequestFulfilled(iI, true);
							if(m_workRequests[iI].bDefenseDemand && m_workRequests[iI].iRequiredStrengthTimes100>=0)m_workRequests[iI].iRequiredStrengthTimes100=0;

							logContractBroker(1, "     <%S>work request %d satisfied by unit %d (%d > %d)", m_ownerName, m_workRequests[iI].iWorkRequestId, suitableUnit->iUnitId, iUnitStrengthTimes100, m_workRequests[iI].iRequiredStrengthTimes100);

#ifdef _DEBUG
							OutputDebugString(CvString::format("work request %d satisfied by unit %d\n", m_workRequests[iI].iWorkRequestId, suitableUnit->iUnitId).c_str());
#endif
						}
						else
						{
							if (m_workRequests[iI].iRequiredStrengthTimes100 < 1)
							{
								m_workRequests[iI].iRequiredStrengthTimes100 = 1;
							}
							// It's partially fulfilled so lower the priority of the remainder
							m_workRequests[iI].iPriority = lowerPartiallyFulfilledRequestPriority(m_workRequests[iI].iPriority, m_workRequests[iI].iRequiredStrengthTimes100, iUnitStrengthTimes100);
							m_workRequests[iI].iMaxPath = ContractTravel::limit(m_workRequests[iI].iPriority >= HIGH_PRIORITY_ESCORT_PRIORITY,
								m_workRequests[iI].iMaxPath);
							m_workRequests[iI].iRequiredStrengthTimes100 -= iUnitStrengthTimes100;

							// SanityCheck needed!
							if (m_workRequests[iI].iRequiredStrengthTimes100 > (iUnitStrengthTimes100 * 10))
							{
								m_workRequests[iI].iRequiredStrengthTimes100 = iUnitStrengthTimes100;
							}

							logContractBroker(1, "     <%S>work request %d partially satisfied by unit %d", m_ownerName, m_workRequests[iI].iWorkRequestId, suitableUnit->iUnitId);

#ifdef _DEBUG
							OutputDebugString(CvString::format("work request %d partially satisfied by unit %d\n", m_workRequests[iI].iWorkRequestId, suitableUnit->iUnitId).c_str());
#endif
						}
					}
				}
			} while (bFound && !m_workRequests[iI].bFulfilled);
		}
	}
	if (retryPass) m_contractPathBudget.completeRetryPass();

	for (size_t iI = firstUnmatched; iI < m_advertisingUnits.size(); ++iI)
	{
		// The prefix already has this pass's stamp.
		if (bThisPlotOnly)
		{
			m_advertisingUnits[iI].iMatchedToRequestSeqThisPlot = m_iNextWorkRequestId;
		}
		else
		{
			m_advertisingUnits[iI].iMatchedToRequestSeqAnyPlot = m_iNextWorkRequestId;
		}
	}

	// Now see if this unit has work assigned
	for (int iI = 0; iI < (int)m_advertisingUnits.size(); iI++)
	{
		if (m_advertisingUnits[iI].iUnitId == pUnit->getID())
		{
			const int iWorkRequest = m_advertisingUnits[iI].iContractedWorkRequest;

			if (-1 != iWorkRequest)
			{
				const workRequest* contractedRequest = findWorkRequest(iWorkRequest);
				if(contractedRequest == NULL)
				{
					m_advertisingUnits[iI].iContractedWorkRequest = -1;
					return false;
				}
				FAssert(NULL != contractedRequest);

                if(pDefenseDemand)*pDefenseDemand=contractedRequest->bDefenseDemand;
                if(pDefenseMaxTurns)*pDefenseMaxTurns=contractedRequest->iMaxPath;
                if(contractedRequest->bDefenseDemand)m_pendingDefenders.erase(pUnit->getID());
                iAtX = contractedRequest->iAtX;
				iAtY = contractedRequest->iAtY;

				pJoinUnit = findUnit(contractedRequest->iUnitId);
				if (pJoinUnit != NULL && isTransportCommitted(pJoinUnit)) return false;
				// Plot/city requests deliberately use -1 and have no join unit.
				// A named unit can also disappear before its contractor moves;
				// release that assignment rather than treating it as a plot job.
				if (!PeacekeepingMissions::enabled())
				{
					FAssert(contractedRequest->iUnitId == -1 || pJoinUnit != NULL);
				}
				else if (contractedRequest->iUnitId != -1 && pJoinUnit == NULL)
				{
					m_advertisingUnits[iI].iContractedWorkRequest = -1;
					return false;
				}
				// The caller may now move, regroup, or run re-entrant callbacks.
				if (m_pathFailurePhase) m_pathFailurePhase->beforeOrders();
				return true;
			}
			return false;
		}
	}
	return false;
}

const workRequest* CvContractBroker::findWorkRequest(int iWorkRequestId) const
{
	PROFILE_FUNC();

	for (int iI = 0; iI < (int)m_workRequests.size(); iI++)
	{
		if (m_workRequests[iI].iWorkRequestId == iWorkRequestId)
		{
			return &m_workRequests[iI];
		}
	}
	return NULL;
}

workRequest* CvContractBroker::findWorkRequestByUnitId(int unitId)
{
	PROFILE_FUNC();

	for (int iI = 0; iI < (int)m_workRequests.size(); iI++)
	{
		if (m_workRequests[iI].iUnitId == unitId)
		{
			return &m_workRequests[iI];
		}
	}
	return NULL;
}

namespace
{
	class ContractRoadGeometry : public TenderRoadGeometry
	{
		TeamTypes m_team;
		int m_flags;
	public:
		ContractRoadGeometry(TeamTypes team, int flags, int baseMoves)
			: TenderRoadGeometry(team, baseMoves), m_team(team), m_flags(flags) {}

		bool land(int index) const
		{
			const TeamTypes owner = GC.getMap().plotByIndex(index)->getTeam();
			if (owner != NO_TEAM && owner != m_team
				&& ((m_flags & MOVE_SAFE_TERRITORY) || atWar(owner, m_team))) return false;
			return TenderRoadGeometry::land(index);
		}
	};

	struct ContractCandidate
	{
		int index, arrival, score;
		ContractCandidate(int i, int a, int s) : index(i), arrival(a), score(s) {}
		bool operator<(const ContractCandidate& other) const
		{
			if (arrival != other.arrival) return arrival < other.arrival;
			if (score != other.score) return score > other.score;
			return index < other.index;
		}
	};

	struct ContractProbe
	{
		CvSelectionGroup* group;
		const CvPlot* target;
		int flags, turns;

		bool operator()(int limit, int& nodes) const
		{
			return CvSelectionGroup::getPathGenerator()->probeContractPath(
				group->plot(), target, group, flags, turns, limit, nodes);
		}
	};
}

int CvContractBroker::contractArrivalEstimate(const workRequest& request, const CvUnit* unit,
	const CvPlot* target, int flags, int turns, ReadOnlyPathFailures& paths, bool routineProperty)
{
	if (unit->atPlot(target)) return 0;
	const CvSelectionGroup* group = unit->getGroup();
	if (!group || !group->plot() || group->getDomainType() != DOMAIN_LAND
		|| !UnitTravelConnectivity::landUnitCanReach(group->getHeadUnit(), target)) return MAX_INT;

	const int baseMoves = std::max(1, group->baseMoves());
	const ContractRoadGeometry geometry(group->getHeadTeam(), flags, baseMoves);
	const bool urgent = !routineProperty && request.iPriority >= HIGH_PRIORITY_ESCORT_PRIORITY;
	const ContractPathSearch::ArrivalField* field = paths.contractPaths().field(geometry, GC.getMap().getType(), geometry.id(target),
		flags, baseMoves, m_contractPathBudget, urgent);
	if (!field)
	{
		m_contractPathBudget.defer(request.iWorkRequestId);
		return MAX_INT;
	}
	const int distance = field->cost(geometry.id(group->plot()));
	if (distance == MAX_INT) return MAX_INT;

	int full = MAX_INT;
	foreach_(const CvUnit* member, group->units())
		full = std::min(full, member->maxMoves());
	if (full <= 0 || full == MAX_INT) return MAX_INT;

	const int remaining = group->movesLeft();
	const __int64 available = remaining + (__int64)full * turns;
	// A positive remainder can pay for the final step. Native movement
	// confirms the actual terrain costs, legality and turn count.
	if (available <= 0 || distance > available + geometry.localCost() - 1) return MAX_INT;
	const int work = std::max(0, distance - remaining);
	return 1 + (int)((__int64)work * 1000 / full);
}

ContractPathSearch::Result CvContractBroker::probeContract(const workRequest& request,
	const CvUnit* unit, const CvPlot* target, int flags, int turns, ReadOnlyPathFailures& paths, bool routineProperty)
{
	CvSelectionGroup* group = unit->getGroup();
	const CvMap& map = GC.getMap();
	ContractProbe search = {group, target, flags, turns};
	const ContractPathSearch::Result result = paths.contractPaths().probe(map.getType(), group->getID(),
		map.plotNum(group->getX(), group->getY()), map.plotNum(target->getX(), target->getY()),
		flags, turns, m_contractPathBudget, !routineProperty && request.iPriority >= HIGH_PRIORITY_ESCORT_PRIORITY,
		m_contractPathBudget.retry(request.iWorkRequestId), search);
	if (result == ContractPathSearch::DEFERRED) m_contractPathBudget.defer(request.iWorkRequestId);
	return result;
}

advertisingUnit* CvContractBroker::findBestUnit(const workRequest& request, bool bThisPlotOnly, const std::vector<int>& candidates, ReadOnlyPathFailures& failedPaths, bool defenseNeedChecked)
{
	if(request.bDefenseDemand)return findDemandDefender(request,bThisPlotOnly,failedPaths,defenseNeedChecked);
	// Defense demand has its own responder index. Ordinary requests cannot
	// select anyone from an empty candidate list; keep the outer dispatcher's
	// target validation, sequence stamps and assigned-work retrieval intact.
	if(candidates.empty())return NULL;
	AI_PERF_SCOPE(CONTRACT_MATCH);
	PROFILE_FUNC();

	int	iBestValue = -1;
	int iBestUnitIndex = -1;

	const CvUnit* balanceTarget = findUnit(request.iUnitId);
	if (balanceTarget != NULL && isTransportCommitted(balanceTarget)) return NULL;
	const bool checkBalance = balanceTarget != NULL && balanceTarget->getGroup() != NULL && !balanceTarget->isHuman()
		&& OffensiveStackBalance::offensive(balanceTarget->getGroup()->getHeadUnitAI());
	const CvPlot* pTargetPlot = balanceTarget ? balanceTarget->plot() : GC.getMap().plot(request.iAtX, request.iAtY);
	if (!pTargetPlot) return NULL;
	OffensiveStackBalance::Counts present;
	bool balanceCounted = false;

	// Only stationary requests for a city's floating defenders use geographic
	// proximity. Escorts, workers, healers and offensive stacks keep their scorer.
	const CvPlot* defensePlot = request.iUnitId < 0 && request.eUnitFlags == DEFENSIVE_UNITCAPABILITIES
		&& (request.eAIType == NO_UNITAI || request.eAIType == UNITAI_CITY_DEFENSE)
		? GC.getMap().plot(request.iAtX, request.iAtY) : NULL;
	const CvCity* defenseCity = defensePlot != NULL ? defensePlot->getPlotCity() : NULL;
	const bool routineDefense = CitySupportSearch::routine(defenseCity,m_eOwner);
	const bool propertySupport = request.iUnitId == -1 && request.eAIType == UNITAI_PROPERTY_CONTROL
		&& request.criteria.m_bPropertyBeneficial && request.criteria.m_eProperty != NO_PROPERTY
		&& pTargetPlot->getPlotCity() && pTargetPlot->getOwner() == m_eOwner;
	const bool nearbyDefense = (!GC.getGame().isNetworkMultiPlayer() || routineDefense) && !bThisPlotOnly && defenseCity != NULL && defenseCity->getOwner() == m_eOwner;
	const int flags = MOVE_SAFE_TERRITORY | MOVE_NO_ENEMY_TERRITORY | MOVE_AVOID_ENEMY_UNITS;
	const int requestedTurns = CitySupportSearch::maxTurns(routineDefense,
		ContractTravel::limit(request.iPriority >= HIGH_PRIORITY_ESCORT_PRIORITY, request.iMaxPath));
	const bool routineProperty = propertySupport && CitySupportSearch::routine(pTargetPlot->getPlotCity(), m_eOwner);
	const int maxTurns = propertySupport
		? CitySupportSearch::propertyHelpTurns(routineProperty, requestedTurns) : requestedTurns;
	const bool retry = !bThisPlotOnly && m_contractPathBudget.retryPending(request.iWorkRequestId);
	// Keep the first eligible miss: it schedules this request for retry.
	// Local candidates can still win without a field.
	const bool noField = !bThisPlotOnly
		&& !m_contractPathBudget.canBuildField(!routineProperty && request.iPriority >= HIGH_PRIORITY_ESCORT_PRIORITY)
		&& !failedPaths.contractPaths().hasFieldFor(GC.getMap(), pTargetPlot, flags);
	const bool localOnly = noField && m_contractPathBudget.deferred(request.iWorkRequestId);
	std::vector<ContractCandidate> remote;
	for (size_t candidate = 0; candidate < candidates.size(); ++candidate)
	{
		const int iI = candidates[candidate];
		advertisingUnit& unitInfo = m_advertisingUnits[iI];
		AI_PERF_COUNT(CONTRACT_CANDIDATES, 1);

		if (unitInfo.iUnitId < 0 || unitInfo.iMinPriority > request.iPriority
			|| (nearbyDefense && unitInfo.iDefensiveValue <= 0)) continue;
		// Don't bother recalculating this advertiser/requestor pair if they have already been calculated previously
		if ((retry || (bThisPlotOnly ? unitInfo.iMatchedToRequestSeqThisPlot : unitInfo.iMatchedToRequestSeqAnyPlot) < request.iWorkRequestId)
		&& unitInfo.iContractedWorkRequest == -1)
		{
			const CvUnit* unitX = findUnit(unitInfo.iUnitId);
			if (unitX == NULL || isTransportCommitted(unitX)
				|| request.eAIType != NO_UNITAI && unitX->AI_getUnitAIType() != request.eAIType)
			{
				continue;
			}
			if (localOnly && !unitX->atPlot(pTargetPlot)) continue;
			if (propertySupport && !unitX->atPlot(pTargetPlot))
			{
				const CvSelectionGroup* group = unitX->getGroup();
				const CvUnit* head = group ? group->getHeadUnit() : NULL;
				if (bThisPlotOnly || iBestUnitIndex >= 0 || !head || group->getDomainType() != DOMAIN_LAND
					|| !UnitTravelConnectivity::landUnitCanReach(head, pTargetPlot)
					|| !ContractTravel::mayArrive(head, pTargetPlot, maxTurns))
				{
					continue;
				}
			}

			// A requested capability is a hard requirement, not just a scoring bonus:
			// skip any unit that has none of the capabilities the request asked for
			// (e.g. a 0-defense unit must not be eligible for a DEFENSIVE contract).
			if (request.eUnitFlags != NO_UNITCAPABILITIES)
			{
				const bool bHasRequestedCapability =
					((request.eUnitFlags & DEFENSIVE_UNITCAPABILITIES) != 0 && unitInfo.iDefensiveValue > 0)
					|| ((request.eUnitFlags & OFFENSIVE_UNITCAPABILITIES) != 0 && unitInfo.iOffensiveValue > 0)
					|| ((request.eUnitFlags & WORKER_UNITCAPABILITIES) != 0 && unitInfo.bIsWorker)
					|| ((request.eUnitFlags & HEALER_UNITCAPABILITIES) != 0 && unitInfo.bIsHealer);
				if (!bHasRequestedCapability)
				{
					continue;
				}
			}

			if (checkBalance)
			{
				OffensiveStackBalance::Counts added;
				added.add(*unitX);
				if (added.defenders != 0)
				{
					if (!balanceCounted)
					{
						present = OffensiveStackBalance::count(*balanceTarget->getGroup());
						balanceCounted = true;
					}
					if (!OffensiveStackBalance::allows(present, added)) continue;
				}
			}

			if (unitX->meetsUnitSelectionCriteria(&request.criteria, &failedPaths.propertyValues()))
			{
				int	iValue = 1;

				if ((request.eUnitFlags & WORKER_UNITCAPABILITIES) == 0 && (request.eUnitFlags & HEALER_UNITCAPABILITIES) == 0)
				{
					if (request.eAIType == NO_UNITAI || unitX->AI_getUnitAIType() == request.eAIType)
					{
						iValue += 10;

						if (unitInfo.iDefensiveValue > 0 && (request.eUnitFlags == 0 || (request.eUnitFlags & DEFENSIVE_UNITCAPABILITIES) != 0))
						{
							iValue += unitInfo.iDefensiveValue;
						}
						if (unitInfo.iOffensiveValue > 0 && (request.eUnitFlags == 0 || (request.eUnitFlags & OFFENSIVE_UNITCAPABILITIES) != 0))
						{
							iValue += unitInfo.iOffensiveValue;
						}
					}
				}
				else if ((request.eUnitFlags & WORKER_UNITCAPABILITIES) != 0 && unitInfo.bIsWorker)
				{
					iValue = 100;
				}
				else if ((request.eUnitFlags & HEALER_UNITCAPABILITIES) != 0 && unitInfo.bIsHealer)
				{
					iValue = 100;
				}

				iValue *= 1000;
				if (unitX->atPlot(pTargetPlot))
				{
					if (iValue > iBestValue)
					{
						iBestValue = iValue;
						iBestUnitIndex = iI;
					}
				}
				else if (!bThisPlotOnly && iBestUnitIndex < 0)
				{
					remote.push_back(ContractCandidate(iI, 0,
						applyDistanceScoringFactor(iValue, unitX->plot(), pTargetPlot, 1)));
				}

#ifdef _DEBUG
				OutputDebugString(CvString::format("Assessed unit %d suitability for work request %d (iValue = %d)\n", unitInfo.iUnitId, request.iWorkRequestId, iValue).c_str());
#endif
				logContractBroker(1, "     <%S> Assessed unit % d suitability for work request% d(iValue = % d)", m_ownerName, unitInfo.iUnitId, request.iWorkRequestId, iValue);
			}
		}
	}

	if (iBestUnitIndex >= 0) return &m_advertisingUnits[iBestUnitIndex];

	size_t eligible = 0;
	for (size_t i = 0; i < remote.size(); ++i)
	{
		const CvUnit* unit = findUnit(m_advertisingUnits[remote[i].index].iUnitId);
		remote[i].arrival = contractArrivalEstimate(request, unit, pTargetPlot, flags, maxTurns, failedPaths, routineProperty);
		if (remote[i].arrival != MAX_INT)
			remote[eligible++] = remote[i];
		else if (noField && m_contractPathBudget.deferred(request.iWorkRequestId)) break;
	}
	remote.erase(remote.begin() + eligible, remote.end());
	std::sort(remote.begin(), remote.end());

	for (size_t i = 0; i < remote.size() && CitySupportSearch::maySearch(routineDefense || routineProperty, (int)i); ++i)
	{
		advertisingUnit& info = m_advertisingUnits[remote[i].index];
		if (probeContract(request, findUnit(info.iUnitId), pTargetPlot, flags, maxTurns, failedPaths, routineProperty)
			== ContractPathSearch::REACHABLE) return &info;
	}
	return NULL;
}

CvUnit* CvContractBroker::findUnit(int iUnitId) const
{
	if (iUnitId == -1)
	{
		return NULL;
	}
	return GET_PLAYER((PlayerTypes)m_eOwner).getUnit(iUnitId);
}

int	CvContractBroker::lowerPartiallyFulfilledRequestPriority(int iPreviousPriority, int iPreviousRequestStrength, int iStrengthProvided) const
{
	return (iPreviousPriority * (iPreviousRequestStrength - iStrengthProvided)) / iPreviousRequestStrength;
}

UnitValueFlags CvContractBroker::unitCapabilities2UnitValueFlags(unitCapabilities eCapabilities) const
{
	UnitValueFlags	valueFlags = (UnitValueFlags)0;

	if ((eCapabilities & DEFENSIVE_UNITCAPABILITIES) != 0)
	{
		valueFlags |= UNITVALUE_FLAGS_DEFENSIVE;
	}
	if ((eCapabilities & OFFENSIVE_UNITCAPABILITIES) != 0)
	{
		valueFlags |= UNITVALUE_FLAGS_OFFENSIVE;
	}

	if (valueFlags == 0)
	{
		valueFlags = UNITVALUE_FLAGS_ALL;
	}

	return valueFlags;
}

void CvContractBroker::internalRemoveUnit(const int unitId, bool bEmployed)
{
	m_pendingDefenders.erase(unitId);
	m_defenseReservations.erase(unitId);
	for (int iI = 0; iI < (int)m_advertisingUnits.size(); iI++)
	{
		if (m_advertisingUnits[iI].iUnitId == unitId)
		{
			advertisingUnit* aUnit = &m_advertisingUnits[iI];
			m_advertisingUnits.erase(aUnit);
			if ((size_t)iI < m_defenseScanned) m_defenseScanned = 0;

			logContractBroker(1, "     <%S> Number of units Remaining in worklist: [%d]", m_ownerName, m_advertisingUnits.size());
			// Only genuine employment counts; bailout removals (path failure, no-work
			// regroup) leave the unit without work and must not inflate this stat.
			if (bEmployed)
			{
				m_iEmployedUnits++;
			}
			break;
		}
	}

}


// A city dispatch has reserved enough real assistance (or imminent training).
// Retire only matching stationary beneficial-property requests. Army/unit
// contracts and other properties retain their priority and normal processing.
int CvContractBroker::fulfillCityPropertyRequests(const CvPlot* plot, const std::vector<int>& remainingNeed)
{
    int fulfilled = 0;
    for (size_t i = 0; i < m_workRequests.size(); ++i)
    {
        workRequest& request = m_workRequests[i];
        const int property = request.criteria.m_eProperty;
        if (!request.bFulfilled && request.iUnitId == -1 && request.eAIType == UNITAI_PROPERTY_CONTROL
            && request.iAtX == plot->getX() && request.iAtY == plot->getY()
            && request.criteria.m_bPropertyBeneficial && property >= 0 && property < (int)remainingNeed.size()
            && remainingNeed[property] <= 0)
        {
            setWorkRequestFulfilled((int)i, true);
            ++fulfilled;
        }
    }
    return fulfilled;
}

void CvContractBroker::postProcessUnitsLookingForWork()
{
	AI_PERF_SCOPE(CONTRACT_POST);
	PROFILE_EXTRA_FUNC();
	ReadOnlyPathFailurePhase phase(m_pathFailurePhase);
	for (int iI = 0; iI < (int)m_advertisingUnits.size(); iI++)
	{
		CvUnit* unitX = findUnit(m_advertisingUnits[iI].iUnitId);

		if (unitX)
		{
			unitX->getGroup()->getHeadUnit()->processContracts();
		}
		phase.completeCall();
	}
}

// Join only responders already reserved for this same destination. No idle
// garrison is recruited here. The resulting group receives one travel order.
int CvContractBroker::groupDefenseReinforcements(CvUnit* leader,const CvPlot* target,int maxTurns)
{
    if(!DefenseDemandPerf::enabled() || !leader || !target || !canReleaseDefender(leader))return 0;
    const CvPlot* origin=leader->plot();const int leaderId=leader->getID();
    std::vector<int> joined;int pathLimit=maxTurns;
    m_pendingDefenders.insert(leaderId);
    for(size_t i=0;i<m_advertisingUnits.size();++i)
    {
        const advertisingUnit& info=m_advertisingUnits[i];
        if(info.iUnitId==leaderId || info.iContractedWorkRequest<0)continue;
        const workRequest* request=findWorkRequest(info.iContractedWorkRequest);
        if(!request || !request->bDefenseDemand || request->iAtX!=target->getX() || request->iAtY!=target->getY())continue;
        CvUnit* unit=findUnit(info.iUnitId);
        if(!unit || unit->plot()!=origin || unit->AI_getUnitAIType()!=leader->AI_getUnitAIType()
            || !canReleaseDefender(unit) || !unit->canJoinGroup(origin,leader->getGroup()))continue;
        unit->joinGroup(leader->getGroup());
        if(unit->getGroup()==leader->getGroup())
        {joined.push_back(unit->getID());pathLimit=std::min(pathLimit,request->iMaxPath);}
    }
    // Individual routes need not be a legal common route for a mixed stack.
    // If the native group path fails, restore individual reserved responders.
    int turns;
    if(!joined.empty() && !leader->generatePath(target,MOVE_NO_ENEMY_TERRITORY|MOVE_AVOID_ENEMY_UNITS,true,&turns,pathLimit))
    {
        for(size_t i=0;i<joined.size();++i)
        {CvUnit* unit=findUnit(joined[i]);if(unit)unit->joinGroup(NULL);}
        joined.clear();
    }
    // contractFulfilled erases advertisements, so only use saved IDs here.
    for(size_t i=0;i<joined.size();++i)
    {CvUnit* unit=findUnit(joined[i]);if(unit)static_cast<CvUnitAI*>(unit)->AI_finishDefenseDemandContract();}
    m_pendingDefenders.erase(leaderId);
    DefenseDemandPerf::count(DefenseDemandPerf::GROUPED,joined.size());
    return (int)joined.size();
}

#include "DefenderDemand.inl"
