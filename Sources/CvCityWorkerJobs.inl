#include "Multitask.h"
namespace Multitask { const std::vector<int>* jobSlots(const CvCity&); }
namespace
{
	const int CityJobTravelTurns = 6;
	const int CityJobMaxWorkers = 3;
	const int CityJobMoveFlags = MOVE_SAFE_TERRITORY | MOVE_WITH_CAUTION | MOVE_NO_ENEMY_TERRITORY;

	#include "CvCityIrrigationJobs.inl"

	struct CityJob
	{
		int city, plot, priority, irrigationTarget;
		BuildTypes build;
		int reserved, active;

		bool operator<(const CityJob& other) const { return priority > other.priority; }
	};

	enum CityJobClaimState { JOB_PENDING, JOB_ISSUING, JOB_ACTIVE };

	struct CityJobClaim
	{
		size_t job;
		int group;
		CityJobClaimState state;
	};

	struct CityJobBid
	{
		CvUnit* worker;
		int arrival;

		bool operator<(const CityJobBid& other) const
		{
			if (arrival != other.arrival) return arrival < other.arrival;
			return worker->getID() < other.worker->getID();
		}
	};

	typedef std::map<int, CityJobClaim> CityJobClaims;

	// Keep the human job queue separate from the AI-only road and irrigation
	// policies. In particular, a worker on manual orders must never bid.
	bool automatedCityWorker(const CvUnit& unit)
	{
		return unit.isHuman() && Multitask::atLeast(9) && !unit.isCargo()
			&& unit.getOwner()==GC.getGame().getActivePlayer() && unit.getDomainType()==DOMAIN_LAND
			&& unit.AI_getUnitAIType()==UNITAI_WORKER && unit.getGroup() && unit.isGroupHead()
			&& unit.getGroup()->getAutomateType()==AUTOMATE_BUILD
			&& unit.getGroup()->countNumUnitAIType(UNITAI_WORKER)==1;
	}

	bool allowedCityJob(const CvPlayerAI& player, const CvPlot& plot, BuildTypes build)
	{
		if (!player.isHumanPlayer()) return true;
		if (player.isOption(PLAYEROPTION_SAFE_AUTOMATION) && plot.getImprovementType()!=NO_IMPROVEMENT
			&& plot.getImprovementType()!=GC.getIMPROVEMENT_CITY_RUINS()) return false;
		return !player.isOption(PLAYEROPTION_LEAVE_FORESTS) || plot.getFeatureType()==NO_FEATURE
			|| !GC.getBuildInfo(build).isFeatureRemove(plot.getFeatureType());
	}

	bool idleCityWorker(const CvUnit* unit)
	{
		return unit && !unit->isDelayedDeath() && unit->canMove()
			&& (CvWorkerService::UsesCityJobs(*static_cast<const CvUnitAI*>(unit)) || automatedCityWorker(*unit))
			&& unit->getGroup()->canAllMove() && !unit->getGroup()->isBusy()
			&& unit->getGroup()->getLengthMissionQueue() == 0;
	}

	const CvPlot* activeCityJob(CvUnit* unit)
	{
		if (!unit || unit->isDelayedDeath() || unit->isCargo() || !unit->getGroup()) return NULL;
		CvSelectionGroup* group = unit->getGroup();
		if (group->AI_getMissionAIType() != MISSIONAI_BUILD) return NULL;
		const CvPlot* target = group->AI_getMissionAIPlot();
		if (!target) return NULL;
		for (int i = 0; i < group->getLengthMissionQueue(); ++i)
		{
			const MissionData* mission = group->getMissionFromQueue(i);
			if (mission && mission->eMissionType == MISSION_BUILD) return target;
		}
		return NULL;
	}

	class CityJobBoard
	{
		int m_turn;
		std::vector<CityJob> m_jobs;
		std::map<int, size_t> m_byPlot;
		CityJobClaims m_claims;
		std::set<int> m_attempted;
		std::set<size_t> m_waiting;

