// Included by CvGameCoreUtils.cpp.
#include <algorithm>
#include <climits>
#include <map>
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
    static int indexOf(const CvPlot& p) { return GC.getMap().plotNum(p.getX(),p.getY()); }

    Finder::Finder(Kind mode, const CvPlot* origin, int id, int allowedTeam, const CvMap* map)
        : grid(map ? *map : GC.getMap()), kind(mode), start(origin), key(id), allowed(allowedTeam), work(NULL), water(false) {}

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
        if (kind == Routes) return validWorkerRoute((PlayerTypes)key, &to, grid.plotNum(to.getX(), to.getY()));
        if (kind == Borders)
            return to.getTeam() == GET_PLAYER((PlayerTypes)key).getTeam()
                && (water ? to.isWater() || to.isActsAsCity() : !to.isWater());
        if (kind == Areas) return from.isWater() == to.isWater();
        if (kind == Irrigation) return to.isPotentialIrrigation();
        if (kind == Steps || kind == Region)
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
        const bool cardinal = kind == Areas && p.isWater();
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
        if (!work || (kind == Borders && water != goal.isWater()))
        {
            water = goal.isWater();
            begin();
        }
        const int end = grid.plotNum(goal.getX(), goal.getY());
        while (work->distance[end]<0 && work->head<work->visited.size())
            expand(work->visited[work->head++]);
        return work->distance[end]>=0;
    }
    int Finder::distanceWithin(const CvPlot& goal, int limit)
    {
        FAssert(kind==Steps);
        if (!work) begin();
        const int end = grid.plotNum(goal.getX(), goal.getY());
        while (work->distance[end]<0 && work->head<work->visited.size()
               && work->distance[work->visited[work->head]]<limit)
            expand(work->visited[work->head++]);
        const int d = work->distance[end];
        return d<=limit ? d : -1;
    }

    const std::vector<int>& Finder::flood()
    {
        begin();
        while (work->head<work->visited.size()) expand(work->visited[work->head++]);
        return work->visited;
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

    // A row stores distances only to previously registered city plots.
    // Bound the triangular table to under 1 MiB of distance data.
    enum { maxCityPlots = 1024, unknownDistance = USHRT_MAX, unreachable = USHRT_MAX-1 };
    typedef std::vector<unsigned short> CityRow;
    static std::map<int, CityRow> cityRows;
    // Map teardown can run outside the lifetime of static STL objects.
    // Defer clearing to the next query and never use a different map's rows.
    static volatile LONG topology = 0;
    static volatile LONG cacheBusy = 0;
    static LONG cachedTopology = 0;
    static const CvMap* cachedMap = NULL;
    long stepRevision() { return topology; }
    void clearStepDistances() { InterlockedIncrement(&topology); }
    struct CityAccess
    {
        ~CityAccess() { InterlockedExchange(&cacheBusy, 0); }
    };

    static CityRow* cityRow(int plot)
    {
        std::map<int, CityRow>::iterator it = cityRows.find(plot);
        if (it!=cityRows.end()) return &it->second;
        const size_t slot = cityRows.size();
        if (slot>=maxCityPlots) return NULL;
        CityRow& row = cityRows[plot];
        row.assign(slot, unknownDistance);
        return &row;
    }

    int cityDistance(const CvPlot& from, const CvPlot& to)
    {
        if (&from==&to) return 0;
        if (from.area()!=to.area()) return -1;
        // Step validation checks entry only. An impassable start can exit.
        if (from.isImpassable() || to.isImpassable())
            return Finder(Steps,&from).distance(to);
        if (InterlockedCompareExchange(&cacheBusy, 1, 0))
            return Finder(Steps,&from).distance(to);
        CityAccess access;
        const LONG version = topology;
        if (cachedTopology != version || cachedMap != &GC.getMap())
        {
            cityRows.clear();
            cachedTopology = version;
            cachedMap = &GC.getMap();
        }
        CityRow* a = cityRow(indexOf(from));
        CityRow* b = cityRow(indexOf(to));
        if (!a || !b) return Finder(Steps,&from).distance(to);
        if (a==b) return 0;
        if (a->size()<b->size()) std::swap(a,b);
        unsigned short& cell = (*a)[b->size()];
        if (cell!=unknownDistance) return cell==unreachable ? -1 : (int)cell;
        const int d = Finder(Steps,&from).distance(to);
        if (d<unreachable) cell = (unsigned short)(d<0 ? unreachable : d);
        return d;
    }

    void irrigate(const CvPlot& origin, bool add)
    {
        Finder finder(Irrigation,&origin);
        const std::vector<int>& plots = finder.flood();
        // When a supply is cut the same traversal can also clear the dry region.
        if (!add)
            for (size_t i=0; i<plots.size(); ++i)
                if (GC.getMap().plotByIndex(plots[i])->isFreshWater()) return;
        for (size_t i=0; i<plots.size(); ++i)
            GC.getMap().plotByIndex(plots[i])->setIrrigated(add);
    }
}
