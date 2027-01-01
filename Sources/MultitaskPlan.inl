#include <bitset>
#include "AI_Defines.h"
#include "CvGameCoreUtils.h"
#include "SmartFinder.h"

namespace Multitask
{
    // Short strategic paths use SmartFinder's Steps rule. A bounded flood
    // serves every nearby destination from a city. Ambiguous misses use the
    // native cache (an unreachable destination has special scoring rules).
    struct Grid
    {
        struct Edges { int next[8], count; };
        int width, height;
        bool wrapX, wrapY;
        long revision;
        std::vector<Edges> links;

        int distance(int a, int b) const
        {
            int dx = abs(a % width - b % width), dy = abs(a / width - b / width);
            if (wrapX) dx = std::min(dx, width - dx);
            if (wrapY) dy = std::min(dy, height - dy);
            return std::max(dx,dy);
        }

        void refresh()
        {
            const CvMap& map = GC.getMap();
            const long epoch = SmartPath::stepRevision();
            if (!links.empty() && epoch == revision && width == map.getGridWidth() && height == map.getGridHeight()) return;
            width = map.getGridWidth(); height = map.getGridHeight();
            wrapX = map.isWrapX(); wrapY = map.isWrapY();
            links.resize(map.numPlots());
            for (int i = 0; i < map.numPlots(); ++i)
            {
                const CvPlot& p = *map.plotByIndex(i);
                Edges& row = links[i];
                row.count = 0;
                foreach_(const CvPlot* q, p.adjacent())
                    if (isLogicalStepPassable(map,p,*q))
                        row.next[row.count++] = map.plotNum(q->getX(),q->getY());
            }
            revision = epoch;
        }
    };
    static Grid grid;

    struct Pressure : Batch
    {
        struct City
        {
            int plot, owner, id, population, area, cities;
            bool hominid;
            int values[MAX_PLAYERS], visits, pairs;
            std::vector<int> unresolved;
        };
        std::vector<City> towns;
        std::vector<int> byPlot;
        // Global new in this DLL can delegate to the game executable.
        // Reserve all worker output and one scratch buffer per execution slot
        // on the simulation thread before publishing the batch.
        std::vector<unsigned char> scratch[Pool::LIMIT+1];
        bool met[MAX_PLAYERS][MAX_PLAYERS];
        bool valid;
        int turn;
        void capture()
        {
            Measure timer(MAP_CAPTURE);
            valid = false;
            towns.clear();
            CvMap& map = GC.getMap();
            if (map.numPlots() > 150000 || GC.getGame().getNumCities() > 1500)
            {
                grid.links.clear();
                return;
            }
            grid.refresh();
            for (int slot = 0; slot <= Pool::LIMIT; ++slot)
                scratch[slot].resize(map.numPlots());
            turn = GC.getGame().getGameTurn();
            byPlot.assign(map.numPlots(), -1);
            for (int i = 0; i < MAX_PLAYERS; ++i)
            {
                const CvPlayer& player = GET_PLAYER((PlayerTypes)i);
                if (!player.isAlive()) continue;
                for (int k = 0; k < MAX_PLAYERS; ++k)
                {
                    const CvPlayer& other = GET_PLAYER((PlayerTypes)k);
                    met[i][k] = other.isAlive() && GET_TEAM(player.getTeam()).isHasMet(other.getTeam());
                }
                foreach_(const CvCity* city, player.cities())
                {
                    City row = {};
                    row.plot = map.plotIndexIfOwned(city->plot());
                    if (row.plot < 0 || !city->area()) continue;
                    row.owner = i;
                    row.id = city->getID();
                    row.area = city->getArea();
                    row.population = city->getPopulation();
                    row.cities = city->area()->getNumCities();
                    row.hominid = city->isHominid();
                    byPlot[row.plot] = (int)towns.size();
                    towns.push_back(row);
                }
            }
            for (size_t i = 0; i < towns.size(); ++i)
                towns[i].unresolved.reserve(towns.size());
        }

        void run(int index, int slot)
        {
            const int radius = DEFAULT_PLAYER_CLOSENESS;
            const int bound = (radius*2+1)*(radius*2+1);
            City& a = towns[index];
            int queue[bound];
            unsigned char depth[bound];
            std::vector<unsigned char>& dist = scratch[slot];
            std::fill(dist.begin(), dist.end(), (unsigned char)255);
            int used = 1;
            queue[0] = a.plot;
            depth[0] = dist[a.plot] = 0;
            for (int i = 0; i < used && depth[i] < radius; ++i)
            {
                const Grid::Edges& row = grid.links[queue[i]];
                for (int j = 0; j < row.count; ++j)
                {
                    const int to = row.next[j];
                    if (dist[to] != 255 || used == bound) continue;
                    queue[used] = to;
                    depth[used++] = dist[to] = depth[i]+1;
                }
            }
            a.visits = used;
            int best[MAX_PLAYERS] = {};
            for (size_t j = 0; j < towns.size(); ++j)
            {
                const City& b = towns[j];
                if (a.plot == b.plot || !met[a.owner][b.owner]) continue;
                ++a.pairs;
                int d = grid.distance(a.plot, b.plot);
                if (a.area != b.area) d = (d+1)/2;
                else if (d <= radius)
                {
                    if (dist[b.plot] == 255) { a.unresolved.push_back(b.plot); continue; }
                    d = dist[b.plot];
                }
                if (d > radius) continue;
                int v = (20+a.population+b.population)*(1+radius-d)/(1+radius);
                v = v*std::min(b.cities,5)/5;
                if (b.cities < 3) v /= 2;
                if (b.hominid) v /= 4;
                a.values[b.owner] += v;
                best[b.owner] = std::max(best[b.owner], v);
            }
            for (int i = 0; i < MAX_PLAYERS; ++i) a.values[i] = best[i]+a.values[i]/4;
        }
    };
    static Pressure pressure;

    static bool pressurePending;
    static void beginPlans()
    {
        pressure.valid = false;
        if (level < 5) return;
        pressure.capture();
        Measure timer(PLANNING);
        pressurePending=pool.submit(pressure,(int)pressure.towns.size());
    }

    static void finishPressure()
    {
        if (!pressurePending) return;
        pressurePending=false;
        Measure timer(PLANNING);
        MT_SCOPE(pressureWait);
        if (!pool.join()) return;
        pressure.valid = true;
        count(FLOODS, (int)pressure.towns.size());
        for (size_t i = 0; i < pressure.towns.size(); ++i)
        {
            count(STEPS, pressure.towns[i].visits);
            count(CITY_PAIRS, pressure.towns[i].pairs);
        }
    }

    bool closeness(const CvCity& city, int range, int* scores)
    {
        if (!atLeast(5) || !pressure.valid || range != DEFAULT_PLAYER_CLOSENESS
            || pressure.turn != GC.getGame().getGameTurn() || grid.revision != SmartPath::stepRevision()) return false;
        const int origin = GC.getMap().plotIndexIfOwned(city.plot());
        if (origin < 0 || origin >= (int)pressure.byPlot.size() || pressure.byPlot[origin] < 0) return false;
        const Pressure::City& row = pressure.towns[pressure.byPlot[origin]];
        if (row.owner != city.getOwner() || row.id != city.getID()) return false;
        for (size_t i = 0; i < row.unresolved.size(); ++i)
        {
            const int d = GC.getMap().calculatePathDistance(city.plot(), GC.getMap().plotByIndex(row.unresolved[i]));
            if (d <= range) return false;
        }
        std::copy(row.values, row.values+MAX_PLAYERS, scores);
        count(PLAN_HITS);
        return true;
    }
}

