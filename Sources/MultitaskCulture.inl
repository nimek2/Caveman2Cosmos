// Immutable inputs match CvCity::cultureDistanceInputs. Keep the actual
// ownership changes and all notifications in the original city order.
namespace Multitask
{
    struct Culture : Batch
    {
        struct Cell
        {
            int tile, distance, next[4], penalty[4], count;
            bool fixed;
        };
        struct District
        {
            int owner, id, center, visits, slot;
            std::vector<int> inputs;
            std::vector<Cell> cells;
        };
        std::vector<District> jobs;
        std::vector<int> byPlot;
        bool ready;

        void prepare()
        {
            ready = false;
            if (!atLeast(9) || pressure.towns.empty() || grid.links.empty()
                || !GC.getGame().isOption(GAMEOPTION_CULTURE_REALISTIC_SPREAD)) return;
            MT_SCOPE(cultureBatch);
            const CvMap& map = GC.getMap();
            byPlot.assign(map.numPlots(),-1);
            std::vector<int> indices(map.numPlots(),-1);
            std::vector<CvCity::CultureTileInput> snapshot;
            if (fluidStage(6)) snapshot.resize(map.numPlots());
            jobs.clear();
            jobs.reserve(pressure.towns.size());
            for (size_t t = 0; t < pressure.towns.size(); ++t)
            {
                CvCity* city = map.plotByIndex(pressure.towns[t].plot)->getPlotCity();
                if (!city || city->getCultureLevel() == NO_CULTURELEVEL) continue;
                const int radius = (int)city->getCultureLevel();
                // Irregular ranges and rectangles which wrap onto themselves
                // retain the general workspace, including its zero seeds.
                if (radius < 1 || radius > 16 || 2*radius+1 >= std::min(grid.width,grid.height)
                    || GC.getCultureLevelInfo(city->getCultureLevel()).getLevel() != radius) continue;
                jobs.push_back(District());
                District& job = jobs.back();
                job.owner = city->getOwner(); job.id = city->getID();
                job.center = pressure.towns[t].plot;
                job.visits = 0;
                job.inputs = city->cultureDistanceInputs(radius,snapshot.empty()?NULL:&snapshot[0]);
                const std::vector<int>& v = job.inputs;
                job.cells.reserve((2*radius+1)*(2*radius+1));
                foreach_(const CvPlot* p, city->plot()->rect(radius,radius))
                {
                    Cell c = {};
                    c.tile = map.plotNum(p->getX(),p->getY());
                    const int d = plotDistance(city->getX(),city->getY(),p->getX(),p->getY());
                    c.fixed = !d || d>radius || (v[2] && !v[3] && d==1);
                    c.distance = c.fixed && d<=1 ? d : MAX_INT;
                    indices[c.tile] = (int)job.cells.size();
                    job.cells.push_back(c);
                }
                for (size_t j = 0; j < job.cells.size(); ++j)
                {
                    Cell& c = job.cells[j];
                    if (c.fixed) continue;
                    const CvPlot* p = map.plotByIndex(c.tile);
                    foreach_(const CvPlot* q, p->cardinalDirectionAdjacent())
                    {
                        const int k = indices[map.plotNum(q->getX(),q->getY())];
                        if (k < 0) continue;
                        const bool river = (v[7+3*j] & (1 << directionXY(p,q))) != 0;
                        const bool center = job.cells[k].tile == job.center;
                        int cost = v[5+3*j];
                        if (river) cost += center ? v[4] : 2*(1+v[4]);
                        if (center) cost /= 3;
                        c.next[c.count] = k;
                        c.penalty[c.count++] = 1+std::max(0,cost/(1+v[6+3*j]));
                    }
                }
                for (size_t j = 0; j < job.cells.size(); ++j) indices[job.cells[j].tile] = -1;
                byPlot[job.center] = (int)jobs.size()-1;
            }
            // Only the plot IDs were read while the pressure jobs wrote
            // their own scores. Join before handing the pool to culture.
            finishPressure();
            if (jobs.empty() || !pool.submit(*this,(int)jobs.size())) return;
            ready = pool.join();
#ifdef C2C_PERFORMANCE_PORT_TEST
            for (size_t i=0; ready && i<jobs.size(); ++i)
            {
                MT_ADD(cityFields,1);
                MT_ADD(cityRelaxations,jobs[i].visits);
                if (jobs[i].slot != Pool::LIMIT) MT_ADD(workerCities,1);
            }
#endif
        }

        void run(int index, int slot)
        {
            District& job = jobs[index];
            job.slot = slot;
            for (int round = 0; round <= 100; ++round)
            {
                bool changed = false;
                for (size_t j = 0; j < job.cells.size(); ++j)
                {
                    Cell& c = job.cells[j];
                    if (c.fixed) continue;
                    for (int i = 0; i < c.count; ++i)
                    {
                        const int d = job.cells[c.next[i]].distance;
                        if (d != MAX_INT && d+c.penalty[i] < c.distance)
                        {
                            c.distance = d+c.penalty[i];
                            changed = true;
                        }
                    }
#ifdef C2C_PERFORMANCE_PORT_TEST
                    ++job.visits;
#endif
                }
                if (!changed) return;
            }
            job.cells.clear(); // non-convergent input, use native recomputation
        }
    };
    static Culture culture;

    void seedCulture(const CvCity& city, const std::vector<int>& inputs, std::map<const CvPlot*,int>& out)
    {
        if (!culture.ready || current != ECONOMY || !atLeast(9) || !out.empty()) return;
        MT_SCOPE(cultureMerge);
        const CvMap& map = GC.getMap();
        const int origin = map.plotIndexIfOwned(city.plot());
        if (origin < 0 || map.numPlots() != (int)culture.byPlot.size() || culture.byPlot[origin]<0) return;
        const Culture::District& job = culture.jobs[culture.byPlot[origin]];
        if (job.id != city.getID() || job.owner != city.getOwner() || job.inputs != inputs || job.cells.empty()) return;
        MT_ADD(cityAccepted,1);
        for (size_t i = 0; i < job.cells.size(); ++i)
            out[map.plotByIndex(job.cells[i].tile)] = job.cells[i].distance;
    }
}
