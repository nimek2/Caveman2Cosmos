#include "UnitWork.h"
// Included after SmartDispatch.inl. Orders contain IDs only. An offer never
// moves another group or changes its mission queue.
#include "SmartSupport.h"
#include "CitySupportPolicy.h"
namespace Support
{
    bool enabled=false;
    typedef std::pair<DomainTypes,int> Skill; // NO_DOMAIN for city properties
    typedef std::map<Skill,int> Skills;
    struct Demand
    {
        int gap, injured, present, minimum;
        Demand() : gap(0), injured(0), present(0), minimum(0) {}
    };
    typedef std::map<Skill,Demand> Needs;
    struct Order
    {
        int plot, group, city, turn, travel;
        Skill skill;
        bool accepted;
    };
    typedef std::map<int,Order> Orders;
    struct Board
    {
        bool ready, productionReady;
        std::set<int> dirty, specialists;
        bool renewCities;
        std::map<int,std::vector<int> > occupants;
        std::map<int,int> contractSite, controllers;
        std::set<std::pair<int,Skill> > retry;
        std::map<int,Skills> skills, buildUp, released;
        typedef std::pair<int,int> Contract;
        std::map<Contract,int> travel;
        std::map<int,Needs> needs;
        std::map<int,std::set<int> > incoming, contracts;
        std::map<int,std::vector<std::pair<UnitAITypes,UnitTypes> > > training;
        Dispatch::Index providers[2], cities, wounded, stacks, shelters;
        Orders orders;
        Board() : ready(false), productionReady(false), renewCities(false) {}
        void release(int id)
        {
            Orders::iterator it=orders.find(id);
            if (it==orders.end()) return;
            incoming[it->second.plot].erase(id);
            orders.erase(it);
        }
        void reserve(const CvUnit& u, const CvPlot& p, Skill skill, bool accepted, int turns)
        {
            release(u.getID());
            const int n=GC.getMap().plotNum(p.getX(),p.getY());
            const Order order={n,u.getGroupID(),p.getPlotCity() ? p.getPlotCity()->getID() : -1,
                GC.getGame().getGameTurn(),turns,skill,accepted};
            orders[u.getID()]=order;
            incoming[n].insert(u.getID());
        }
    };
    static Board boards[MAX_PC_PLAYERS];
    static std::vector<UnitCombatTypes> classes;
    int healingCount() { return enabled ? (int)classes.size() : GC.getNumUnitCombatInfos(); }
    int healingClass(int index) { return enabled ? (int)classes[index] : index; }
    static int crime=-1;
    void forget(int owner)
    {
        if (owner>=0 && owner<MAX_PC_PLAYERS) boards[owner]=Board();
    }
    void reset()
    {
        if (enabled)
            for (int i=0; i<MAX_PC_PLAYERS; ++i) boards[i]=Board();
        classes.clear();
        enabled=false;
    }
    void beginRound(bool on)
    {
        if (!on) { reset(); return; }
        if (!enabled)
        {
            crime=GC.getInfoTypeForString("PROPERTY_CRIME",true);
            for (int i=0; i<GC.getNumUnitCombatInfos(); ++i)
                if (GC.getUnitCombatInfo((UnitCombatTypes)i).isHealsAs()) classes.push_back((UnitCombatTypes)i);
        }
        enabled=true;
        for (int i=0; i<MAX_PC_PLAYERS; ++i)
        {
            Board& b=boards[i];
            Orders saved;
            saved.swap(b.orders);
            b.retry.clear();
            b.incoming.clear();
            b.training.clear();
            b.productionReady=false;
            // City trends and specialist rates can change without movement.
            // Retain the ordinary stacks, including wounds and unmet demand.
            b.renewCities=true;
            b.dirty.insert(b.specialists.begin(),b.specialists.end());
            b.skills.clear();
            b.buildUp.clear();
            b.released.clear();
            b.travel.clear();
            for (Orders::const_iterator it=saved.begin(); it!=saved.end(); ++it)
                if (!it->second.accepted)
                    b.retry.insert(std::make_pair(it->second.plot,it->second.skill));
                else if (AIPlans::enabled && it->second.turn+1==GC.getGame().getGameTurn())
                {
                    b.orders.insert(*it);
                    b.incoming[it->second.plot].insert(it->first);
                }
        }
    }
    static bool valid(PlayerTypes owner) { return owner>=0 && owner<MAX_PC_PLAYERS; }
    bool use(PlayerTypes owner) { return enabled && valid(owner) && !GET_PLAYER(owner).isHumanPlayer(true); }
    static bool medic(UnitAITypes ai) { return ai==UNITAI_HEALER || ai==UNITAI_HEALER_SEA; }
    static bool controller(UnitAITypes ai) { return ai==UNITAI_PROPERTY_CONTROL || ai==UNITAI_PROPERTY_CONTROL_SEA; }
    bool use(const CvUnit& u)
    {
        return use(u.getOwner()) && !u.isNPC() && !u.isCargo() && !u.isAutomated() && !u.isDelayedDeath()
            && u.plot() && u.getGroup() && u.isGroupHead() && (medic(u.AI_getUnitAIType()) || controller(u.AI_getUnitAIType()));
    }
    static int number(const CvPlot& p) { return GC.getMap().plotNum(p.getX(),p.getY()); }
    void changed(PlayerTypes owner, const CvPlot& p)
    {
        if (valid(owner) && boards[owner].ready) boards[owner].dirty.insert(number(p));
    }
    void removed(const CvUnit& u, const CvPlot& p)
    {
        const PlayerTypes owner=u.getOwner();
        if (!valid(owner) || !boards[owner].ready) return;
        Board& b=boards[owner];
        b.skills.erase(u.getID());
        b.buildUp.erase(u.getID());
        changed(owner,p);
    }
    void invalidate(const CvUnit& u)
    {
        const PlayerTypes owner=u.getOwner();
        if (!valid(owner) || !boards[owner].ready) return;
        boards[owner].skills.erase(u.getID());
        boards[owner].buildUp.erase(u.getID());
        if (u.plot()) changed(owner,*u.plot());
    }
    void productionChanged(PlayerTypes owner)
    {
        if (valid(owner)) boards[owner].productionReady=false;
    }
    void cityChanged(const CvPlot& p)
    {
        for (int i=0; i<MAX_PC_PLAYERS; ++i)
            if (boards[i].ready && (i==p.getOwner() || boards[i].needs.count(number(p))))
            {
                changed((PlayerTypes)i,p);
                productionChanged((PlayerTypes)i);
            }
    }
    // Match getPropertyNeed's weighted ten-turn projection. Existing local
    // sources are already in the trend. Only incoming sources reduce the gap.
    static void sources(const CvPropertyManipulators* manip, const CvGameObject* object, Skills* rates, bool training=false)
    {
        if (!manip) return;
        foreach_(const CvPropertySource* s, manip->getSources())
        {
            if (s->getType()!=PROPERTYSOURCE_CONSTANT || s->getObjectType()!=GAMEOBJECT_CITY) continue;
            const PropertyTypes prop=s->getProperty();
            const CvPropertySourceConstant* source=static_cast<const CvPropertySourceConstant*>(s);
            // A future unit has no game object on which to evaluate dynamic expressions.
            if (training && (!dynamic_cast<const IntExprConstant*>(source->getAmountPerTurnExpr()) || !s->isActive(object))) continue;
            const int amount=source->getAmountPerTurn(object);
            int& rate=(*rates)[Skill(NO_DOMAIN,prop)];
            const long long delta=(long long)amount*(GC.getPropertyInfo(prop).getAIWeight()/50)*10;
            rate=(int)std::max(-1000000000LL,std::min(1000000000LL,rate+delta));
        }
    }
    static Skills& profile(Board& b, const CvUnit& u)
    {
        if (b.skills.count(u.getID())) return b.skills[u.getID()];
        Skills& rates=b.skills[u.getID()];
        if (controller(u.AI_getUnitAIType()))
        {
            // Build Up is lost when the unit moves. Only its home may rely on it.
            sources(u.getUnitInfo().getPropertyManipulators(),u.getGameObject(),&rates);
            const std::map<PromotionTypes,PromotionKeyedInfo>& held=u.getPromotionKeyedInfo();
            for (std::map<PromotionTypes,PromotionKeyedInfo>::const_iterator it=held.begin(); it!=held.end(); ++it)
            {
                if (!it->second.m_bHasPromotion) continue;
                const CvPromotionInfo& promotion=GC.getPromotionInfo(it->first);
                const CvPropertyManipulators* effects=promotion.getPropertyManipulators();
                if (!effects || effects->getSources().empty()) continue;
                const int line=promotion.getPromotionLine();
                const bool fixed=line!=NO_PROMOTIONLINE && GC.getPromotionLineInfo((PromotionLineTypes)line).isBuildUp();
                sources(effects,u.getGameObject(),fixed ? &b.buildUp[u.getID()] : &rates);
            }
        }
        else if (medic(u.AI_getUnitAIType()) && u.getNumHealSupportTotal()>0)
            for (size_t i=0; i<classes.size(); ++i)
                if (u.getHealUnitCombatTypeTotal(classes[i])>0)
                    rates[Skill(u.getDomainType(),classes[i])]=u.getNumHealSupportTotal()+1;
        return rates;
    }
    static int capacity(const Skills& skills, Skill s)
    {
        Skills::const_iterator it=skills.find(s);
        return it==skills.end() ? 0 : std::max(0,it->second);
    }
    static void detach(Board& b,int n)
    {
        const CvPlot& p=*GC.getMap().plotByIndex(n);
        const int x=p.getX(), y=p.getY();
        if (b.occupants.count(n))
        {
            const std::vector<int>& old=b.occupants[n];
            for (size_t i=0; i<old.size(); ++i)
            {
                const int id=old[i];
                b.providers[0].erase(id,x,y);
                b.providers[1].erase(id,x,y);
                if (b.contractSite.count(id))
                {
                    const int dest=b.contractSite[id];
                    b.contracts[dest].erase(id);
                    if (b.contracts[dest].empty()) b.contracts.erase(dest);
                    b.contractSite.erase(id);
                }
            }
            b.occupants.erase(n);
            b.specialists.erase(n);
        }
    }
    static void update(Board& b, PlayerTypes owner, const CvPlot& p)
    {
        const int n=number(p), x=p.getX(), y=p.getY();
        Needs& needs=b.needs[n];
        needs.clear();
        b.controllers.erase(n);
        b.cities.erase(n,x,y); b.wounded.erase(n,x,y); b.stacks.erase(n,x,y);
        b.shelters.erase(n,x,y);
        const CvCity* city=p.getPlotCity();
        if (city && city->getOwner()==owner)
        {
            b.shelters.add(n,x,y);
            for (int k=0; k<GC.getNumPropertyInfos(); ++k)
            {
                if (!GC.getPropertyInfo((PropertyTypes)k).getAIWeight()) continue;
                Demand& d=needs[Skill(NO_DOMAIN,k)];
                d.gap=city->getPropertyNeed((PropertyTypes)k);
                d.minimum=GC.getC2C_MIN_PROP_CONTROL()+(k==crime ? p.getNumCriminals()*2 : 0);
                if (d.gap>0) b.cities.add(n,x,y);
            }
        }
        foreach_(const CvUnit* u, p.units())
        {
            if (u->getOwner()!=owner || u->isCargo() || u->isDelayedDeath()) continue;
            if (controller(u->AI_getUnitAIType()) || medic(u->AI_getUnitAIType()))
            {
                if (city && controller(u->AI_getUnitAIType())) ++b.controllers[n];
                b.specialists.insert(n);
                b.occupants[n].push_back(u->getID());
                const Skills& skills=profile(b,*u);
                if (use(*u))
                {
                    b.providers[medic(u->AI_getUnitAIType())].add(u->getID(),x,y);
                    const MissionAITypes ai=u->getGroup()->AI_getMissionAIType();
                    if (ai==MISSIONAI_CONTRACT || ai==MISSIONAI_CONTRACT_UNIT)
                    {
                        const CvPlot* dest=u->getGroup()->AI_getMissionAIPlot();
                        if (dest && dest!=&p)
                        {
                            b.contracts[number(*dest)].insert(u->getID());
                            b.contractSite[u->getID()]=number(*dest);
                        }
                    }
                }
                if (city && city->getOwner()==owner)
                    for (Skills::const_iterator it=skills.begin(); it!=skills.end(); ++it)
                        if (it->first.first==NO_DOMAIN && it->second>0) ++needs[it->first].present;
            }
            DomainTypes domain=u->getDomainType();
            if (domain==DOMAIN_AIR) domain=p.isWater() ? DOMAIN_SEA : DOMAIN_LAND;
            if (domain!=DOMAIN_LAND && domain!=DOMAIN_SEA) continue;
            for (size_t i=0; i<classes.size(); ++i)
            {
                const UnitCombatTypes c=classes[i];
                const bool patient=u->isHasUnitCombat(c);
                const int supply=u->getNumHealSupportTotal()>0 && u->getHealUnitCombatTypeTotal(c)>0
                    ? u->getNumHealSupportTotal()+1 : 0;
                if (!patient && !supply) continue;
                Demand& d=needs[Skill(domain,c)];
                d.gap+=int(patient);
                d.injured+=int(patient && u->getDamage()>0);
                d.present+=supply;
            }
        }
        for (Needs::const_iterator it=needs.begin(); it!=needs.end(); ++it)
        {
            const Demand& d=it->second;
            if (it->first.first==NO_DOMAIN) continue;
            if (d.injured>d.present) b.wounded.add(n,x,y);
            if (d.gap-d.present>=3) b.stacks.add(n,x,y);
        }
        if (needs.empty()) b.needs.erase(n);
    }
    static Board& refresh(PlayerTypes owner)
    {
        Board& b=boards[owner];
        if (!b.ready)
        {
            b.ready=true;
            b.renewCities=true;
            foreach_(const CvUnit* u, GET_PLAYER(owner).units())
                if (u->plot()) changed(owner,*u->plot());
        }
        if (b.renewCities)
        {
            b.renewCities=false;
            foreach_(const CvCity* city, GET_PLAYER(owner).cities()) changed(owner,*city->plot());
        }
        while (!b.dirty.empty())
        {
            std::set<int> plots;
            plots.swap(b.dirty);
            for (std::set<int>::const_iterator it=plots.begin(); it!=plots.end(); ++it) detach(b,*it);
            for (std::set<int>::const_iterator it=plots.begin(); it!=plots.end(); ++it)
                update(b,owner,*GC.getMap().plotByIndex(*it));
        }
        return b;
    }
    static bool matches(const CvUnit& u, const Order& order, const CvPlot& p)
    {
        if (!use(u) || u.getGroupID()!=order.group || (medic(u.AI_getUnitAIType())!=(order.skill.first!=NO_DOMAIN)))
            return false;
        if (order.city>=0 && (!p.getPlotCity() || p.getPlotCity()->getID()!=order.city || p.getOwner()!=u.getOwner()))
            return false;
        if (!order.accepted) return Dispatch::idle(u);
        const CvSelectionGroup* group=u.getGroup();
        const MissionAITypes ai=group->AI_getMissionAIType();
        return (ai==NO_MISSIONAI && !group->getLengthMissionQueue())
            || ((ai==MISSIONAI_HEAL_SUPPORT || ai==MISSIONAI_PROPERTY_CONTROL_RESPONSE
                || ai==MISSIONAI_PROPERTY_CONTROL_MAINTAIN) && group->AI_getMissionAIPlot()==&p);
    }
    static int forecast(int amount, int turns)
    {
        return (int)((long long)amount*(10-std::min(10,std::max(0,turns)))/10);
    }