namespace Multitask
{
    // These are hints, never permissions. Each plan uses only revealed enemy
    // cities and the owner's own units. Groups performing a mission still go
    // through the standard mission, combat, transport and path checks.
    static int queueMarches();
    static void backgroundMarch(int index, int slot);
    static void collectMarches(bool valid);

    static bool separateFronts(int a, int b);

    struct Orders : Batch
    {
        struct Goal
        {
            int plot, owner, city, population, area, defence, assigned, demand;
            bool coastal, road;
            int count, approach[8], cover[8];
        };
        struct Assignment
        {
            int tile, city, slot, build, value, area;
            bool taken;
        };
        struct Contact { int tile, defenders, cover, committed; bool city, home; };
        struct Order
        {
            int origin, id, unit, role, area, goal, owner, city, distance, size, staging, home, task, nearest;
            enum { NEARBY=12 };
            int nearby[NEARBY], n;
            int target, fallback, partner[2], alternate, power;
            bool operator<(const Order& other) const { return origin < other.origin; }
        };
        struct Guard
        {
            int unit, city, strength, minimum, rank;
            bool operator<(const Guard& b) const { return unit<b.unit; }
            static bool strongest(const Guard& a,const Guard& b)
            {
                if (a.city!=b.city) return a.city<b.city;
                if (a.strength!=b.strength) return a.strength>b.strength;
                return a.unit<b.unit;
            }
        };
        struct Rating
        {
            int city, owner, population, damage, value;
        };
        struct Proposals
        {
            std::vector<int> slots;
            // A filtered hint list is still useful to AI_bestCityBuild, but
            // cannot substitute for a complete scan by the job board.
            int completeRadius;
        };
        typedef std::map<int,Proposals> CityProposals;
        struct Empire
        {
#ifdef C2C_PERFORMANCE_PORT_TEST
            int visited, fronts, reserved, candidates, slot;
            __int64 first, last;
#endif
            bool split;
            std::vector<Goal> goals;
            std::vector<Assignment> builds, borders;
            CityProposals proposals;
            std::vector<Guard> guards;
            std::vector<Order> orders;
            std::vector<Contact> contacts;
            std::map<int,int> slots;
            std::map<int,Rating> ratings; // Owner-only, valid for one snapshot.
        } empire[MAX_PC_PLAYERS];
        // Disjoint output ranges. Only read immutable formation attributes
        // across regions. Contact and objective reservations stay per player.
        struct Front { int player, first, end; };
        std::vector<Front> regions;
        static void partners(Empire& e,size_t k)
        {
            Order& o=e.orders[k];
            int merit[2]={};
            for (size_t j=0;j<e.orders.size();++j)
            {
                const Order& other=e.orders[j];
                if (j==k || !other.power || o.area!=other.area ||
                    other.size<o.size || (other.size==o.size && other.unit>o.unit)) continue;
                const int d=grid.distance(o.origin,other.origin);
                if (d>5) continue;
                const int r=other.role==UNITAI_ATTACK_CITY;
                const int score=other.power/(1+d);
                if (score>merit[r]) { merit[r]=score; o.partner[r]=other.unit; }
            }
        }

        std::vector<int> jobs;
        bool submitted, valid;
        int turn;
        enum { RADIUS = 16, CAPACITY = (2*RADIUS+1)*(2*RADIUS+1) };

