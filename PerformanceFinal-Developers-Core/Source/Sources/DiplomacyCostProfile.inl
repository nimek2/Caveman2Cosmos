#ifdef C2C_DIPLO_COST_PROFILE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

namespace DiplomacyCostProfile
{
    namespace
    {
        struct Bucket
        {
            unsigned __int64 calls, inclusive, exclusive, work, results, nonzero, mismatches;
            __int64 valueSum;
        };
        const int slots = MAX_TEAMS + 1;
        Bucket buckets[MetricCount][slots][slots][2];
        bool probes[slots][slots];
        Scope* current = NULL;
        DWORD ownerThread = 0;
        int recordedTurn = -1;
        const char* output = NULL;
        bool initialized = false, wroteHeader = false;
        LARGE_INTEGER frequency;
        const char* names[MetricCount] = {
            "AI_doDiplo", "AI_doTurnPost", "AI_vassalTrade", "AI_surrenderTrade",
            "canVassalRevolt", "deal.isCancelable", "AI_isLandTarget",
            "AI_hasCitiesInPrimaryArea", "AI_calculateAdjacentLandPlots",
            "ownedAdjacentProbe", "getPower(false)", "getPower(true)",
            "getDefensivePower", "getEnemyPower", "getCurrentMasterPower",
            "isAVassal", "getVassalCount", "adjacentCacheHit",
            "adjacentCacheBuild", "adjacentReferenceCheck",
            "tradeDenialQuery", "tradeValueQuery", "tradeOfferQuery", "tradeMemoHit",
            "tradeMemoMiss", "tradePolicyHit", "tradePolicyMiss", "tradeIndexBuild",
            "tradeReferenceCheck", "tradeKnownBuild", "tradeEpochChange",
            "diploTechSources", "diploExistingDeals", "diploResources", "diploTechnology",
            "categoryNoTechTrading", "categoryTechCapability", "categoryTechPolitics", "categoryNoResourceTrade", "categoryResourceNetwork", "categoryResourcePolitics", "categoryReferenceCheck", "diploCityGifts", "diploWorkers", "diploMilitary", "diploBonusExchange", "diploWarPayments", "diploWarAllies", "diploEmbargo",
            "categoryWarPolitics", "tradeBonusValue", "bonusIndexReferenceCheck", "bonusUnitScan"
        };
        bool enabled()
        {
            if (!initialized)
            {
                initialized = true;
                output = getenv("C2C_DIPLO_COST_PROFILE");
                if (output && output[0])
                {
                    ownerThread = GetCurrentThreadId();
                    QueryPerformanceFrequency(&frequency);
                }
            }
            // These are serial decision diagnostics. Never share an active
            // scope or mutate its counters from a world/AI worker thread.
            return output && output[0] && ownerThread == GetCurrentThreadId();
        }
        int slot(int team) { return team >= 0 && team < MAX_TEAMS ? team : MAX_TEAMS; }
        __int64 ticks() { LARGE_INTEGER value; QueryPerformanceCounter(&value); return value.QuadPart; }
    }

    void flush()
    {
        if (!enabled() || current || recordedTurn < 0) return;
        FILE* file = fopen(output, wroteHeader ? "a" : "w");
        if (!file) return;
        if (!wroteHeader)
            fprintf(file, "turn\tmetric\tteam\totherTeam\tvassalContext\tcalls\tinclusiveMs\texclusiveMs\tworkItems\tresults\tnonzeroResults\tresultSum\tmismatches\n");
        wroteHeader = true;
        for (int metric = 0; metric < MetricCount; ++metric)
            for (int team = 0; team < slots; ++team)
                for (int other = 0; other < slots; ++other)
                    for (int context = 0; context < 2; ++context)
                    {
                        const Bucket& b = buckets[metric][team][other][context];
                        if (!b.calls) continue;
                        fprintf(file, "%d\t%s\t%d\t%d\t%d\t%I64u\t%.6f\t%.6f\t%I64u\t%I64u\t%I64u\t%I64d\t%I64u\n",
                            recordedTurn, names[metric], team == MAX_TEAMS ? -1 : team,
                            other == MAX_TEAMS ? -1 : other, context, b.calls,
                            1000.0 * b.inclusive / frequency.QuadPart,
                            1000.0 * b.exclusive / frequency.QuadPart,
                            b.work, b.results, b.nonzero, b.valueSum, b.mismatches);
                    }
        fclose(file);
        memset(buckets, 0, sizeof(buckets));
        memset(probes, 0, sizeof(probes));
        recordedTurn = -1;
    }

    void resetMeasurement()
    {
        if (!enabled() || current) return;
        memset(buckets, 0, sizeof(buckets));
        memset(probes, 0, sizeof(probes));
        recordedTurn = -1;
        wroteHeader = false;
    }

    Scope::Scope(Metric metric, int team, int other)
        : m_parent(NULL), m_start(0), m_children(0), m_excluded(0), m_work(0),
          m_metric(metric), m_team(slot(team)), m_other(slot(other)), m_context(0),
          m_value(0), m_active(false), m_hasValue(false), m_mismatch(false)
    {
        if (!enabled() || !GC.getGame().isFinalInitialized()) return;
        const int turn = GC.getGame().getGameTurn();
        if (!current && recordedTurn != turn) flush();
        recordedTurn = turn;
        m_parent = current;
        m_context = (m_parent && m_parent->m_context) || metric == VassalTrade
            || metric == SurrenderTrade || metric == VassalRevolt;
        m_active = true;
        current = this;
        m_start = ticks();
    }

    Scope::~Scope() { finish(); }

    void Scope::finish()
    {
        if (!m_active) return;
        const __int64 elapsed = ticks() - m_start;
        const __int64 measured = elapsed - m_excluded;
        Bucket& b = buckets[m_metric][m_team][m_other][m_context];
        ++b.calls;
        b.inclusive += measured;
        b.exclusive += elapsed - m_children;
        b.work += m_work;
        if (m_hasValue) { ++b.results; b.valueSum += m_value; if (m_value) ++b.nonzero; }
        if (m_mismatch) ++b.mismatches;
        if (m_parent)
        {
            m_parent->m_children += elapsed;
            // Shadow work is measured separately and subtracted from all
            // enclosing decision scopes. It never supplies a gameplay result.
            m_parent->m_excluded += (m_metric == OwnedAdjacentProbe || m_metric == AdjacentReferenceCheck || m_metric == TradeReferenceCheck || m_metric == TradeCategoryReference || m_metric == TradeBonusIndexReference) ? elapsed : m_excluded;
        }
        current = m_parent;
        m_active = false;
    }

    bool probeOnce(int team, int other)
    {
        if (!enabled() || !GC.getGame().isFinalInitialized()) return false;
        bool& seen = probes[slot(team)][slot(other)];
        if (seen) return false;
        seen = true;
        return true;
    }
}
#endif
