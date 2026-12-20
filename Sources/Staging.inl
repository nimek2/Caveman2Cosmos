// Included by CvUnitAI.cpp. Only plot numbers and full, versioned IDs
// survive a callback. The shared board never moves units in the pre-turn.
namespace Staging
{
    typedef std::pair<int,int> Key;
    static int number(const CvPlot& p) { return GC.getMap().plotNum(p.getX(),p.getY()); }
    static int distance(const CvPlot& a,const CvPlot& b)
    {
        return stepDistance(a.getX(),a.getY(),b.getX(),b.getY());
    }
    struct Estimate { unsigned long long stamp; int score; };
    static std::map<Key,Estimate> estimates;
    static std::map<Key,bool> relevant;
    static unsigned revision=1;
    void changed()
    {
        ++revision;
        estimates.clear();
        relevant.clear();
    }
    int threat(CvCity& city, TeamTypes target)
    {
        if (!TurnIndexes::mapEnabled || target==NO_TEAM) return city.AI_cityThreat(target);
        const Key key(number(*city.plot()),target);
        const unsigned long long stamp=TurnIndexes::stamp(city.getX(),city.getY(),city.getTeam(),3);
        std::map<Key,Estimate>::const_iterator it=estimates.find(key);
        if (it!=estimates.end() && it->second.stamp==stamp) return it->second.score;
        const Estimate value={stamp,city.AI_cityThreat(target)};
        estimates[key]=value;
        return value.score;
    }
    bool port(CvCity& city, TeamTypes team)
    {
        CvArea* water=city.waterArea();
        if (!water) return false;
        if (!TurnIndexes::mapEnabled && !SmartPath::enabled)
            return GET_TEAM(team).AI_isWaterAreaRelevant(water);
        if (!SmartPath::enabled)
        {
            const Key key(team,water->getID());
            if (!relevant.count(key)) relevant[key]=GET_TEAM(team).AI_isWaterAreaRelevant(water);
            return relevant[key];
        }

        // Survey all coastal cities once per team. Count a canal city once
        // even when it opens onto several connected seas.
        const int basin=SmartPath::component(*city.plot(),true);
        const Key key(team,basin);
        if (!relevant.count(key))
        {
            const CvArea* biggest=GC.getMap().findBiggestArea(true);
            std::map<int,Key> counts;
            for (int i=0;i<MAX_PC_PLAYERS;++i)
            {
                const CvPlayer& player=GET_PLAYER((PlayerTypes)i);
                foreach_(const CvCity* c, player.cities())
                {
                    if (!c->waterArea()) continue;
                    const int id=SmartPath::component(*c->plot(),true);
                    Key& n=counts[id];
                    if (player.getTeam()==team) ++n.first;
                    else ++n.second;
                    if ((biggest && c->waterArea()==biggest) || (n.first>=2 && n.second>=2))
                        relevant[Key(team,id)]=true;
                }
            }
            for (std::map<int,Key>::const_iterator it=counts.begin();it!=counts.end();++it)
                relevant.insert(std::make_pair(Key(team,it->first),false)); // cache negative results as well
        }
        return relevant[key];
    }