        void collect()
        {
            MT_SCOPE(snapshotOrders);
            Measure capture(MAP_CAPTURE);
            regions.clear();
            jobs.clear();
            turn = GC.getGame().getGameTurn();
            for (int i = 0; i < MAX_PC_PLAYERS; ++i)
            {
                Empire& e = empire[i];
                e.guards.clear(); e.goals.clear(); e.orders.clear(); e.slots.clear(); e.ratings.clear(); e.builds.clear(); e.borders.clear(); e.proposals.clear();
                const CvPlayer& player = GET_PLAYER((PlayerTypes)i);
                if (!player.isAlive()) continue;
                const bool human=player.isHumanPlayer();
                if (human && (level<9 || i!=GC.getGame().getActivePlayer())) continue;
                for (int j = 0; j < MAX_PC_PLAYERS; ++j)
                {
                    const CvPlayer& other = GET_PLAYER((PlayerTypes)j);
                    if (!other.isAlive() || (i != j && (human || !atWar(player.getTeam(), other.getTeam())))) continue;
                    foreach_(const CvCity* city, other.cities())
                    {
                        if (i != j && !city->plot()->isRevealed(player.getTeam(), false)) continue;
                        Goal g = {};
                        g.plot = GC.getMap().plotIndexIfOwned(city->plot());
                        if (g.plot < 0) continue;
                        g.owner = j;
                        g.city = city->getID();
                        g.population = i == j || city->isVisible(player.getTeam(), false) ? city->getPopulation() : 1;
                        g.area = city->getArea();
                        g.assigned = 0;
                    g.defence = i != j && city->isVisible(player.getTeam(),false)
                        ? std::max(0,city->getDefenseModifier(false)-city->getDefenseDamage()) : 0;
                    g.coastal = city->plot()->isCoastalLand();
                        g.road = i == j && city->getNumWorkers() <= 2 && !city->isConnectedToCapital();
                        if (level >= 9 && i != j)
                        {
                            foreach_(const CvPlot* q, city->plot()->adjacent())
                            {
                                if (!q->isVisible(player.getTeam(),false) || q->getArea()!=g.area) continue;
                                const int index = GC.getMap().plotIndexIfOwned(q);
                                if (index < 0) continue;
                                int score = std::max(0,q->defenseModifier(player.getTeam(),false)+100);
                                if (!q->isRiverCrossing(directionXY(q,city->plot())))
                                    score -= 12*GC.getRIVER_ATTACK_MODIFIER();
                                if (q->getTeam()==NO_TEAM || !atWar(player.getTeam(),q->getTeam())) score+=100;
                                g.cover[g.count]=score;
                                g.approach[g.count++]=index;
                            }
                        }
                        if (human && fluidStage(2))
                        {
                            const int need=city->AI_getWorkersNeeded(), have=city->getNumWorkers();
                            g.demand=(10*std::max(0,need-have)+need)*(need+1)*100/(have+1);
                            if (city->isCapital()) g.demand*=2;
                        }
                        e.goals.push_back(g);
                        if (level>=9 && i==j)
                        {
                            Proposals& proposals=e.proposals[city->getID()];
                            proposals.completeRadius=city->getNumCityPlots();
                            const bool safe=player.isOption(PLAYEROPTION_SAFE_AUTOMATION);
                            for (int slot=0;slot<city->getNumCityPlots();++slot)
                            {
                                const int value=city->AI_getBestBuildValue(slot);
                                if (value<=0 || city->AI_getBestBuild(slot)==NO_BUILD) continue;
                                const CvPlot* tile=plotCity(city->getX(),city->getY(),slot);
                                if (!tile || tile->getWorkingCity()!=city ||
                                    (safe && tile->getImprovementType()!=NO_IMPROVEMENT &&
                                     tile->getImprovementType()!=GC.getIMPROVEMENT_CITY_RUINS()))
                                {
                                    proposals.completeRadius=-1;
                                    continue;
                                }
                                proposals.slots.push_back(slot);
                                Assignment a={GC.getMap().plotIndexIfOwned(tile),city->getID(),slot,
                                    city->AI_getBestBuild(slot),value,tile->getArea(),false};
                                if (a.tile>=0) e.builds.push_back(a);
                            }
                        }
                    }
                }
                bool scouts=false;
                e.contacts.clear();
                std::set<int> seen;
                foreach_(const CvSelectionGroup* group, player.groups())
                {
                    const CvUnit* head = group->getHeadUnit();
                    if (!head || !head->plot() || head->isCargo()) continue;
                    const int role = head->AI_getUnitAIType();
                    // Never assign manually controlled units or redirect specialised automation.
                    if (human && !((role==UNITAI_WORKER && group->getAutomateType()==AUTOMATE_BUILD)
                        || (role==UNITAI_EXPLORE && group->getAutomateType()==AUTOMATE_EXPLORE))) continue;
                    if (role==UNITAI_CITY_DEFENSE && level>=9 && group->getNumUnits()==1 &&
                        !head->getDamage() && head->getDomainType()==DOMAIN_LAND)
                    {
                        const CvCity* post=head->plot()->getPlotCity();
                        if (post && post->getOwner()==i && head->AI_isCityGarrison(post))
                        {
                            Guard g={head->getID(),post->getID(),head->baseCombatStr(),post->AI_minDefenders(),0};
                            e.guards.push_back(g);
                        }
                        continue;
                    }
                    if (level>=9 && role==UNITAI_EXPLORE && head->getDomainType()==DOMAIN_LAND) scouts=true;
                    else if (role != UNITAI_WORKER && role != UNITAI_ATTACK_CITY && role != UNITAI_ASSAULT_SEA
                        && !(level>=9 && role==UNITAI_ATTACK && head->getDomainType()==DOMAIN_LAND)) continue;
                    Order o = {};
                    o.origin = GC.getMap().plotIndexIfOwned(head->plot());
                    if (o.origin < 0) continue;
                    o.size = group->getNumUnits();
                    o.id = group->getID();
                    o.unit = head->getID();
                    o.area = head->plot()->getArea();
                    o.role = role;
                    o.goal = o.owner = o.city = -1;
                    o.distance = MAX_INT;
                    o.home=o.task=o.staging=-1;
                    o.nearest=MAX_INT;
                    o.target=o.fallback=o.partner[0]=o.partner[1]=o.alternate=-1;
                    if (level>=9 && (role==UNITAI_ATTACK_CITY || role==UNITAI_ATTACK))
                    {
                        o.power=std::max(1,head->baseCombatStr())*std::min(100,o.size);
                        foreach_(const CvPlot* q,head->plot()->rect(3,3))
                        {
                            if (!q->getNumUnits() || !q->isVisible(player.getTeam(),false)
                                || !q->isVisibleEnemyUnit(head)) continue;
                            const int tile=GC.getMap().plotIndexIfOwned(q);
                            if (tile<0 || !seen.insert(tile).second) continue;
                            Contact c={tile,q->getNumVisibleEnemyUnits(head),
                                std::max(0,q->defenseModifier(player.getTeam(),false)),0,
                                q->isCity(false),q->getOwner()==i};
                            e.contacts.push_back(c);
                        }
                    }
                    if (role==UNITAI_WORKER)
                    {
                        const CvCity* home=head->plot()->getPlotCity();
                        if (!home) home=head->plot()->getWorkingCity();
                        if (home && home->getOwner()==i) o.home=home->getID();
                    }
                    e.orders.push_back(o);
                }
                if (scouts)
                {
                    // The existing team frontier is a turn snapshot. Do not
                    // query terrain or owners under the fog for these hints.
                    const std::vector<int>& border=GC.getMap().AI_explorationFrontier(player.getTeam());
                    for (size_t j=0;j<border.size();++j)
                    {
                        const CvPlot* q=GC.getMap().plotByIndex(border[j]);
                        if (!q) continue;
                        Assignment a={border[j],-1,-1,-1,q->isRevealedGoody(player.getTeam())?100:2,
                            q->getArea(),false};
                        e.borders.push_back(a);
                    }
                }
                // Keep a single terrain flood hot for formations sharing a tile.
                if (level >= 9) std::stable_sort(e.orders.begin(),e.orders.end());
                for (int k=0; k<(int)e.orders.size(); ++k) e.slots[e.orders[k].id]=k;
                e.split=fluidStage(3) && !human && e.orders.size()>=16;
                if (e.split)
                {
                    int band=-1;
                    for (int k=0;k<(int)e.orders.size();++k)
                    {
                        if (!e.orders[k].power) continue;
                        const int row=e.orders[k].origin/grid.width/8;
                        if (row!=band)
                        {
                            Front front={i,k,k+1};
                            regions.push_back(front);
                            band=row;
                        }
                        else regions.back().end=k+1;
                    }
                }
                count(ORDERS, (int)e.orders.size());
                count(GOALS, (int)e.goals.size());
                if (!e.orders.empty() || !e.guards.empty()) jobs.push_back(i);
            }
            // Keep a player's reservations private to one job. Prefer distant
            // theatres on neighbouring queue slots. All proposed interactions
            // are still checked by the simulation owner at consumption time.
            for (size_t i = 1; i < jobs.size(); ++i)
            {
                for (size_t j = i; j < jobs.size(); ++j)
                    if (separateFronts(jobs[i-1],jobs[j]))
                    {
                        std::swap(jobs[i],jobs[j]);
                        break;
                    }
            }
        }