    // Evaluate the signed surplus too. getPropertyNeed returns -1 for
    // every surplus, which cannot establish whether a donor can spare a unit.
    static long long signedGap(const CvCity& city, PropertyTypes property)
    {
        const CvPropertyInfo& info=GC.getPropertyInfo(property);
        const int era=GET_PLAYER(city.getOwner()).getCurrentEra();
        const int target=info.isTargetLevelbyEraType(era) ? info.getTargetLevelbyEraType(era) : info.getTargetLevel();
        const CvProperties* state=city.getPropertiesConst();
        return ((long long)target-state->getValueByProperty(property)
            -10LL*state->getChangeByProperty(property))*(info.getAIWeight()/50);
    }

    static int arrivingContract(Board& b, const CvUnit& u, const CvPlot& p, Skill skill)
    {
        const int amount=capacity(b.skills[u.getID()],skill);
        if (!amount || skill.first!=NO_DOMAIN) return amount;
        const Board::Contract key(u.getID(),number(p));
        if (!b.travel.count(key))
        {
            int turns=0;
            // Restored missions have no fresh broker bid. Probe at most once
            // per active contract per round, never for every property.
            if (!u.generatePath(&p,MOVE_SAFE_TERRITORY | MOVE_AVOID_ENEMY_UNITS,false,&turns,CitySupportPolicy::CRISIS))
                turns=10;
            b.travel[key]=turns;
        }
        return forecast(amount,b.travel[key]);
    }

