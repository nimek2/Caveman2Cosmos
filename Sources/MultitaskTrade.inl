namespace Multitask
{
    // Inputs are copied after clearing the owner's old partners. World writes
    // are suspended for the batch. Workers rank, the owner reserves in the
    // original source-city order so two cities cannot claim one foreign slot.
    struct TradeBatch : Batch
    {
        struct City
        {
            int x, y, area, team, component, population, modifier, foreign, plot;
        };
        typedef std::pair<int, int> Bid;
        struct Source
        {
            City city;
            std::vector<Bid> bids;
        };
        std::vector<Source> sources;
        std::vector<City> targets;
        int width, height, overseas, population, range, rate;
        bool wrapX, wrapY;
        int owner;
        TradeBatch() : owner(-1) {}

        void run(int id, int)
        {
            Source& s = sources[id];
            const City& a = s.city;
            for (size_t j = 0; j < targets.size(); ++j)
            {
                const City& b = targets[j];
                if (b.component != a.component || a.plot == b.plot) continue;
                int dx = abs(a.x-b.x), dy = abs(a.y-b.y);
                if (wrapX) dx = std::min(dx, width-dx);
                if (wrapY) dy = std::min(dy, height-dy);
                const int distance = std::max(dx,dy) + std::min(dx,dy)/2;
                const int base = std::max(100, std::min(b.population*population, distance*range)*rate/100);
                const int mod = a.modifier + b.modifier + (a.area != b.area ? overseas : 0)
                    + (a.team != b.team ? a.foreign : 0);
                const int value = base*mod/100;
                if (value > 0) s.bids.push_back(Bid(-value, (int)j));
            }
            std::sort(s.bids.begin(), s.bids.end());
        }

        City capture(const CvCity& city, PlayerTypes observer, int modifier) const
        {
            City c;
            c.x = city.getX(); c.y = city.getY(); c.area = city.getArea();
            c.team = city.getTeam(); c.population = city.getPopulation();
            c.modifier = modifier; c.foreign = city.getForeignTradeRouteModifier();
            c.plot = GC.getMap().plotNum(c.x, c.y);
            c.component = 0;
            if (!GC.getIGNORE_PLOT_GROUP_FOR_TRADE_ROUTES())
            {
                const CvPlot* root = TradeNetworkViews::component(observer, city.plot());
                c.component = root ? GC.getMap().plotIndexIfOwned(root) : -1;
            }
            return c;
        }

        void prepare(const CvPlayer& player)
        {
            Measure captureTime(TRADE_CAPTURE);
            const CvMap& map = GC.getMap();
            width = map.getGridWidth(); height = map.getGridHeight();
            wrapX = map.isWrapX(); wrapY = map.isWrapY();
            overseas = GC.getOVERSEAS_TRADE_MODIFIER();
            population = GC.getTHEIR_POPULATION_TRADE_PERCENT();
            range = GC.getWorldInfo(map.getWorldSize()).getTradeProfitPercent();
            rate = GC.getTRADE_PROFIT_PERCENT();
            const PlayerTypes id = player.getID();
            const CvCity* first = NULL;
            foreach_(const CvCity* city, player.cities())
            {
                if (city->isDisorder() || city->isPlundered() || city->isQuarantined() || !city->getTradeRoutes()) continue;
                City c = capture(*city, id, city->totalTradeModifier());
                if (c.component < 0) continue;
                first = city;
                sources.push_back(Source());
                sources.back().city = c;
            }
            if (sources.empty()) return;
            for (int i = 0; i < MAX_PLAYERS; ++i)
            {
                if (!player.canHaveTradeRoutesWith((PlayerTypes)i)) continue;
                const CvPlayer& other = GET_PLAYER((PlayerTypes)i);
                int extra = 0;
                if (other.getTeam() != player.getTeam())
                {
                    extra = player.getForeignTradeRouteModifier() + GET_TEAM(player.getTeam()).getForeignTradeModifier()
                        + first->getPeaceTradeModifier(other.getTeam());
                    for (int k = 0; k < GC.getNumCivicOptionInfos(); ++k)
                    {
                        const CivicTypes civic = player.getCivics((CivicOptionTypes)k);
                        if (civic == other.getCivics((CivicOptionTypes)k))
                            extra += GC.getCivicInfo(civic).getSharedCivicTradeRouteModifier();
                    }
                }
                foreach_(const CvCity* city, other.cities())
                {
                    City c = capture(*city, id, extra);
                    if (c.component >= 0) targets.push_back(c);
                }
            }
            for (size_t i = 0; i < sources.size(); ++i) sources[i].bids.reserve(targets.size());
        }
    };

    Trade::Trade(const CvPlayer& player) : data(NULL)
    {
#ifdef _MOD_FRACTRADE
        if (!atLeast(4) || pool.busy() || player.isNPC() || player.getNumCities() < 2) return;
        // Bound temporary storage in the 32-bit process on very large maps.
        if (GC.getGame().getNumCities() > 1500) return;
        std::auto_ptr<TradeBatch> task(new TradeBatch);
        task->prepare(player);
        if (!task->sources.empty())
        {
            Measure work(TRADE_WAIT);
            count(TRADE_JOBS, (int)task->sources.size());
            count(ROUTE_PAIRS, (int)(task->sources.size()*task->targets.size()));
            if (pool.submit(*task, (int)task->sources.size()) && pool.join())
                task->owner = player.getID();
        }
        data = task.release();
#endif
    }
    Trade::~Trade() { delete data; }

    bool Trade::assign(CvCity& city, std::vector<IDInfo>& slots) const
    {
        if (!data || data->owner != city.getOwner()) return false;
        const int plot = GC.getMap().plotNum(city.getX(), city.getY());
        for (size_t i = 0; i < data->sources.size(); ++i)
        {
            const TradeBatch::Source& s = data->sources[i];
            if (s.city.plot != plot) continue;
            const int limit = std::min(city.getTradeRoutes(), (int)slots.size());
            count(ROUTE_SCORES, (int)s.bids.size());
            int filled = 0;
            for (size_t k = 0; k < s.bids.size() && filled < limit; ++k)
            {
                const TradeBatch::City& target = data->targets[s.bids[k].second];
                CvCity* partner = GC.getMap().plotByIndex(target.plot)->getPlotCity();
                if (!partner || (partner->getTeam() != city.getTeam() && partner->isTradeRoute(city.getOwner()))) continue;
                slots[filled++] = partner->getIDInfo();
            }
            return true;
        }
        return false;
    }
}
