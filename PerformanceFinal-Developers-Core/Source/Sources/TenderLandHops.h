#pragma once

#include <limits.h>
#include <map>
#include <queue>
#include <vector>

// One bounded road distance field per destination, shared by its city bids.
// Costs guide the choice only. Native movement validates the winning offer.
class TenderLandHops
{
    struct Hop
    {
        int cost, next;
        Hop() : cost(INT_MAX), next(-1) {}
    };
    struct Pending
    {
        int cost, plot;
        Pending(int c, int p) : cost(c), plot(p) {}
        bool operator<(const Pending& other) const
        { return cost == other.cost ? plot > other.plot : cost > other.cost; }
    };
    typedef std::map<int, Hop> Hops;
    Hops m_hops;
public:
    enum { LOCAL_STEPS = 3, SEARCH_BUDGET = 512 };

    template<class Graph> void build(const Graph& graph, int target, int budget = SEARCH_BUDGET,
        bool allowOffRoad = false)
    {
        m_hops.clear();
        if (!graph.land(target)) return;
        m_hops[target].cost = 0;
        std::priority_queue<Pending> pending;
        pending.push(Pending(0, target));
        for (int visits = 0; !pending.empty() && visits < budget;)
        {
            const Pending node = pending.top();
            pending.pop();
            if (m_hops.find(node.plot)->second.cost != node.cost) continue;
            ++visits;
            for (int d = 0; d < 8; ++d)
            {
                const int next = graph.neighbor(node.plot, d);
                if (next < 0 || !graph.land(next)) continue;
                const int road = graph.roadCost(next, node.plot);
                if (road == 0 && !allowOffRoad && graph.distance(next, target) > LOCAL_STEPS) continue;
                const int cost = node.cost + (road > 0 ? road : graph.localCost());
                Hop& hop = m_hops[next];
                if (cost >= hop.cost) continue;
                hop.cost = cost;
                hop.next = node.plot;
                pending.push(Pending(cost, next));
            }
        }
    }

    int cost(int plot) const
    {
        const Hops::const_iterator hop = m_hops.find(plot);
        return hop == m_hops.end() ? INT_MAX : hop->second.cost;
    }

    // Append the route toward the target. Positive costs ensure progress.
    void appendGuide(int anchor, std::vector<int>& guide) const
    {
        for (Hops::const_iterator hop = m_hops.find(anchor); hop != m_hops.end(); hop = m_hops.find(hop->second.next))
            guide.push_back(hop->first);
    }
};

template<class Graph> void appendTenderLine(const Graph& graph, int from, int to, std::vector<int>& guide)
{
    guide.push_back(from);
    while (from != to)
    {
        const int distance = graph.distance(from, to);
        int next = -1;
        for (int d = 0; d < 8; ++d)
        {
            const int neighbor = graph.neighbor(from, d);
            if (neighbor >= 0 && graph.distance(neighbor, to) < distance)
            {
                next = neighbor;
                break;
            }
        }
        if (next < 0) break;
        from = next;
        guide.push_back(from);
    }
}