    enum { AssaultSize=8, MaxFronts=3, TravelLimit=8, PlanTurns=3 };
    enum Role { ASSAULT, SIEGE, SCREEN, MEDIC, DETECTOR, TRANSPORT, ESCORT, NONE };
    static Role role(const CvUnit& unit)
    {
        switch (unit.AI_getUnitAIType())
        {
        case UNITAI_ATTACK_CITY: return ASSAULT;
        case UNITAI_COLLATERAL: return SIEGE;
        case UNITAI_ATTACK:
        case UNITAI_COUNTER: return SCREEN;
        case UNITAI_HEALER: return MEDIC;
        case UNITAI_SEE_INVISIBLE: return DETECTOR;
        case UNITAI_ASSAULT_SEA: return TRANSPORT;
        case UNITAI_ESCORT_SEA: return ESCORT;
        default: return NONE;
        }
    }
    struct Front
    {
        int city, goal, score;
        TeamTypes enemy;
        bool naval;
        int open[NONE];
    };
    struct Order
    {
        int front, city, goal, head, size, origin, since;
        Role job;
        bool accepted;
    };
    typedef std::map<int,Order> Orders;
    struct Board
    {
        unsigned version;
        std::vector<Front> fronts;
        Orders orders;
        std::set<int> blocked;
        Board() : version(0) {}
    };
    static Board boards[MAX_PC_PLAYERS];
    void reset()
    {
        changed();
        for (int i=0;i<MAX_PC_PLAYERS;++i) boards[i]=Board();
    }
    void beginRound()
    {
        // Keep only prior decisions until this player's new nominations.
        if (!Support::enabled) { reset(); return; }
        estimates.clear();
        relevant.clear();
        for (int i=0;i<MAX_PC_PLAYERS;++i) boards[i].fronts.clear();
    }
    static bool conflict(TeamTypes team,TeamTypes other)
    {
        return other!=team && GET_TEAM(other).isAlive() && (GET_TEAM(team).isAtWar(other)
            || GET_TEAM(team).AI_isSneakAttackPreparing(other) || GET_TEAM(team).AI_isSneakAttackReady(other));
    }
    static int region(const CvPlot& p,bool sea)
    {
        if (SmartPath::enabled) return SmartPath::component(p,sea);
        if (!sea || p.isWater()) return p.getArea();
        const CvArea* water=p.waterArea();
        return water ? water->getID() : -1;
    }
    static bool stronger(const Front& a,const Front& b)
    {
        if (a.score!=b.score) return a.score>b.score;
        return Key(a.city,a.goal)<Key(b.city,b.goal);
    }
    static void survey(CvPlayerAI& player,Board& board)
    {
        const TeamTypes team=player.getTeam();
        // One known rally objective per opponent and connected region.
        typedef std::pair<Key,bool> Sector;
        std::map<Sector,const CvCity*> goals;
        std::set<TeamTypes> enemies;
        for (int i=0;i<MAX_PC_PLAYERS;++i)
        {
            const CvPlayer& other=GET_PLAYER((PlayerTypes)i);
            if (!other.isAlive() || !conflict(team,other.getTeam())) continue;
            foreach_(const CvCity* c,other.cities())
            {
                if (!c->isRevealed(team,false)) continue;
                enemies.insert(other.getTeam());
                for (int sea=0;sea<=1;++sea)
                {
                    if (sea && !c->waterArea()) continue;
                    const Sector sector(Key(other.getTeam(),region(*c->plot(),sea!=0)),sea!=0);
                    const CvCity*& best=goals[sector];
                    if (!best || c->getPopulation()>best->getPopulation()) best=c;
                }
            }
        }
        if (goals.empty()) return;
        std::map<Sector,Front> best;
        foreach_(CvCity* city,player.cities())
        {
            const int mode=city->area()->getAreaAIType(team);
            const bool naval=(mode==AREAAI_ASSAULT || mode==AREAAI_ASSAULT_MASSING || mode==AREAAI_ASSAULT_ASSIST)
                && port(*city,team);
            for (std::set<TeamTypes>::const_iterator it=enemies.begin();it!=enemies.end();++it)
            {
                Sector sector(Key(*it,region(*city->plot(),false)),false);
                if (!goals.count(sector) && naval) sector=Sector(Key(*it,region(*city->plot(),true)),true);
                if (!goals.count(sector)) continue;
                const CvCity& goal=*goals[sector];
                const int score=(1+threat(*city,*it))*1000/(5+distance(*city->plot(),*goal.plot()));
                Front f={number(*city->plot()),number(*goal.plot()),score,*it,sector.second,
                    {AssaultSize,2,2,1,1,sector.second ? 2 : 0,sector.second ? 1 : 0}};
                if (!best.count(sector) || stronger(f,best[sector])) best[sector]=f;
            }
        }
        std::vector<Front> ranked;
        for (std::map<Sector,Front>::const_iterator it=best.begin();it!=best.end();++it)
            ranked.push_back(it->second);
        std::sort(ranked.begin(),ranked.end(),stronger);
        std::set<int> used;
        for (size_t i=0;i<ranked.size() && board.fronts.size()<MaxFronts;++i)
            if (used.insert(ranked[i].city).second) board.fronts.push_back(ranked[i]);
    }

