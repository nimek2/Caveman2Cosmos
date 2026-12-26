#pragma once
#include <vector>
#include "CvEnums.h"
class CvPlot;
class CvPlayer;
class CvCity;
class CvUnit;
class CvSelectionGroup;
struct IDInfo;

// One owner mutates the game. The selected mode is latched for a whole round.
namespace Multitask
{
    // Owner-thread diagnostics, excluded from normal DLLs.
#ifdef C2C_PERFORMANCE_PORT_TEST
    struct Counter
    {
        const char* name;
        __int64 calls, ticks;
        Counter* next;
        explicit Counter(const char* label);
    };
    struct Scope
    {
        Counter& counter;
        __int64 start;
        explicit Scope(Counter& entry);
        ~Scope();
    };
#define MT_SCOPE(label) static Multitask::Counter mt_##label(#label); Multitask::Scope watch_##label(mt_##label)
#define MT_ADD(label, value) do { static Multitask::Counter mt_##label(#label); mt_##label.calls += (value); } while (0)
#else
#define MT_SCOPE(label) ((void)0)
#define MT_ADD(label, value) ((void)0)
#endif
    enum Phase { IDLE, ECONOMY, POLICY, DIPLOMACY, FINALIZE };
    bool enabled();
    bool takeIncome(int owner);
    Phase phase();
    void activate();
    bool consume(int player);
    void forget(int player);
#ifdef C2C_PERFORMANCE_PORT_TEST
    void count(int metric, int amount = 1);
#else
    inline void count(int, int = 1) {}
#endif
    enum Metric { ECONOMIC_TURNS, POLICIES, DIPLOMATS, DEAL_SCANS, ROUTE_BUILDS, MOVES,
        TYPICAL_CALLS, STRENGTH_VISITS, TRAIN_CHECKS, TEAM_JOBS, RANKED,
        PRODUCTION_CALLS, UNIT_VISITS, ROUTE_PAIRS, ROUTE_SCORES, TRADE_JOBS,
        PRESSURE_CALLS, CITY_PAIRS, FLOODS, STEPS, PLAN_HITS, PLAN_MISSES, ORDERS, GOALS, ACTIVATIONS, RESCHEDULED, WORKER_TASKS, OWNER_TASKS,
        PATHS, GROUP_PATHS, OLD_PATHS, LAND_PATHS, GROUP_MOVES, UNIT_MOVES,
        PACKETS, SIMULATED, ACCEPTED, CONFLICTS, EXPANDED, BACKGROUND, EMPIRES,
        UNIQUE_DESTINATIONS, FRESH, FALLBACKS, METRICS };
    enum Clock { OTHER, SETTLE, CIVICS, DEALS, FINISH, PREPARE_STRENGTH,
        TYPICAL, PRODUCTION, TRADE, TRADE_CAPTURE, TRADE_WAIT, PRESSURE, MAP_CAPTURE,
        PLANNING, WAIT, APPLY, SEARCH, MOVEMENT, PUBLISH, SNAPSHOT, EXECUTE, MERGE, CLOCKS };
    struct Measure
    {
#ifdef C2C_PERFORMANCE_PORT_TEST
        Clock clock;
        __int64 start;
        explicit Measure(Clock id);
        ~Measure();
#else
        explicit Measure(Clock) {}
#endif
    };
    int typical(const CvPlayer& player, UnitAITypes role);
    bool atLeast(int stage);
    bool fluidStage(int step);
    void workerHubs(const CvUnit& unit, std::vector<int>& cities);
    const std::vector<BuildingTypes>* availableBuildings(TeamTypes team,const std::vector<BuildingTypes>* source);
    bool closeness(const CvCity& city, int range, int* scores);
    const CvCity* objective(const CvUnit& unit);
    int initiative(const CvSelectionGroup& group);
    int nextPlayer(int id);
    void beginWave(int player);
    void endWave();
    bool bufferOrder(const CvSelectionGroup& group, int x, int y, int flags);
    CvPlot* movement(const CvSelectionGroup& group, const CvPlot& destination, int flags, int& cost);
    void duringHumanTurn();
    void stopPlanning();
    struct TradeBatch;
    class Trade
    {
        TradeBatch* data;
        Trade(const Trade&);
        Trade& operator=(const Trade&);
    public:
        explicit Trade(const CvPlayer& player);
        ~Trade();
        bool assign(CvCity& city, std::vector<IDInfo>& slots) const;
    };
}
