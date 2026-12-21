// Included by CvUnitAI.cpp. Only the sequential simulation thread uses these.
namespace AIPlans
{
	bool enabled = false;
	static unsigned int epoch = 0;
	static int currentTurn = -1;
	static char logPath[MAX_PATH] = { 0 };
	struct Counters { int lookups, candidates, hits, stored; };
	static Counters counts[KIND_COUNT];

	void reset()
	{
		enabled = false;
		++epoch;
		currentTurn = -1;
		const DWORD n = GetEnvironmentVariableA("C2C_AI_PLAN_LOG", logPath, MAX_PATH);
		if (!n || n >= MAX_PATH) logPath[0] = 0;
	}

	void beginRound(int turn, bool usePlans)
	{
		if (logPath[0] && enabled && currentTurn >= 0)
		{
			FILE* log = fopen(logPath, "a");
			if (log)
			{
				static const char* names[] = {"none","garrison","resource","settle","explore","worker","siege","retreat","upgrade"};
				for (int k = 1; k < KIND_COUNT; ++k)
				{
					const Counters& c = counts[k];
					fprintf(log, "%d\t%s\t%d\t%d\t%d\t%d\n", currentTurn, names[k],
						c.lookups, c.candidates, c.hits, c.stored);
				}
				fclose(log);
			}
		}
		if (enabled != usePlans || turn != currentTurn + 1) ++epoch;
		currentTurn = turn;
		enabled = usePlans;
		if (logPath[0]) memset(counts, 0, sizeof(counts));
	}
}

bool CvUnitAI::AI_planContext(AIPlans::Context& context, AIPlans::Kind kind) const
{
	if (!AIPlans::enabled || isHuman() || isNPC() || isTempUnit() || isDelayedDeath()
		|| isCargo() || (kind != AIPlans::RETREAT && isHurt()) || isMadeAttack() || AI_isAwaitingContract() || isWaitingOnUnitAIAny()
		|| GET_PLAYER(getOwner()).isHumanPlayer(true)) return false;
	const CvSelectionGroup* group = getGroup();
	if (!group || group->getHeadUnit() != this || group->isAutomated()
		|| group->AI_isGroupAttack() || group->AI_isForceSeparate()
		|| group->getArmyID() != -1 || group->headMissionQueueNode()
		|| group->AI_getMissionAIType() == MISSIONAI_CONTRACT_UNIT) return false;
	context.owner = getOwner();
	context.team = getTeam();
	context.group = group->getID();
	context.size = group->getNumUnits();
	context.role = AI_getUnitAIType();
	context.map = GC.getGame().getCurrentMap();
	context.origin = GC.getMap().plotNum(getX(), getY());
	return true;
}

void CvUnitAI::AI_recordPlan(AIPlans::Kind kind, const CvPlot* target, int detail, int policy)
{
	if (!AIPlans::enabled) return;
	AIPlans::Context now;
	if (!target || !AI_planContext(now, kind)) return;
	m_plan.remember(kind, now, GC.getGame().getGameTurn(), AIPlans::epoch,
		GC.getMap().plotNum(target->getX(), target->getY()), target->getOwner(), detail, policy);
	if (AIPlans::logPath[0]) ++AIPlans::counts[kind].stored;
}

CvPlot* CvUnitAI::AI_planTarget(AIPlans::Kind kind, int policy)
{
	if (!AIPlans::enabled) return NULL;
	Diagnostics::count(3,false);
	if (AIPlans::logPath[0]) ++AIPlans::counts[kind].lookups;
	if (m_plan.kind != kind) return NULL;
	AIPlans::Context now;
	if (!AI_planContext(now, kind)) { m_plan.clear(); return NULL; }
	if (!m_plan.take(kind, now, GC.getGame().getGameTurn(), AIPlans::epoch, policy))
		return NULL;
	if (AIPlans::logPath[0]) ++AIPlans::counts[kind].candidates;
	if (m_plan.target < 0 || m_plan.target >= GC.getMap().numPlots()) return NULL;
	CvPlot* dest = GC.getMap().plotByIndex(m_plan.target);
	if (!dest || dest->getOwner() != m_plan.targetOwner || (kind != AIPlans::RETREAT && kind != AIPlans::UPGRADE && dest->area() != area())) return NULL;
	if (GET_PLAYER(getOwner()).AI_getAnyPlotDanger(plot(), kind == AIPlans::GARRISON ? 3 : 2)) return NULL;
	if (kind != AIPlans::SIEGE && (dest->isVisibleEnemyUnit(this)
		|| dest->getTotalTurnDamage(getGroup()) > 0 || dest->getFeatureTurnDamage() > 0)) return NULL;
	return dest;
}

void CvUnitAI::AI_acceptPlan(AIPlans::Kind kind)
{
	m_plan.accept(kind, GC.getGame().getGameTurn(), GC.getMap().plotNum(getX(), getY()));
	Diagnostics::count(3,true);
	if (AIPlans::logPath[0]) ++AIPlans::counts[kind].hits;
}