        void run(int id, int slot)
        {
            if (id >= (int)jobs.size())
            {
                const int n=id-(int)jobs.size();
                if (n>=(int)regions.size()) backgroundMarch(n-(int)regions.size(),slot);
                else
                {
                    const Front& front=regions[n];
                    Empire& e=empire[front.player];
                    for (int k=front.first;k<front.end;++k)
                        if (e.orders[k].power) partners(e,k);
                }
                return;
            }
            const int player = jobs[id];
            Empire& e = empire[player];
#ifdef C2C_PERFORMANCE_PORT_TEST
            e.first = now();
            e.visited = e.fronts = e.reserved = e.candidates = 0;
            e.slot = slot;
#endif
            // Reserve the core of each garrison, strongest first. A mobile
            // reserve above the minimum still evaluates normal guard posts.
            std::sort(e.guards.begin(),e.guards.end(),Guard::strongest);
            int rank=0;
            for (size_t j=0;j<e.guards.size();++j)
            {
                Guard& g=e.guards[j];
                if (!j || g.city!=e.guards[j-1].city) rank=0;
                g.rank=++rank;
            }
            std::sort(e.guards.begin(),e.guards.end());
            // Scratch used earlier by the city-pressure wave. No other batch
            // can own this slot. Only touch nodes visited by this search.
            std::vector<unsigned char>& distance = pressure.scratch[slot];
            std::fill(distance.begin(),distance.end(),(unsigned char)255);
            int queue[CAPACITY], used=0;
            for (size_t k = 0; k < e.orders.size(); ++k)
            {
                Order& o = e.orders[k];
                if (used && queue[0]!=o.origin)
                {
                    for (int j=0; j<used; ++j) distance[queue[j]]=255;
                    used=0;
                }
                // Private per-empire tactical buffer. Rank two attacks and a
                // rendezvous for each role. The live owner still computes the
                // actual odds, route, and permission to merge or attack.
                if (o.power)
                {
                    int first=0, second=0;
                    Contact* picked=NULL;
                    for (size_t j=0;j<e.contacts.size();++j)
                    {
                        Contact& c=e.contacts[j];
                        const int d=grid.distance(o.origin,c.tile);
                        if (!d || d>4) continue;
                        const int demand=std::max(1,c.defenders);
                        const int risk=std::min(100,demand*10/std::max(1,o.size));
                        const int score=(c.home?200000:100000)/((d+1)*(10+risk+c.cover/10+
                            std::min(50,std::max(0,c.committed-demand))+
                            (c.city && o.role!=UNITAI_ATTACK_CITY ? 12:0)));
                        if (score>first)
                        {
                            second=first; o.fallback=o.target;
                            first=score; o.target=c.tile; picked=&c;
                        }
                        else if (score>second) {second=score; o.fallback=c.tile;}
                    }
                    if (picked) picked->committed+=o.size;
                    if (!e.split) partners(e,k);
                    if (o.role==UNITAI_ATTACK) continue;
                }
                // One writer per empire owns all its reservations. A rejected
                // suggestion on the owner thread never suppresses native AI.
                const bool scout=o.role==UNITAI_EXPLORE;
                if (scout || o.role==UNITAI_WORKER)
                {
                    std::vector<Assignment>& work=scout?e.borders:e.builds;
                    __int64 best=0;
                    for (size_t j=0;j<work.size();++j)
                    {
                        const Assignment& a=work[j];
                        const int d=grid.distance(o.origin,a.tile);
                        if (scout)
                        {
                            o.nearest=std::min(o.nearest,d);
                            // Frontier order is by plot index. Preserve that tie
                            // break and the live search's four-candidate rule.
                            if (d && (o.n<Order::NEARBY || d<grid.distance(o.origin,o.nearby[o.n-1])))
                            {
                                if (o.n<Order::NEARBY) ++o.n;
                                int k=o.n-1;
                                while (k && grid.distance(o.origin,o.nearby[k-1])>d)
                                {
                                    o.nearby[k]=o.nearby[k-1];
                                    --k;
                                }
                                o.nearby[k]=a.tile;
                            }
                        }
                        if (a.taken || a.area!=o.area || (scout && !d)) continue;
                        const __int64 score=(__int64)a.value*(a.city==o.home && !scout?300:100)/(2+d);
                        if (score>best) { best=score; o.task=(int)j; }
                    }
                    if (o.task>=0) work[o.task].taken=true;
                    if (scout) continue;
                }
                int hubs[Order::NEARBY]={};
                int highest = 0, chosen = -1;
                for (size_t j = 0; j < e.goals.size(); ++j)
                {
                    Goal& g = e.goals[j];
                    const bool hub=o.role==UNITAI_WORKER && g.demand>0;
                    if (o.role == UNITAI_WORKER ? !g.road && !hub : g.owner == player) continue;
                    if (o.role == UNITAI_ASSAULT_SEA ? !g.coastal : g.area != o.area) continue;
                    int d = grid.distance(o.origin,g.plot);
                    // A land army can compare every local objective with one
                    // flood. This is a terrain estimate, not entry permission.
                    if (o.role != UNITAI_ASSAULT_SEA && d <= RADIUS)
                    {
                        if (!used)
                        {
                            queue[used++] = o.origin;
                            distance[o.origin] = 0;
                            for (int h=0; h<used && distance[queue[h]]<RADIUS; ++h)
                            {
                                const Grid::Edges& row = grid.links[queue[h]];
                                for (int n=0; n<row.count; ++n)
                                {
                                    const int next = row.next[n];
                                    if (distance[next]!=255 || used==CAPACITY) continue;
                                    distance[next] = distance[queue[h]]+1;
                                    queue[used++] = next;
                                }
                            }
#ifdef C2C_PERFORMANCE_PORT_TEST
                            e.visited+=used;
                            ++e.fronts;
#endif
                        }
                        d = std::min(int(distance[g.plot]),RADIUS+1);
                    }
                    // Reuse the same terrain flood for all crews at this origin.
                    // A hub is only a fallback after actual builds are exhausted.
                    if (hub)
                    {
                        const int merit=g.demand*100/(3+d);
                        if (o.n<Order::NEARBY || merit>hubs[o.n-1])
                        {
                            if (o.n<Order::NEARBY) ++o.n;
                            int j=o.n-1;
                            while (j && hubs[j-1]<merit)
                            {
                                hubs[j]=hubs[j-1];
                                o.nearby[j]=o.nearby[j-1];
                                --j;
                            }
                            hubs[j]=merit;
                            o.nearby[j]=g.city;
                        }
                        if (!g.road) continue;
                    }
                    // Do not send every formation to the same objective.
                    // Additional troops can still reinforce difficult sieges.
                    const int demand = o.role == UNITAI_WORKER ? 1 : 6 + g.population + g.defence/10;
                    const int excess = std::max(0,g.assigned-demand+1);
                    const int score = (10+std::min(20,g.population))*10000/
                        ((2+d)*(10+std::min(20,excess)+std::min(8,g.defence/25)));
#ifdef C2C_PERFORMANCE_PORT_TEST
                    ++e.candidates;
#endif
                    if (score <= highest) continue;
                    highest = score;
                    chosen = (int)j;
                    o.distance = d;
                    o.goal = g.plot;
                    o.owner = g.owner;
                    o.city = g.city;
                }
                if (chosen >= 0) e.goals[chosen].assigned += o.size;
#ifdef C2C_PERFORMANCE_PORT_TEST
                if (chosen >= 0) ++e.reserved;
#endif
                if (chosen>=0 && used && o.role==UNITAI_ATTACK_CITY)
                {
                    const Goal& g=e.goals[chosen];
                    int best=0, backup=0;
                    for (int j=0;j<g.count;++j)
                    {
                        const int tile=g.approach[j], d=distance[tile];
                        if (d>RADIUS) continue;
                        const int score=(g.cover[j]+(d==0?50:0))*1000/(1+d);
                        if (score>best) { backup=best; o.alternate=o.staging; best=score; o.staging=tile; }
                        else if (score>backup) { backup=score; o.alternate=tile; }
                    }
                }
            }
#ifdef C2C_PERFORMANCE_PORT_TEST
            e.last = now();
#endif
        }

        void finish()
        {
            if (!submitted) return;
            Measure timer(WAIT);
            valid = pool.join();
            submitted = false;
            collectMarches(valid);
#ifdef C2C_PERFORMANCE_PORT_TEST
            if (valid && logPath)
            {
                FILE* f = fopen((std::string(logPath)+".empires").c_str(),"a");
                for (size_t i=0; i<jobs.size(); ++i)
                {
                    const Empire& e = empire[jobs[i]];
                    if (jobs[i]==GC.getGame().getActivePlayer() && GET_PLAYER((PlayerTypes)jobs[i]).isHumanPlayer())
                    {
                        MT_ADD(humanPlans,e.orders.size());
                        MT_ADD(humanOptions,e.builds.size());
                        for (size_t j=0;j<e.orders.size();++j)
                            if (e.orders[j].task>=0) MT_ADD(humanAssignments,1);
                    }
                    else MT_ADD(aiEmpires,1);
                    MT_ADD(workOptions,e.builds.size());
                    for (size_t j=0;j<e.orders.size();++j)
                    {
                        const Order& o=e.orders[j];
                        if (o.target>=0) MT_ADD(plannedAttacks,1);
                        if (o.partner[0]>=0 || o.partner[1]>=0) MT_ADD(plannedMerges,1);
                        if (o.alternate>=0) MT_ADD(plannedFlanks,1);
                    }
                    MT_ADD(frontierOptions,e.borders.size());
                    for (size_t k=0;k<e.orders.size();++k)
                        if (e.orders[k].task>=0) MT_ADD(plannedJobs,1);
                    MT_ADD(aiCandidates,e.candidates);
                    MT_ADD(aiFields,e.fronts);
                    MT_ADD(aiVisits,e.visited);
                    MT_ADD(aiReserved,e.reserved);
                    if (e.slot != Pool::LIMIT) MT_ADD(aiOffThread,e.reserved);
                    if (f) fprintf(f,"%d %d %d %d %I64d %I64d\n",turn,jobs[i],e.slot,e.reserved,e.first,e.last);
                }
                if (f) fclose(f);
            }
#endif
        }
    };
    static Orders orders;
    static bool scheduled;

