#pragma once

// Enabled only in the two AIPerf build configurations. Normal builds have no
// timing, counters, allocations or logging overhead from these macros.
#ifdef C2C_AI_PERF_ENABLE
#include "CvGameCoreDLL.h"
#include "CvGameAI.h"
#include "CvGlobals.h"
#include <map>

namespace AIPerf
{
	enum Scope
	{
		UPDATE_MOVES, UNIT_UPDATE, GROUP_PRIORITIES, GROUP_UPDATE, UNIT_DECISION,
		AUTO_MISSIONS, CONTRACT_POST, CONTRACT_MATCH, CONTRACT_PROCESS,
		UNIT_TARGET_QUERY, PATH, PATH_REUSE_VALIDATION, REACHABLE_POPULATE,
		REACHABLE_EXPANSION, CITY_PRODUCTION, CITY_CITIZENS, CITY_GUARD, ANY_ATTACK, PATROL, SAFETY, SAFETY_EVAL, SAFETY_PATH, SAFETY_SCORE, SAFETY_DANGER, SAFETY_SET, SAFETY_BOUND, MOVES_BUSY_CHECK, MOVES_READY_CHECK, MOVES_AUTOMOVES, PLAYER_TURN, PLAYER_UNIT_TURN, TURN_DANGER, CITY_TURN, TURN_ACTIVATION, PLAYER_PRE, PLAYER_POST, PLAYER_CACHE, PLAYER_GOLD, PLAYER_RESEARCH, PLAYER_RESOURCE, PLAYER_TRADE, PLAYER_FINANCE, UNIT_TURN_PRE, UNIT_TURN_POST, UNIT_TURN_GROUPS, PLAYER_EVENTS, NUM_SCOPES
	};
	enum Counter
	{
		GROUP_PRIORITY_EVALUATIONS, UNIT_DECISIONS, REPEATED_UNIT_DECISIONS,
		CONTRACT_CANDIDATES, CONTRACT_PATHS_PRUNED, TARGET_PATHS_PRUNED,
		PATH_REQUESTS, PATH_FAILURES, PATH_REUSED, PATH_SEARCHES,
		PATH_RESET_GROUP, PATH_RESET_ORIGIN, PATH_NODES_PROCESSED,
		PATH_NODES_COSTED, REACHABLE_HITS, REACHABLE_MISSES,
		REACHABLE_EVICTIONS, SAFETY_EVALS, SAFETY_ENEMY_SKIPS, SAFETY_PATH_REQUESTS,
		SAFETY_PATH_FAILURES, SAFETY_PATH_DUPLICATES, SAFETY_SECOND_PASSES,
		SAFETY_DISTANT_REQUESTS, SAFETY_DISTANT_FAILURES, SAFETY_CANDIDATES_PRUNED, SAFETY_BOUND_APPLIED, SAFETY_FLOOD_PLOTS, SAFETY_FLOOD_FALLBACKS,
		REACHABLE_CLEARS, NUM_COUNTERS
	};
	struct Stat
	{
		int calls;
		double totalMs, selfMs, maxMs;
		Stat() : calls(0), totalMs(0), selfMs(0), maxMs(0) {}
	};
	struct Round
	{
		struct RoleStat
		{
			Stat decisions, paths;
			unsigned __int64 nodesProcessed, nodesCosted;
			RoleStat() : nodesProcessed(0), nodesCosted(0) {}
		};
		std::map<int, RoleStat> roles;
		Stat scopes[NUM_SCOPES];
		unsigned __int64 counters[NUM_COUNTERS];
		// Map, owner and unit ID: repeated decisions can include legitimate moves.
		typedef std::pair<int, std::pair<int, int> > UnitKey;
		std::map<UnitKey, int> unitDecisions;
		double measuredRootMs;
		Round() : measuredRootMs(0) { memset(counters, 0, sizeof(counters)); }
	};
	class Timer;
	class SafetyTrace;
	struct State
	{
		DWORD thread;
		double frequency;
		Timer* active;
		SafetyTrace* activeSafety;
		std::map<int, Round> rounds;
		State() : thread(GetCurrentThreadId()), frequency(0), active(NULL), activeSafety(NULL)
		{
			LARGE_INTEGER hz;
			if (QueryPerformanceFrequency(&hz)) frequency = (double)hz.QuadPart;
		}
	};
	inline State& state() { static State s; return s; }
	inline bool enabled()
	{
		return state().frequency > 0 && state().thread == GetCurrentThreadId()
			&& GC.getGame().isFinalInitialized();
	}
	inline const char* variant()
	{
#if defined(C2C_AI_PERF_BASELINE) || defined(C2C_AI_SAFETY_BASELINE) || defined(C2C_AI_MOVES_BASELINE)
		return "baseline";
#else
		return "optimized";
#endif
	}
	inline const char* logFile()
	{
#if defined(C2C_AI_PERF_BASELINE) || defined(C2C_AI_SAFETY_BASELINE) || defined(C2C_AI_MOVES_BASELINE)
		return "AIPerf_Baseline.log";
#else
		return "AIPerf_Optimized.log";
#endif
	}
	inline int activeRole();
	inline void count(Counter counter, unsigned __int64 amount)
	{
		if (!enabled()) return;
		Round& round = state().rounds[GC.getGame().getGameTurn()];
		round.counters[counter] += amount;
		const int role = activeRole();
		if (role >= 0 && (counter == PATH_NODES_PROCESSED || counter == PATH_NODES_COSTED))
		{
			Round::RoleStat& stat = round.roles[role];
			if (counter == PATH_NODES_PROCESSED) stat.nodesProcessed += amount;
			else stat.nodesCosted += amount;
		}
	}
	inline void unitDecision(int owner, int unit)
	{
		if (!enabled()) return;
		Round& round = state().rounds[GC.getGame().getGameTurn()];
		const Round::UnitKey key(CURRENT_MAP, std::make_pair(owner, unit));
		++round.counters[UNIT_DECISIONS];
		if (++round.unitDecisions[key] > 1) ++round.counters[REPEATED_UNIT_DECISIONS];
	}
	inline void flush(int turn)
	{
		State& s = state();
		std::map<int, Round>::iterator found = s.rounds.find(turn);
		if (found == s.rounds.end() || s.thread != GetCurrentThreadId()) return;
		const Round& round = found->second;
		gDLL->logMsg(logFile(), CvString::format(
			"AI_PERF_ROUND variant=%s turn=%d measuredRootMs=%.3f uniqueUnits=%u",
			variant(), turn, round.measuredRootMs, (unsigned int)round.unitDecisions.size()).c_str());
		const char* scopeNames[] = {
			"UPDATE_MOVES", "UNIT_UPDATE", "GROUP_PRIORITIES", "GROUP_UPDATE", "UNIT_DECISION",
			"AUTO_MISSIONS", "CONTRACT_POST", "CONTRACT_MATCH", "CONTRACT_PROCESS",
			"UNIT_TARGET_QUERY", "PATH", "PATH_REUSE_VALIDATION", "REACHABLE_POPULATE",
			"REACHABLE_EXPANSION", "CITY_PRODUCTION", "CITY_CITIZENS", "CITY_GUARD", "ANY_ATTACK", "PATROL", "SAFETY", "SAFETY_EVAL", "SAFETY_PATH", "SAFETY_SCORE", "SAFETY_DANGER", "SAFETY_SET", "SAFETY_BOUND", "MOVES_BUSY_CHECK", "MOVES_READY_CHECK", "MOVES_AUTOMOVES", "PLAYER_TURN", "PLAYER_UNIT_TURN", "TURN_DANGER", "CITY_TURN", "TURN_ACTIVATION", "PLAYER_PRE", "PLAYER_POST", "PLAYER_CACHE", "PLAYER_GOLD", "PLAYER_RESEARCH", "PLAYER_RESOURCE", "PLAYER_TRADE", "PLAYER_FINANCE", "UNIT_TURN_PRE", "UNIT_TURN_POST", "UNIT_TURN_GROUPS", "PLAYER_EVENTS"
		};
		for (int i = 0; i < NUM_SCOPES; ++i)
		{
			const Stat& stat = round.scopes[i];
			gDLL->logMsg(logFile(), CvString::format(
				"AI_PERF_SCOPE variant=%s turn=%d scope=%s calls=%d totalMs=%.3f selfMs=%.3f maxMs=%.3f",
				variant(), turn, scopeNames[i], stat.calls, stat.totalMs, stat.selfMs, stat.maxMs).c_str());
		}
		for (std::map<int, Round::RoleStat>::const_iterator role = round.roles.begin(); role != round.roles.end(); ++role)
		{
			const Round::RoleStat& stat = role->second;
			gDLL->logMsg(logFile(), CvString::format(
				"AI_PERF_ROLE variant=%s turn=%d unitAI=%d decisionCalls=%d decisionMs=%.3f pathCalls=%d pathMs=%.3f nodesProcessed=%I64u nodesCosted=%I64u",
				variant(), turn, role->first, stat.decisions.calls, stat.decisions.totalMs,
				stat.paths.calls, stat.paths.totalMs, stat.nodesProcessed, stat.nodesCosted).c_str());
		}
		const char* counterNames[] = {
			"GROUP_PRIORITY_EVALUATIONS", "UNIT_DECISIONS", "REPEATED_UNIT_DECISIONS",
			"CONTRACT_CANDIDATES", "CONTRACT_PATHS_PRUNED", "TARGET_PATHS_PRUNED",
			"PATH_REQUESTS", "PATH_FAILURES", "PATH_REUSED", "PATH_SEARCHES",
			"PATH_RESET_GROUP", "PATH_RESET_ORIGIN", "PATH_NODES_PROCESSED",
			"PATH_NODES_COSTED", "REACHABLE_HITS", "REACHABLE_MISSES",
			"REACHABLE_EVICTIONS", "SAFETY_EVALS", "SAFETY_ENEMY_SKIPS", "SAFETY_PATH_REQUESTS",
			"SAFETY_PATH_FAILURES", "SAFETY_PATH_DUPLICATES", "SAFETY_SECOND_PASSES",
			"SAFETY_DISTANT_REQUESTS", "SAFETY_DISTANT_FAILURES", "SAFETY_CANDIDATES_PRUNED", "SAFETY_BOUND_APPLIED", "SAFETY_FLOOD_PLOTS", "SAFETY_FLOOD_FALLBACKS",
			"REACHABLE_CLEARS"
		};
		for (int i = 0; i < NUM_COUNTERS; ++i)
			gDLL->logMsg(logFile(), CvString::format(
				"AI_PERF_COUNT variant=%s turn=%d counter=%s value=%I64u",
				variant(), turn, counterNames[i], round.counters[i]).c_str());
		s.rounds.erase(found);
	}
	inline void reset()
	{
		// Called when a new game/save is loaded, before any measured work starts.
		state().rounds.clear();
	}
	class Timer
	{
		Scope m_scope;
		int m_turn;
		bool m_enabled;
		LARGE_INTEGER m_start;
		Timer* m_parent;
		double m_childrenMs;
		int m_role;
	public:
		explicit Timer(Scope scope, int role = -1) : m_scope(scope), m_turn(0), m_enabled(enabled()),
			m_parent(NULL), m_childrenMs(0), m_role(role)
		{
			if (m_enabled)
			{
				m_turn = GC.getGame().getGameTurn();
				m_parent = state().active;
				if (m_role < 0 && m_parent) m_role = m_parent->m_role;
				state().active = this;
				QueryPerformanceCounter(&m_start);
			}
		}
		~Timer()
		{
			if (!m_enabled) return;
			LARGE_INTEGER end;
			QueryPerformanceCounter(&end);
			State& s = state();
			const double ms = 1000.0 * (end.QuadPart - m_start.QuadPart) / s.frequency;
			Round& round = s.rounds[m_turn];
			Stat& stat = round.scopes[m_scope];
			++stat.calls;
			stat.totalMs += ms;
			stat.selfMs += std::max(0.0, ms - m_childrenMs);
			stat.maxMs = std::max(stat.maxMs, ms);
			if (m_role >= 0 && (m_scope == UNIT_DECISION || m_scope == PATH))
			{
				Round::RoleStat& role = round.roles[m_role];
				Stat& roleStat = m_scope == PATH ? role.paths : role.decisions;
				++roleStat.calls;
				roleStat.totalMs += ms;
			}
			if (m_parent) m_parent->m_childrenMs += ms;
			else round.measuredRootMs += ms;
			s.active = m_parent;
		}
		int role() const { return m_role; }
	private:
		Timer(const Timer&);
		Timer& operator=(const Timer&);
	};
	// Diagnostic lifetime is one safety decision: its origin and range stay fixed.
	// This is a query trace, not a gameplay cache.
	class SafetyTrace
	{
		SafetyTrace* m_parent;
		bool m_enabled;
		bool m_predictedUnreachable;
		std::map<std::pair<const void*, int>, int> m_queries;
	public:
		SafetyTrace() : m_parent(NULL), m_enabled(enabled()), m_predictedUnreachable(false)
		{
			if (m_enabled) { m_parent = state().activeSafety; state().activeSafety = this; }
		}
		~SafetyTrace() { if (m_enabled) state().activeSafety = m_parent; }
		void predict(bool unreachable) { m_predictedUnreachable = unreachable; }
		bool predictedUnreachable() const { return m_predictedUnreachable; }
		void query(const void* plot, int flags)
		{
			if (++m_queries[std::make_pair(plot, flags)] > 1) count(SAFETY_PATH_DUPLICATES, 1);
		}
	private:
		SafetyTrace(const SafetyTrace&);
		SafetyTrace& operator=(const SafetyTrace&);
	};
	inline void safetyQuery(const void* plot, int flags)
	{
		if (!enabled()) return;
		count(SAFETY_PATH_REQUESTS, 1);
		if (state().activeSafety) state().activeSafety->query(plot, flags);
	}

