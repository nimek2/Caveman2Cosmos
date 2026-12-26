// Private movement state. Only the simulation owner captures the board and
// publishes deltas. There are no Cv pointers or engine calls in run().
#include "UnitMovementProfile.h"
namespace Multitask
{
    struct Motion : Batch
    {
        enum { MAX_STEPS = 32, LIMIT = 1024 };
        typedef std::pair<int,int> Key;
        struct Tile
        {
            int owner, road, rail, terrain, feature, cost;
            unsigned rivers;
            bool hills;
        };
        struct Route { int standard, flat; };
        struct Team
        {
            bool bridge;
            std::vector<Route> routes;
        };
        struct Step { int to, spent; };
        struct Packet
        {
            int owner, team, id, origin, goal, flags, base, start, limit;
            int nodes, size, cursor, slot, nextGoal, nextProfile;
#ifdef C2C_PERFORMANCE_PORT_TEST
            __int64 first, last;
#endif
            UnitMovementProfile profile;
            std::vector<int> members;
            Step path[MAX_STEPS];
        };
        struct Node { int distance, previous, stamp; };
        struct State
        {
            std::vector<Node> nodes;
            std::vector<Key> heap;
            int stamp;
        } scratch[Pool::LIMIT+1];
        struct Wave
        {
            std::vector<Packet> packets;
            std::map<Key,int> index;
            std::vector<int> roots;
            void clear() { packets.clear(); index.clear(); roots.clear(); }

            // One search per origin and price function. Group-specific
            // budgets, flags, rosters and validation stay on each packet.
            void bundle()
            {
                MT_SCOPE(bundle);
                std::map<int,int> heads;
                for (int i = 0; i < (int)packets.size(); ++i)
                {
                    Packet& p = packets[i];
                    p.nextGoal = -1;
                    // Keep a separate search root for every movement profile
                    // on a tile. An unrelated first stack cannot hide a match.
                    if (packets.size()>1)
                    {
                        int& head=heads[p.origin];
                        bool linked=false;
                        for (int k=head-1;k>=0;k=packets[k].nextProfile)
                        {
                            Packet& q=packets[k];
                            if (p.team!=q.team || p.owner!=q.owner || p.base!=q.base
                                || p.profile<q.profile || q.profile<p.profile) continue;
                            p.nextGoal=q.nextGoal;
                            q.nextGoal=i;
                            linked=true;
                            MT_ADD(sharedOrigins,1);
                            break;
                        }
                        if (linked) continue;
                        p.nextProfile=head-1;
                        head=i+1;
                    }
                    roots.push_back(i);
                }
                MT_ADD(reachSearches,roots.size());
            }
        } queued, issued;
        // A failed native retry can make a group ready for AI_update again.
        // Yield at most once per turn. A second attempt must return its real
        // result to the caller so the AI can choose a different action.
        std::set<Key> yielded;
        Wave* active;
        Team teams[MAX_TEAMS];
        std::vector<Tile> board;
        int turn, collecting, denominator, river, version;
        bool available;
#ifdef C2C_PERFORMANCE_PORT_TEST
        bool singleThread, singleStep;
#endif

        void reset()
        {
            active = NULL;
            collecting = -1;
            available = false;
            yielded.clear();
            queued.clear();
            issued.clear();
        }

        bool currentBoard() const
        {
            return available && atLeast(9) && current == IDLE
                && turn == GC.getGame().getGameTurn() && version == SmartPath::stepRevision()
                && (int)board.size() == GC.getMap().numPlots();
        }

