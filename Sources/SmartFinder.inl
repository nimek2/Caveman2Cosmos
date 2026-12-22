// Included by CvGameCoreUtils.cpp.
#include <algorithm>
namespace SmartPath
{
    struct Candidate
    {
        int id, cost, estimate;
        Candidate(int i, int g, int h) : id(i), cost(g), estimate(g+h) {}
        bool operator<(const Candidate& other) const
        {
            if (estimate != other.estimate) return estimate > other.estimate;
            if (cost != other.cost) return cost < other.cost;
            return id > other.id;
        }
    };
    struct Workspace
    {
        std::vector<int> visited, distance, parent;
        std::vector<Candidate> open;
        size_t head;
        Workspace() : head(0) {}
        void clear()
        {
            for (size_t i=0; i<visited.size(); ++i) distance[visited[i]] = -1;
            visited.clear();
            open.clear();
            head = 0;
        }
    };
    // The simulation and interface can overlap. A nested or concurrent
    // search gets its own workspace until the shared one is released.
    static Workspace scratch;
    static volatile LONG scratchBusy = 0;


    Finder::Finder(Kind mode, const CvPlot* origin, int id, int allowedTeam, const CvMap* map)
        : grid(map ? *map : GC.getMap()), kind(mode), start(origin), key(id), allowed(allowedTeam), work(NULL) {}

    Finder::~Finder()
    {
        if (work == &scratch)
        {
            work->clear();
            InterlockedExchange(&scratchBusy, 0);
        }
        else delete work;
    }
    void Finder::begin()
    {
        // setArea can trigger another search while the outer list is in use.
        if (!work)
        {
            work = InterlockedCompareExchange(&scratchBusy, 1, 0) ? new Workspace : &scratch;
            work->distance.resize(grid.numPlots(), -1);
        }
        else work->clear();
        const int root = grid.plotNum(start->getX(), start->getY());
        work->visited.push_back(root);
        work->distance[root] = 0;
    }

    bool Finder::valid(const CvPlot& from, const CvPlot& to) const
    {
        if (kind == Steps)
        {
            if (grid.plotNum(to.getX(), to.getY()) == key) return false;
            if (&grid == &GC.getMap()) return isLogicalStepPassable(grid, from, to);
            // CvPlot::area() resolves IDs through the active map.
            return !to.isImpassable() && from.getArea() == to.getArea()
                && (!from.isWater() || !to.isWater()
                    || grid.plot(from.getX(), to.getY())->isWater()
                    || grid.plot(to.getX(), from.getY())->isWater());
        }

        // Team movement deliberately follows teamStepValid, including
        // transit rights instead of the ordinary step impassability test.
        if (from.area()!=to.area()) return false;
        if (from.isWater() && to.isWater()
            && !GC.getMap().plot(from.getX(),to.getY())->isWater()
            && !GC.getMap().plot(to.getX(),from.getY())->isWater()) return false;
        const TeamTypes owner = to.getTeam();
        if (owner==NO_TEAM || owner==allowed) return true;
        const CvTeamAI& team = GET_TEAM((TeamTypes)key);
        return team.isFriendlyTerritory(owner) || team.AI_getWarPlan(owner)!=NO_WARPLAN
            || team.isOpenBorders(owner);
    }

    void Finder::expand(int id)
    {
        const CvPlot& p = *grid.plotByIndex(id);
        const bool cardinal = false;
        CvPlot* const* neighbors = grid.cachedPathNeighbors(id);
        // N, NE, E, SE, S, SW, W, NW. Water areas exclude diagonals.
        for (int i = 0; i < NUM_DIRECTION_TYPES; i += cardinal ? 2 : 1)
        {
            const CvPlot* q = neighbors ? neighbors[i] :
                grid.plot(p.getX() + GC.getPlotDirectionX()[i], p.getY() + GC.getPlotDirectionY()[i]);
            if (!q) continue;
            const int next = grid.plotNum(q->getX(), q->getY());
            if (work->distance[next]>=0 || !valid(p,*q)) continue;
            work->distance[next] = work->distance[id]+1;
            work->visited.push_back(next);
        }
    }
    bool Finder::reaches(const CvPlot& goal)
    {
        if (kind==TeamSteps && start->area()!=goal.area()) return false;
        if (!work) begin();
        const int end = grid.plotNum(goal.getX(), goal.getY());
        while (work->distance[end]<0 && work->head<work->visited.size())
            expand(work->visited[work->head++]);
        return work->distance[end]>=0;
    }
    // Single-target step costs are uniform. Use the wrapped step heuristic,
    // and allocate parents only when the caller needs the actual route.
    int Finder::distance(const CvPlot& goal, std::vector<CvPlot*>* path)
    {
        if (path) path->clear();
        if (start->getArea() != goal.getArea()) return -1;
        if (kind == Steps && start != &goal && (goal.isImpassable() || grid.plotNum(goal.getX(), goal.getY()) == key)) return -1;
        begin();
        const int root = grid.plotNum(start->getX(), start->getY()), end = grid.plotNum(goal.getX(), goal.getY());
        if (path) work->parent.resize(work->distance.size());
        work->open.push_back(Candidate(root,0,0));
        while (!work->open.empty())
        {
            std::pop_heap(work->open.begin(),work->open.end());
            const Candidate best = work->open.back();
            work->open.pop_back();
            if (best.cost!=work->distance[best.id]) continue;
            if (best.id==end)
            {
                if (path)
                {
                    for (int i=end; ; i=work->parent[i])
                    {
                        path->push_back(grid.plotByIndex(i));
                        if (i==root) break;
                    }
                }
                return best.cost;
            }
            const CvPlot& p = *grid.plotByIndex(best.id);
            CvPlot* const* neighbors = grid.cachedPathNeighbors(best.id);
            for (int i = 0; i < NUM_DIRECTION_TYPES; ++i)
            {
                const CvPlot* q = neighbors ? neighbors[i] :
                    grid.plot(p.getX() + GC.getPlotDirectionX()[i], p.getY() + GC.getPlotDirectionY()[i]);
                if (!q) continue;
                const int next = grid.plotNum(q->getX(), q->getY());
                int& cost = work->distance[next];
                if ((cost>=0 && cost<=best.cost+1) || !valid(p,*q)) continue;
                if (cost<0) work->visited.push_back(next);
                cost = best.cost+1;
                if (path) work->parent[next] = best.id;
                work->open.push_back(Candidate(next, cost, &grid == &GC.getMap() ? stepDistance(q->getX(),q->getY(),goal.getX(),goal.getY()) : 0));
                std::push_heap(work->open.begin(),work->open.end());
            }
        }
        return -1;
    }
}
