// One lazy census, then refresh changed heads. A preference is not a mission.
// Only the selected group can issue its own orders, after live checks.
#include "SmartDispatch.h"
#include <set>
namespace Dispatch
{
    typedef std::pair<int,int> Job;
    struct Offer
    {
        int id, group, x, y, destination, build, flags;
    };
    struct Roster
    {
        struct Entry { int role,x,y; };
        std::map<int,Entry> heads;
        std::set<int> dirty;
        bool ready;
        std::map<int,Index> byRole;
        std::map<Job,Offer> offers;
        std::map<int,Job> nominated;
        std::set<Job> retry;
        Roster() : ready(false) {}
        void clear(bool newRound)
        {
            retry.clear();
            if (newRound)
                for (std::map<Job,Offer>::const_iterator it=offers.begin(); it!=offers.end(); ++it)
                    retry.insert(it->first);
            if (!newRound)
            {
                ready=false;
                byRole.clear();
                heads.clear();
                dirty.clear();
            }
            offers.clear();
            nominated.clear();
        }
    };
    static Roster rosters[MAX_PC_PLAYERS];
    void forget(int owner)
    {
        if (owner>=0 && owner<MAX_PC_PLAYERS) rosters[owner].clear(false);
    }
    void reset()
    {
        for (int i=0; i<MAX_PC_PLAYERS; ++i) rosters[i].clear(false);
    }
    void beginRound()
    {
        for (int i=0; i<MAX_PC_PLAYERS; ++i) rosters[i].clear(true);
    }
    int preferred(const CvUnit& unit, Duty duty)
    {
        const Roster& roster=rosters[unit.getOwner()];
        std::map<int,Job>::const_iterator it=roster.nominated.find(unit.getID());
        if (it==roster.nominated.end() || it->second.first!=duty) return -1;
        return it->second.second;
    }

    static int role(const CvUnit& u)
    {
        switch (u.AI_getUnitAIType())
        {
        case UNITAI_SETTLER_SEA: return UNITAI_ASSAULT_SEA;
        case UNITAI_CITY_COUNTER:
        case UNITAI_CITY_SPECIAL: return UNITAI_CITY_DEFENSE;
        default: return u.AI_getUnitAIType();
        }
    }
    static bool idle(const CvUnit& u)
    {
        const CvSelectionGroup* g=u.getGroup();
        return g && u.plot() && !u.isDelayedDeath() && !u.isCargo() && !u.isAutomated()
            && g->getHeadUnit()==&u && g->getActivityType()==ACTIVITY_AWAKE
            && !g->getLengthMissionQueue() && g->AI_getMissionAIType()==NO_MISSIONAI
            && !g->hasMoved() && g->canAllMove() && !g->isBusy() && !g->isCargoBusy();
    }
    void changed(const CvUnit& u)
    {
        const int owner=u.getOwner();
        if (owner>=0 && owner<MAX_PC_PLAYERS && rosters[owner].ready) rosters[owner].dirty.insert(u.getID());
    }
    static void add(Roster& roster,const CvUnit& u)
    {
        if (!u.plot() || !u.getGroup() || u.getGroup()->getHeadUnit()!=&u || u.isDelayedDeath()) return;
        const Roster::Entry e={role(u),u.getX(),u.getY()};
        roster.heads[u.getID()]=e;
        roster.byRole[e.role].add(u.getID(),e.x,e.y);
    }
    static void census(Roster& roster, PlayerTypes owner)
    {
        // Availability changes even on a quiet tile. Test it at dispatch.
        if (!roster.ready)
        {
            roster.ready=true;
            foreach_(const CvSelectionGroup* group, GET_PLAYER(owner).groups())
            {
                const CvUnit* u=group->getHeadUnit();
                if (u && u->getOwner()==owner) add(roster,*u);
            }
        }
        for (std::set<int>::const_iterator it=roster.dirty.begin(); it!=roster.dirty.end(); ++it)
        {
            if (roster.heads.count(*it))
            {
                const Roster::Entry e=roster.heads[*it];
                roster.byRole[e.role].erase(*it,e.x,e.y);
                roster.heads.erase(*it);
            }
            const CvUnit* u=GET_PLAYER(owner).getUnit(*it);
            if (u && u->getID()==*it && u->getOwner()==owner) add(roster,*u);
        }
        roster.dirty.clear();
    }
    static bool capable(const CvUnit& u, const CvPlot& goal, Duty duty, int build, const CvUnit* passenger)
    {
        if (goal.isVisibleEnemyUnit(&u)) return false;
        if (duty==WORK)
        {
            if (build<0 ? !u.canBuildRoute() : !u.canBuild(&goal,(BuildTypes)build)) return false;
            return SmartPath::workArea(u,goal,u.getArea()==goal.getArea() || u.getDomainType()==DOMAIN_SEA);
        }
        if (duty==GUARD)
        {
            // Protect existing local garrisons from being counted as free.
            if (!u.canDefend() || u.plot()->isCity(true) || u.atPlot(&goal)) return false;
            if (!SmartPath::use(u)) return u.getArea()==goal.getArea() || u.getGroup()->canMoveAllTerrain();
        }
        else if (!passenger || u.getGroup()->hasCargo() || !Rescue::carrier(*u.getGroup(),*passenger)) return false;
        return !SmartPath::use(u) || SmartPath::connected(*u.getGroup(),goal);
    }