        void snapshot()
        {
            const CvMap& map = GC.getMap();
            turn = GC.getGame().getGameTurn();
            version = grid.revision;
            denominator = GC.getMOVE_DENOMINATOR();
            river = GC.getRIVER_EXTRA_MOVEMENT();
            board.resize(map.numPlots());
            for (int i = 0; i < map.numPlots(); ++i)
            {
                const CvPlot& p = *map.plotByIndex(i);
                Tile& cell = board[i];
                cell.owner = -1;
                if (!p.isOwned() || p.isWater() || p.isAsPeak() || p.isImpassable()
                    || p.getTerrainType() == NO_TERRAIN) continue;
                cell.owner = p.getOwner();
                cell.road = p.getRoadRouteType();
                cell.rail = p.getRailRouteType();
                cell.hills = p.isHills();
                cell.terrain = p.getTerrainType();
                cell.feature = p.getFeatureType();
                cell.cost = GC.getTerrainInfo(p.getTerrainType()).getMovementCost()
                    + (cell.hills ? GC.getHILLS_EXTRA_MOVEMENT() : 0);
                if (cell.feature != NO_FEATURE)
                    cell.cost += GC.getFeatureInfo(p.getFeatureType()).getMovementCost();
                cell.rivers = 0;
                const Grid::Edges& edges = grid.links[i];
                for (int k = 0; k < edges.count; ++k)
                    if (p.isRiverCrossing(directionXY(&p,map.plotByIndex(edges.next[k]))))
                        cell.rivers |= 1u << k;
            }
            for (int i = 0; i < MAX_TEAMS; ++i)
            {
                const CvTeam& team = GET_TEAM((TeamTypes)i);
                Team& copy = teams[i];
                copy.routes.clear();
                if (!team.isAlive()) continue;
                copy.bridge = team.isBridgeBuilding();
                for (int j = 0; j < GC.getNumRouteInfos(); ++j)
                {
                    const RouteTypes id = (RouteTypes)j;
                    const CvRouteInfo& info = GC.getRouteInfo(id);
                    Route r = { std::max(1,info.getMovementCost()+team.getRouteChange(id)), info.getFlatMovementCost() };
                    copy.routes.push_back(r);
                }
            }
            for (int i = 0; i <= Pool::LIMIT; ++i)
            {
                scratch[i].nodes.assign(board.size(), Node());
                scratch[i].stamp = 0;
                scratch[i].heap.reserve(8*LIMIT+1);
            }
        }

        static bool eligible(const CvSelectionGroup& g, const CvPlot* dest, int flags)
        {
            if (!dest || !g.getHeadUnit() || !g.plot() || g.plot() == dest
                || g.getDomainType() != DOMAIN_LAND || g.AI_isGroupAttack()
                || g.plot()->getOwner() != g.getOwner() || dest->getOwner() != g.getOwner()
                || dest->isWater() || dest->isFighting() || g.getNumUnits() > 128
                || (flags & (MOVE_THROUGH_ENEMY | MOVE_DIRECT_ATTACK | MOVE_LOCAL_RALLY
                    | MOVE_DECLARE_WAR | MOVE_TERMINUS_DECLARES_WAR))) return false;
            return !g.getHeadUnit()->isCargo() && !g.getHeadUnit()->hasCargo();
        }

        bool add(Wave& wave, const CvSelectionGroup& g, const CvPlot* dest, int flags, bool fresh)
        {
            if (!eligible(g,dest,flags)) return false;
            const int origin = GC.getMap().plotIndexIfOwned(g.plot());
            const int goal = GC.getMap().plotIndexIfOwned(dest);
            if (origin < 0 || goal < 0 || board[origin].owner != g.getOwner()
                || board[goal].owner != g.getOwner() || teams[g.getTeam()].routes.empty()) return false;
            const UnitMovementProfile* profile = g.uniformMovementProfile();
            if (!profile) return false;
            const CvUnit& head = *g.getHeadUnit();
            const int before = fresh ? head.getMoves() : 0;
            if (before >= head.maxMoves()) return false;
            Packet p = {};
            p.owner = g.getOwner(); p.team = g.getTeam(); p.id = g.getID();
            p.flags = flags; p.origin = origin; p.goal = goal;
            p.profile = *profile;
            p.start = before; p.limit = head.maxMoves(); p.base = head.baseMoves();
            foreach_(const CvUnit* u, g.units())
            {
                if (u->isDead() || u->isCargo() || u->hasCargo() || u->isFighting()
                    || u->getFacingDirection(true) != NO_DIRECTION
                    || u->isHiddenNationality() || u->plot() != g.plot()
                    || u->maxMoves() != p.limit || (fresh && u->getMoves() != before)) return false;
                p.members.push_back(u->getID());
            }
            const Key key(p.owner,p.id);
            if (wave.index.find(key) != wave.index.end()) return false;
            wave.index[key] = (int)wave.packets.size();
            wave.packets.push_back(p);
            return true;
        }

