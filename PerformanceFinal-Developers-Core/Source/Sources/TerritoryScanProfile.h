#pragma once

// Opt-in, main-thread diagnostics. No map queries, RNG or allocations per call.
namespace TerritoryScanProfile
{
    enum Metric
    {
        HasAdjacent, AdjacentRead, AdjacentBuild, EnemyDanger, DangerArea,
        HostileArea, Unimproved, StolenRadius, PlotWar, BonusWar, SetTech,
        TechBefore, TechAfter, TechAnnounce, Irrigate, TechValue, PeakTech,
        ObjectPlayer, ObjectTeam, Warnings, TriggerPlayer, EventBorders,
        DefensiveCold, OwnedBonusCold, AdvancedRoute, MetricCount
    };
#ifdef C2C_TERRITORY_SCAN_PROFILE
    class Body;
    class Scope
    {
        friend class Body;
        Scope* m_parent;
        __int64 m_start, m_children, m_body;
        unsigned __int64 m_visited, m_retained, m_bodies;
        int m_metric, m_owner;
        bool m_active;
        Scope(const Scope&);
        Scope& operator=(const Scope&);
    public:
        Scope(Metric metric, int owner);
        ~Scope();
        void visit(bool retained) { if (m_active) { ++m_visited; m_retained += retained; } }
        void retain() { if (m_active) ++m_retained; }
    };
    class Body
    {
        Scope& m_scope;
        __int64 m_start, m_children;
        Body(const Body&);
        Body& operator=(const Body&);
    public:
        explicit Body(Scope& scope);
        ~Body();
    };
    void flush();
    bool beginMeasurement();
#else
    inline void flush() {}
    inline bool beginMeasurement() { return false; }
#endif
}

#ifdef C2C_TERRITORY_SCAN_PROFILE
#define TERRITORY_SCOPE(name, metric, owner) TerritoryScanProfile::Scope name(TerritoryScanProfile::metric, owner)
#define TERRITORY_VISIT(name, retained) name.visit(retained)
#define TERRITORY_RETAIN(name) name.retain()
#define TERRITORY_BODY(name) TerritoryScanProfile::Body territoryBody(name)
#else
#define TERRITORY_SCOPE(name, metric, owner) ((void)0)
#define TERRITORY_VISIT(name, retained) ((void)0)
#define TERRITORY_RETAIN(name) ((void)0)
#define TERRITORY_BODY(name) ((void)0)
#endif