    static int incoming(Board& b, PlayerTypes owner, const CvPlot& p, Skill skill, int exclude, int* responders=NULL)
    {
        const int n=number(p);
        int total=0;
        if (b.contracts.count(n))
        {
            const std::set<int>& contracts=b.contracts[n];
            for (std::set<int>::const_iterator it=contracts.begin(); it!=contracts.end(); ++it)
            {
                const CvUnit* u=GET_PLAYER(owner).getUnit(*it);
                if (!u || *it==exclude || !use(*u) || u->atPlot(&p) || u->getGroup()->AI_getMissionAIPlot()!=&p) continue;
                const MissionAITypes ai=u->getGroup()->AI_getMissionAIType();
                if (ai==MISSIONAI_CONTRACT || ai==MISSIONAI_CONTRACT_UNIT)
                {
                    if (responders && controller(u->AI_getUnitAIType())) ++*responders;
                    total+=arrivingContract(b,*u,p,skill);
                }
            }
        }
        if (!b.incoming.count(n)) return total;
        const std::set<int>& ids=b.incoming[n];
        for (std::set<int>::const_iterator it=ids.begin(); it!=ids.end(); ++it)
        {
            if (*it==exclude) continue;
            const CvUnit* u=GET_PLAYER(owner).getUnit(*it);
            if (!u || !matches(*u,b.orders[*it],p)) continue;
            if (responders && controller(u->AI_getUnitAIType()) && !u->atPlot(&p)) ++*responders;
            // Local effects are already included in the census or city trend.
            if (u->atPlot(&p)) continue;
            const Order& order=b.orders[*it];
            const int turns=order.travel-(GC.getGame().getGameTurn()-order.turn);
            const int amount=capacity(b.skills[*it],skill);
            total+=skill.first==NO_DOMAIN ? forecast(amount,turns) : amount;
        }
        return total;
    }
    static int trainingHelp(const CvCity& city, Skill s)
    {
        if (!city.isProduction() || city.getProductionUnit()==NO_UNIT || !controller(city.getProductionUnitAI())) return 0;
        const int turns=city.getProductionTurnsLeft();
        if (turns>3) return 0;
        if (city.getOrderQueueLength())
        {
            const int dest=city.getOrderAt(0).getUnitPlotIndex();
            if (dest!=0xffff && dest!=number(*city.plot())) return 0;
        }
        Skills rates;
        sources(GC.getUnitInfo(city.getProductionUnit()).getPropertyManipulators(),city.getGameObject(),&rates,true);
        return forecast(capacity(rates,s),std::max(1,turns));
    }

