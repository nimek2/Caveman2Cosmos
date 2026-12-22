#pragma once
#include <vector>

// Reverse road distances are shared by groups heading for the same city.
// They only suggest a corridor. The live group must still path through it.
class StagingRoadGuides
{
    struct Search
    {
        int city, owner, turn;
        unsigned __int64 revision;
        std::vector<short> distance;
        std::vector<int> queue;
        size_t head;
        Search() : city(-1), owner(-1), turn(-1), revision(0), head(0) {}
    };
    enum { SLOTS = 8, LIMIT = 2048 };
    Search searches[SLOTS];

public:
    void clear()
    {
        for (int i = 0; i < SLOTS; ++i) searches[i].city = -1;
    }

    template<class Graph>
    bool build(const Graph& graph, int turn, unsigned __int64 revision, int from, int city,
               std::vector<int>& guide)
    {
        if (!graph.road(from) || !graph.road(city)) return false;
        // Bound retained distance tables on very large maps.
        const int slots = std::max(1, std::min((int)SLOTS, 1048576 / graph.size()));
        Search& s = searches[city % slots];
        if (s.city != city || s.owner != graph.owner || s.turn != turn ||
            s.revision != revision || (int)s.distance.size() != graph.size())
        {
            s.city = city;
            s.owner = graph.owner;
            s.turn = turn;
            s.revision = revision;
            s.distance.assign(graph.size(), (short)-1);
            s.distance[city] = 0;
            s.queue.clear();
            s.queue.push_back(city);
            s.head = 0;
        }

        // Finish each expansion so the next origin can resume at the frontier.
        while (s.distance[from] < 0 && s.head < s.queue.size() && s.head < LIMIT)
        {
            const int p = s.queue[s.head++];
            for (int d = 0; d < 8; ++d)
            {
                const int n = graph.neighbor(p, d);
                if (n < 0 || s.distance[n] != -1) continue;
                if (!graph.road(n)) { s.distance[n] = -2; continue; }
                s.distance[n] = (short)(s.distance[p] + 1);
                s.queue.push_back(n);
            }
        }
        if (s.distance[from] < 0) return false;

        // Walk downhill in the original forward BFS tie order.
        guide.push_back(from);
        while (from != city)
        {
            int next = -1;
            for (int d = 0; d < 8; ++d)
            {
                const int n = graph.neighbor(from, d);
                if (n >= 0 && s.distance[n] == s.distance[from] - 1 && graph.road(n))
                {
                    next = n;
                    break;
                }
            }
            if (next < 0) return false;
            guide.push_back(next);
            from = next;
        }
        return true;
    }
};