    bool defer(const CvUnit& self, const CvPlot& goal, Duty duty, int flags,
               int maxTurns, int build, const CvUnit* passenger)
    {
        const PlayerTypes owner=self.getOwner();
        const int distance=stepDistance(self.getX(),self.getY(),goal.getX(),goal.getY());
        if (distance==0 || maxTurns<0 || owner<0 || owner>=MAX_PC_PLAYERS) return false;
        Roster& roster=rosters[owner];
        const int destination=GC.getMap().plotNum(goal.getX(),goal.getY());
        const Job job(duty,passenger ? passenger->getID() : destination);
        // An unserved preference may never block the same job two rounds running.
        if (roster.retry.count(job)) return false;
        std::map<Job,Offer>::iterator saved=roster.offers.find(job);
        if (saved!=roster.offers.end())
        {
            const Offer offer=saved->second;
            if (offer.id==self.getID()) return false;
            CvUnit* u=GET_PLAYER(owner).getUnit(offer.id);
            if (u && u->getOwner()==owner && u->getID()==offer.id && u->getGroupID()==offer.group
                && offer.destination==destination && offer.flags==flags && offer.build==build
                && role(*u)==role(self) && u->getDomainType()==self.getDomainType()
                && u->getX()==offer.x && u->getY()==offer.y && idle(*u)
                && stepDistance(offer.x,offer.y,goal.getX(),goal.getY())<distance
                && capable(*u,goal,duty,build,passenger)) return true;
            roster.offers.erase(saved);
            roster.nominated.erase(offer.id);
        }
        if (!roster.ready || !roster.dirty.empty()) census(roster,owner);
        Search peers;
        peers.start(roster.byRole[role(self)],goal.getX(),goal.getY(),NULL,distance-1);
        int probes=0;
        for (int id=peers.next(); id>=0; id=peers.next())
        {
            if (id==self.getID() || roster.nominated.count(id)) continue;
            CvUnit* u=GET_PLAYER(owner).getUnit(id);
            if (!u || u->getID()!=id || u->getOwner()!=owner || !idle(*u)
                || u->getDomainType()!=self.getDomainType() || role(*u)!=role(self)
                || stepDistance(u->getX(),u->getY(),goal.getX(),goal.getY())>=distance
                || !capable(*u,goal,duty,build,passenger)) continue;
            // Avoid a second all-pairs search. Probe at most two closer heads.
            const int bound=std::min(maxTurns,duty==PICKUP ? 12 : 4);
            int turns=0;
            if (!u->atPlot(&goal))
            {
                if (++probes>2) break;
                if (!u->generatePath(&goal,flags,false,&turns,bound) || turns>bound) continue;
            }
            const Offer offer={id,u->getGroupID(),u->getX(),u->getY(),destination,build,flags};
            roster.offers[job]=offer;
            roster.nominated[id]=job;
            return true;
        }
        return false;
    }
}