    static bool wanted(Board& b, PlayerTypes owner, const CvPlot& p, Skill s, bool urgent, int exclude)
    {
        const int n=number(p);
        if (!b.needs.count(n) || !b.needs[n].count(s)) return false;
        const Demand& d=b.needs[n][s];
        if (s.first==NO_DOMAIN)
        {
            if (p.getOwner()!=owner || !p.getPlotCity() || d.gap<=0) return false;
            int count=b.controllers.count(n) ? b.controllers[n] : 0;
            const int net=d.gap-incoming(b,owner,p,s,exclude,&count)-trainingHelp(*p.getPlotCity(),s);
            // After ten providers require a remaining gap of at least 5%,
            // unless an endangered city needs immediate assistance.
            return net>0 && (count<CitySupportPolicy::SOFT_LIMIT || p.getPlotCity()->AI_isDanger()
                || CitySupportPolicy::significant(GC.getPropertyInfo((PropertyTypes)s.second),net,20));
        }
        const int net=(urgent ? d.injured : d.gap)-d.present;
        return net-incoming(b,owner,p,s,exclude)>=(urgent ? 1 : 3);
    }
    static bool stationed(Board& b, const CvUnit& u, bool urgentOnly)
    {
        const int n=number(*u.plot());
        if (!b.needs.count(n)) return false;
        const Needs& needs=b.needs[n];
        const Skills& skills=b.skills[u.getID()];
        const CvCity* city=u.plot()->getPlotCity();
        if (controller(u.AI_getUnitAIType()) && city && city->getOwner()==u.getOwner())
        {
            if (u.getGroup()->getNumUnits()>1 || city->AI_isDanger() || !CitySupportPolicy::canSpareHappiness(*city,
                u.isMilitaryHappiness() ? GET_PLAYER(u.getOwner()).getHappyPerMilitaryUnit() : 0)) return true;
            // Protect a built-up specialist even if its sole effect vanishes on departure.
            if (b.buildUp.count(u.getID()))
            {
                const Skills& fixed=b.buildUp[u.getID()];
                for (Skills::const_iterator i=fixed.begin(); i!=fixed.end(); ++i)
                    if (i->second>0) return true;
            }
        }
        for (Skills::const_iterator it=skills.begin(); it!=skills.end(); ++it)
        {
            if (it->second<=0 || !needs.count(it->first)) continue;
            const Demand& d=needs.find(it->first)->second;
            if (it->first.first==NO_DOMAIN)
            {
                if (d.gap>0 || d.present<=d.minimum) return true;
                const int spent=b.released.count(n) ? capacity(b.released[n],it->first) : 0;
                if (city && signedGap(*city,(PropertyTypes)it->first.second)+spent+it->second>0) return true;
            }
            else
            {
                const int others=d.present-it->second;
                const bool self=u.isHasUnitCombat((UnitCombatTypes)it->first.second);
                if (d.injured-int(self && u.getDamage()>0)>others || (!urgentOnly && d.gap-int(self)-others>=3))
                    return true;
            }
        }
        return false;
    }
    static bool harmful(const Skills& rates, const CvPlot& p)
    {
        const CvCity* city=p.getPlotCity();
        if (city)
            for (Skills::const_iterator it=rates.begin(); it!=rates.end(); ++it)
                if (it->first.first==NO_DOMAIN && it->second<0
                    && signedGap(*city,(PropertyTypes)it->first.second)-it->second>0) return true;
        return false;
    }

