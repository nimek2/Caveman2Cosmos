#include "UnitWork.h"
// Included by CvUnitAI after SmartSupport. Provider and request indices hold
// IDs only. The chosen group always issues its own orders after live checks.
#include "SmartAssignments.h"
namespace Assignments
{
    enum Kind { INVESTIGATE, DETECT, PORT, FERRY, AIR, RELIGION, CORPORATION, HURRY,
                CONVOY, DECK, MISSILE, BODYGUARD };
    typedef std::pair<Kind,int> Job;
    typedef std::pair<Job,int> Ticket;
    struct Location { int x,y,role; bool carrier; };
    struct Offer
    {
        Ticket ticket;
        int group, targetGroup, targetOwner, turn, strength;
        UnitAITypes role;
        bool accepted;
    };
    typedef std::map<int,Offer> Offers;
    struct Board
    {
        bool ready;
        std::map<int,Location> roster;
        std::map<int,Dispatch::Index> roles;
        Dispatch::Index carriers;
        Offers offers;
        std::set<Ticket> retry;
        std::set<int> dirty;
        Board() : ready(false) {}
    };
    struct Listings
    {
        std::map<Job,Dispatch::Index> sites;
        std::set<int> dirty;
    };
    static Board boards[MAX_PC_PLAYERS];
    static std::map<int,Listings> markets;
    static bool active=false;
    void forget(int owner)
    {
        if (owner>=0 && owner<MAX_PC_PLAYERS) boards[owner]=Board();
        markets.clear();
    }
    void reset()
    {
        if (active)
            for (int i=0; i<MAX_PC_PLAYERS; ++i) boards[i]=Board();
        markets.clear();
        active=false;
    }
    void beginRound(bool on)
    {
        if (!on) { reset(); return; }
        active=true;
        markets.clear();
        for (int i=0; i<MAX_PC_PLAYERS; ++i)
        {
            Board& b=boards[i];
            Offers old;
            old.swap(b.offers);
            // Membership survives. Offers and vacancies have round lifetimes.
            b.retry.clear();
            for (Offers::const_iterator it=old.begin(); it!=old.end(); ++it)
            {
                const Offer& o=it->second;
                if (!o.accepted) b.retry.insert(o.ticket);
                else if (AIPlans::enabled && o.turn+1==GC.getGame().getGameTurn()) b.offers.insert(*it);
            }
        }
    }
    static bool use(const CvUnit& u)
    {
        return active && Support::use(u.getOwner()) && !u.isNPC() && u.plot() && u.getGroup()
            && !u.isDelayedDeath() && !u.isCargo() && !u.isAutomated() && u.isGroupHead();
    }
    static int index(const CvPlot& plot) { return GC.getMap().plotNum(plot.getX(),plot.getY()); }
    void cityChanged(const CvPlot& p, bool ownership)
    {
        if (!ownership)
        {
            std::map<int,Listings>::iterator it=markets.find(p.getOwner());
            if (it!=markets.end()) it->second.dirty.insert(index(p));
            return;
        }
        // Retain the old owner's removal even if the plot is no longer a city.
        for (std::map<int,Listings>::iterator it=markets.begin(); it!=markets.end(); ++it)
            it->second.dirty.insert(index(p));
    }
    void changed(const CvUnit& u)
    {
        const int owner=u.getOwner();
        if (owner>=0 && owner<MAX_PC_PLAYERS && boards[owner].ready) boards[owner].dirty.insert(u.getID());
    }
    static void add(Board& b, const CvUnit& u)
    {
        if (!u.plot() || u.isDelayedDeath()) return;
        const Location l={u.getX(),u.getY(),u.AI_getUnitAIType(),u.isCarrier()};
        b.roster[u.getID()]=l;
        b.roles[l.role].add(u.getID(),l.x,l.y);
        if (l.carrier) b.carriers.add(u.getID(),l.x,l.y);
    }
    static Board& roster(PlayerTypes owner)
    {
        Board& b=boards[owner];
        if (!b.ready)
        {
            foreach_(const CvUnit* u, GET_PLAYER(owner).units()) add(b,*u);
            b.ready=true;
        }
        for (std::set<int>::const_iterator it=b.dirty.begin(); it!=b.dirty.end(); ++it)
        {
            if (b.roster.count(*it))
            {
                const Location l=b.roster[*it];
                b.roles[l.role].erase(*it,l.x,l.y);
                if (l.carrier) b.carriers.erase(*it,l.x,l.y);
                b.roster.erase(*it);
            }
            const CvUnit* u=GET_PLAYER(owner).getUnit(*it);
            if (u && u->getID()==*it && u->getOwner()==owner) add(b,*u);
        }
        b.dirty.clear();
        return b;
    }
    static bool available(const CvUnit& u)
    {
        return use(u) && Dispatch::idle(u) && !u.AI_isAwaitingContract();
    }
    static bool connected(const CvUnit& u, const CvPlot& p)
    {
        return !SmartPath::use(u) || SmartPath::connected(*u.getGroup(),p,true);
    }
    bool detects(const CvUnit& u, InvisibleTypes type)
    {
        if (type==NO_INVISIBLE) return false;
        if (GC.getGame().isOption(GAMEOPTION_COMBAT_HIDE_SEEK)) return u.visibilityIntensityTotal(type)>0;
        for (int i=0; i<u.getNumSeeInvisibleTypes(); ++i)
            if (u.getSeeInvisibleType(i)==type) return true;
        return false;
    }
    template<class Range>
    static bool covered(const Range& units, PlayerTypes owner, InvisibleTypes type, const CvUnit* skip=NULL)
    {
        foreach_(const CvUnit* u, units)
            if (u!=skip && u->getOwner()==owner && !u->isCargo() && !u->isDelayedDeath() && detects(*u,type)) return true;
        return false;
    }
    static bool cityNeeds(const CvCity& city, Job job)
    {
        const CvPlot& p=*city.plot();
        switch (job.first)
        {
        case INVESTIGATE: return p.getNumCriminals()>0;
        case DETECT: return !covered(p.units(),city.getOwner(),(InvisibleTypes)job.second);
        case RELIGION: return !city.isHasReligion((ReligionTypes)job.second);
        case CORPORATION: return !city.isHasCorporation((CorporationTypes)job.second);
        case PORT: return city.getProductionUnitAI()==job.second
                || p.getNumPlayerUnitAI((UnitAITypes)job.second,city.getOwner())>0;
        case FERRY: return city.AI_getWorkersNeeded()>0;
        case AIR: return city.AI_neededAirDefenders()>0;
        case HURRY: return city.isProduction();
        default: return false;
        }
    }
    static const Dispatch::Index& sites(PlayerTypes owner, Job job)
    {
        Listings& m=markets[owner];
        for (std::set<int>::const_iterator it=m.dirty.begin(); it!=m.dirty.end(); ++it)
        {
            const CvPlot* p=GC.getMap().plotByIndex(*it);
            const CvCity* city=p->getPlotCity();
            for (std::map<Job,Dispatch::Index>::iterator j=m.sites.begin(); j!=m.sites.end(); ++j)
            {
                j->second.erase(*it,p->getX(),p->getY());
                if (city && city->getOwner()==owner && cityNeeds(*city,j->first))
                    j->second.add(*it,p->getX(),p->getY());
            }
        }
        m.dirty.clear();
        if (!m.sites.count(job))
        {
            Dispatch::Index& list=m.sites[job];
            foreach_(const CvCity* c, GET_PLAYER(owner).cities())
                if (cityNeeds(*c,job)) list.add(index(*c->plot()),c->getX(),c->getY());
        }
        return m.sites[job];
    }
    // The legacy mode walks the original free list in its original order.
    class Cities
    {
        PlayerTypes owner;
        int cursor;
        Dispatch::Search search;
        bool indexed;
    public:
        Cities(const CvUnit& u, PlayerTypes player, Kind kind, int key=0)
            : owner(player), cursor(-1), indexed(use(u))
        {
            if (indexed)
            {
                const Job job(kind,key);
                search.start(sites(owner,job),u.getX(),u.getY());
                const Offers& offers=boards[u.getOwner()].offers;
                Offers::const_iterator it=offers.find(u.getID());
                if (it!=offers.end() && it->second.ticket.first==job && it->second.targetOwner==owner)
                    search.prefer(it->second.ticket.second);
            }
        }
        CvCity* next()
        {
            if (!indexed) return cursor<0 ? GET_PLAYER(owner).firstCity(&cursor) : GET_PLAYER(owner).nextCity(&cursor);
            for (int n=search.next(); n>=0; n=search.next())
            {
                CvCity* city=GC.getMap().plotByIndex(n)->getPlotCity();
                if (city && city->getOwner()==owner) return city;
            }
            return NULL;
        }
    };
    class Units
    {
        PlayerTypes owner;
        int cursor;
        UnitAITypes role;
        Dispatch::Search search;
    public:
        bool indexed;
        Units(const CvUnit& u, UnitAITypes ai, bool on)
            : owner(u.getOwner()),cursor(-1),role(ai),indexed(on && use(u))
        {
            if (indexed)
            {
                Board& b=roster(owner);
                search.start(role==NO_UNITAI ? b.carriers : b.roles[role],u.getX(),u.getY());
                Offers::const_iterator it=b.offers.find(u.getID());
                if (it!=b.offers.end() && it->second.targetGroup>=0 && (role==NO_UNITAI || it->second.ticket.first.second==role))
                    search.prefer(it->second.ticket.second);
            }
        }
        CvUnit* next()
        {
            if (!indexed) return cursor<0 ? GET_PLAYER(owner).firstUnit(&cursor) : GET_PLAYER(owner).nextUnit(&cursor);
            for (int id=search.next(); id>=0; id=search.next())
            {
                CvUnit* u=GET_PLAYER(owner).getUnit(id);
                if (u && u->getID()==id && u->getOwner()==owner && u->plot() && !u->isDelayedDeath()
                    && (role==NO_UNITAI || u->AI_getUnitAIType()==role)) return u;
            }
            return NULL;
        }
        CvSelectionGroup* group()
        {
            if (!indexed)
            {
                CvSelectionGroup* g;
                do { g=cursor<0 ? GET_PLAYER(owner).firstSelectionGroup(&cursor) : GET_PLAYER(owner).nextSelectionGroup(&cursor); }
                while (g && !g->getNumUnits());
                return g;
            }
            while (CvUnit* u=next()) if (u->getGroup() && u->isGroupHead()) return u->getGroup();
            return NULL;
        }
    };
    static bool specialist(UnitAITypes role)
    {
        return role==UNITAI_INVESTIGATOR || role==UNITAI_SEE_INVISIBLE || role==UNITAI_SEE_INVISIBLE_SEA
            || role==UNITAI_ESCORT || role==UNITAI_HUNTER_ESCORT;
    }
    static bool holdsPost(const CvUnit& u)
    {
        const CvPlot& p=*u.plot();
        if (!p.getPlotCity() || p.getOwner()!=u.getOwner()) return false;
        if (u.AI_getUnitAIType()==UNITAI_INVESTIGATOR)
            return p.getNumCriminals()>0 && p.getNumPlayerUnitAI(UNITAI_INVESTIGATOR,u.getOwner())<=p.getNumCriminals();
        if (u.AI_getUnitAIType()==UNITAI_SEE_INVISIBLE || u.AI_getUnitAIType()==UNITAI_SEE_INVISIBLE_SEA)
            for (int i=0; i<GC.getNumInvisibleInfos(); ++i)
                if (detects(u,(InvisibleTypes)i) && !covered(p.units(),u.getOwner(),(InvisibleTypes)i,&u)) return true;
        return false;
    }
    static bool live(const CvUnit& u, const Offer& o)
    {
        if (!use(u) || u.getGroupID()!=o.group || u.AI_getUnitAIType()!=o.role) return false;
        if (!o.accepted) return available(u);
        const MissionAITypes ai=u.getGroup()->AI_getMissionAIType();
        if (ai==NO_MISSIONAI) return !u.getGroup()->getLengthMissionQueue();
        if (o.targetGroup>=0)
        {
            const CvUnit* target=u.getGroup()->AI_getMissionAIUnit();
            return ai==MISSIONAI_GROUP && target && target->getID()==o.ticket.second && target->getOwner()==u.getOwner();
        }
        return (ai==MISSIONAI_INVESTIGATOR_RESPONSE || ai==MISSIONAI_SEE_INVISIBLE_MAINTAIN
            || ai==MISSIONAI_SEE_INVISIBLE_SEA_MAINTAIN)
            && u.getGroup()->AI_getMissionAIPlot()==GC.getMap().plotByIndex(o.ticket.second);
    }
    static void put(Board& b, const CvUnit& u, Ticket ticket, int owner, int group, bool accepted, int strength=0)
    {
        const Offer offer={ticket,u.getGroupID(),group,owner,GC.getGame().getGameTurn(),strength,u.AI_getUnitAIType(),accepted};
        b.offers[u.getID()]=offer;
        if (!accepted) SmartUnits::wake(u.getOwner(),u.getGroupID());
    }
    static bool missing(const CvUnit& target, InvisibleTypes type)
    {
        return !covered(target.getGroup()->units(),target.getOwner(),type);
    }
    static bool canServe(const CvUnit& u, const CvPlot& p, const CvUnit* target, InvisibleTypes type, int strength)
    {
        if (u.getGroup()->getNumUnits()!=1 || p.isVisibleEnemyUnit(&u)) return false;
        if (type!=NO_INVISIBLE && !detects(u,type)) return false;
        if (target)
        {
            if (&u==target || u.getGroup()==target->getGroup() || u.getDomainType()!=target->getDomainType()
                || !u.canJoinGroup(&p,target->getGroup())) return false;
            if (type==NO_INVISIBLE && (!u.canDefend() || u.getGroup()->getStrength()<strength)) return false;
        }
        return u.atPlot(&p) || connected(u,p);
    }
    static int vacancies(const CvCity& city, InvisibleTypes type)
    {
        const CvPlot& p=*city.plot();
        if (type!=NO_INVISIBLE) return !covered(p.units(),city.getOwner(),type);
        const int criminals=p.getNumCriminals();
        const int local=p.getNumPlayerUnitAI(UNITAI_INVESTIGATOR,city.getOwner());
        return std::max(0,criminals-local);
    }
    static bool nominate(PlayerTypes owner, const CvPlot& p, const CvUnit* target, UnitAITypes role,
                         InvisibleTypes type, int strength, int need, const CvUnit* actor=NULL)
    {
        if (need<=0) return true;
        Board& b=roster(owner);
        const Kind kind=type!=NO_INVISIBLE ? DETECT : target ? BODYGUARD : INVESTIGATE;
        const Ticket ticket(Job(kind,type),target ? target->getID() : index(p));
        const int group=target ? target->getGroupID() : -1;
        for (Offers::const_iterator it=b.offers.begin(); it!=b.offers.end(); ++it)
        {
            const Offer& o=it->second;
            if (o.targetGroup!=group || o.ticket.second!=ticket.second || o.ticket.first.first!=kind) continue;
            const CvUnit* u=GET_PLAYER(owner).getUnit(it->first);
            if (u && live(*u,o) && (type==NO_INVISIBLE || detects(*u,type))
                && (kind!=BODYGUARD || (o.role==role && u->getGroup()->getStrength()>=strength))
                && (target || !u->atPlot(&p)) && --need<=0) return true;
        }
        if (b.retry.count(ticket)) return false;
        Dispatch::Search search;
        const int radius=actor ? stepDistance(actor->getX(),actor->getY(),p.getX(),p.getY())-1 : -1;
        if (actor && radius<1) return false;
        search.start(b.roles[role],p.getX(),p.getY(),NULL,radius);
        int probes=0;
        for (int id=search.next(); id>=0 && probes<2; id=search.next())
        {
            const CvUnit* u=GET_PLAYER(owner).getUnit(id);
            if (!u || !available(*u) || u->AI_getUnitAIType()!=role || b.offers.count(id) || holdsPost(*u) || (!target && u->atPlot(&p))
                || !canServe(*u,p,target,type,strength)) continue;
            if (type!=NO_INVISIBLE && u->AI_beneficialPropertyValueToCity(NULL,NO_PROPERTY)<0) continue;
            if (!u->atPlot(&p))
            {
                ++probes;
                if (!u->generatePath(&p,MOVE_WITH_CAUTION,false)) continue;
            }
            put(b,*u,ticket,owner,group,false,strength);
            return true;
        }
        return false;
    }
    bool request(const CvUnit& target, UnitAITypes role, InvisibleTypes type, int strength)
    {
        if (!use(target) || !specialist(role)) return false;
        if (type!=NO_INVISIBLE && !missing(target,type)) return true;
        return nominate(target.getOwner(),*target.plot(),&target,role,type,strength,1);
    }
    bool cityRequest(const CvCity& city, InvisibleTypes type)
    {
        if (!Support::use(city.getOwner())) return false;
        return nominate(city.getOwner(),*city.plot(),NULL,type==NO_INVISIBLE ? UNITAI_INVESTIGATOR : UNITAI_SEE_INVISIBLE,
            type,0,vacancies(city,type));
    }
    static bool enact(CvUnit& u, const Offer& o)
    {
        const PlayerTypes owner=u.getOwner();
        const InvisibleTypes type=(InvisibleTypes)o.ticket.first.second;
        CvUnit* target=NULL;
        CvPlot* p=NULL;
        if (o.targetGroup>=0)
        {
            target=GET_PLAYER(owner).getUnit(o.ticket.second);
            if (!target || target->getID()!=o.ticket.second || !use(*target) || target->getGroupID()!=o.targetGroup
                || (type!=NO_INVISIBLE && !missing(*target,type))) return false;
            p=target->plot();
        }
        else
        {
            p=GC.getMap().plotByIndex(o.ticket.second);
            if (!p->getPlotCity() || p->getOwner()!=owner || !vacancies(*p->getPlotCity(),type)) return false;
        }
        if (!canServe(u,*p,target,type,o.strength)) return false;
        if (u.atPlot(p))
        {
            if (!target) return false;
            u.getGroup()->mergeIntoGroup(target->getGroup());
            return true;
        }
        if (!UnitWork::probe(u,p,MOVE_WITH_CAUTION,NULL,MAX_INT)) return false;
        const CvPlot* step=u.getPathEndTurnPlot();
        if (!step || u.atPlot(step)) return false;
        const MissionAITypes mission=target ? MISSIONAI_GROUP : type==NO_INVISIBLE ? MISSIONAI_INVESTIGATOR_RESPONSE
            : u.getDomainType()==DOMAIN_SEA ? MISSIONAI_SEE_INVISIBLE_SEA_MAINTAIN : MISSIONAI_SEE_INVISIBLE_MAINTAIN;
        const int id=u.getID();
        put(boards[owner],u,o.ticket,owner,o.targetGroup,true,o.strength);
        if (u.getGroup()->pushMissionInternal(MISSION_MOVE_TO,step->getX(),step->getY(),MOVE_WITH_CAUTION,
            false,false,mission,p,target)) return true;
        boards[owner].offers.erase(id);
        return false;
    }
    static bool serve(CvUnit& u)
    {
        UnitWork::Section timing("Assignments::serve");
        if (!use(u) || !specialist(u.AI_getUnitAIType()) || u.AI_isAwaitingContract()) return false;
        Board& b=boards[u.getOwner()];
        const int id=u.getID();
        if (b.offers.count(id))
        {
            const Offer order=b.offers[id];
            b.offers.erase(id);
            if (live(u,order) && enact(u,order)) return true;
        }
        const bool investigate=u.AI_getUnitAIType()==UNITAI_INVESTIGATOR;
        if (!investigate && u.AI_getUnitAIType()!=UNITAI_SEE_INVISIBLE && u.AI_getUnitAIType()!=UNITAI_SEE_INVISIBLE_SEA)
            return false;
        if (holdsPost(u))
            return u.getGroup()->pushMissionInternal(MISSION_SKIP,u.getX(),u.getY(),0,false,false,
                investigate ? MISSIONAI_INVESTIGATOR_MAINTAIN : u.getDomainType()==DOMAIN_SEA ?
                MISSIONAI_SEE_INVISIBLE_SEA_MAINTAIN : MISSIONAI_SEE_INVISIBLE_MAINTAIN,u.plot());
        for (int i=investigate ? -1 : 0; i<(investigate ? 0 : GC.getNumInvisibleInfos()); ++i)
        {
            const InvisibleTypes type=(InvisibleTypes)i;
            if (!investigate && !detects(u,type)) continue;
            Cities cities(u,u.getOwner(),investigate ? INVESTIGATE : DETECT,i);
            while (CvCity* c=cities.next())
            {
                if (UnitWork::defer(&u)) return false;
                const int need=vacancies(*c,type);
                if (u.atPlot(c->plot()) || !need) continue;
                if (nominate(u.getOwner(),*c->plot(),NULL,u.AI_getUnitAIType(),type,0,need,&u)) continue;
                const Ticket ticket(Job(investigate ? INVESTIGATE : DETECT,i),index(*c->plot()));
                const Offer order={ticket,u.getGroupID(),-1,u.getOwner(),GC.getGame().getGameTurn(),0,u.AI_getUnitAIType(),false};
                b.offers.erase(id);
                if (enact(u,order)) return true;
            }
        }
        return false;
    }