	inline void safetyPredict(bool unreachable)
	{
		if (enabled() && state().activeSafety) state().activeSafety->predict(unreachable);
	}
	inline bool safetyUnexpectedReach()
	{
		return enabled() && state().activeSafety && state().activeSafety->predictedUnreachable();
	}

	inline int activeRole() { return state().active ? state().active->role() : -1; }
}
#define AI_PERF_CONCAT_IMPL(a,b) a##b
#define AI_PERF_CONCAT(a,b) AI_PERF_CONCAT_IMPL(a,b)
#define AI_PERF_SCOPE(scope) AIPerf::Timer AI_PERF_CONCAT(aiPerfTimer_,__LINE__)(AIPerf::scope)
#define AI_PERF_UNIT_SCOPE(role) AIPerf::Timer AI_PERF_CONCAT(aiPerfUnitTimer_,__LINE__)(AIPerf::UNIT_DECISION, role)
#define AI_PERF_COUNT(counter, amount) AIPerf::count(AIPerf::counter, amount)
#define AI_PERF_UNIT_DECISION(owner, unit) AIPerf::unitDecision(owner, unit)
#define AI_PERF_SAFETY_TRACE() AIPerf::SafetyTrace AI_PERF_CONCAT(aiPerfSafety_,__LINE__)
#define AI_PERF_SAFETY_QUERY(plot, flags) AIPerf::safetyQuery(plot, flags)
#ifdef C2C_AI_SAFETY_SHADOW
#define AI_PERF_SAFETY_PREDICT(unreachable) AIPerf::safetyPredict(unreachable)
#else
#define AI_PERF_SAFETY_PREDICT(unreachable) do {} while (0)
#endif
#define AI_PERF_FLUSH(turn) AIPerf::flush(turn)
#define AI_PERF_RESET() AIPerf::reset()
#else
#define AI_PERF_SCOPE(scope)
#define AI_PERF_UNIT_SCOPE(role)
#define AI_PERF_COUNT(counter, amount) do {} while (0)
#define AI_PERF_UNIT_DECISION(owner, unit)
#define AI_PERF_SAFETY_TRACE()
#define AI_PERF_SAFETY_QUERY(plot, flags) do {} while (0)
#define AI_PERF_SAFETY_PREDICT(unreachable) do {} while (0)
#define AI_PERF_FLUSH(turn)
#define AI_PERF_RESET()
#endif
