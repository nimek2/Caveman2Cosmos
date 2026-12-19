// The owner and full unit ID identify one request per stranded group head.
// No raw pointers, reservations or sleeping activities survive a load.
#include <map>
namespace Rescue
{
    struct Request
    {
        int group, role, x, y, count, expires, ship, pickup;
    };
    typedef std::map<int,Request> Queue;
    static Queue requests[MAX_PC_PLAYERS];
    bool enabled = false;
    void changed()
    {
        if (enabled)
            for (int i=0; i<MAX_PC_PLAYERS; ++i) requests[i].clear();
    }
    void reset() { changed(); enabled = false; }
    void beginRound(bool on)
    {
        if (!on) { reset(); return; }
        enabled = true;
        const int now = GC.getGame().getGameTurn();
        for (int i=0; i<MAX_PC_PLAYERS; ++i)
        {
            Queue& q = requests[i];
            for (Queue::iterator it=q.begin(); it!=q.end(); )
            {
                if (it->second.expires <= now) q.erase(it++);
                else ++it;
            }
        }
    }
    bool use(const CvUnit& u)
    {
        return enabled && u.getOwner() >= 0 && u.getOwner() < MAX_PC_PLAYERS
            && !u.isNPC() && !GET_PLAYER(u.getOwner()).isHumanPlayer(true)
            && !u.isDelayedDeath() && u.getGroup() && !u.isAutomated() && !u.isCargo();
    }
    static bool safe(const CvUnit& u)
    {
        return u.getDomainType()==DOMAIN_LAND && u.plot() && u.plot()->isCoastalLand()
            && u.isGroupHead() && !u.getGroup()->getLengthMissionQueue()
            && (u.getGroup()->getActivityType()==ACTIVITY_AWAKE || u.getGroup()->getActivityType()==ACTIVITY_HOLD)
            && u.getGroup()->AI_getMissionAIType()==NO_MISSIONAI
            && !GET_PLAYER(u.getOwner()).AI_getAnyPlotDanger(u.plot(), 2);
    }
    static bool matches(const Request& r, const CvUnit& u)
    {
        return use(u) && u.getGroup() && u.getGroupID()==r.group
            && u.getX()==r.x && u.getY()==r.y && u.AI_getUnitAIType()==r.role
            && u.getGroup()->getNumUnits()==r.count && safe(u);
    }
    static bool assigned(const Request& r, const CvUnit& u)
    {
        if (r.ship < 0) return false;
        const CvSelectionGroup* ship = GET_PLAYER(u.getOwner()).getSelectionGroup(r.ship);
        return ship && ship->getID()==r.ship && ship->getLengthMissionQueue()>0
            && ship->AI_getMissionAIType()==MISSIONAI_PICKUP && ship->AI_getMissionAIUnit()==&u;
    }
    bool post(CvUnit& u)
    {
        if (!use(u) || !safe(u) || !u.getGroup()->isStranded()) return false;
        Request r = { u.getGroupID(), u.AI_getUnitAIType(), u.getX(), u.getY(),
            u.getGroup()->getNumUnits(), GC.getGame().getGameTurn()+4+(u.getID()%3), -1, -1 };
        requests[u.getOwner()][u.getID()] = r;
        u.getGroup()->pushMission(MISSION_SKIP);
        return true;
    }
    bool wait(CvUnit& u)
    {
        if (u.getOwner() < 0 || u.getOwner() >= MAX_PC_PLAYERS) return false;
        Queue& q = requests[u.getOwner()];
        Queue::iterator it = q.find(u.getID());
        if (it == q.end()) return false;
        const Request r = it->second;
        if (!matches(r, u) || (r.ship >= 0 && !assigned(r,u)))
        {
            q.erase(it);
            if (u.getGroup()) u.getGroup()->invalidateIsStrandedCache();
            return false;
        }
        u.getGroup()->pushMission(MISSION_SKIP);
        return true;
    }
    static int capacity(const CvSelectionGroup& ship, const CvUnit& u)
    {
        const int slots = ship.getCargoSpaceAvailable(u.getSpecialUnitType(), u.getDomainType());
        return GC.getGame().isOption(GAMEOPTION_COMBAT_SIZE_MATTERS)
            && slots < u.getGroup()->getNumUnitCargoVolumeTotal() ? 0 : slots;
    }
    CvPlot* pickupPlot(const CvSelectionGroup& ship, const CvUnit& u)
    {
        if (!use(u) || ship.getOwner()!=u.getOwner() || !ship.getHeadUnit()) return NULL;
        const Queue& q = requests[u.getOwner()];
        Queue::const_iterator it = q.find(u.getID());
        if (it==q.end() || it->second.ship!=ship.getID() || !matches(it->second,u) || capacity(ship,u)<=0)
            return NULL;
        const int i = it->second.pickup;
        if (i<0 || i>=GC.getMap().numPlots()) return NULL;
        CvPlot* coast = GC.getMap().plotByIndex(i);
        if (!coast->isWater() || coast->isVisibleEnemyUnit(ship.getHeadUnit())) return NULL;
        return coast;
    }
}

bool CvUnitAI::AI_answerRescue(UnitAITypes role, int maxTurns)
{
    using namespace Rescue;
    const PlayerTypes owner = getOwner();
    Queue& q = requests[owner];
    if (q.empty()) return false;
    // Evaluate only active requests. No map-wide reachability set per ship.
    int bestScore=0, bestID=-1, pickup=-1;
    const Queue snapshot(q);
    for (Queue::const_iterator it=snapshot.begin(); it!=snapshot.end(); ++it)
    {
        CvUnit* u = GET_PLAYER(owner).getUnit(it->first);
        const Request& r = it->second;
        if (!u || u->getID()!=it->first || u->getOwner()!=owner || !matches(r,*u))
        {
            q.erase(it->first);
            continue;
        }
        if ((role!=NO_UNITAI && u->AI_getUnitAIType()!=role) || assigned(r,*u)
            || !capacity(*getGroup(),*u)) continue;
        const int weight = 1000 * std::min(1000, r.count);
        if (weight <= bestScore) continue;
        foreach_(CvPlot* coast, u->plot()->adjacent())
        {
            if (!coast->isWater() || coast->isVisibleEnemyUnit(this)
                || (SmartPath::use(*this) && !SmartPath::connected(*getGroup(), *coast))) continue;
            const int bound = std::min(maxTurns, weight/(bestScore+1)-1);
            if (bound < 0) break;
            int turns=0;
            if (!atPlot(coast) && !generatePath(coast,0,true,&turns,bound)) continue;
            if (turns>bound) continue;
            bestScore=weight/(turns+1);
            bestID=it->first;
            pickup=GC.getMap().plotNum(coast->getX(),coast->getY());
            if (!turns) break;
        }
    }
    if (bestID<0) return false;
    CvUnit* target = GET_PLAYER(owner).getUnit(bestID);
    Queue::iterator chosen = q.find(bestID);
    if (chosen==q.end() || !target || target->getID()!=bestID || !matches(chosen->second,*target)) return false;
    const int shipID=getGroupID();
    chosen->second.ship=shipID;
    chosen->second.pickup=pickup;
    chosen->second.expires=GC.getGame().getGameTurn()+12;
    // The existing pickup mission follows the passenger and loads from shore.
    // Mission callbacks may immediately move or split either group.
    if (getGroup()->pushMissionInternal(MISSION_MOVE_TO_UNIT,owner,bestID,0,false,false,MISSIONAI_PICKUP,NULL,target))
        return true;
    chosen=q.find(bestID);
    if (chosen!=q.end() && chosen->second.ship==shipID) q.erase(chosen);
    return false;
}