    bool canSupply(const CvUnit& u, const CvPlot& p, PropertyTypes type)
    {
        if (!use(u) || !controller(u.AI_getUnitAIType())) return false;
        Board& b=refresh(u.getOwner());
        const Skills& skills=profile(b,u);
        const Skill s(NO_DOMAIN,type);
        return capacity(skills,s)>0 && !stationed(b,u,false) && !harmful(skills,p)
            && wanted(b,u.getOwner(),p,s,false,u.getID());
    }

    static int travelLimit(Board& b, const CvPlot& p, Skill skill)
    {
        if (skill.first!=NO_DOMAIN) return MAX_INT;
        const int gap=b.needs[number(p)][skill].gap;
        return p.getPlotCity()->AI_isDanger() || CitySupportPolicy::crisis(GC.getPropertyInfo((PropertyTypes)skill.second),gap)
            ? CitySupportPolicy::CRISIS : CitySupportPolicy::PROPERTY;
    }
    static CvPlot* path(const CvUnit& u, const CvPlot& p, int* probes=NULL, int limit=MAX_INT, int* turns=NULL)
    {
        if (u.atPlot(&p) || p.isVisibleEnemyUnit(&u)
            || (SmartPath::use(u) && !SmartPath::connected(*u.getGroup(),p,true))
            || (probes && ++*probes>2)
            || !(probes ? u.generatePath(&p,MOVE_WITH_CAUTION,false,turns,limit)
                        : UnitWork::probe(u,&p,MOVE_WITH_CAUTION,turns,limit))
            || (turns && *turns>limit)) return NULL;
        CvPlot* step=u.getPathEndTurnPlot();
        return step && !u.atPlot(step) ? step : NULL;
    }
    // A safe fallback also uses the spatial search. Returning home is not
    // a reservation against a specific job.
    bool shelter(CvUnit& u)
    {
        Board& b=refresh(u.getOwner());
        Dispatch::Search search;
        search.start(b.shelters,u.getX(),u.getY());
        for (int n=search.next(); n>=0; n=search.next())
        {
            CvPlot* p=GC.getMap().plotByIndex(n);
            if (p->getOwner()!=u.getOwner() || !p->getPlotCity()) continue;
            CvPlot* step=path(u,*p);
            if (step) return u.getGroup()->pushMissionInternal(MISSION_MOVE_TO,step->getX(),step->getY(),
                MOVE_WITH_CAUTION,false,false,NO_MISSIONAI);
        }
        return false;
    }
    // The destination can nominate a closer, reachable, uncommitted group.
    // Never defer to an equally distant unit (which could defer straight back).
    static bool offer(Board& b, PlayerTypes owner, const CvPlot& p, Skill s, int range)
    {
        if (range==0 || b.retry.count(std::make_pair(number(p),s))) return false;
        int probes=0;
        Dispatch::Search search;
        search.start(b.providers[s.first!=NO_DOMAIN],p.getX(),p.getY(),NULL,range);
        for (int id=search.next(); id>=0 && probes<2; id=search.next())
        {
            int turns=0;
            const CvUnit* u=GET_PLAYER(owner).getUnit(id);
            if (!u || !use(*u) || u->AI_isAwaitingContract() || b.orders.count(id) || !Dispatch::idle(*u)
                || (range>=0 && stepDistance(u->getX(),u->getY(),p.getX(),p.getY())>range) || !capacity(b.skills[id],s)
                || stationed(b,*u,false) || harmful(b.skills[id],p) || !path(*u,p,&probes,travelLimit(b,p,s),&turns)) continue;
            b.reserve(*u,p,s,false,turns);
            SmartUnits::wake(owner,u->getGroupID());
            return true;
        }
        return false;
    }
    // Ask one nearby compatible medic to treat a stranded patient. An
    // offer never consumes the patient's turn or redirects a busy provider.
    bool requestTreatment(const CvUnit& patient)
    {
        const PlayerTypes owner=patient.getOwner();
        if (!use(owner) || !patient.plot() || patient.isCargo() || patient.isAutomated()
            || patient.isDelayedDeath() || patient.getDamage()<=0 || !patient.isGroupHead()) return false;
        Board& b=refresh(owner);
        const CvPlot& p=*patient.plot();
        for (size_t i=0;i<classes.size();++i)
        {
            if (!patient.isHasUnitCombat(classes[i])) continue;
            const Skill s(patient.getDomainType(),classes[i]);
            if (wanted(b,owner,p,s,true,-1) && offer(b,owner,p,s,4)) return true;
        }
        return false;
    }
    static bool send(Board& b, CvUnit& u, CvPlot& p, Skill skill)
    {
        int turns=0;
        if (skill.first==NO_DOMAIN && harmful(b.skills[u.getID()],p)) return false;
        CvPlot* step=path(u,p,NULL,travelLimit(b,p,skill),&turns);
        if (!step) return false;
        const int id=u.getID();
        const int from=number(*u.plot());
        Skills cost;
        if (skill.first==NO_DOMAIN && u.plot()->getPlotCity()) cost=b.skills[id];
        b.reserve(u,p,skill,true,turns);
        if (u.getGroup()->pushMissionInternal(MISSION_MOVE_TO,step->getX(),step->getY(),MOVE_WITH_CAUTION,
            false,false,skill.first==NO_DOMAIN ? MISSIONAI_PROPERTY_CONTROL_RESPONSE : MISSIONAI_HEAL_SUPPORT,&p))
        {
            // The mission may have invalidated the unit and its cached profile.
            for (Skills::const_iterator it=cost.begin(); it!=cost.end(); ++it)
                if (it->second>0) b.released[from][it->first]+=it->second;
            return true;
        }
        b.release(id);
        return false;
    }
    static bool seek(Board& b, CvUnit& u, const Dispatch::Index& index, bool urgent, int range)
    {
        Dispatch::Search search;
        search.start(index,u.getX(),u.getY(),NULL,range);
        int routineProbes=0;
        const Skills& skills=b.skills[u.getID()];
        for (int n=search.next(); n>=0; n=search.next())
        {
            if (!urgent && UnitWork::defer(&u)) break;
            CvPlot& p=*GC.getMap().plotByIndex(n);
            if (u.atPlot(&p)) continue;
            for (Skills::const_iterator it=skills.begin(); it!=skills.end(); ++it)
            {
                if (it->second<=0 || !wanted(b,u.getOwner(),p,it->first,urgent,u.getID())) continue;
                if (it->first.first==NO_DOMAIN && travelLimit(b,p,it->first)==CitySupportPolicy::PROPERTY
                    && routineProbes++>=CitySupportPolicy::CANDIDATES) continue;
                const int closer=stepDistance(p.getX(),p.getY(),u.getX(),u.getY())-1;
                if (offer(b,u.getOwner(),p,it->first,closer)
                    && !wanted(b,u.getOwner(),p,it->first,urgent,u.getID())) continue;
                if (send(b,u,p,it->first)) return true;
                break;
            }
        }
        return false;
    }
    static bool hold(CvUnit& u)
    {
        return u.getGroup()->pushMissionInternal(MISSION_SKIP,u.getX(),u.getY(),0,false,false,
            medic(u.AI_getUnitAIType()) ? MISSIONAI_HEAL_SUPPORT : MISSIONAI_PROPERTY_CONTROL_MAINTAIN,u.plot());
    }
    bool assign(CvUnit& u)
    {
        UnitWork::Section timing("Support::assign");
        // The broker owns the second pass once a unit advertised itself.
        if (u.AI_isAwaitingContract()) return false;
        const PlayerTypes owner=u.getOwner();
        Board& b=refresh(owner);
        const int id=u.getID();
        const bool heal=medic(u.AI_getUnitAIType());
        profile(b,u);
        Order previous;
        const bool assigned=b.orders.count(id)!=0;
        if (assigned) { previous=b.orders[id]; b.release(id); }
        if (stationed(b,u,true)) return hold(u);
        if (heal && seek(b,u,b.wounded,true,4)) return true;
        if (heal && stationed(b,u,false)) return hold(u);
        if (assigned)
        {
            CvPlot& p=*GC.getMap().plotByIndex(previous.plot);
            if (matches(u,previous,p) && capacity(b.skills[id],previous.skill)
                && (wanted(b,owner,p,previous.skill,false,id) || (heal && wanted(b,owner,p,previous.skill,true,id)))
                && send(b,u,p,previous.skill)) return true;
        }
        if (!heal) return seek(b,u,b.cities,false,-1);
        return seek(b,u,b.wounded,true,25) || seek(b,u,b.stacks,false,25);
    }