        int roadCost(const Packet& p, int a, int b) const
        {
            if (a < 0 || b < 0) return MAX_INT;
            const std::vector<Route>& routes = teams[p.team].routes;
            const int regular = std::max(routes[a].standard,routes[b].standard);
            const int flat = std::max(routes[a].flat,routes[b].flat)*p.base;
            return std::max(1,std::min(denominator,std::min(regular,flat)));
        }

        // Mirror the ordinary land branch of CvPlot::movementCost. Every
        // selected edge is priced again by the authoritative code at merge.
        int price(const Packet& p, int from, int to, int edge) const
        {
            typedef UnitMovementProfile P;
            const int rules = p.profile.rules;
            if (rules & P::Flat) return denominator;
            const Tile& a = board[from];
            const Tile& b = board[to];
            const bool crossing = (a.rivers & (1u<<edge)) != 0;
            if (!crossing || teams[p.team].bridge)
            {
                const int road = std::min(roadCost(p,a.road,b.road),roadCost(p,a.rail,b.rail));
                if (road < MAX_INT) return road;
            }
            int cost = (rules & P::IgnoreCost) ? 1 :
                b.cost + (crossing && !(rules & P::IgnoreRiver) ? river : 0);
            cost = std::max(1,cost-p.profile.discount);
            const std::vector<int>& doubles = p.profile.doubleMoves;
            const bool feature = (b.hills && (rules & P::Hills)) ||
                (b.feature >= 0 && std::find(doubles.begin(),doubles.end(),-1-b.feature) != doubles.end());
            const bool terrain = std::find(doubles.begin(),doubles.end(),b.terrain) != doubles.end();
            return std::max(90, cost*denominator/(feature && cost>1 ? 4 : terrain || feature ? 2 : 1));
        }

        void run(int index, int slot)
        {
            const int root = active->roots[index];
            Packet& p = active->packets[root];
            int outstanding = 1;
            for (int k = p.nextGoal; k >= 0; k = active->packets[k].nextGoal) ++outstanding;
            p.slot = slot;
#ifdef C2C_PERFORMANCE_PORT_TEST
            p.first = now();
#endif
            State& s = scratch[slot];
            ++s.stamp;
            s.heap.clear();
            Node start = {0,-1,s.stamp};
            s.nodes[p.origin] = start;
            s.heap.push_back(Key(0,p.origin));
            while (!s.heap.empty() && p.nodes < LIMIT)
            {
                std::pop_heap(s.heap.begin(),s.heap.end());
                const Key key = s.heap.back();
                s.heap.pop_back();
                const int from = key.second;
                if (-key.first != s.nodes[from].distance) continue;
                ++p.nodes;
                if (from == p.goal || p.nextGoal >= 0)
                {
                    for (int k = root; k >= 0; k = active->packets[k].nextGoal)
                    {
                        Packet& target = active->packets[k];
                        if (from != target.goal) continue;
                        target.slot = slot;
                        int route[LIMIT], length = 0;
                        for (int at = from; at != p.origin; at = s.nodes[at].previous)
                            route[length++] = at;
                        int spent = target.start;
                        while (length && spent < target.limit && target.size < MAX_STEPS)
                        {
                            const int to = route[--length];
                            spent = target.start + s.nodes[to].distance;
                            Step step = {to,spent};
                            target.path[target.size++] = step;
                        }
#ifdef C2C_PERFORMANCE_PORT_TEST
                        target.first = p.first;
                        target.last = now();
#endif
                        if (--outstanding == 0) return;
                    }
                }
                const Grid::Edges& row = grid.links[from];
                for (int j = 0; j < row.count; ++j)
                {
                    const int to = row.next[j];
                    if (board[to].owner != p.owner) continue;
                    Node& n = s.nodes[to];
                    const int distance = s.nodes[from].distance + price(p,from,to,j);
                    if (n.stamp == s.stamp && n.distance <= distance) continue;
                    n.stamp = s.stamp;
                    n.previous = from;
                    n.distance = distance;
                    s.heap.push_back(Key(-distance,to));
                    std::push_heap(s.heap.begin(),s.heap.end());
                }
            }
        }

