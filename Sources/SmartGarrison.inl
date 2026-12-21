// Each post publishes its requirements once per round or on a local change.
// Keep only IDs across callbacks. Incoming units remain live mission queries.
#include "GuardOrder.h"
#include "CitySupportPolicy.h"
#include <set>
#include <map>
#include <vector>
namespace Garrison
{
    bool enabled = false;
    struct Need
    {
        int minimum, regular;
        bool happiness, urgent;
        Need() : minimum(0), regular(0), happiness(false), urgent(false) {}
        int vacancies(bool minOnly, bool militaryHappiness, int incoming) const
        {
            const int slots = minOnly ? minimum : std::max(regular, happiness && militaryHappiness ? 1 : 0);
            return std::max(0, slots - incoming);
        }
    };
    typedef std::map<int, Need> Requests;
    struct Board
    {
        std::set<int> dirty;
        Requests jobs[2];
        Dispatch::Index locations[2][2]; // city/fort, ordinary/urgent
    };
    static Board boards[MAX_PC_PLAYERS];
    static std::vector<int> owners;
    static std::set<int> bases, posts;
    void reset()
    {
        enabled = false;
        owners.clear();
        posts.clear();
        bases.clear();
        for (int p=0; p<MAX_PC_PLAYERS; ++p)
        {
            boards[p].dirty.clear();
            boards[p].jobs[0].clear();
            boards[p].jobs[1].clear();
            for (int i=0; i<2; ++i)
                for (int j=0; j<2; ++j) boards[p].locations[i][j].clear();
        }
    }
    void beginRound(bool on)
    {
        if (enabled && !on) reset();
        enabled = on;
        // Refresh demand every round. Membership survives until a plot changes.
        if (enabled)
        {
            // Demand is dynamic, but keep spatial entries until the need
            // disappears or changes urgency. Vacant posts often stay vacant.
            for (std::set<int>::const_iterator it=posts.begin(); it!=posts.end(); ++it)
                boards[owners[*it]].dirty.insert(*it);
        }
    }
    bool use(const CvUnit& u)
    {
        return enabled && u.getOwner() >= 0 && u.getOwner() < MAX_PC_PLAYERS
            && !u.isNPC() && !GET_PLAYER(u.getOwner()).isHumanPlayer(true)
            && u.getGroup() && !u.isAutomated() && !u.isCargo() && u.getDomainType() == DOMAIN_LAND;
    }
    static bool fort(const CvPlot& p)
    {
        if (p.getImprovementType() == NO_IMPROVEMENT) return false;
        const CvImprovementInfo& imp = GC.getImprovementInfo(p.getImprovementType());
        return imp.isMilitaryStructure() || imp.isUpgradeRequiresFortify();
    }
    void changed(const CvPlot& p)
    {
        if (!enabled || owners.empty()) return;
        const int id = GC.getMap().plotNum(p.getX(), p.getY());
        if (id < 0 || id >= (int)owners.size()) return;
        int& old = owners[id];
        if (p.isCity(true)) bases.insert(id);
        else bases.erase(id);
        if (old >= 0)
        {
            for (int i=0; i<2; ++i)
            {
                Requests& jobs = boards[old].jobs[i];
                Requests::iterator it = jobs.find(id);
                if (it==jobs.end()) continue;
                boards[old].locations[i][it->second.urgent].erase(id,p.getX(),p.getY());
                jobs.erase(it);
            }
            boards[old].dirty.erase(id);
            posts.erase(id);
            old = -1;
        }
        if (p.getOwner() >= 0 && p.getOwner() < MAX_PC_PLAYERS && (p.isCity() || fort(p)))
        {
            old = p.getOwner();
            posts.insert(id);
            boards[old].dirty.insert(id);
        }
    }
    static void ensurePosts()
    {
        if (owners.empty())
        {
            owners.assign(GC.getMap().numPlots(), -1);
            for (int i=0; i<(int)owners.size(); ++i) changed(*GC.getMap().plotByIndex(i));
        }
    }
    static Board& board(int player)
    {
        ensurePosts();
        return boards[player];
    }
}