// Reuse only the strategic target. The native mission engine still decides
// the actual movement and handles interruptions and combat.
bool CvUnitAI::AI_planExplore(CvPlot* previous, int range)
{
	if (!previous || (m_plan.kind == AIPlans::EXPLORE && m_plan.policy != range)) return false;
	CvPlot* target = AI_planTarget(AIPlans::EXPLORE, range);
	if (!target || target != previous || atPlot(target)
		|| (!target->isRevealed(getTeam(), false) && !target->isAdjacentRevealed(getTeam()))
		|| (target->isRevealed(getTeam(), false) && !target->isRevealedGoody(getTeam())
			&& !target->isAdjacentNonrevealed(getTeam()))
		|| !canEnterPlot(target)
		|| GET_PLAYER(getOwner()).AI_plotTargetMissionAIs(target, MISSIONAI_EXPLORE, getGroup(), 3) != 0)
		return false;
	const int flags = MOVE_NO_ENEMY_TERRITORY | MOVE_HEAL_AS_NEEDED25
		| (range < 0 ? MOVE_AVOID_ENEMY_UNITS : 0);
	if (!generatePath(target, flags, false, NULL, range < 0 ? MAX_INT : range)) return false;
	const CvPlot* step = getPathEndTurnPlot();
	if (!step || atPlot(step) || step->isVisibleEnemyUnit(this) || exposedToDanger(step, 60)) return false;
	const CvPlot* order = (range < 0 ? target->isRevealedGoody(getTeam()) : getDomainType() == DOMAIN_LAND) ? step : target;
	AI_acceptPlan(AIPlans::EXPLORE);
	return getGroup()->pushMissionInternal(MISSION_MOVE_TO, order->getX(), order->getY(), flags,
		false, false, MISSIONAI_EXPLORE, target);
}

bool CvUnitAI::AI_planResource(int minimum)
{
	if (getGroup()->AI_getMissionAIType() != MISSIONAI_GUARD_BONUS) return false;
	CvPlot* target = AI_planTarget(AIPlans::RESOURCE, minimum);
	if (!target || getGroup()->AI_getMissionAIPlot() != target || target->getOwner() != getOwner()
		|| !AI_plotValid(target) || !target->isVisible(getTeam(), false)) return false;
	const BonusTypes bonus = target->getNonObsoleteBonusType(getTeam());
	const ImprovementTypes improvement = target->getImprovementType();
	if (bonus == NO_BONUS || bonus != m_plan.object || improvement == NO_IMPROVEMENT
		|| !GC.getImprovementInfo(improvement).isImprovementBonusTrade(bonus)) return false;
	CvPlayerAI& owner = GET_PLAYER(getOwner());
	int value = owner.AI_bonusVal(bonus) + std::max(0, 200 * GC.getBonusInfo(bonus).getAIObjective());
	if (target->getPlotGroupConnectedBonus(getOwner(), bonus) == 1) value *= 2;
	if (value <= minimum || owner.AI_plotTargetMissionAIs(target, MISSIONAI_GUARD_BONUS, getGroup()) != 0
		|| owner.AI_getAnyPlotDanger(target, 2)) return false;
	if (atPlot(target))
	{
		AI_acceptPlan(AIPlans::RESOURCE);
		getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_GUARD_BONUS, target);
		return true;
	}
	if (!generatePath(target, 0, false)) return false;
	const CvPlot* step = getPathEndTurnPlot();
	if (!step || atPlot(step) || step->isVisibleEnemyUnit(this) || exposedToDanger(step, 60)) return false;
	AI_acceptPlan(AIPlans::RESOURCE);
	return getGroup()->pushMissionInternal(MISSION_MOVE_TO, step->getX(), step->getY(), 0,
		false, false, MISSIONAI_GUARD_BONUS, target);
}

bool CvUnitAI::AI_planFound()
{
	if (getGroup()->AI_getMissionAIType() != MISSIONAI_FOUND) return false;
	CvPlot* target = AI_planTarget(AIPlans::SETTLE);
	if (!target || getGroup()->AI_getMissionAIPlot() != target || atPlot(target)
		|| !canFound(target) || !getGroup()->canDefend()
		|| getGroup()->getStrength() < AI_minSettlerDefense()) return false;
	CvPlayerAI& owner = GET_PLAYER(getOwner());
	bool listed = false;
	for (int i = 0; i < owner.AI_getNumCitySites(); ++i)
		if (owner.AI_getCitySite(i) == target) { listed = true; break; }
	if (!listed || target->getFoundValue(getOwner()) <= 0
		|| owner.AI_plotTargetMissionAIs(target, MISSIONAI_FOUND, getGroup()) != 0
		|| owner.AI_getAnyPlotDanger(target, 2) || !generateSafePathforVulnerable(target)) return false;
	const CvPlot* step = getPathEndTurnPlot();
	if (!step || atPlot(step) || step->isVisibleEnemyUnit(this) || exposedToDanger(step, 60)) return false;
	AI_acceptPlan(AIPlans::SETTLE);
	return getGroup()->pushMissionInternal(MISSION_MOVE_TO, step->getX(), step->getY(), MOVE_WITH_CAUTION,
		false, false, MISSIONAI_FOUND, target);
}