    static bool available(const CvUnit& unit)
    {
        const CvSelectionGroup* g=unit.getGroup();
        return g && unit.plot() && unit.isGroupHead() && !unit.isDelayedDeath() && !unit.isCargo()
            && !unit.isAutomated() && !g->hasCargo() && !g->getLengthMissionQueue()
            && (g->AI_getMissionAIType()==NO_MISSIONAI
                || (g->AI_getMissionAIType()==MISSIONAI_GROUP && !g->AI_getMissionAIUnit()))
            && !unit.AI_isAwaitingContract()
            && !g->AI_isCityGarrison(unit.plot()->getPlotCity())
            && (unit.getDomainType()==DOMAIN_SEA || unit.plot()->getOwner()==unit.getOwner());
    }
    static bool reachable(const CvUnit& u,const Front& f)
    {
        const bool sea=u.getDomainType()==DOMAIN_SEA;
        if (sea && !f.naval) return false;
        const CvPlot& city=*GC.getMap().plotByIndex(f.city);
        return SmartPath::enabled ? SmartPath::connected(*u.getGroup(),city)
            : region(*u.plot(),sea)==region(city,sea);
    }
    static void reserve(Board& b,int index,const CvUnit& u,int since)
    {
        Front& f=b.fronts[index];
        const Role job=role(u);
        const int size=u.getGroup()->getNumUnits();
        const Order order={index,f.city,f.goal,u.getID(),size,number(*u.plot()),since,job,false};
        b.orders[u.getGroup()->getID()]=order;
        f.open[job]-=size;
    }
    void prepare(CvPlayerAI& player)
    {
        Board& b=boards[player.getID()];
        Orders previous;
        if (b.version==revision) previous.swap(b.orders);
        b=Board();
        b.version=revision;
        survey(player,b);
        if (b.fronts.empty()) return;

        // Sort the nominations globally so one group cannot fill two posts.
        // No path generation, movement or contract changes during this pass.
        typedef std::pair<int,Key> Bid;
        std::vector<Bid> bids;
        const int turn=GC.getGame().getGameTurn();
        foreach_(CvSelectionGroup* group,player.groups())
        {
            const CvUnit* u=group->getHeadUnit();
            if (!u || role(*u)==NONE || !available(*u)) continue;
            const int id=group->getID();
            Orders::const_iterator it=previous.find(id);
            const Order* old=it==previous.end() ? NULL : &it->second;
            if (old && (old->head!=u->getID() || old->job!=role(*u)
                || old->size!=group->getNumUnits())) old=NULL;
            // A nomination ignored in favour of higher priority work must
            // not lock the same slot again. The group can still volunteer.
            if (old && !old->accepted) continue;
            if (old && (old->origin==number(*u->plot()) || turn-old->since>=TravelLimit))
            {
                // A failed advance or a completed wait gives normal AI the next turn.
                b.blocked.insert(id);
                continue;
            }
            for (int i=0;i<(int)b.fronts.size();++i)
            {
                const Front& f=b.fronts[i];
                if (!f.open[role(*u)] || !reachable(*u,f)) continue;
                const int d=distance(*u->plot(),*GC.getMap().plotByIndex(f.city));
                const bool keep=AIPlans::enabled && old && old->city==f.city && old->goal==f.goal
                    && turn-old->since<PlanTurns && d<distance(*GC.getMap().plotByIndex(old->origin),*GC.getMap().plotByIndex(f.city));
                bids.push_back(Bid(keep ? -1 : d,Key(id,i)));
            }
        }
        std::sort(bids.begin(),bids.end());
        for (size_t i=0;i<bids.size();++i)
        {
            const int id=bids[i].second.first, index=bids[i].second.second;
            if (b.orders.count(id)) continue;
            const CvUnit& u=*player.getSelectionGroup(id)->getHeadUnit();
            if (b.fronts[index].open[role(u)]<=0) continue;
            Orders::const_iterator old=previous.find(id);
            const bool continuing=AIPlans::enabled && old!=previous.end() && old->second.accepted && old->second.head==u.getID()
                && old->second.job==role(u) && old->second.size==u.getGroup()->getNumUnits()
                && old->second.city==b.fronts[index].city
                && old->second.goal==b.fronts[index].goal;
            reserve(b,index,u,continuing ? old->second.since : turn);
        }
    }

