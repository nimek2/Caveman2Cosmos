#pragma once

#include <algorithm>
#include <map>
#include <set>
#include "TenderLandHops.h"

namespace ContractPathSearch
{
    enum Result { REACHABLE, NO_PATH, DEFERRED };

    // A broker belongs to one player. Orders use the regular pathfinder.
    class Budget
    {
        enum { NORMAL_NODES = 16000, URGENT_RESERVE = 8000,
               NORMAL_PROBE = 1024, URGENT_PROBE = 4096 };
        int m_turn, m_normal, m_reserve, m_fields, m_urgentFields;
        bool m_retryPassPending;
        std::set<int> m_deferredRequests, m_retries;
    public:
        Budget() : m_turn(-1), m_normal(0), m_reserve(0), m_fields(0), m_urgentFields(0), m_retryPassPending(false) {}

        bool beginTurn(int turn)
        {
            if (turn == m_turn) return false;
            m_turn = turn;
            m_normal = NORMAL_NODES;
            m_reserve = URGENT_RESERVE;
            m_fields = 48;
            m_urgentFields = 16;
            m_retries.clear();
            m_retries.swap(m_deferredRequests);
            m_retryPassPending = !m_retries.empty();
            return true;
        }
        int allowance(bool urgent, bool retry = false) const
        {
            const int limit = urgent ? (retry ? 8192 : URGENT_PROBE) : (retry ? 4096 : NORMAL_PROBE);
            return std::min(limit, urgent ? m_normal + m_reserve : m_normal);
        }
        void spend(int nodes)
        {
            nodes = std::max(1, nodes);
            const int ordinary = std::min(m_normal, nodes);
            m_normal -= ordinary;
            m_reserve -= nodes - ordinary;
        }
        bool takeField(bool urgent)
        {
            if (m_fields > 0) { --m_fields; return true; }
            if (urgent && m_urgentFields > 0) { --m_urgentFields; return true; }
            return false;
        }
        void defer(int request) { m_deferredRequests.insert(request); }
        bool retry(int request) const { return m_retries.count(request) != 0; }
        // Reopen previous advertisers once. New advertisers can still use the
        // higher retry allowance on the same request later this turn.
        bool retryPassPending() const { return m_retryPassPending; }
        bool retryPending(int request) const { return m_retryPassPending && retry(request); }
        void completeRetryPass() { m_retryPassPending = false; }
    };

    // Shared only while candidate selection is read-only. Group IDs are
    // player-local, and all probes use the group's actual origin.
    class Phase
    {
        struct Key
        {
            int map, group, origin, target, flags, turns;
            bool operator<(const Key& other) const
            {
                if (map != other.map) return map < other.map;
                if (group != other.group) return group < other.group;
                if (origin != other.origin) return origin < other.origin;
                if (target != other.target) return target < other.target;
                if (flags != other.flags) return flags < other.flags;
                return turns < other.turns;
            }
        };
        struct Attempt
        {
            Result result;
            int limit;
            Attempt(Result r, int n) : result(r), limit(n) {}
        };
        std::map<Key, Attempt> m_probes;
        typedef std::pair<std::pair<int, int>, std::pair<int, int> > FieldKey;
        typedef std::map<FieldKey, TenderLandHops> Fields;
        Fields m_fields;
    public:
        void clear() { m_probes.clear(); m_fields.clear(); }

        template<class Graph>
        const TenderLandHops* field(const Graph& graph, int map, int target, int flags, int baseMoves,
            Budget& budget, bool urgent)
        {
            const FieldKey key(std::make_pair(map, target), std::make_pair(flags, baseMoves));
            Fields::iterator found = m_fields.find(key);
            if (found != m_fields.end()) return &found->second;
            if (!budget.takeField(urgent)) return NULL;
            TenderLandHops& fresh = m_fields[key];
            fresh.build(graph, target, 1024, true);
            return &fresh;
        }

        template<class Probe>
        Result probe(int map, int group, int origin, int target, int flags, int turns,
            Budget& budget, bool urgent, bool retry, Probe& search)
        {
            const Key key = {map, group, origin, target, flags, turns};
            const int allowance = budget.allowance(urgent, retry);
            std::map<Key, Attempt>::iterator found = m_probes.find(key);
            if (found != m_probes.end())
            {
                // An urgent request can spend more on an unfinished search.
                if (found->second.result != DEFERRED || !urgent || allowance <= found->second.limit)
                    return found->second.result;
            }
            if (!allowance) return DEFERRED;
            int nodes = 0;
            const bool reachable = search(allowance, nodes);
            budget.spend(nodes);
            const Result result = reachable ? REACHABLE : nodes >= allowance ? DEFERRED : NO_PATH;
            if (found != m_probes.end()) found->second = Attempt(result, allowance);
            else m_probes.insert(std::make_pair(key, Attempt(result, allowance)));
            return result;
        }
    };
}
