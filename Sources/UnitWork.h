#pragma once

// The game runs AI decisions on the simulation thread. A passenger may run
// another AI_update inside the transport's decision. Never retain its frame.
namespace UnitWork
{
    struct Totals
    {
        int head, role, x, y, decisions, calls, hits, cutoffs, stalls;
        long long nodes, ticks, longest;
        const char* section;
        int reachHits, reachBuilds, reachLive, reachSaved, reachVerified, reachMismatch;
        int allowance;
        bool deferred;
        Totals() : head(-1), role(-1), x(0), y(0), decisions(0), calls(0), hits(0),
            cutoffs(0), stalls(0), nodes(0), ticks(0), longest(0), section("other"),
            reachHits(0), reachBuilds(0), reachLive(0), reachSaved(0), reachVerified(0), reachMismatch(0),
            allowance(1), deferred(false) {}

        // Check between complete candidates only. Give a deferred group
        // progressively more room on subsequent turns, then a full retry.
        bool exhausted()
        {
            if (allowance < 8 && (calls >= 256*allowance || nodes >= 100000LL*allowance))
                deferred = true;
            return deferred;
        }
    };

    struct Frame;
    inline Frame*& current() { static Frame* value = 0; return value; }

    struct Failure { const void* plot; int flags, limit; };
    struct Frame
    {
        Frame* parent;
        Totals* totals;
        const void* actor;
        long long (*clock)();
        long long start, nested;
        bool cache, populated, stagingTried;
        unsigned generation, cutoffs;
        // The frame ends with this decision. Only explicit, read-only AI
        // probes by its owner may use this table. Never cache successful paths.
        Failure failed[128];
        // Exhausted retreat filters for this decision only. Bit 0 is a
        // primary area, bit 1 requires an airlift. Store the exact horizon.
        int retreatMiss[4];
        Frame(Totals* t, const void* unit, bool remember, long long (*timer)())
            : parent(current()), totals(t), actor(unit), clock(timer), start(0),
              nested(0), cache(remember), populated(remember), stagingTried(false), generation(0), cutoffs(0)
        {
            if (parent) parent->invalidate();
            current() = this;
            invalidate();
            if (totals) { ++totals->decisions; start = clock(); }
        }
        ~Frame()
        {
            if (totals)
            {
                const long long elapsed = clock()-start;
                totals->ticks += elapsed-nested;
                if (parent) parent->nested += elapsed;
            }
            current() = parent;
        }
        void invalidate()
        {
            ++generation;
            for (int i=0;i<4;++i) retreatMiss[i]=-1;
            if (populated) for (int i=0; i<128; ++i) failed[i].plot = 0;
            populated=false;
        }
    };

    // Local reachable sets also exist outside a decision and with the
    // optional path and sector caches disabled. Keep a cheap change stamp.
    inline unsigned long long& reachRevision() { static unsigned long long value = 0; return value; }
    inline void invalidate() { ++reachRevision(); if (current()) current()->invalidate(); }
    inline Totals* totals() { return current() ? current()->totals : 0; }
    inline void request() { if (totals()) ++totals()->calls; }
    inline void cutoff()
    {
        if (totals()) ++totals()->cutoffs;
        if (current()) ++current()->cutoffs;
    }
    inline bool defer(const void* actor)
    {
        return totals() && current()->actor==actor && totals()->exhausted();
    }
    struct Section
    {
        Totals* t;
        const char* name;
        long long start;
        explicit Section(const char* label) : t(totals()), name(label),
            start(t ? current()->clock()-current()->nested : 0) {}
        ~Section()
        {
            if (!t) return;
            const long long elapsed=current()->clock()-current()->nested-start;
            if (elapsed>t->longest) { t->longest=elapsed; t->section=name; }
        }
    };

    template<class Unit, class Plot>
    bool probe(Unit& unit, Plot* plot, int flags, int* turns, int limit)
    {
        Frame* f=current();
        if (!f || !f->cache || f->actor!=&unit)
            return unit.generatePath(plot,flags,true,turns,limit);
        const unsigned key=(unsigned)plot->getX()*31u + plot->getY() + 67u*flags + 13u*limit;
        Failure& slot=f->failed[key%128];
        if (slot.plot==plot && slot.flags==flags && slot.limit==limit)
        {
            if (f->totals) ++f->totals->hits;
            return false;
        }
        const unsigned before=f->generation, cutoffs=f->cutoffs;
        if (unit.generatePath(plot,flags,true,turns,limit)) return true;
        if (before==f->generation && cutoffs==f->cutoffs)
        {
            f->populated=true;
            slot.plot=plot; slot.flags=flags; slot.limit=limit;
        }
        return false;
    }

    Totals* planning(int owner);
    long long now();
    void stalled(int owner, int group);
    void round(int turn);
    void clear();
}