bool CvUnitAI::AI_fillGarrison(bool forts, bool minimum, int maxTurns)
{
    using namespace Garrison;
    if (!getGroup()->canDefend()) return false;
    const PlayerTypes owner = getOwner();
    Board& posts = board(owner);
    std::set<int> refresh;
    refresh.swap(posts.dirty);
    for (std::set<int>::const_iterator it=refresh.begin(); it!=refresh.end(); ++it)
    {
        CvPlot* p = GC.getMap().plotByIndex(*it);
        if (p->getOwner() != owner) continue;
        CvCity* city = p->getPlotCity();
        Need need;
        if (city)
        {
            need.minimum = city->AI_minDefenders() - p->plotCount(PUF_isUnitAIType, UNITAI_CITY_DEFENSE, -1, NULL, owner);
            if (!city->AI_isDefended())
                need.regular = std::max(1, city->AI_neededDefenders() - p->getNumDefenders(owner));
            need.happiness = CitySupportPolicy::needsHappiness(*city, GET_PLAYER(owner).getHappyPerMilitaryUnit());
            need.urgent = city->AI_isDanger();
        }
        else if (fort(*p))
        {
            const int have = p->plotCount(PUF_isCityAIType, -1, -1, NULL, owner);
            need.minimum = 1 - have;
            if (GC.getImprovementInfo(p->getImprovementType()).isMilitaryStructure())
                need.regular = AI_getPlotDefendersNeeded(p, 1) - have;
            need.urgent = GET_PLAYER(owner).AI_getPlotDanger(p, 2) > 0;
        }
        const int kind=city==NULL;
        Requests& current=posts.jobs[kind];
        Requests::iterator old=current.find(*it);
        const bool needed=need.minimum>0 || need.regular>0 || need.happiness;
        const bool reuse=old!=current.end() && needed && old->second.urgent==need.urgent;
        if (old!=current.end() && !reuse)
        {
            posts.locations[kind][old->second.urgent].erase(*it,p->getX(),p->getY());
            current.erase(old);
        }
        if (needed)
        {
            current[*it]=need;
            if (!reuse) posts.locations[kind][need.urgent].add(*it,p->getX(),p->getY());
        }
    }
    const Requests& jobs = posts.jobs[forts];
    if (jobs.empty()) return false;
    const MissionAITypes mission = forts ? MISSIONAI_GUARD_BONUS : MISSIONAI_GUARD_CITY;
    CvPlot* best = NULL;
    const CvPlot* step = NULL;
    int bestScore = 0;
    bool forHappiness = false;
    // The nearest viable ordinary ring is enough. Always compare urgent posts.
    int routineProbes = 0;
    bool emergencyFound = false;
    for (int pass=0; pass<3; ++pass)
    {
        // If ten turns found no relief, honour the caller's wider emergency range.
        if (pass==2 && (emergencyFound || maxTurns<=CitySupportPolicy::EMERGENCY)) break;
        const bool urgent = pass!=0;
        Dispatch::Search search;
        search.start(posts.locations[forts][urgent],getX(),getY());
        search.prefer(Dispatch::preferred(*this,Dispatch::GUARD));
        for (int id=search.next(); id>=0; id=search.next(!urgent && best!=NULL))
        {
            Requests::const_iterator it=jobs.find(id);
            if (it==jobs.end()) continue;
            const Need need = it->second;
            if (!need.vacancies(minimum, isMilitaryHappiness(), 0)) continue;
            CvPlot* p = GC.getMap().plotByIndex(id);
            if (p->getOwner() != owner || atPlot(p) || (forts ? !fort(*p) : !p->isCity())
                || !AI_plotValid(p) || p->isVisibleEnemyUnit(this)) continue;
            if (SmartPath::use(*this) ? !SmartPath::connected(*getGroup(), *p)
                : (p->area() != area() && !getGroup()->canMoveAllTerrain())) continue;
            const int left = need.vacancies(minimum, isMilitaryHappiness(),
                GET_PLAYER(owner).AI_plotTargetMissionAIs(p, mission, getGroup()));
            if (!left) continue;
            const bool happinessOnly = !forts && !minimum && need.regular<=0 && need.minimum<=0;
            const bool emergency = need.urgent && !happinessOnly;
            if ((pass==2 || emergencyFound) && !emergency) continue;
            const int weight = (emergency ? 4000 : 1000) * std::min(100, left);
            // A nearby routine vacancy must not prune the first real emergency.
            const int incumbent = emergency && !emergencyFound ? 0 : bestScore;
            const int policy = happinessOnly ? CitySupportPolicy::HAPPINESS
                : emergency ? (pass==2 ? maxTurns : int(CitySupportPolicy::EMERGENCY))
                : !forts && need.minimum>0 ? CitySupportPolicy::MINIMUM : CitySupportPolicy::ROUTINE;
            const int limit = std::min(std::min(maxTurns, policy), weight / (incumbent+1) - 2);
            int turns;
            if (limit < 0) continue;
            if (!urgent && left==1 && !need.happiness && Dispatch::defer(*this,*p,Dispatch::GUARD,0,limit)) continue;
            if (!emergency && (forts || need.minimum<=0) && routineProbes++ >= CitySupportPolicy::CANDIDATES) continue;
            if (!generatePath(p, 0, true, &turns, limit) || turns > limit) continue;
            const int score = weight / (turns+2);
            if (score > incumbent && getPathEndTurnPlot() && !atPlot(getPathEndTurnPlot()))
            {
                if (emergency) emergencyFound = true;
                bestScore = score;
                best = p;
                forHappiness = happinessOnly;
                step = getPathEndTurnPlot();
            }
        }
    }
    if (!best) return false;
    CvSelectionGroup* original = getGroup();
    const CvCity* home = original->plot()->getPlotCity();
    const bool local = home && original->plot()->getOwner()==owner;
    const int bonus = GET_PLAYER(owner).getHappyPerMilitaryUnit();
    if (local && (home->AI_isDanger() || original->plot()->getNumDefenders(owner)
        - (forts || minimum ? original->getNumUnits() : 1) < home->AI_minDefenders())) return false;
    if (!forts && !minimum)
    {
        CvUnit* defender = original->AI_ejectBestDefender(best);
        if (!defender) return false;
        if ((forHappiness && !defender->isMilitaryHappiness())
            || (local && defender->isMilitaryHappiness() && !CitySupportPolicy::canSpareHappiness(*home,bonus)))
        {
            if (defender->getGroup()!=original) defender->joinGroup(original);
            return false;
        }
        return GuardOrder::send(this, original, defender, step, best);
    }
    if (local && bonus>0 && !CitySupportPolicy::canSpareHappiness(*home,bonus*original->getNumUnits())) return false;
    return original->pushMissionInternal(MISSION_MOVE_TO, step->getX(), step->getY(), 0, false, false, mission, best);
}
