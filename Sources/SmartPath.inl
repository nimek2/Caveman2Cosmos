// Included once by CvUnitAI.cpp. Components are optimistic. Exact movement,
// visibility, canal access, attacks, remaining moves and ZOC stay in the DLL.
#include "TravelCache.h"
#include <vector>
#include <bitset>
namespace SmartPath
{
    bool enabled = false;
    typedef std::bitset<MAX_TEAMS> Teams;
    struct Passage
    {
        Teams enemies, freeEntry;
    };
    static Passage passage[MAX_TEAMS];
    static Teams knownTeams;
    void diplomacyChanged() { knownTeams.reset(); if (enabled) TravelCache::diplomacy(); }

    static const Passage& accessFor(TeamTypes team)
    {
        Passage& row = passage[team];
        if (!knownTeams[team])
        {
            // Include NPCs. Peace alone does not grant passage.
            for (int i=0; i<MAX_TEAMS; ++i)
            {
                const TeamTypes other = (TeamTypes)i;
                row.enemies[i] = atWar(team, other);
                row.freeEntry[i] = GET_TEAM(team).isFriendlyTerritory(other) || GET_TEAM(team).isOpenBorders(other);
            }
            knownTeams.set(team);
        }
        return row;
    }

    static bool hostile(const Teams& enemies, const CvPlot& plot)
    {
        const TeamTypes team = plot.getTeam();
        return team >= 0 && enemies[team];
    }

    struct Components
    {
        std::vector<int> labels;
        Teams excluded;
        void clear() { labels.clear(); }
        static int index(const CvPlot& p) { return GC.getMap().plotNum(p.getX(), p.getY()); }
        static bool transit(const CvPlot& p, bool sea)
        {
            return sea ? (p.isWater() || p.isCity(true) || p.isCanMoveSeaUnits())
                       : (!p.isWater() || p.isSeaTunnel() || p.isCity());
        }
        bool joins(const CvPlot& from, const CvPlot& to, bool sea, const Teams& blocked, bool label=false)
        {
            const int count = GC.getMap().numPlots();
            const int a = index(from), b = index(to);
            if (a < 0 || b < 0 || a >= count || b >= count || (a == b && !label)) return true;
            // Amphibious destinations and special starts need the ordinary validator.
            if (!transit(from, sea) || !transit(to, sea)) return true;
            if (excluded != blocked || (int)labels.size() != count)
            {
                excluded = blocked;
                labels.assign(count, -1);
            }
            if (labels[a] == -1)
            {
                const bool restricted = excluded.any();
                std::vector<int> pending(1, a);
                labels[a] = a;
                while (!pending.empty())
                {
                    const CvPlot* p = GC.getMap().plotByIndex(pending.back());
                    pending.pop_back();
                    foreach_(const CvPlot* q, p->adjacent())
                    {
                        const int i = index(*q);
                        if (labels[i] != -1 || !transit(*q, sea)) continue;
                        if (restricted && hostile(excluded, *q)) continue;
                        // Match pathValid. A port on the corner must be visited explicitly.
                        if (sea && p->isWater() && q->isWater()
                            && p->getX()!=q->getX() && p->getY()!=q->getY()
                            && !GC.getMap().plot(p->getX(),q->getY())->isWater()
                            && !GC.getMap().plot(q->getX(),p->getY())->isWater()) continue;
                        labels[i] = a;
                        pending.push_back(i);
                    }
                }
            }
            return labels[a] == labels[b];
        }
    };
    // Equal enemy sets exclude exactly the same transit plots, even for different teams.
    static const Teams unrestricted;
    static Components physical[2], peaceful[2];
    // A component ID is valid until topologyChanged. Ordinary flood visits
    // include sea tunnels on land and canal cities on water.
    int component(const CvPlot& plot, bool sea)
    {
        if (!Components::transit(plot,sea)) return -1;
        Components& graph=physical[sea];
        const int id=Components::index(plot);
        if (id<0 || id>=GC.getMap().numPlots()) return -1;
        graph.joins(plot,plot,sea,unrestricted,true);
        return graph.labels[id];
    }
    void bordersChanged() { peaceful[0].clear(); peaceful[1].clear(); }
    void topologyChanged() { physical[0].clear(); physical[1].clear(); bordersChanged(); clearCities(); }
    void reset() { enabled = false; TravelCache::reset(); topologyChanged(); clearStepDistances(); diplomacyChanged(); }
    void beginRound(bool on) { if (!on && enabled) reset(); enabled = on; }
    bool use(const CvUnit& u)
    {
        return enabled && u.getOwner() >= 0 && u.getOwner() < MAX_PC_PLAYERS
            && !u.isNPC() && !GET_PLAYER(u.getOwner()).isHumanPlayer(true) && u.getGroup() && !u.isAutomated() && !u.isCargo();
    }
    bool connected(const CvSelectionGroup& g, const CvPlot& to, bool civilian)
    {
        const CvPlot* from = g.plot();
        const bool sea = g.getDomainType() == DOMAIN_SEA;
        if (!from || (!sea && g.getDomainType() != DOMAIN_LAND)) return true;
        const TeamTypes team = civilian ? g.getTeam() : (TeamTypes)-1;
        if (team >= 0)
        {
            const Passage& row = accessFor(team);
            const TeamTypes target = to.getTeam();
            if (target >= 0 && row.enemies[target]) return false;
            if (g.canMoveAllTerrain()) return true;
            // Limited borders, escorts and special units need the live group rules.
            // Leave possible war declarations and the current tile to the engine.
            if (target >= 0 && from != &to && !row.freeEntry[target]
                && !g.canEnterTerritory(target) && !GET_TEAM(team).AI_isSneakAttackReady(target)) return false;
            // A worker already in hostile territory must retain a way home.
            if (row.enemies.any() && !hostile(row.enemies, *from))
                return peaceful[sea].joins(*from, to, sea, row.enemies);
        }
        else if (g.canMoveAllTerrain()) return true;
        return physical[sea].joins(*from, to, sea, unrestricted);
    }
    bool canApproachCoast(const CvSelectionGroup& group, const CvPlot& to)
    {
        if (group.getDomainType()!=DOMAIN_SEA || group.canMoveAllTerrain()) return true;
        if (Components::transit(to,true)) return connected(group,to);
        // A landing can use any neighboring ocean, including one reached via a port.
        foreach_(const CvPlot* p, to.adjacent())
            if (Components::transit(*p,true) && connected(group,*p)) return true;
        return false;
    }
    bool workArea(const CvUnit& u, const CvPlot& to, bool original)
    {
        if (!use(u)) return original;
        return connected(*u.getGroup(), to, true);
    }
}