    void duringHumanTurn()
    {
        if (!atLeast(7) || grid.links.empty() || scheduled || current != IDLE) return;
        scheduled = true;
        orders.collect();
        Measure timer(PLANNING);
        // The engine may spend seconds or minutes on the human player.
        // Submit the pending marches with strategic planning. Autoplay uses
        // the same first-consumer barrier and can help drain the queue.
        const int extra = level >= 9 ? queueMarches() : 0;
        MT_ADD(militaryRegions,orders.regions.size());
        orders.submitted = pool.submit(orders, (int)(orders.jobs.size()+orders.regions.size())+extra);
        if (extra && !orders.submitted) collectMarches(false);
        if (level < 9) orders.finish();
    }

    void stopPlanning()
    {
        orders.finish();
        orders.valid = pressure.valid = scheduled = false;
    }

    static const Orders::Order* plan(const CvUnit& unit, bool assignment=false)
    {
        const int player = unit.getOwner();
        if (!atLeast(7) || player < 0 || player >= MAX_PC_PLAYERS || !unit.plot()) return NULL;
        orders.finish();
        if (!orders.valid || orders.turn != GC.getGame().getGameTurn()) return NULL;
        const Orders::Empire& e = orders.empire[player];
        const std::map<int,int>::const_iterator it = e.slots.find(unit.getGroupID());
        if (it == e.slots.end()) return NULL;
        const Orders::Order& o = e.orders[it->second];
        if (o.unit != unit.getID() || o.role != unit.AI_getUnitAIType()
            || !unit.getGroup() || o.size != unit.getGroup()->getNumUnits()
            || o.origin != GC.getMap().plotIndexIfOwned(unit.plot())) return NULL;
        if (unit.isHuman())
        {
            if (!assignment || (o.role==UNITAI_WORKER && unit.getGroup()->getAutomateType()!=AUTOMATE_BUILD)
                || (o.role==UNITAI_EXPLORE && unit.getGroup()->getAutomateType()!=AUTOMATE_EXPLORE)) return NULL;
        }
        if (assignment) return &o;
        if (o.goal<0) return NULL;
        const CvPlot* target = GC.getMap().plotByIndex(o.goal);
        if (!target || !target->getPlotCity() || target->getOwner() != o.owner
            || target->getPlotCity()->getID() != o.city) return NULL;
        if (o.owner != player && (!target->isRevealed(unit.getTeam(), false)
            || !atWar(unit.getTeam(),target->getTeam()))) return NULL;
        return &o;
    }

    bool holdCore(const CvUnit& unit,const CvCity& city)
    {
        MT_SCOPE(guardPlan);
        const int i=unit.getOwner();
        if (i<0 || i>=MAX_PC_PLAYERS || city.getOwner()!=i) return false;
        orders.finish();
        if (!orders.valid || orders.turn!=GC.getGame().getGameTurn()) return false;
        const std::vector<Orders::Guard>& guards=orders.empire[i].guards;
        const Orders::Guard key={unit.getID()};
        const std::vector<Orders::Guard>::const_iterator it=std::lower_bound(guards.begin(),guards.end(),key);
        return it!=guards.end() && it->unit==unit.getID() && it->city==city.getID()
            && it->rank<=it->minimum && it->rank<=city.AI_minDefenders();
    }

    const std::vector<int>* buildSlots(const CvCity& city)
    {
        if (city.getOwner()<0 || city.getOwner()>=MAX_PC_PLAYERS) return NULL;
        orders.finish();
        if (!orders.valid || orders.turn!=GC.getGame().getGameTurn()) return NULL;
        const Orders::Empire& e=orders.empire[city.getOwner()];
        const Orders::CityProposals::const_iterator it=e.proposals.find(city.getID());
        return it==e.proposals.end() ? NULL : &it->second.slots;
    }

    // Only the simulation owner reads this index. Workers receive the
    // separate flat assignment list, so consulting it never waits for them.
    static Orders::Proposals* cityProposals(const CvCity& city)
    {
        if (!atLeast(9) || city.getOwner()<0 || city.getOwner()>=MAX_PC_PLAYERS ||
            orders.turn!=GC.getGame().getGameTurn() || !(orders.valid || orders.submitted)) return NULL;
        Orders::CityProposals& cities=orders.empire[city.getOwner()].proposals;
        const Orders::CityProposals::iterator it=cities.find(city.getID());
        return it==cities.end() ? NULL : &it->second;
    }
    void invalidateJobSlots(const CvCity& city)
    {
        Orders::Proposals* p=cityProposals(city);
        if (p) p->completeRadius=-1;
    }
    const std::vector<int>* jobSlots(const CvCity& city)
    {
        const Orders::Proposals* p=cityProposals(city);
        return p && p->completeRadius==city.getNumCityPlots() ? &p->slots : NULL;
    }

    void workerHubs(const CvUnit& unit,std::vector<int>& cities)
    {
        if (!unit.isHuman() || !fluidStage(2)) return;
        const Orders::Order* o=plan(unit,true);
        if (o && o->role==UNITAI_WORKER) cities.assign(o->nearby,o->nearby+o->n);
    }

    void nearbyFrontier(const CvUnit& unit,std::vector<int>& first)
    {
        const Orders::Order* o=plan(unit,true);
        if (o && o->role==UNITAI_EXPLORE) first.assign(o->nearby,o->nearby+o->n);
    }

    int nearestFrontier(const CvUnit& unit)
    {
        const Orders::Order* o=plan(unit,true);
        return o && o->role==UNITAI_EXPLORE ? o->nearest : 0;
    }

    CvCity* workCity(const CvUnit& unit)
    {
        const Orders::Order* o=plan(unit,true);
        if (!o || o->task<0 || o->role!=UNITAI_WORKER) return NULL;
        return GET_PLAYER(unit.getOwner()).getCity(orders.empire[unit.getOwner()].builds[o->task].city);
    }