		CvPlot* liveJob(const CityJob& job, const CvPlayerAI& player) const
		{
			CvPlot* plot = GC.getMap().plotByIndex(job.plot);
			const CvCity* city = player.getCity(job.city);
			if (!plot || !city || plot->getOwner() != player.getID() || !allowedCityJob(player,*plot,job.build)) return NULL;
			if (job.irrigationTarget >= 0)
			{
				const CvPlot* target = GC.getMap().plotByIndex(job.irrigationTarget);
				const ImprovementTypes current = plot->getImprovementType();
				return !plot->isWater() && !plot->getWorkingCity()
					&& (current == NO_IMPROVEMENT || current == GC.getIMPROVEMENT_CITY_RUINS())
					&& plot->isIrrigationAvailable(true) && !plot->isPotentialIrrigation()
					&& target && irrigationBenefit(*city, *target) > 0
					&& canPlanIrrigationRelay(*plot, player, job.build, false) ? plot : NULL;
			}
			if (plot->getWorkingCity() != city) return NULL;
			const int slot = city->getCityPlotIndex(plot);
			return slot >= 0 && city->AI_getBestBuild(slot) == job.build ? plot : NULL;
		}

		void claim(int unit, int group, size_t job, CityJobClaimState state)
		{
			const CityJobClaim reservation = {job, group, state};
			m_claims.insert(std::make_pair(unit, reservation));
			++m_jobs[job].reserved;
			if (state == JOB_ACTIVE) ++m_jobs[job].active;
		}

		void release(CityJobClaims::iterator position)
		{
			const CityJobClaim reservation = position->second;
			--m_jobs[reservation.job].reserved;
			if (reservation.state == JOB_ACTIVE) --m_jobs[reservation.job].active;
			m_waiting.insert(reservation.job);
			m_claims.erase(position);
		}

		void refreshClaims(const CvPlayerAI& player, std::vector<CvUnit*>* idle)
		{
			for (CityJobClaims::iterator it = m_claims.begin(); it != m_claims.end();)
			{
				CityJobClaims::iterator checked = it++;
				const CityJobClaim& reservation = checked->second;
				if (reservation.state == JOB_ISSUING) continue;
				CvUnit* worker = player.getUnit(checked->first);
				if (!worker || worker->getGroupID() != reservation.group
					|| (reservation.state == JOB_PENDING ? !idleCityWorker(worker)
						: activeCityJob(worker) != GC.getMap().plotByIndex(m_jobs[reservation.job].plot)))
					release(checked);
			}
			// A worker building an improvement cannot also have an empty
			// mission queue. Preserve role order and finish claiming before bids.
			const std::vector<CvUnit*>& workers = player.getUnitsByAIRole(UNITAI_WORKER);
			if (m_waiting.empty()) idle = NULL;
			if (idle) MT_ADD(workerVisitsAvoided,workers.size());
			foreach_(CvUnit* worker, workers)
			{
				if (const CvPlot* target = activeCityJob(worker))
				{
					const int index = GC.getMap().plotNum(target->getX(), target->getY());
					std::map<int, size_t>::const_iterator job = m_byPlot.find(index);
					if (job != m_byPlot.end() && m_claims.find(worker->getID()) == m_claims.end())
						claim(worker->getID(), worker->getGroupID(), job->second, JOB_ACTIVE);
				}
				else if (idle && available(worker)) idle->push_back(worker);
			}
		}

		bool available(CvUnit* worker) const
		{
			return idleCityWorker(worker) && !m_attempted.count(worker->getID()) && !m_claims.count(worker->getID());
		}

