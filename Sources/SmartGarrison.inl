// Each post publishes its requirements once per round or on a local change.
// Keep only IDs across callbacks. Incoming units remain live mission queries.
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
    };
    static Board boards[MAX_PC_PLAYERS];
    static std::vector<int> owners;
    void reset()
    {
        enabled = false;
        owners.clear();
        for (int p=0; p<MAX_PC_PLAYERS; ++p)
        {
            boards[p].dirty.clear();
            boards[p].jobs[0].clear();
            boards[p].jobs[1].clear();
        }
    }
    void beginRound(bool on)
    {
        if (enabled) reset();
        enabled = on;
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
        if (old >= 0)
        {
            boards[old].jobs[0].erase(id);
            boards[old].jobs[1].erase(id);
            boards[old].dirty.erase(id);
            old = -1;
        }
        if (p.getOwner() >= 0 && p.getOwner() < MAX_PC_PLAYERS && (p.isCity() || fort(p)))
        {
            old = p.getOwner();
            boards[old].dirty.insert(id);
        }
    }
    static Board& board(int player)
    {
        if (owners.empty())
        {
            owners.assign(GC.getMap().numPlots(), -1);
            for (int i=0; i<(int)owners.size(); ++i) changed(*GC.getMap().plotByIndex(i));
        }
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
            need.happiness = !city->AI_isAdequateHappinessMilitary();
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
        if (need.minimum > 0 || need.regular > 0 || need.happiness)
            posts.jobs[city == NULL][*it] = need;
    }
    const Requests& jobs = posts.jobs[forts];
    if (jobs.empty()) return false;
    const MissionAITypes mission = forts ? MISSIONAI_GUARD_BONUS : MISSIONAI_GUARD_CITY;
    typedef std::vector<std::pair<int, Need> > Candidates;
    const Candidates snapshot(jobs.begin(), jobs.end());
    CvPlot* best = NULL;
    const CvPlot* step = NULL;
    int bestScore = 0;
    for (Candidates::const_iterator it=snapshot.begin(); it!=snapshot.end(); ++it)
    {
        const Need& need = it->second;
        if (!need.vacancies(minimum, isMilitaryHappiness(), 0)) continue;
        CvPlot* p = GC.getMap().plotByIndex(it->first);
        if (p->getOwner() != owner || atPlot(p) || (forts ? !fort(*p) : !p->isCity())
            || !AI_plotValid(p) || p->isVisibleEnemyUnit(this)) continue;
        if (SmartPath::use(*this) ? !SmartPath::connected(*getGroup(), *p)
            : (p->area() != area() && !getGroup()->canMoveAllTerrain())) continue;
        const int left = need.vacancies(minimum, isMilitaryHappiness(),
            GET_PLAYER(owner).AI_plotTargetMissionAIs(p, mission, getGroup()));
        if (!left) continue;
        const int weight = (need.urgent ? 4000 : 1000) * std::min(100, left);
        const int limit = std::min(maxTurns, weight / (bestScore+1) - 2);
        int turns;
        if (limit < 0 || !generatePath(p, 0, true, &turns, limit) || turns > limit) continue;
        const int score = weight / (turns+2);
        if (score > bestScore && getPathEndTurnPlot() && !atPlot(getPathEndTurnPlot()))
        {
            bestScore = score;
            best = p;
            step = getPathEndTurnPlot();
        }
    }
    if (!best) return false;
    CvSelectionGroup* original = getGroup();
    CvUnit* defender = forts || minimum ? NULL : original->AI_ejectBestDefender(best);
    CvSelectionGroup* assigned = defender ? defender->getGroup() : original;
    const bool handled = assigned == original || defender == this;
    if (assigned->pushMissionInternal(MISSION_MOVE_TO, step->getX(), step->getY(), 0, false, false, mission, best))
        return handled;
    if (defender && assigned != original) defender->joinGroup(original);
    return false;
}