    // One supply count per eligible group. Ships already dispatched reserve
    // their remaining capacity, not the volume of the hull or its passengers.
    static bool compatible(const CvUnit& hull, const CvSelectionGroup& passengers)
    {
        foreach_(const CvUnit* member,passengers.units())
            if (!hull.cargoSpaceAvailable(member->getSpecialUnitType(),member->getDomainType())) return false;
        return true;
    }
    static int freeSpace(const CvSelectionGroup& group, const CvUnit& passenger)
    {
        const bool sm=GC.getGame().isOption(GAMEOPTION_COMBAT_SIZE_MATTERS);
        const int need=sm ? passenger.getGroup()->getNumUnitCargoVolumeTotal() : 1;
        int total=0;
        foreach_(const CvUnit* ship,group.units())
        {
            if (ship->isDelayedDeath()) continue;
            const int room=ship->cargoSpaceAvailable(passenger.getSpecialUnitType(),passenger.getDomainType());
            if (room<need) continue;
            if (compatible(*ship,*passenger.getGroup())) total+=room;
        }
        return total;
    }
    static bool portOpen(const CvUnit& ship, const CvCity& city, UnitAITypes role, bool production)
    {
        const bool sm=GC.getGame().isOption(GAMEOPTION_COMBAT_SIZE_MATTERS);
        const CvUnit* first=NULL;
        int need=0;
        foreach_(const CvUnit* u,city.plot()->units())
        {
            if (u->getOwner()!=ship.getOwner() || !u->getGroup() || !u->isGroupHead() || u->AI_getUnitAIType()!=role
                || (u->getDomainType()==DOMAIN_AIR && u->getUnitInfo().getAirRange()<=0)
                || u->isDelayedDeath() || u->isCargo() || (!production && GC.getGame().getGameTurn()-u->getGameTurnCreated()<=1)
                || !freeSpace(*ship.getGroup(),*u)) continue;
            if (!first) first=u;
            need+=sm ? u->getGroup()->getNumUnitCargoVolumeTotal() : u->getGroup()->getNumUnits();
        }
        if (production && city.getProductionUnitAI()==role && city.getProductionTurnsLeft()<4)
        {
            const CvUnitInfo& info=GC.getUnitInfo(city.getProductionUnit());
            const int size=sm ? std::max(1,info.getSMCargoVolume()) : 1;
            if ((info.getDomainType()!=DOMAIN_AIR || info.getAirRange()>0)
                && ship.cargoSpaceAvailable((SpecialUnitTypes)info.getSpecialUnitType(),info.getDomainType())>=size) need+=size;
        }
        if (need<=0) return false;
        const Board& b=boards[ship.getOwner()];
        const Ticket ticket(Job(PORT,role),index(*city.plot()));
        for (Offers::const_iterator it=b.offers.begin(); it!=b.offers.end(); ++it)
        {
            if (it->first==ship.getID() || it->second.ticket!=ticket || !it->second.accepted) continue;
            const CvUnit* other=GET_PLAYER(ship.getOwner()).getUnit(it->first);
            if (!other || !use(*other) || other->getGroupID()!=it->second.group
                || other->getGroup()->AI_getMissionAIType()!=MISSIONAI_PICKUP
                || other->getGroup()->AI_getMissionAIPlot()!=city.plot()) continue;
            need-=first ? freeSpace(*other->getGroup(),*first) : other->getGroup()->getCargoSpace();
        }
        return need>0;
    }
    static void book(const CvUnit& ship, const CvCity& city, UnitAITypes role)
    {
        if (use(ship)) put(boards[ship.getOwner()],ship,Ticket(Job(PORT,role),index(*city.plot())),ship.getOwner(),-1,true);
    }
    static int incomingAir(const CvUnit& self, const CvPlot& p)
    {
        if (!use(self)) return 0;
        const Offers& orders=boards[self.getOwner()].offers;
        int total=0;
        for (Offers::const_iterator it=orders.begin(); it!=orders.end(); ++it)
        {
            const Offer& o=it->second;
            if (!o.accepted || o.ticket.first.first!=AIR || o.ticket.second!=index(p) || it->first==self.getID()) continue;
            const CvUnit* u=GET_PLAYER(self.getOwner()).getUnit(it->first);
            if (u && use(*u) && !u->atPlot(&p) && u->getGroupID()==o.group
                && u->getGroup()->getLengthMissionQueue() && u->getGroup()->AI_getMissionAIPlot()==&p) ++total;
        }
        return total;
    }
    static bool rebase(CvUnit& u, const CvPlot& p)
    {
        Board& b=boards[u.getOwner()];
        const int id=u.getID();
        put(b,u,Ticket(Job(AIR,0),index(p)),p.getOwner(),-1,true);
        if (u.getGroup()->pushMissionInternal(MISSION_MOVE_TO,p.getX(),p.getY(),0,false,false,NO_MISSIONAI,&p)) return true;
        b.offers.erase(id);
        return false;
    }
    static bool airRoom(const CvUnit& u, const CvUnit& carrier)
    {
        if (!use(u)) return true;
        const bool sm=GC.getGame().isOption(GAMEOPTION_COMBAT_SIZE_MATTERS);
        int room=carrier.cargoSpaceAvailable(u.getSpecialUnitType(),u.getDomainType());
        const Offers& orders=boards[u.getOwner()].offers;
        for (Offers::const_iterator it=orders.begin(); it!=orders.end(); ++it)
        {
            const Offer& o=it->second;
            if (!o.accepted || (o.ticket.first.first!=MISSILE && o.ticket.first.first!=DECK)
                || o.ticket.second!=carrier.getID() || it->first==u.getID()) continue;
            const CvUnit* plane=GET_PLAYER(u.getOwner()).getUnit(it->first);
            if (plane && use(*plane) && plane->getGroupID()==o.group && plane->getGroup()->getLengthMissionQueue()
                && plane->getGroup()->AI_getMissionAIUnit()==&carrier) room-=sm ? plane->SMCargoVolume() : 1;
        }
        return room>=(sm ? u.SMCargoVolume() : 1);
    }
    static bool embark(CvUnit& u, CvUnit& carrier, Kind kind)
    {
        if (!airRoom(u,carrier) || !u.canLoadOntoUnit(&carrier,carrier.plot())) return false;
        if (u.atPlot(carrier.plot())) { u.setTransportUnit(&carrier); return true; }
        Board& b=boards[u.getOwner()];
        const int id=u.getID();
        put(b,u,Ticket(Job(kind,carrier.AI_getUnitAIType()),carrier.getID()),u.getOwner(),carrier.getGroupID(),true);
        if (u.getGroup()->pushMissionInternal(MISSION_MOVE_TO,carrier.getX(),carrier.getY(),0,false,false,
            MISSIONAI_LOAD_SPECIAL,carrier.plot(),&carrier)) return true;
        b.offers.erase(id);
        return false;
    }
    // A reverse preference lasts at most one round. Check the actual role,
    // capacity and path before deferring. Never defer the same job twice in
    // succession if a previously nominated group did something else.
    static bool defer(const CvUnit& self, const CvPlot& p, Kind kind, int key, const CvUnit* target=NULL,
                      int maxTurns=MAX_INT, bool production=false)
    {
        if (!use(self) || self.atPlot(&p)) return false;
        const int range=stepDistance(self.getX(),self.getY(),p.getX(),p.getY())-1;
        const Ticket ticket(Job(kind,key),target ? target->getID() : index(p));
        Board& b=roster(self.getOwner());
        if (b.retry.count(ticket)) return false;
        if (b.offers.count(self.getID()) && !b.offers[self.getID()].accepted && b.offers[self.getID()].ticket==ticket)
        {
            b.offers.erase(self.getID());
            return false;
        }
        Dispatch::Search search;
        search.start(b.roles[self.AI_getUnitAIType()],p.getX(),p.getY(),NULL,range);
        int probes=0;
        for (int id=search.next(); id>=0 && probes<2; id=search.next())
        {
            const CvUnit* u=GET_PLAYER(self.getOwner()).getUnit(id);
            if (!u || !available(*u) || u->AI_getUnitAIType()!=self.AI_getUnitAIType() || u->getDomainType()!=self.getDomainType() || u->getUnitType()!=self.getUnitType()
                || u->getGroup()->getNumUnits()!=1 || p.isVisibleEnemyUnit(u)) continue;
            if (b.offers.count(id) && (b.offers[id].accepted || b.offers[id].ticket!=ticket)) continue;
            switch (kind)
            {
            case CONVOY:
                if (!target || u==target || u->getGroup()==target->getGroup() || !u->canJoinGroup(&p,target->getGroup())
                    || u->getGroup()->baseMoves()<target->getGroup()->baseMoves() || u->hasCargo()) continue;
                break;
            case PORT:
                if (u->hasCargo() || !p.getPlotCity() || !portOpen(*u,*p.getPlotCity(),(UnitAITypes)key,production)) continue;
                break;
            case FERRY: if (!u->getUnitAICargo(UNITAI_WORKER) || !u->canCargoAllMove()) continue; break;
            case AIR: if (u->getDamage() || !u->canAirDefend(&p) || !u->canEnterPlot(&p)
                    || (u->plot()->getPlotCity() && u->plot()->getPlotCity()->AI_neededAirDefenders()>0)) continue;
                break;
            case DECK: case MISSILE: if (!target || !u->canLoadOntoUnit(target,&p) || !airRoom(*u,*target)) continue; break;
            case RELIGION: if (!u->canSpread(&p,(ReligionTypes)key)) continue; break;
            case CORPORATION: if (!u->canSpreadCorporation(&p,(CorporationTypes)key)) continue; break;
            case HURRY: if (!u->canHurry(&p)) continue; break;
            default: return false;
            }
            if (u->getDomainType()!=DOMAIN_AIR && !u->atPlot(&p))
            {
                if (!connected(*u,p)) continue;
                ++probes;
                int turns=0;
                if (!u->generatePath(&p,MOVE_WITH_CAUTION,false,&turns,maxTurns) || turns>maxTurns) continue;
            }
            put(b,*u,ticket,p.getOwner(),target ? target->getGroupID() : -1,false);
            return true;
        }
        return false;
    }
}
