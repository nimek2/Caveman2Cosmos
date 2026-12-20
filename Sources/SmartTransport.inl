#include "UnitWork.h"
// The owner and full unit ID identify one request per stranded group head.
// No raw pointers, reservations or sleeping activities survive a load.
#include <map>
#include <vector>
namespace Rescue
{
    const int pickupLifetime = 12;
    struct Request
    {
        int group, role, x, y, count, expires, ship, pickup;
        bool review;
    };
    typedef std::map<int,Request> Queue;
    static Queue requests[MAX_PC_PLAYERS];
    static Dispatch::Index locations[MAX_PC_PLAYERS];
    static void removeRequest(int owner, int id)
    {
        Queue& q = requests[owner];
        Queue::iterator it=q.find(id);
        if (it==q.end()) return;
        locations[owner].erase(id,it->second.x,it->second.y);
        q.erase(it);
    }
    bool enabled = false;
    void changed()
    {
        // A distant canal or treaty must not cancel every ongoing pickup.
        // Recheck on the passenger's next activation when it can move again.
        if (!enabled) return;
        for (int i=0; i<MAX_PC_PLAYERS; ++i)
            for (Queue::iterator it=requests[i].begin(); it!=requests[i].end(); ++it)
                it->second.review = true;
    }
    void reset()
    {
        for (int i=0; i<MAX_PC_PLAYERS; ++i)
        {
            requests[i].clear();
            locations[i].clear();
        }
        enabled = false;
    }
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
                if (it->second.expires <= now) removeRequest(i,(it++)->first);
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
            u.getGroup()->getNumUnits(), GC.getGame().getGameTurn()+4+(u.getID()%3), -1, -1, false };
        removeRequest(u.getOwner(),u.getID());
        requests[u.getOwner()][u.getID()] = r;
        locations[u.getOwner()].add(u.getID(),r.x,r.y);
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
            removeRequest(u.getOwner(),u.getID());
            if (u.getGroup()) u.getGroup()->invalidateIsStrandedCache();
            return false;
        }
        if (r.review)
        {
            it->second.review = false;
            u.getGroup()->invalidateIsStrandedCache();
            if (!u.getGroup()->isStranded())
            {
                removeRequest(u.getOwner(),u.getID());
                return false;
            }
        }
        u.getGroup()->pushMission(MISSION_SKIP);
        return true;
    }
    CvUnit* carrier(const CvSelectionGroup& ship, const CvUnit& u)
    {
        // Remote loading works on one hull at a time. Standard groups may
        // split. Size Matters groups must fit without splitting a unit.
        const bool sm = GC.getGame().isOption(GAMEOPTION_COMBAT_SIZE_MATTERS);
        const int need = sm ? u.getGroup()->getNumUnitCargoVolumeTotal() : u.getGroup()->getNumUnits();
        CvUnit* best = NULL;
        int most = 0;
        foreach_(CvUnit* boat, ship.units())
        {
            if (boat->isDelayedDeath()) continue;
            const int slots = boat->cargoSpaceAvailable(u.getSpecialUnitType(), u.getDomainType());
            if (slots <= most || (sm && slots < need)) continue;
            bool compatible = true;
            foreach_(const CvUnit* member, u.getGroup()->units())
            {
                if (!boat->cargoSpaceAvailable(member->getSpecialUnitType(), member->getDomainType()))
                {
                    compatible = false;
                    break;
                }
            }
            if (!compatible) continue;
            if (slots >= need) return boat;
            best = boat;
            most = slots;
        }
        return best;
    }
    CvPlot* pickupPlot(const CvSelectionGroup& ship, const CvUnit& u)
    {
        if (!use(u) || ship.getOwner()!=u.getOwner() || !ship.getHeadUnit()) return NULL;
        const Queue& q = requests[u.getOwner()];
        Queue::const_iterator it = q.find(u.getID());
        if (it==q.end() || it->second.ship!=ship.getID() || !matches(it->second,u) || !carrier(ship,u))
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
    Dispatch::Search search;
    search.start(locations[owner],getX(),getY());
    search.prefer(Dispatch::preferred(*this,Dispatch::PICKUP));
    for (int id=search.next(); id>=0; id=search.next(bestID>=0))
    {
        if (UnitWork::defer(this)) break;
        Queue::const_iterator it=q.find(id);
        if (it==q.end()) continue;
        const Request r = it->second;
        if (role!=NO_UNITAI && r.role!=role) continue;
        const int weight = 1000 * std::min(1000, r.count);
        if (weight <= bestScore) continue;
        CvUnit* u = GET_PLAYER(owner).getUnit(id);
        if (u && u->getOwner()==owner && u->getID()==id && assigned(r,*u)) continue;
        if (!u || u->getID()!=id || u->getOwner()!=owner || !matches(r,*u))
        {
            removeRequest(owner,id);
            continue;
        }
        if (!carrier(*getGroup(),*u)) continue;
        std::vector<std::pair<int,int> > shores;
        foreach_(CvPlot* coast, u->plot()->adjacent())
        {
            if (!coast->isWater() || coast->isVisibleEnemyUnit(this)
                || (SmartPath::use(*this) && !SmartPath::connected(*getGroup(), *coast))) continue;
            shores.push_back(std::make_pair(stepDistance(getX(),getY(),coast->getX(),coast->getY()),
                GC.getMap().plotNum(coast->getX(),coast->getY())));
        }
        std::sort(shores.begin(),shores.end());
        for (size_t n=0; n<shores.size(); ++n)
        {
            CvPlot* coast=GC.getMap().plotByIndex(shores[n].second);
            const int bound = std::min(std::min(maxTurns, pickupLifetime), weight/(bestScore+1)-1);
            if (bound < 0) break;
            if (UnitWork::defer(this)) break;
            if (bestID!=id && Dispatch::defer(*this,*coast,Dispatch::PICKUP,0,bound,-1,u)) break;
            int turns=0;
            if (!atPlot(coast) && !UnitWork::probe(*this,coast,0,&turns,bound)) continue;
            if (turns>bound) continue;
            bestScore=weight/(turns+1);
            bestID=id;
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
    chosen->second.expires=GC.getGame().getGameTurn()+pickupLifetime;
    // The existing pickup mission follows the passenger and loads from shore.
    // Mission callbacks may immediately move or split either group.
    if (getGroup()->pushMissionInternal(MISSION_MOVE_TO_UNIT,owner,bestID,0,false,false,MISSIONAI_PICKUP,NULL,target))
        return true;
    chosen=q.find(bestID);
    if (chosen!=q.end() && chosen->second.ship==shipID) removeRequest(owner,bestID);
    return false;
}