        void execute(Wave& wave)
        {
            Measure timer(EXECUTE);
            if (wave.packets.empty()) return;
            wave.bundle();
            active = &wave;
            // Keep the cross-empire wave parallel. For a handful of new
            // orders, waking and joining the pool costs more than the march.
            bool local = &wave == &issued && wave.roots.size() < 16;
#ifdef C2C_PERFORMANCE_PORT_TEST
            if (singleThread) local = true;
#endif
            if (local)
            {
                for (int i = 0; i < (int)wave.roots.size(); ++i) run(i, Pool::LIMIT);
            }
            else if (!pool.submit(*this,(int)wave.roots.size()) || !pool.join())
                wave.index.clear();
            complete(wave);
        }

        void complete(Wave& wave)
        {
            active = NULL;
#ifdef C2C_PERFORMANCE_PORT_TEST
            std::bitset<MAX_PC_PLAYERS> owners;
            for (size_t i = 0; i < wave.packets.size(); ++i)
            {
                const Packet& p = wave.packets[i];
                owners.set(p.owner);
                count(PACKETS);
                count(EXPANDED,p.nodes);
                count(SIMULATED,p.size);
                if (p.slot != Pool::LIMIT) count(BACKGROUND,p.size);
            }
            if (&wave == &queued && logPath)
            {
                FILE* f = fopen((std::string(logPath)+".motion").c_str(),"a");
                if (f)
                {
                    for (size_t i = 0; i < wave.packets.size(); ++i)
                    {
                        const Packet& p = wave.packets[i];
                        if (p.size) fprintf(f,"%d %d %d %d %I64d %I64d\n", turn,p.owner,p.slot,p.size,p.first,p.last);
                    }
                    fclose(f);
                }
            }
            if (&wave == &queued) count(EMPIRES,(int)owners.count());
            else count(FRESH,(int)wave.packets.size());
#endif
        }

        void begin()
        {
            reset();
            if (!atLeast(9) || grid.links.empty()
                || grid.links.size() != (size_t)GC.getMap().numPlots()) return;
#ifdef C2C_PERFORMANCE_PORT_TEST
            const char* mode = getenv("C2C_MT_MOTION");
            if (mode && *mode == '0') return;
            singleThread = mode && (*mode == '3' || *mode == '4');
            singleStep = mode && *mode == '3';
#endif
            {
                Measure capture(SNAPSHOT);
                if (grid.revision != SmartPath::stepRevision())
                {
                    pressure.valid = false;
                    grid.refresh();
                }
                snapshot();
                available = true;
                for (int id = 0; id < MAX_PC_PLAYERS; ++id)
                {
                    const CvPlayer& player = GET_PLAYER((PlayerTypes)id);
                    if (!ready[id] || (player.isHumanPlayer() && id!=GC.getGame().getActivePlayer())) continue;
                    foreach_(const CvSelectionGroup* group, player.groups())
                    {
                        const MissionData* order = group->getMissionFromQueue(0);
                        if (!order) continue;
                        if (player.isHumanPlayer())
                        {
                            // Read existing travel orders only. Never speculate about
                            // a route build, an attack or an unissued manual move.
                            if (order->eMissionType!=MISSION_MOVE_TO && order->eMissionType!=MISSION_MOVE_TO_UNIT) continue;
                            MT_ADD(humanTravelOrders,1);
                        }
                        const CvPlot* dest = NULL;
                        if (order->eMissionType == MISSION_MOVE_TO || order->eMissionType == MISSION_ROUTE_TO)
                            dest = GC.getMap().plot(order->iData1,order->iData2);
                        else if (order->eMissionType == MISSION_MOVE_TO_UNIT && order->iData1 == id)
                        {
                            const CvUnit* target = player.getUnit(order->iData2);
                            if (target) dest = target->plot();
                        }
                        if (add(queued,*group,dest,order->iFlags,false) && player.isHumanPlayer())
                            MT_ADD(humanPackets,1);
                    }
                }
            }
#ifdef C2C_PERFORMANCE_PORT_TEST
            if (singleThread) execute(queued);
#endif
        }

        Packet* find(Wave& wave, const Key& key)
        {
            std::map<Key,int>::const_iterator it = wave.index.find(key);
            return it == wave.index.end() ? NULL : &wave.packets[it->second];
        }