		void assign(const CvPlayerAI& player)
		{
			std::vector<CvUnit*> idle;
			const bool shared = Multitask::atLeast(9);
			refreshClaims(player, shared ? &idle : NULL);
			if (m_waiting.empty()) return;
			if (!shared)
			{
				foreach_(CvUnit* worker, player.getUnitsByAIRole(UNITAI_WORKER))
					if (available(worker)) idle.push_back(worker);
			}
			if (idle.empty()) return;

			const TenderRoadGeometry geometry(player.getTeam());
			for (std::set<size_t>::const_iterator it = m_waiting.begin(); it != m_waiting.end() && !idle.empty(); ++it)
			{
				CityJob& job = m_jobs[*it];
				if (job.reserved >= CityJobMaxWorkers) continue;
				const CvPlot* target = liveJob(job, player);
				if (!target) continue;
				if (player.isOption(PLAYEROPTION_SAFE_AUTOMATION)
					&& target->getImprovementType() != NO_IMPROVEMENT
					&& target->getImprovementType() != GC.getIMPROVEMENT_CITY_RUINS()) continue;

				std::vector<CityJobBid> bids;
				for (size_t i = 0; i < idle.size(); ++i)
				{
					CvUnit* worker = idle[i];
                    if (player.isHumanPlayer()) MT_ADD(humanBids,1);
					if (UnitTravelConnectivity::landUnitCanReach(worker, target)
						&& ContractTravel::mayArrive(worker, target, CityJobTravelTurns)
						&& !target->isVisibleEnemyUnit(worker) && worker->hasBuild(job.build))
					{
						const CityJobBid bid = {worker, 0};
						bids.push_back(bid);
					}
				}
				if (bids.empty()) continue;
				if (bids.size() > 1)
				{
					const int destination = geometry.id(target);
					// Reuse the existing road field across workers and unchanged turns.
					// Keep this selector's original 512-node search budget.
					const TenderLandHops& hops = geometry.workerHops(destination, TenderLandHops::SEARCH_BUDGET);
					for (size_t i = 0; i < bids.size(); ++i)
					{
						CvUnit* worker = bids[i].worker;
						int anchor;
						const int cost = geometry.estimate(worker->plot(), destination, &hops, MAX_INT, anchor);
						const int moves = std::max(1, worker->maxMoves());
						const int alreadySpent = std::max(0, moves - worker->movesLeft());
						bids[i].arrival = static_cast<int>(std::min<__int64>(MAX_INT,
							((__int64)cost + alreadySpent) * 1000 / moves));
					}
					std::sort(bids.begin(), bids.end());
				}

				int wanted = CityJobMaxWorkers;
				for (size_t i = 0; i < bids.size() && job.reserved < wanted; ++i)
				{
					CvUnit* worker = bids[i].worker;
					if (!worker->canBuild(target, job.build)) continue;
					wanted = std::min(wanted, std::max(1, static_cast<const CvUnitAI*>(worker)->AI_calculatePlotWorkersNeeded(target, job.build)));
					if (job.reserved >= wanted) break;
					claim(worker->getID(), worker->getGroupID(), *it, JOB_PENDING);
					idle.erase(std::find(idle.begin(), idle.end(), worker));
				}
			}
			m_waiting.clear();
		}

	public:
		CityJobBoard() : m_turn(-1) {}

		void refresh(const CvPlayerAI& player)
		{
			const int turn = GC.getGame().getGameTurn();
			if (m_turn != turn)
			{
				*this = CityJobBoard();
				m_turn = turn;
				const CvMap& map = GC.getMap();
				std::set<int> published;
				{
					MT_SCOPE(workerJobScan);
					foreach_(const CvCity* city, player.cities())
					{
						const std::vector<int>* slots = Multitask::jobSlots(*city);
						const int count = slots ? (int)slots->size() : city->getNumCityPlots();
						if (slots) MT_ADD(workerJobSkipped,city->getNumCityPlots()-count);
						for (int k = 0; k < count; ++k)
						{
							const int i = slots ? (*slots)[k] : k;
							MT_ADD(workerJobSlots,1);
							const BuildTypes build = city->AI_getBestBuild(i);
							const int value = city->AI_getBestBuildValue(i);
							if (build == NO_BUILD || value <= 0) continue;
							const CvPlot* plot = plotCity(city->getX(), city->getY(), i);
							if (!plot || plot->getWorkingCity() != city || plot->getOwner() != player.getID()) continue;
							const int index = map.plotNum(plot->getX(), plot->getY());
							if (!published.insert(index).second) continue;
							if (!allowedCityJob(player,*plot,build)) continue;
							if (player.isHumanPlayer()) MT_ADD(humanJobs,1);
							MT_ADD(workerJobPublished,1);
							const CityJob job = {city->getID(), index, value, -1, build, 0, 0};
							m_jobs.push_back(job);
						}
					}
				}
				IrrigationRelayPlanner planner(player);
				if (!player.isHumanPlayer() && planner.available())
				{
					foreach_(const CvCity* city, player.cities())
					{
						int bestPriority = 0;
						const CvPlot* bestTarget = NULL;
						IrrigationRelay bestRelay;
						for (int i = 0; i < city->getNumCityPlots(); ++i)
						{
							const CvPlot* target = plotCity(city->getX(), city->getY(), i);
							if (!target) continue;
							const int benefit = irrigationBenefit(*city, *target);
							if (benefit * 100 <= bestPriority) continue;
							IrrigationRelay relay;
							if (!planner.find(*target, relay)) continue;
							const int priority = benefit * 100 / relay.distance;
							if (priority > bestPriority)
							{
								bestPriority = priority;
								bestTarget = target;
								bestRelay = relay;
							}
						}
						if (!bestTarget || bestRelay.plot->getWorkingCity()) continue;
						const int index = map.plotNum(bestRelay.plot->getX(), bestRelay.plot->getY());
						if (!published.insert(index).second) continue;
						const int target = map.plotNum(bestTarget->getX(), bestTarget->getY());
						const CityJob job = {city->getID(), index, bestPriority, target, bestRelay.build, 0, 0};
						m_jobs.push_back(job);
					}
				}
				std::stable_sort(m_jobs.begin(), m_jobs.end());
				for (size_t i = 0; i < m_jobs.size(); ++i)
				{
					m_byPlot.insert(std::make_pair(m_jobs[i].plot, i));
					m_waiting.insert(i);
				}
			}
			MT_SCOPE(workerJobRefresh);
			assign(player);
		}

