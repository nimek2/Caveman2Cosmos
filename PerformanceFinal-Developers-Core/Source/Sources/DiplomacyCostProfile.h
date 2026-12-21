#pragma once

// Opt-in diagnostics only. The ordinary build compiles every scope away.
// Inclusive times nest; exclusive times may be summed without double counting.
namespace DiplomacyCostProfile
{
    enum Metric
    {
        Diplo, TeamPost, VassalTrade, SurrenderTrade, VassalRevolt,
        DealCancelable, LandTarget, PrimaryArea, AdjacentLand,
        OwnedAdjacentProbe, PowerOwn, PowerWithVassals, DefensivePower,
        EnemyPower, CurrentMasterPower, IsAVassal, VassalCount,
        AdjacentCacheHit, AdjacentCacheBuild, AdjacentReferenceCheck,
        TradeDenialQuery, TradeValueQuery, TradeOfferQuery, TradeMemoHit,
        TradeMemoMiss, TradePolicyHit, TradePolicyMiss, TradeIndexBuild,
        TradeReferenceCheck, TradeKnownBuild, TradeEpochChange,
        DiploTechSources, DiploExistingDeals, DiploResources, DiploTechnology,
        CategoryNoTechTrading, CategoryTechCapability, CategoryTechPolitics, CategoryNoResourceTrade, CategoryResourceNetwork, CategoryResourcePolitics, TradeCategoryReference, DiploCityGifts, DiploWorkers, DiploMilitary, DiploBonusExchange, DiploWarPayments, DiploWarAllies, DiploEmbargo,
        CategoryWarPolitics,
        TradeBonusValue,
        TradeBonusIndexReference, TradeBonusUnitScan,
        MetricCount
    };
#ifdef C2C_DIPLO_COST_PROFILE
    class Scope
    {
        Scope* m_parent;
        __int64 m_start, m_children, m_excluded;
        unsigned __int64 m_work;
        int m_metric, m_team, m_other, m_context, m_value;
        bool m_active, m_hasValue, m_mismatch;
        Scope(const Scope&);
        Scope& operator=(const Scope&);
    public:
        Scope(Metric metric, int team, int other = -1);
        ~Scope();
        void finish();
        void work(unsigned __int64 value) { if (m_active) m_work += value; }
        int result(int value) { if (m_active) { m_hasValue = true; m_value = value; } return value; }
        void mismatch() { if (m_active) m_mismatch = true; }
    };
    bool probeOnce(int team, int other);
    void flush();
    void resetMeasurement();
#else
    class Scope
    {
    public:
        Scope(Metric, int, int = -1) {}
        void finish() {}
        void work(unsigned __int64) {}
        int result(int value) { return value; }
        void mismatch() {}
    };
    inline bool probeOnce(int, int) { return false; }
    inline void flush() {}
    inline void resetMeasurement() {}
#endif
}