bool CvUnitAI::AI_planGarrison()
{
	if (AI_getUnitAIType() != UNITAI_CITY_DEFENSE || getGroup()->getNumUnits() != 1
		|| getGroup()->AI_getMissionAIType() != MISSIONAI_GUARD_CITY) return false;
	CvPlot* target = AI_planTarget(AIPlans::GARRISON);
	if (!target || !atPlot(target) || target->getOwner() != getOwner() || !canDefend()) return false;
	CvCity* city = target->getPlotCity();
	if (!city || city->getID() != m_plan.object || !AI_isCityGarrison(city) || city->AI_isDanger())
		return false;
	// Release surplus defenders to the normal contract and movement logic.
	if (target->plotCount(PUF_isUnitAIType, UNITAI_CITY_DEFENSE, -1, NULL, getOwner())
		> city->AI_minDefenders()) return false;
	AI_acceptPlan(AIPlans::GARRISON);
	getGroup()->AI_setAsGarrison(city);
	getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_GUARD_CITY, NULL);
	return true;
}

// Keep the city, not a stale build. Re-run the existing build selector for
// this one city so jobs, automation rules and worker reservations stay live.
bool CvUnitAI::AI_planWorker(const CvCity* excluded, int flags, const CvCity*& bestCity,
	const CvPlot*& bestPlot, BuildTypes& bestBuild)
{
	const MissionAITypes mission = getGroup()->AI_getMissionAIType();
	if (mission != MISSIONAI_BUILD && mission != MISSIONAI_REGROUP) return false;
	CvPlot* target = AI_planTarget(AIPlans::WORK_CITY);
	if (!target || target->getOwner() != getOwner()) return false;
	CvCity* city = target->getPlotCity();
	const CvPlot* previous = getGroup()->AI_getMissionAIPlot();
	if (!city || city == excluded || city->getID() != m_plan.object || !previous
		|| (previous != target && previous->getWorkingCity() != city)
		|| city->AI_isDanger() || city->AI_getWorkersNeeded() <= city->getNumWorkers()) return false;
	CvPlot* job = NULL;
	BuildTypes build = NO_BUILD;
	if (!AI_bestCityBuild(city, &job, &build, NULL, this) || !job || build == NO_BUILD
		|| atPlot(job) || job->getOwner() != getOwner() || job->getWorkingCity() != city
		|| !AI_plotValid(job) || !canBuild(job, build) || job->isVisibleEnemyUnit(this)
		|| GET_PLAYER(getOwner()).AI_getAnyPlotDanger(job, 2)
		|| !generatePath(job, flags, false)) return false;
	const CvPlot* step = getPathEndTurnPlot();
	if (!step || atPlot(step) || exposedToDanger(step, 60)) return false;
	bestCity = city;
	bestPlot = job;
	bestBuild = build;
	AI_acceptPlan(AIPlans::WORK_CITY);
	return true;
}

// Restrict reuse to long-range marching. Reassess locally near a target,
// on a new front, or when our team no longer has an active war.
CvCity* CvUnitAI::AI_planSiege(int flags, bool huntBarbs)
{
	CvPlot* target = AI_planTarget(AIPlans::SIEGE, huntBarbs ? 1 : 0);
	if (!target || !target->isRevealed(getTeam(), false)
		|| stepDistance(getX(), getY(), target->getX(), target->getY()) <= 2
		|| area()->getAreaAIType(getTeam()) == AREAAI_DEFENSIVE) return NULL;
	CvCity* city = target->getPlotCity();
	if (!city || city->getID() != m_plan.object || city->getOwner() == getOwner()
		|| (!huntBarbs && city->getOwner() >= MAX_PC_PLAYERS)
		|| !GET_TEAM(getTeam()).isAtWar(city->getTeam())
		|| !AI_potentialEnemy(city->getTeam(), target)) return NULL;
	int turns = 0;
	if (!generatePath(target, flags, false, &turns) || turns <= 2) return NULL;
	if (city->isVisible(getTeam(), false))
	{
		const int support = GET_TEAM(getTeam()).AI_getOurPlotStrength(target, 2, false, false, true);
		const int strength = GET_TEAM(getTeam()).AI_getOurPlotStrength(plot(), 1, false, false, true);
		const int defense = GET_PLAYER(getOwner()).AI_getEnemyPlotStrength(target, 1, true, false);
		const int capacity = std::max(6, 3 * target->getNumVisiblePotentialEnemyDefenders(this));
		if (2 * (strength + support) <= GC.getBBAI_SKIP_BOMBARD_BASE_STACK_RATIO() * defense
			|| GET_PLAYER(getOwner()).AI_cityTargetUnitsByPath(city, getGroup(), turns, capacity) > capacity) return NULL;
		// Strength queries can run path searches. Restore this group's path.
		if (!generatePath(target, flags, false)) return NULL;
	}
	AI_acceptPlan(AIPlans::SIEGE);
	return city;
}