    CvPlot* assignment(const CvUnit& unit, const CvCity* city, int& slot)
    {
        const Orders::Order* o=plan(unit,true);
        if (!o || o->task<0 || o->role!=(city?UNITAI_WORKER:UNITAI_EXPLORE)) return NULL;
        const Orders::Empire& e=orders.empire[unit.getOwner()];
        const Orders::Assignment& a=(city?e.builds:e.borders)[o->task];
        if (city && (city->getOwner()!=unit.getOwner() || city->getID()!=a.city ||
            a.slot>=city->getNumCityPlots() || city->AI_getBestBuild(a.slot)!=a.build ||
            city->AI_getBestBuildValue(a.slot)<=0)) return NULL;
        CvPlot* tile=GC.getMap().plotByIndex(a.tile);
        if (unit.isHuman())
        {
            if (!tile || (city && (tile->getWorkingCity()!=city || city->getCityPlotIndex(tile)!=a.slot
                || tile->getOwner()!=unit.getOwner()
                || (GET_PLAYER(unit.getOwner()).isOption(PLAYEROPTION_LEAVE_FORESTS)
                    && tile->getFeatureType()!=NO_FEATURE
                    && GC.getBuildInfo((BuildTypes)a.build).isFeatureRemove(tile->getFeatureType()))))) return NULL;
            MT_ADD(humanHints,1);
        }
        slot=a.slot;
        return tile;
    }

    const CvUnit* partner(const CvUnit& unit,UnitAITypes role)
    {
        if (role!=UNITAI_ATTACK && role!=UNITAI_ATTACK_CITY) return NULL;
        const Orders::Order* o=plan(unit,true);
        if (!o || !o->power) return NULL;
        const int id=o->partner[role==UNITAI_ATTACK_CITY];
        return id<0 ? NULL : GET_PLAYER(unit.getOwner()).getUnit(id);
    }

    void rankAttacks(const CvUnit& unit,std::vector<CvPlot*>& targets)
    {
        if (targets.size()<2) return;
        const Orders::Order* o=plan(unit,true);
        if (!o || o->target<0) return;
        size_t pos=0;
        for (int pass=0;pass<2;++pass)
        {
            const int tile=pass?o->fallback:o->target;
            if (tile<0) continue;
            CvPlot* q=GC.getMap().plotByIndex(tile);
            std::vector<CvPlot*>::iterator it=std::find(targets.begin()+pos,targets.end(),q);
            if (it==targets.end() || !q->isVisibleEnemyUnit(&unit)) continue;
            std::rotate(targets.begin()+pos,it,it+1);
            ++pos;
            MT_ADD(promotedAttacks,1);
        }
    }

    const CvPlot* staging(const CvUnit& unit, const CvCity& goal,bool alternate)
    {
        const Orders::Order* o=plan(unit);
        if (!o || o->staging<0 || o->goal!=GC.getMap().plotIndexIfOwned(goal.plot())) return NULL;
        const int tile=alternate ? o->alternate : o->staging;
        return tile<0 ? NULL : GC.getMap().plotByIndex(tile);
    }

    // Share deterministic strategic ratings only. Distance from each stack,
    // legality, current strength and movement paths remain live.
    int armyRating(const CvUnit& unit, const CvCity& city)
    {
        MT_SCOPE(armyRating);
        const int i=unit.getOwner();
        const int tile=GC.getMap().plotIndexIfOwned(city.plot());
        if (i<0 || i>=MAX_PC_PLAYERS || tile<0 || !orders.valid || orders.turn!=GC.getGame().getGameTurn())
            return GET_PLAYER(unit.getOwner()).AI_targetCityValue(&city,false,false);
        std::map<int,Orders::Rating>& scores=orders.empire[i].ratings;
        const std::map<int,Orders::Rating>::iterator it=scores.find(tile);
        if (it!=scores.end())
        {
            const Orders::Rating& r=it->second;
            if (r.city==city.getID() && r.owner==city.getOwner() &&
                r.population==city.getPopulation() && r.damage==city.getDefenseDamage())
            {
                MT_ADD(ratingHits,1);
                return r.value;
            }
        }
        Orders::Rating r={city.getID(),city.getOwner(),city.getPopulation(),city.getDefenseDamage(),
                          GET_PLAYER(unit.getOwner()).AI_targetCityValue(&city,false,false)};
        scores[tile]=r;
        return r.value;
    }

    const CvCity* objective(const CvUnit& unit)
    {
        Measure timer(APPLY);
        const Orders::Order* o = plan(unit);
        if (!o) { count(PLAN_MISSES); return NULL; }
        count(PLAN_HITS);
        return GC.getMap().plotByIndex(o->goal)->getPlotCity();
    }

    int initiative(const CvSelectionGroup& group)
    {
        Measure timer(APPLY);
        const CvUnit* head = group.getHeadUnit();
        if (!head) return 32;
        const UnitAITypes role = head->AI_getUnitAIType();
        if (role != UNITAI_WORKER && role != UNITAI_ATTACK_CITY && role != UNITAI_ASSAULT_SEA) return 32;
        const Orders::Order* o = plan(*head);
        return o ? std::min(31,o->distance) : 32;
    }

    // Spatial overlap is a scheduling hint only. Legality never depends on
    // this coarse index. Include remote expeditions and mission destinations.
    struct Fronts
    {
        typedef std::bitset<MAX_PC_PLAYERS> Mask;
        std::vector<Mask> blocks;
        Mask neighbours[MAX_PC_PLAYERS];
        int columns, rows;
        enum { SIZE = 6 };

        void mark(int owner, const CvPlot* p)
        {
            if (!p || p->getX() < 0 || p->getY() < 0) return;
            const int x = p->getX()/SIZE, y = p->getY()/SIZE;
            if (x < columns && y < rows) blocks[y*columns+x].set(owner);
        }

        void build()
        {
            Measure timer(MAP_CAPTURE);
            const CvMap& map = GC.getMap();
            columns = (map.getGridWidth()+SIZE-1)/SIZE;
            rows = (map.getGridHeight()+SIZE-1)/SIZE;
            blocks.assign(columns*rows, Mask());
            for (int id = 0; id < MAX_PC_PLAYERS; ++id)
            {
                neighbours[id].reset();
                if (!ready[id]) continue;
                const CvPlayer& player = GET_PLAYER((PlayerTypes)id);
                foreach_(const CvCity* city, player.cities()) mark(id,city->plot());
                foreach_(const CvSelectionGroup* group, player.groups())
                {
                    if (!group->getHeadUnit()) continue;
                    mark(id,group->plot());
                    if (group->AI_getMissionAIType() != NO_MISSIONAI) mark(id,group->AI_getMissionAIPlot());
                }
            }
            for (int y = 0; y < rows; ++y)
            for (int x = 0; x < columns; ++x)
            {
                const Mask& occupants = blocks[y*columns+x];
                if (!occupants.any()) continue;
                Mask overlap;
                for (int dy = -1; dy <= 1; ++dy)
                for (int dx = -1; dx <= 1; ++dx)
                {
                    int a = x + dx, b = y + dy;
                    if (map.isWrapX()) a = (a + columns) % columns;
                    if (map.isWrapY()) b = (b + rows) % rows;
                    if (a >= 0 && b >= 0 && a < columns && b < rows)
                        overlap |= blocks[b*columns+a];
                }
                for (int id = 0; id < MAX_PC_PLAYERS; ++id)
                    if (occupants.test(id)) neighbours[id] |= overlap;
            }
        }
    };
    static Fronts fronts;
    static bool separateFronts(int a, int b)
    {
        return !fronts.blocks.empty() && !fronts.neighbours[a].test(b);
    }