        // An intermediate position must have no entry effect. In particular
        // never skip a trap, a city, an improvement that acts as a city, a
        // feature transformation, a meeting or a movement shown to a human.
        static bool transit(const CvPlot& tile, const CvSelectionGroup& g)
        {
            if (tile.isCity(true) || tile.isGoody(g.getTeam())
                || tile.isVisibleToWatchingHuman() || tile.getTotalTurnDamage(&g) > 0) return false;
            // Land transit through our own stationary units cannot board a
            // carrier. Never skip over another owner's unit, even a hidden one.
            foreach_(const CvUnit* u, tile.units())
                if (u->getOwner() != g.getOwner() || u->isArmedTrap()) return false;
            const FeatureTypes feature = tile.getFeatureType();
            if (feature != NO_FEATURE && !CvString(GC.getFeatureInfo(feature).getOnUnitChangeTo()).empty())
                return false;
            for (int i = 0; i < MAX_PC_TEAMS; ++i)
                if (i != g.getTeam() && tile.isVisible((TeamTypes)i,false)
                    && !GET_TEAM(g.getTeam()).isHasMet((TeamTypes)i)) return false;
            return true;
        }

        CvPlot* publish(Packet& p, const CvSelectionGroup& g, const CvPlot& dest, int flags, int& cost)
        {
            if (p.cursor >= p.size) return NULL;
            const CvMap& map = GC.getMap();
            const int start = p.cursor ? p.path[p.cursor-1].spent : p.start;
            const int origin = p.cursor ? p.path[p.cursor-1].to : p.origin;
            if (p.team != g.getTeam() || p.flags != flags || map.plotIndexIfOwned(&dest) != p.goal
                || map.plotIndexIfOwned(g.plot()) != origin || g.getNumUnits() != (int)p.members.size()
                || !eligible(g,&dest,flags)) return NULL;
            int j = 0;
            foreach_(const CvUnit* u, g.units())
                if (u->getID() != p.members[j++] || u->plot() != g.plot() || !u->canMove()
                    || u->getMoves() != start || u->maxMoves() != p.limit || u->hasCargo()
                    || u->getFacingDirection(true) != NO_DIRECTION
                    || u->isCargo() || u->isFighting() || u->isHiddenNationality()) return NULL;
            bool war = false;
            if (!NewPathDestValid(&g,dest.getX(),dest.getY(),flags,war) || war) return NULL;

            const CvPlot* from = g.plot();
            CvPlot* result = NULL;
            int spent = start;
            const int first = p.cursor;
            while (p.cursor < p.size)
            {
                const Step& step = p.path[p.cursor];
                CvPlot* to = GC.getMap().plotByIndex(step.to);
                if (!to || to->getOwner() != g.getOwner() || to->isFighting() || to->isWater()
                    || to->isVisibleEnemyUnit(g.getOwner()) || !isLogicalStepPassable(map,*from,*to)
                    || !ContextFreeNewPathValidFunc(&g,from->getX(),from->getY(),to->getX(),to->getY(),
                        flags,true,false,1,NULL,NULL) || !moveToValid(&g,to,flags)) break;
                if (!(flags & MOVE_IGNORE_DANGER) && !g.canFight() && !g.alwaysInvisible()
                    && GET_PLAYER(g.getOwner()).AI_getAnyPlotDanger(to)) break;
                bool exact = true;
                foreach_(const CvUnit* u, g.units())
                {
                    if (!u->canEnterPlot(to) || to->movementCost(u,from) != step.spent-spent)
                    { exact = false; break; }
                }
                if (!exact || (p.cursor != first && to->isVisibleToWatchingHuman())) break;
                result = to;
                ++p.cursor;
                spent = step.spent;
#ifdef C2C_PERFORMANCE_PORT_TEST
                if (singleStep) break;
#endif
                // Human orders must always publish individual steps to the EXE.
                if (g.isHuman() || p.cursor == p.size || !transit(*to,g)) break;
                from = to;
            }
            if (!result) return NULL;
            cost = spent-start;
            count(ACCEPTED,p.cursor-first);
            count(UNIQUE_DESTINATIONS);
            return result;
        }
    };
    static Motion motion;

    static int queueMarches()
    {
        if (!motion.available || motion.queued.packets.empty()) return 0;
#ifdef C2C_PERFORMANCE_PORT_TEST
        if (motion.singleThread) return 0;
#endif
        motion.queued.bundle();
        motion.active = &motion.queued;
        return (int)motion.queued.roots.size();
    }