    bool managed(const CvUnitAI& u)
    {
        if (!Support::use(u.getOwner()) || role(u)==NONE || !u.getGroup()) return false;
        const Board& b=boards[u.getOwner()];
        return b.version==revision && !b.fronts.empty();
    }
    static CvCity* target(const Front& f,const CvUnitAI& u)
    {
        CvCity* city=GC.getMap().plotByIndex(f.city)->getPlotCity();
        CvCity* goal=GC.getMap().plotByIndex(f.goal)->getPlotCity();
        if (!city || city->getOwner()!=u.getOwner() || !goal || goal->getTeam()!=f.enemy
            || !goal->isRevealed(u.getTeam(),false) || !conflict(u.getTeam(),f.enemy)) return NULL;
        return goal;
    }
    CvCity* objective(const CvUnitAI& u)
    {
        if (!managed(u)) return NULL;
        const Board& b=boards[u.getOwner()];
        for (size_t i=0;i<b.fronts.size();++i)
        {
            const Front& f=b.fronts[i];
            if (!f.naval && f.city==number(*u.plot())) return target(f,u);
        }
        return NULL;
    }
    static void release(Board& b,int id)
    {
        Orders::iterator it=b.orders.find(id);
        if (it==b.orders.end()) return;
        const Order& o=it->second;
        b.fronts[o.front].open[o.job]+=o.size;
        b.orders.erase(it);
    }
    static bool inbound(const Board& b,int index,const CvUnitAI& u)
    {
        for (Orders::const_iterator it=b.orders.begin();it!=b.orders.end();++it)
        {
            const Order& o=it->second;
            if (o.front!=index || o.job!=ASSAULT || !o.accepted || o.origin==o.city) continue;
            const CvSelectionGroup* g=GET_PLAYER(u.getOwner()).getSelectionGroup(it->first);
            if (g && g->getHeadUnit() && g->getHeadUnit()->getID()==o.head
                && g->getHeadUnit()->plot() && number(*g->getHeadUnit()->plot())!=o.origin
                && number(*g->getHeadUnit()->plot())!=o.city) return true;
        }
        return false;
    }

    bool serve(CvUnitAI& u)
    {
        if (!managed(u)) return false;
        UnitWork::Frame* frame=UnitWork::current();
        if (frame && frame->actor==&u)
        {
            if (frame->stagingTried) return false;
            frame->stagingTried=true;
        }
        UnitWork::Section timing("Staging::serve");
        Board& b=boards[u.getOwner()];
        const int id=u.getGroup()->getID();
        if (b.blocked.count(id))
        {
            UnitWork::stalled(u.getOwner(),id);
            return false;
        }
        const Role job=role(u);
        int preferred=-1, since=GC.getGame().getGameTurn();
        Orders::iterator it=b.orders.find(id);
        if (it!=b.orders.end())
        {
            const Order o=it->second;
            if (o.accepted) return false;
            if (o.head==u.getID() && job==o.job && o.size==u.getGroup()->getNumUnits())
            {
                preferred=o.front;
                since=o.since;
            }
            release(b,id);
        }
        if (!available(u) || !u.getGroup()->canAllMove() || u.getGroup()->isBusy() || u.getGroup()->isCargoBusy()) return false;

        // If a city had no candidate or lost one, an idle group can take
        // the nearest open post. Never probe the same city twice.
        std::vector<Key> choices;
        for (int i=0;i<(int)b.fronts.size();++i)
        {
            const Front& f=b.fronts[i];
            if ((i!=preferred && f.open[job]<=0) || !target(f,u) || !reachable(u,f)) continue;
            if (job!=ASSAULT && f.open[ASSAULT]>=AssaultSize) continue;
            choices.push_back(Key(i==preferred ? -1 : distance(*u.plot(),*GC.getMap().plotByIndex(f.city)),i));
        }
        if (choices.empty() || GET_PLAYER(u.getOwner()).AI_getAnyPlotDanger(u.plot(),1)) return false;
        std::sort(choices.begin(),choices.end());
        for (size_t i=0;i<choices.size() && !UnitWork::defer(&u);++i)
        {
            const int index=choices[i].second;
            const Front& f=b.fronts[index];
            CvPlot* city=GC.getMap().plotByIndex(f.city);
            const bool here=u.atPlot(city);
            CvPlot* step=city;
            if (here)
            {
                // Wait at most once, and only for a force already moving.
                if (job!=ASSAULT || u.getGroup()->getNumUnits()>=AssaultSize || !inbound(b,index,u)) return false;
            }
            else
            {
                int turns=0;
                if (!UnitWork::probe(u,city,MOVE_NO_ENEMY_TERRITORY,&turns,TravelLimit) || turns>TravelLimit) continue;
                step=u.getPathEndTurnPlot();
                if (!step || u.atPlot(step) || u.exposedToDanger(step,60)) continue;
            }
            reserve(b,index,u,index==preferred ? since : GC.getGame().getGameTurn());
            b.orders[id].accepted=true;
            const bool issued=u.getGroup()->pushMissionInternal(here ? MISSION_SKIP : MISSION_MOVE_TO,
                step->getX(),step->getY(),MOVE_NO_ENEMY_TERRITORY,false,false,MISSIONAI_GROUP,city);
            if (!issued) release(b,id);
            return issued;
        }
        // Failed every available route. A new scheduler slice in this turn
        // must not restart the same search. Keep ordinary AI actions available.
        b.blocked.insert(id);
        return false;
    }
}