    // Active player retains the normal boundary. Only move a later empire
    // ahead of its peers if no earlier opponent of the same priority is
    // waiting on the same war. An entire remote alliance cannot hold up
    // a direct threat to the human; the wars still run serially.
    // The ready mask doubles as the outstanding movement roster.
    static int dynamicOrder;
    static bool loadedOrder;
    static int planningRound = -1, priorityRound = -1;
    static std::bitset<MAX_PLAYERS> priority, suspended;
    // Keep the presentation request separate from the activation roster:
    // allowing input must never skip a front pass or reset a unit's moves.
    static bool planningRequested;
    static bool attempted, yieldRequested;
    static int unitOwner=-1;
    static std::vector<int> remainingUnits;
    static size_t cursor;

    static void clearUnits()
    {
        unitOwner=-1;
        remainingUnits.clear();
        cursor=0;
    }

    // Only group IDs cross a UI frame. A previous action may destroy a
    // group or change the roster before the next slice reacquires it.
    std::vector<int>& saveUnits(int owner)
    {
        clearUnits();
        unitOwner=owner;
        return remainingUnits;
    }

    // Preserve the normal order of shadow updates, automatic units and
    // queued missions, but let Fluid handle input before any of them.
    void runShadows(CvPlayer& player);
    static bool shadowsPending;
    static std::vector<int> missions;
    static size_t missionIndex;

    static void clearAuto()
    {
        shadowsPending=false;
        missions.clear();
        missionIndex=0;
    }

    bool canRequestPlanning(PlayerTypes owner)
    {
        const CvGame& game=GC.getGame();
        // Scheduling and the human's automatic moves must be identical with either UI mode.
        if (owner!=game.getActivePlayer() || game.isGameMultiPlayer() || game.isSimultaneousTeamTurns()
            || game.isMPOption(MPOPTION_SIMULTANEOUS_TURNS) || game.getCurrentMap()!=MAP_EARTH || game.getElapsedGameTurns()<=0
            || game.getAIAutoPlay(owner)>0 || gDLL->GetAutorun() || gDLL->GetWorldBuilderMode()
            || !getBugOptionBOOL("MainInterface__Multitask",true)) return false;
        return true;
    }

    bool requestPlanning(PlayerTypes owner)
    {
        clearAuto();
        planningRequested=false;
        attempted=yieldRequested=false;
        if (!canRequestPlanning(owner)) return false;
        planningRequested=shadowsPending=true;
        return true;
    }

    bool yieldForInput()
    {
        if (!attempted || !WorldTurn::wantsPlanningFrame()) return false;
        MT_ADD(inputBreaks,1);
        yieldRequested=true;
        return true;
    }

    // Keep IDs rather than EXE selection pointers across simulation slices.
    static int selectedGroup, selectedCity, camera;
    static bool focused;

    static void captureFocus()
    {
        focused=planningRequested && WorldTurn::earlyPlanning() && GC.getGame().getActiveTeam()!=NO_TEAM;
        if (!focused) return;
        CvDLLInterfaceIFaceBase* ui=gDLL->getInterfaceIFace();
        const CvUnit* unit=ui->getHeadSelectedUnit();
        const CvCity* city=ui->getHeadSelectedCity();
        const CvPlot* view=ui->getLookAtPlot();
        selectedGroup=unit && unit->getOwner()==GC.getGame().getActivePlayer() ? unit->getGroupID() : -1;
        selectedCity=city ? GC.getMap().plotIndexIfOwned(city->plot()) : -1;
        camera=view ? GC.getMap().plotIndexIfOwned(view) : -1;
        focused=selectedGroup>=0 || selectedCity>=0 || camera>=0;
    }

    static bool nearFocus(const CvPlot& tile, int index, int radius)
    {
        const CvPlot* center=index>=0 ? GC.getMap().plotByIndex(index) : NULL;
        return center && plotDistance(tile.getX(),tile.getY(),center->getX(),center->getY())<=radius;
    }

    int focusRank(const CvSelectionGroup& group)
    {
        if (!focused || !planningRequested) return 0;
        if (group.getOwner()==GC.getGame().getActivePlayer() && group.getID()==selectedGroup) return 0;
        const CvPlot* tile=group.plot();
        if (!tile || !tile->isVisible(GC.getGame().getActiveTeam(),false)) return 3;
        if (nearFocus(*tile,selectedCity,3)) return 1;
        if (nearFocus(*tile,camera,8)) return 2;
        return 3;
    }

    void prioritizeView(CvPlayer& player, std::vector<int>& ids, size_t first)
    {
        if (!focused || !planningRequested || first>=ids.size() || player.getID()!=GC.getGame().getActivePlayer()) return;
        MT_SCOPE(focusSort);
        std::vector<int> buckets[4];
        for (size_t i=first;i<ids.size();++i)
        {
            const CvSelectionGroup* group=player.getSelectionGroup(ids[i]);
            const int rank=group ? focusRank(*group) : 3;
            buckets[rank].push_back(ids[i]);
        }
        MT_ADD(focusGroups,ids.size()-first);
        MT_ADD(focusNear,buckets[0].size()+buckets[1].size()+buckets[2].size());
        for (int k=0;k<4;++k)
            for (size_t j=0;j<buckets[k].size();++j,++first)
            {
                if (ids[first]!=buckets[k][j]) MT_ADD(focusChanges,1);
                ids[first]=buckets[k][j];
            }
    }

    static bool autoMissions(CvPlayer& player)
    {
        if (missions.empty())
        {
            foreach_(const CvSelectionGroup* group, player.groups())
                missions.push_back(group->getID());
        }
        else MT_ADD(missionResumes,1);
        prioritizeView(player,missions,missionIndex);
        while (missionIndex<missions.size())
        {
            CvSelectionGroup* group=player.getSelectionGroup(missions[missionIndex++]);
            if (group) { MT_ADD(humanMissions,1); group->autoMission(); }
            if (missionIndex<missions.size() && yieldForInput()) return false;
        }
        clearAuto();
        return true;
    }

    bool resumeUnits(CvPlayer& player)
    {
        if (unitOwner!=player.getID()) return false;
        const bool human=player.isHumanPlayer();
        MT_ADD(resumedWaves,1);
        if (human) prioritizeView(player,remainingUnits,cursor);
        else beginWave(unitOwner);
        while (cursor<remainingUnits.size())
        {
            CvSelectionGroup* group=player.getSelectionGroup(remainingUnits[cursor++]);
            if (group && group->AI_update()) { cursor=remainingUnits.size(); break; }
            if (cursor<remainingUnits.size() && yieldForInput()) break;
        }
        if (!human) endWave();
        if (cursor==remainingUnits.size()) clearUnits();
        return true;
    }

    // Suspend only between complete movement waves. Keep one active player
    // and let the ordinary AI loop finish all remaining groups after Fluid.
    static bool frontPass(int id)
    {
        return id>=0 && id<MAX_PLAYERS && priorityRound==GC.getGame().getGameTurn()
            && planningRound!=priorityRound && priority.test(id);
    }

    bool resumeEmpire(int id)
    {
        if (id<0 || id>=MAX_PLAYERS || !suspended.test(id)) return false;
        suspended.reset(id);
        MT_ADD(resumedEmpires,1);
        return true;
    }

    static bool humanTarget(const CvPlot* plot, PlayerTypes owner)
    {
        return plot && (plot->getOwner()==owner || (plot->isUnit() && plot->plotCount(NULL,-1,-1,NULL,owner)>0));
    }