		bool take(CvUnitAI& worker, CvPlot*& target, BuildTypes& build)
		{
			CityJobClaims::iterator found = m_claims.find(worker.getID());
			if (found == m_claims.end() || found->second.state != JOB_PENDING) return false;
			CityJob& job = m_jobs[found->second.job];
			CvPlot* plot = liveJob(job, GET_PLAYER(worker.getOwner()));
			m_attempted.insert(worker.getID());
			if (job.active >= CityJobMaxWorkers || !plot || !worker.canBuild(plot, job.build)
				|| plot->isVisibleEnemyUnit(&worker) || !UnitTravelConnectivity::landUnitCanReach(&worker, plot)
				|| !ContractTravel::mayArrive(&worker, plot, CityJobTravelTurns))
			{
				release(found);
				return false;
			}

			PathWorkBudget budget(1500, 8000);
			int turns;
			if (!worker.atPlot(plot) && !worker.getGroup()->generatePath(worker.plot(), plot, CityJobMoveFlags,
				true, &turns, CityJobTravelTurns, -1, &budget))
			{
				release(found);
				return false;
			}
			found->second.state = JOB_ISSUING;
			target = plot;
			build = job.build;
			return true;
		}

		void finish(int worker, bool started)
		{
			CityJobClaims::iterator found = m_claims.find(worker);
			if (found == m_claims.end() || found->second.state != JOB_ISSUING) return;
			if (!started)
			{
				release(found);
				return;
			}
			found->second.state = JOB_ACTIVE;
			++m_jobs[found->second.job].active;
		}
	};

	typedef std::map<std::pair<int, int>, CityJobBoard> CityJobBoards;
	CityJobBoards& cityJobBoards() { static CityJobBoards boards; return boards; }
}

bool CvWorkerService::UsesCityJobs(const CvUnitAI& worker)
{
	return !worker.isHuman() && !worker.isNPC() && !worker.isCargo() && worker.getDomainType() == DOMAIN_LAND
		&& worker.AI_getUnitAIType() == UNITAI_WORKER && worker.getGroup() && worker.isGroupHead()
		&& worker.getGroup()->countNumUnitAIType(UNITAI_WORKER) == 1;
}

bool CvWorkerService::ReserveCityJob(CvUnitAI& worker, CvPlot*& target, BuildTypes& build)
{
	AI_PERF_SCOPE(WORKER_BUILD_EVAL);
	if (!idleCityWorker(&worker)) return false;
	CityJobBoard& board = cityJobBoards()[std::make_pair(GC.getMap().getType(), worker.getOwner())];
	if (worker.isHuman())
    {
        MT_SCOPE(humanJobBoard);
        board.refresh(GET_PLAYER(worker.getOwner()));
        if (!board.take(worker,target,build)) return false;
        MT_ADD(humanJobsReserved,1);
        return true;
    }
	board.refresh(GET_PLAYER(worker.getOwner()));
	return board.take(worker, target, build);
}

void CvWorkerService::FinishCityJobAssignment(int map, int owner, int unit, bool started)
{
	CityJobBoards::iterator board = cityJobBoards().find(std::make_pair(map, owner));
	if (board != cityJobBoards().end()) board->second.finish(unit, started);
}

void CvWorkerService::ResetCityJobs()
{
	cityJobBoards().clear();
	roadUpgradeBoards().clear();
}
