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
        bool busy;
        Workspace() : head(0), busy(false) {}
        void clear()
        {
            for (size_t i=0; i<visited.size(); ++i) distance[visited[i]] = -1;
            visited.clear();
            open.clear();
            head = 0;
        }
    };
    static Workspace scratch;
    static int indexOf(const CvPlot& p) { return GC.getMap().plotNum(p.getX(),p.getY()); }

    Finder::Finder(Kind mode, const CvPlot* origin, int id, int allowedTeam)
        : kind(mode), start(origin), key(id), allowed(allowedTeam), work(NULL), water(false) {}

    Finder::~Finder()
    {
        if (work == &scratch)
        {
            work->clear();
            work->busy = false;
        }
        else delete work;
    }
    void Finder::begin()
    {
        // setArea can trigger another search while the outer list is in use.
        if (!work)
        {
            work = scratch.busy ? new Workspace : &scratch;
            work->busy = true;
            work->distance.resize(GC.getMap().numPlots(), -1);
        }
        else work->clear();
        const int root = indexOf(*start);
        work->visited.push_back(root);
        work->distance[root] = 0;
    }

    bool Finder::valid(const CvPlot& from, const CvPlot& to) const
    {
        switch (kind)
        {
        case Areas: return from.isWater() == to.isWater();
        case Irrigation: return to.isPotentialIrrigation();
        case Routes:
            return (!to.isOwned() || to.getTeam()==GET_PLAYER((PlayerTypes)key).getTeam())
                && to.getRouteType()==GET_PLAYER((PlayerTypes)key).getBestRoute(&to);
        case Borders:
            return to.getTeam()==GET_PLAYER((PlayerTypes)key).getTeam()
                && (water ? to.isWater() || to.isActsAsCity() : !to.isWater());
        case TradeGroup:
        {
            const PlayerTypes player = (PlayerTypes)key;
            const TeamTypes team = GET_PLAYER(player).getTeam();
            return from.getPlotGroup(player)==to.getPlotGroup(player) && to.isTradeNetwork(team)
                && to.isTradeNetworkConnected(&from,team);
        }
        default: break;
        }
        // Match stepValid and teamStepValid, including their different passability rules.
        if (from.area()!=to.area()) return false;
        if (from.isWater() && to.isWater()
            && !GC.getMap().plot(from.getX(),to.getY())->isWater()
            && !GC.getMap().plot(to.getX(),from.getY())->isWater()) return false;
        if (kind!=TeamSteps) return !to.isImpassable() && indexOf(to)!=key;
        const TeamTypes owner = to.getTeam();
        if (owner==NO_TEAM || owner==allowed) return true;
        const CvTeamAI& team = GET_TEAM((TeamTypes)key);
        return team.isFriendlyTerritory(owner) || team.AI_getWarPlan(owner)!=NO_WARPLAN
            || team.isOpenBorders(owner);
    }

    void Finder::expand(int id)
    {
        const CvPlot& p = *GC.getMap().plotByIndex(id);
        // The cardinal-only restriction in FAStar applies only to water areas.
        CvPlot::adjacent_range neighbors = kind==Areas && p.isWater()
            ? p.cardinalDirectionAdjacent() : p.adjacent();
        foreach_(const CvPlot* q, neighbors)
        {
            const int next = indexOf(*q);
            if (work->distance[next]>=0 || !valid(p,*q)) continue;
            work->distance[next] = work->distance[id]+1;
            work->visited.push_back(next);
        }
    }
    bool Finder::reaches(const CvPlot& goal)
    {
        if (kind==TeamSteps && start->area()!=goal.area()) return false;
        if (!work || (kind==Borders && water!=goal.isWater()))
        {
            water = goal.isWater();
            begin();
        }
        const int end = indexOf(goal);
        while (work->distance[end]<0 && work->head<work->visited.size())
            expand(work->visited[work->head++]);
        return work->distance[end]>=0;
    }
    int Finder::distanceWithin(const CvPlot& goal, int limit)
    {
        FAssert(kind==Steps);
        if (!work) begin();
        const int end = indexOf(goal);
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
        if (start->area()!=goal.area()) return -1;
        begin();
        const int root = indexOf(*start), end = indexOf(goal);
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
                        path->push_back(GC.getMap().plotByIndex(i));
                        if (i==root) break;
                    }
                }
                return best.cost;
            }
            const CvPlot& p = *GC.getMap().plotByIndex(best.id);
            foreach_(const CvPlot* q, p.adjacent())
            {
                const int next = indexOf(*q);
                int& cost = work->distance[next];
                if ((cost>=0 && cost<=best.cost+1) || !valid(p,*q)) continue;
                if (cost<0) work->visited.push_back(next);
                cost = best.cost+1;
                if (path) work->parent[next] = best.id;
                work->open.push_back(Candidate(next,cost,stepDistance(q->getX(),q->getY(),goal.getX(),goal.getY())));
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
    void clearStepDistances() { cityRows.clear(); }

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

    StepPath::StepPath(const CvPlot& from, const CvPlot& to, bool resetFirst) : legacy(NULL), cursor(0)
    {
        if (enabled)
        {
            Finder(Steps,&from).distance(to,&reversePath);
            return;
        }
        FAStar& finder = GC.getStepFinder();
        if (resetFirst) gDLL->getFAStarIFace()->ForceReset(&finder);
        if (gDLL->getFAStarIFace()->GeneratePath(&finder,from.getX(),from.getY(),to.getX(),to.getY(),false,-1,true))
            legacy = gDLL->getFAStarIFace()->GetLastNode(&finder);
    }
    int StepPath::length() const
    {
        return legacy ? legacy->m_iData1 : (int)reversePath.size()-1;
    }
    CvPlot* StepPath::current() const
    {
        if (legacy) return GC.getMap().plotSorenINLINE(legacy->m_iX,legacy->m_iY);
        return cursor<(int)reversePath.size() ? reversePath[cursor] : NULL;
    }
    const CvPlot* StepPath::towardGoal() const
    {
        if (legacy)
        {
            const FAStarNode* prev = legacy->m_pPrev;
            return prev ? GC.getMap().plotSorenINLINE(prev->m_iX,prev->m_iY) : NULL;
        }
        return cursor>0 ? reversePath[cursor-1] : NULL;
    }
    void StepPath::advance()
    {
        if (legacy) legacy = legacy->m_pParent;
        else ++cursor;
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