    bool frontGroup(const CvSelectionGroup& group)
    {
        const CvPlayer& human=GET_PLAYER(GC.getGame().getActivePlayer());
        const CvPlot* p=group.plot();
        const CvPlot* goal=group.AI_getMissionAIPlot();
        if (!p || !group.getHeadUnit() || group.AI_isGroupAttack()) return true;
        if (humanTarget(p,human.getID()) || humanTarget(goal,human.getID()) || p->isAdjacentPlayer(human.getID())) return true;
        const TeamTypes team=GET_PLAYER(group.getOwner()).getTeam();
        if (group.getOwner()<MAX_PC_PLAYERS && !atWar(team,human.getTeam())
            && !GET_TEAM(team).AI_isSneakAttackReady(human.getTeam())) return false;
        if (group.getDomainType()==DOMAIN_AIR || p->isVisible(human.getTeam(),false)) return true;
        // Include hidden approaching stacks as well as visible targets.
        const int radius=std::min(12,std::max(3,group.baseMoves()+1));
        foreach_(const CvPlot* q,p->rect(radius,radius))
            if (humanTarget(q,human.getID())) return true;
        return false;
    }

    bool onFront(const CvSelectionGroup& group)
    {
        if (!frontPass(group.getOwner())) return true;
        const bool local=frontGroup(group);
        if (local) MT_ADD(frontGroups,1);
        else MT_ADD(deferredGroups,1);
        return local;
    }

    // The early city UI can open before the local movement pass. Only
    // trust the roster after the actual handoff, including the NPC turns.
    bool movementSettled(const CvUnit& unit)
    {
        const PlayerTypes id=unit.getOwner();
        if (planningRound!=GC.getGame().getGameTurn() || priorityRound!=planningRound || ready[id]) return false;
        // An empire can resume remote groups after completing its local pass.
        // Use the same group predicate as frontComplete for that case.
        if (!suspended.test(id) && !GET_PLAYER(id).isTurnActive()) return true;
        CvSelectionGroup* group=unit.getGroup();
        return group && frontGroup(*group) && !group->AI_isGroupAttack()
            && !group->readyToMove(true) && !group->readyToAuto() && !group->isBusy();
    }

    // A fight or a regroup can leave another local action pending. Finish
    // that empire normally rather than suspending it with a live threat.
    static bool frontComplete(CvPlayer& player)
    {
        foreach_(CvSelectionGroup* group,player.groups())
        {
            if ((group->AI_isGroupAttack() || group->readyToMove(true) || group->readyToAuto()) && frontGroup(*group))
            {
                priority.reset(player.getID());
                return false;
            }
        }
        return true;
    }

    // Resolve the human's wars, shared team, forces along
    // the border, and missions bound for their territory before opening
    // the planning view. The world remains authoritative for every order.
    static void classify(const CvPlayer& human)
    {
        MT_SCOPE(classify);
        priority.reset();
        for (int i=0; i<MAX_PC_PLAYERS; ++i)
        {
            if (!ready[i]) continue;
            const CvPlayer& p = GET_PLAYER((PlayerTypes)i);
            if (p.getTeam()==human.getTeam() || atWar(p.getTeam(),human.getTeam())
                || GET_TEAM(p.getTeam()).AI_isSneakAttackReady(human.getTeam()))
            {
                priority.set(i);
                continue;
            }
            foreach_(const CvSelectionGroup* g,p.groups())
            {
                const CvPlot* here = g->plot();
                const CvPlot* target = g->AI_getMissionAIPlot();
                if (humanTarget(here,human.getID()) || (here && here->isAdjacentPlayer(human.getID()))
                    || humanTarget(target,human.getID()))
                {
                    priority.set(i);
                    break;
                }
            }
        }
        // NPCs have no prepared economy. They still get a native activation,
        // with nearby animals and barbarian attacks resolved before handoff.
        for (int i=MAX_PC_PLAYERS;i<MAX_PLAYERS;++i)
        {
            ready[i]=GET_PLAYER((PlayerTypes)i).isAlive();
            if (ready[i]) priority.set(i);
        }
        MT_ADD(priorityEmpires,priority.count());
    }

    int nextPlayer(int id)
    {
        const int turn = GC.getGame().getGameTurn();
        if (current != IDLE || id < 0 || id >= MAX_PLAYERS
            || (id >= MAX_PC_PLAYERS && priorityRound!=turn)) return -1;
        if (planningRequested && id==GC.getGame().getActivePlayer() && priorityRound!=turn)
        {
            // A mid-turn save has no prepared economy. Only slots after the
            // human still need activation. Keep their normal doTurn calls.
            if (!level)
            {
                loadedOrder=true;
                for (int i=id+1;i<MAX_PC_PLAYERS;++i)
                    ready[i]=GET_PLAYER((PlayerTypes)i).isAlive();
            }
            if (loadedOrder || (dynamicOrder && atLeast(9)))
            {
                classify(GET_PLAYER((PlayerTypes)id));
                priorityRound=turn;
            }
        }
        if (!dynamicOrder && !loadedOrder) return -1;
        Measure timer(OTHER);
        int best = -1, bestCost = -1;
        bool remote = false;
#ifdef C2C_PERFORMANCE_PORT_TEST
        checkpoint(id,priorityRound==turn && priority.test(id));
#endif
        bool urgent=false, waiting=false;
        for (int n = 0; n < MAX_PC_PLAYERS; ++n)
        {
            const int i = (n + turn) % MAX_PC_PLAYERS;
            if (!ready[i]) continue;
            const CvPlayer& p = GET_PLAYER((PlayerTypes)i);
            if (!p.isAlive()) continue;
            const bool important = priorityRound==turn && priority.test(i);
            if (important) waiting=true;
            bool conflict = false;
            for (int j = 0; j < i; ++j)
            {
                if (important && !priority.test(j)) continue;
                if (ready[j] && atWar(p.getTeam(), GET_PLAYER((PlayerTypes)j).getTeam()))
                { conflict = true; break; }
            }
            if (conflict) continue;
            const int cost = p.getNumSelectionGroups() + p.getNumCities()*4;
            const bool independent = id<MAX_PC_PLAYERS && !fronts.blocks.empty() && !fronts.neighbours[id].test(i);
            if ((important && !urgent) || (important == urgent &&
                ((independent && !remote) || (independent == remote && cost > bestCost))))
            {
                best = i;
                bestCost = cost;
                remote = independent;
                urgent = important;
            }
        }
        if (!waiting && priorityRound==turn)
        {
            for (int i=MAX_PC_PLAYERS;i<MAX_PLAYERS;++i)
                if (ready[i] && GET_PLAYER((PlayerTypes)i).isAlive()) return i;
        }
        if (!waiting && suspended.any())
        {
            // Resume the interrupted rosters before untouched empires.
            for (int i=0;i<MAX_PLAYERS;++i)
                if (suspended.test(i) && GET_PLAYER((PlayerTypes)i).isAlive()) { best=i; break; }
        }
        if (best >= 0)
        {
            if (!waiting && priorityRound==turn && planningRound!=turn)
            {
                planningRound = turn;
#ifdef C2C_PERFORMANCE_PORT_TEST
                MT_ADD(remoteAtHandoff,std::count(ready,ready+MAX_PC_PLAYERS,1));
                for (int j=0;j<MAX_PC_PLAYERS;++j)
                    if (ready[j]) MT_ADD(unitsAfterGate,GET_PLAYER((PlayerTypes)j).getNumUnits());
#endif
            }
            if (best < id) count(RESCHEDULED);
            return best;
        }
        // Only the priority schedule has already activated the NPC slots.
        return priorityRound==turn ? MAX_PLAYERS : MAX_PC_PLAYERS;
    }
}
