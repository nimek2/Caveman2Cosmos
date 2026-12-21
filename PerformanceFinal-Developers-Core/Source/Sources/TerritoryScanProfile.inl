#ifdef C2C_TERRITORY_SCAN_PROFILE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

namespace TerritoryScanProfile
{
    namespace
    {
        struct Bucket
        {
            unsigned __int64 calls, inclusive, exclusive, body, visited, retained, bodies, maximum;
        };
        Bucket buckets[MetricCount][MAX_PLAYERS + 1];
        Scope* current = NULL;
        const char* output = NULL;
        DWORD thread = 0;
        LARGE_INTEGER frequency;
        int recordedTurn = -1;
        bool initialized = false, measuring = false, header = false;
        const char* names[MetricCount] = {
            "AI_hasAdjacentLandPlots", "AI_calculateAdjacentLandPlots", "adjacentCacheBuild",
            "countEnemyDanger", "countEnemyDangerByArea", "AI_countNumAreaHostileUnits",
            "countUnimprovedBonuses", "AI_calculateStolenCityRadiusPlots", "AI_calculatePlotWarValue",
            "AI_calculateBonusWarValue", "setHasTech", "setHasTech.bonusBefore", "setHasTech.bonusAfter",
            "setHasTech.bonusAnnounce", "AI_irrigateTerritory", "AI_techValue", "AI_techValue.peaks",
            "GameObjectPlayer.foreachPlots", "GameObjectTeam.foreachPlots", "doWarnings", "canTriggerPlayer",
            "canTriggerPlayer.sharedBorders", "defensivePosts.coldBuild", "countOwnedBonuses.coldBuild",
            "AI_advancedStartRouteTerritory"
        };
        __int64 ticks() { LARGE_INTEGER value; QueryPerformanceCounter(&value); return value.QuadPart; }
        bool enabled()
        {
            if (!initialized)
            {
                initialized = true;
                output = getenv("C2C_TERRITORY_SCAN_PROFILE");
                thread = GetCurrentThreadId();
                QueryPerformanceFrequency(&frequency);
            }
            return measuring && output && *output && thread == GetCurrentThreadId();
        }
    }

    bool beginMeasurement()
    {
        enabled();
        if (!output || !*output || current || thread != GetCurrentThreadId()) return false;
        memset(buckets, 0, sizeof(buckets));
        recordedTurn = -1;
        header = false;
        measuring = true;
        return true;
    }

    void flush()
    {
        if (!enabled() || current || recordedTurn < 0) return;
        FILE* file = fopen(output, header ? "a" : "w");
        if (!file) return;
        if (!header)
            fprintf(file, "turn\tmetric\towner\tcalls\tinclusiveMs\texclusiveMs\tbodyExclusiveMs\tresidualMs\tvisited\tretained\tbodyCalls\tmaxMs\n");
        header = true;
        for (int metric = 0; metric < MetricCount; ++metric)
            for (int owner = 0; owner <= MAX_PLAYERS; ++owner)
            {
                const Bucket& b = buckets[metric][owner];
                if (!b.calls) continue;
                fprintf(file, "%d\t%s\t%d\t%I64u\t%.6f\t%.6f\t%.6f\t%.6f\t%I64u\t%I64u\t%I64u\t%.6f\n",
                    recordedTurn, names[metric], owner == MAX_PLAYERS ? -1 : owner, b.calls,
                    1000.0*b.inclusive/frequency.QuadPart, 1000.0*b.exclusive/frequency.QuadPart,
                    1000.0*b.body/frequency.QuadPart, 1000.0*(b.exclusive-b.body)/frequency.QuadPart,
                    b.visited, b.retained, b.bodies, 1000.0*b.maximum/frequency.QuadPart);
            }
        fclose(file);
        memset(buckets, 0, sizeof(buckets));
        recordedTurn = -1;
    }

    Scope::Scope(Metric metric, int owner)
        : m_parent(NULL), m_start(0), m_children(0), m_body(0), m_visited(0),
          m_retained(0), m_bodies(0), m_metric(metric), m_owner(owner >= 0 && owner < MAX_PLAYERS ? owner : MAX_PLAYERS), m_active(false)
    {
        if (!enabled() || !GC.getGame().isFinalInitialized()) return;
        int turn = GC.getGame().getGameTurn();
        if (!current && recordedTurn != turn) flush();
        recordedTurn = turn;
        m_parent = current;
        current = this;
        m_active = true;
        m_start = ticks();
    }

    Scope::~Scope()
    {
        if (!m_active) return;
        __int64 elapsed = ticks() - m_start;
        Bucket& b = buckets[m_metric][m_owner];
        ++b.calls;
        b.inclusive += elapsed;
        b.exclusive += elapsed - m_children;
        b.body += m_body;
        b.visited += m_visited;
        b.retained += m_retained;
        b.bodies += m_bodies;
        if ((unsigned __int64)elapsed > b.maximum) b.maximum = elapsed;
        if (m_parent) m_parent->m_children += elapsed;
        current = m_parent;
    }

    Body::Body(Scope& scope) : m_scope(scope), m_start(0), m_children(0)
    {
        if (!scope.m_active) return;
        m_children = scope.m_children;
        m_start = ticks();
    }
    Body::~Body()
    {
        if (!m_scope.m_active) return;
        m_scope.m_body += ticks() - m_start - (m_scope.m_children - m_children);
        ++m_scope.m_bodies;
    }
}
#endif
