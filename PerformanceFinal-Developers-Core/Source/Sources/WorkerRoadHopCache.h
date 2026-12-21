#pragma once
#include "TenderLandHops.h"

namespace WorkerRoadHops
{
    inline unsigned __int64& generation()
    {
        static unsigned __int64 value = 1;
        return value;
    }

    inline void invalidate() { ++generation(); }

    class Cache
    {
        enum { SLOTS = 32 };
        struct Entry
        {
            unsigned __int64 revision, network;
            int map, team, origin, moves, denominator, budget;
            TenderLandHops hops;
            Entry() : revision(0), network(0), map(-1), team(-1), origin(-1), moves(0), denominator(0), budget(0) {}
        };
        Entry m_entries[SLOTS];

    public:
        void clear()
        {
            for (int i = 0; i < SLOTS; ++i) m_entries[i] = Entry();
        }

        template<class Geometry>
        const TenderLandHops& get(const Geometry& geometry, int map, int team, int origin, int moves,
            unsigned __int64 network, int budget = 96)
        {
            const unsigned int hash = (unsigned int)origin ^ ((unsigned int)origin >> 5)
                ^ ((unsigned int)map * 7u) ^ ((unsigned int)team * 11u) ^ ((unsigned int)moves * 17u)
                ^ ((unsigned int)budget * 23u) ^ ((unsigned int)budget >> 5);
            Entry& entry = m_entries[hash & (SLOTS - 1)];
            const unsigned __int64 revision = generation();
            if (entry.revision != revision || entry.network != network || entry.map != map || entry.team != team
                || entry.origin != origin || entry.moves != moves || entry.denominator != geometry.localCost()
                || entry.budget != budget)
            {
                entry.hops.build(geometry, origin, budget);
                entry.revision = revision;
                entry.network = network;
                entry.map = map;
                entry.team = team;
                entry.origin = origin;
                entry.moves = moves;
                entry.denominator = geometry.localCost();
                entry.budget = budget;
            }
            return entry.hops;
        }
    };

    inline Cache& shared()
    {
        static Cache cache;
        return cache;
    }
}