    // The city and army checks use the same class-specific accounting as
    // movement. Air patients were already assigned to the local land/sea pool.
    int shortage(PlayerTypes owner, const CvPlot& p, UnitCombatTypes combat, DomainTypes domain, bool request)
    {
        if (domain!=DOMAIN_LAND && domain!=DOMAIN_SEA) return 0;
        Board& b=refresh(owner);
        const Skill s(domain,combat);
        const int n=number(p);
        if (!b.needs.count(n) || !b.needs[n].count(s)) return 0;
        const Demand& d=b.needs[n][s];
        const int gap=d.gap-d.present;
        if (gap<3) return 0;
        int net=gap-incoming(b,owner,p,s,-1);
        if (net>=3 && request && offer(b,owner,p,s,25)) net=gap-incoming(b,owner,p,s,-1);
        return std::max(0,net/3);
    }

    static bool pending(Board& b, PlayerTypes owner, const CvPlot& p, Skill skill)
    {
        CvPlayerAI& player=GET_PLAYER(owner);
        const bool heal=skill.first!=NO_DOMAIN;
        CvUnitSelectionCriteria criteria;
        if (heal) criteria.m_eHealUnitCombat=(UnitCombatTypes)skill.second;
        else criteria.m_eProperty=(PropertyTypes)skill.second;
        CvContractBroker& broker=player.getContractBroker();
        if (heal ? broker.numRequestsOutstanding(skill.first==DOMAIN_SEA ? UNITAI_HEALER_SEA : UNITAI_HEALER,false,&p,&criteria)
            : (broker.numRequestsOutstanding(UNITAI_PROPERTY_CONTROL,false,&p,&criteria)
                || broker.numRequestsOutstanding(UNITAI_PROPERTY_CONTROL_SEA,false,&p,&criteria))) return true;
        if (!b.productionReady)
        {
            b.training.clear();
            foreach_(const CvCity* city, player.cities())
                for (int i=0; i<city->getOrderQueueLength(); ++i)
                {
                    const OrderData o=city->getOrderAt(i);
                    if (o.eOrderType!=ORDER_TRAIN) continue;
                    UnitAITypes role=o.getUnitContractedAIType();
                    if (!medic(role) && !controller(role)) role=o.getUnitAIType();
                    if (!medic(role) && !controller(role)) continue;
                    const int dest=o.getUnitPlotIndex()==0xffff ? number(*city->plot()) : o.getUnitPlotIndex();
                    b.training[dest].push_back(std::make_pair(role,o.getUnitType()));
                }
            b.productionReady=true;
        }
        const std::vector<std::pair<UnitAITypes,UnitTypes> >& units=b.training[number(p)];
        for (size_t i=0; i<units.size(); ++i)
        {
            const UnitTypes type=units[i].second;
            if (heal!=medic(units[i].first)) continue;
            if (heal ? (GC.getUnitInfo(type).getDomainType()==skill.first && player.AI_unitHealerValue(type,criteria.m_eHealUnitCombat)>0)
                     : player.AI_unitPropertyValue(type,criteria.m_eProperty)>0) return true;
        }
        return false;
    }
    static bool covered(PlayerTypes owner, const CvPlot& p, Skill s)
    {
        Board& b=refresh(owner);
        const bool heal=s.first!=NO_DOMAIN;
        if (pending(b,owner,p,s)) return true;
        if (!wanted(b,owner,p,s,false,-1) && !(heal && wanted(b,owner,p,s,true,-1)))
            return !heal || incoming(b,owner,p,s,-1)>0;
        if (!offer(b,owner,p,s,heal ? 25 : -1)) return false;
        return !wanted(b,owner,p,s,false,-1) && !(heal && wanted(b,owner,p,s,true,-1));
    }
    bool propertyCovered(PlayerTypes owner, const CvPlot& p, PropertyTypes property)
    {
        return use(owner) && covered(owner,p,Skill(NO_DOMAIN,property));
    }
    bool healerCovered(PlayerTypes owner, const CvPlot& p, UnitCombatTypes combat, DomainTypes domain)
    {
        return use(owner) && covered(owner,p,Skill(domain,combat));
    }
}