    static void backgroundMarch(int index, int slot)
    {
        motion.run(index,slot);
    }

    static void collectMarches(bool valid)
    {
        if (!motion.active) return;
        if (!valid) motion.queued.index.clear();
#ifdef C2C_PERFORMANCE_PORT_TEST
        for (size_t i = 0; i < motion.queued.packets.size(); ++i)
        {
            const Motion::Packet& p = motion.queued.packets[i];
            if (p.slot != Pool::LIMIT) MT_ADD(queuedWorkerSteps,p.size);
            MT_ADD(queuedSteps,p.size);
        }
#endif
        motion.complete(motion.queued);
    }

    CvPlot* movement(const CvSelectionGroup& group, const CvPlot& destination, int flags, int& cost)
    {
        if (!motion.currentBoard() || group.getOwner() >= MAX_PC_PLAYERS) return NULL;
        if (group.isHuman())
        {
            if (!GET_PLAYER(group.getOwner()).isEndTurn() || group.getOwner()!=GC.getGame().getActivePlayer()) return NULL;
            MT_ADD(humanTravelCalls,1);
        }
        if (motion.active) orders.finish();
        if (motion.active) return NULL;
        Measure timer(MERGE);
        const Motion::Key key(group.getOwner(),group.getID());
        Motion::Packet* packet = motion.find(motion.issued,key);
        if (!packet) packet = motion.find(motion.queued,key);
        if (!packet || packet->cursor >= packet->size) return NULL;
        CvPlot* result;
        if (group.isHuman())
        {
            MT_SCOPE(humanTravelMerge);
            result=motion.publish(*packet,group,destination,flags,cost);
            if (result) MT_ADD(humanSteps,1);
        }
        else result=motion.publish(*packet,group,destination,flags,cost);
        if (!result)
        {
            packet->cursor = packet->size;
            count(CONFLICTS);
        }
        return result;
    }

    void beginWave(int player)
    {
        if (player >= MAX_PC_PLAYERS || !motion.currentBoard()) return;
#ifdef C2C_PERFORMANCE_PORT_TEST
        const char* mode = getenv("C2C_MT_MOTION");
        if (mode && *mode == '1') return;
#endif
        motion.issued.clear();
        motion.collecting = player;
    }

    bool bufferOrder(const CvSelectionGroup& g, int x, int y, int flags)
    {
        if (motion.collecting < 0 || motion.collecting != g.getOwner() || g.isHuman() || !motion.currentBoard()
            || !g.canAllMove() || g.AI_isForceSeparate() || g.getLengthMissionQueue() != 1
            || stepDistance(g.getX(),g.getY(),x,y) <= 1) return false;
        Measure timer(SNAPSHOT);
        const Motion::Key key(g.getOwner(),g.getID());
        if (motion.yielded.count(key) || !motion.add(motion.issued,g,GC.getMap().plot(x,y),flags,true))
            return false;
        motion.yielded.insert(key);
        return true;
    }

    void endWave()
    {
        const int owner = motion.collecting;
        if (owner < 0) return;
        motion.collecting = -1;
        if (motion.issued.packets.empty()) return;
        orders.finish();
        if (motion.currentBoard()) motion.execute(motion.issued);
        // Reacquire groups by ID. A preceding order can kill a group, recruit
        // a member or replace an order. The native mission owns all callbacks.
        CvPlayer& player = GET_PLAYER((PlayerTypes)owner);
        for (size_t i = 0; i < motion.issued.packets.size(); ++i)
        {
            const Motion::Packet& p = motion.issued.packets[i];
            CvSelectionGroup* group = player.getSelectionGroup(p.id);
            if (!group || !group->getHeadUnit() || group->getHeadUnit()->getID() != p.members.front()
                || group->getActivityType() != ACTIVITY_MISSION || group->isBusy()) continue;
            const MissionData* order = group->getMissionFromQueue(0);
            if (order && order->eMissionType == MISSION_MOVE_TO && order->iFlags == p.flags
                && GC.getMap().plotIndexIfOwned(GC.getMap().plot(order->iData1,order->iData2)) == p.goal)
                group->autoMission();
        }
        motion.issued.clear();
    }
}
