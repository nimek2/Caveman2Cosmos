// Included once by CvUnitAI.cpp. Components are optimistic. Exact movement,
// visibility, canal access, attacks, remaining moves and ZOC stay in the DLL.
#include <vector>
namespace SmartPath
{
    bool enabled = false;
    struct Components
    {
        std::vector<int> labels;
        int team;
        Components() : team(-1) {}
        void clear() { labels.clear(); }
        static int index(const CvPlot& p) { return GC.getMap().plotNum(p.getX(), p.getY()); }
        static bool transit(const CvPlot& p, bool sea)
        {
            return sea ? (p.isWater() || p.isCity(true) || p.isCanMoveSeaUnits())
                       : (!p.isWater() || p.isSeaTunnel() || p.isCity());
        }
        bool joins(const CvPlot& from, const CvPlot& to, bool sea, int playerTeam)
        {
            const int count = GC.getMap().numPlots();
            const int a = index(from), b = index(to);
            if (a < 0 || b < 0 || a >= count || b >= count || a == b) return true;
            // Amphibious destinations and special starts need the ordinary validator.
            if (!transit(from, sea) || !transit(to, sea)) return true;
            if (team != playerTeam || (int)labels.size() != count)
            {
                team = playerTeam;
                labels.assign(count, -1);
            }
            if (labels[a] == -1)
            {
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
                        if (team >= 0 && q->isOwned() && atWar((TeamTypes)team, q->getTeam())) continue;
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
    // Keep at most two unrestricted and two current worker-team maps.
    static Components physical[2], peaceful[2];
    void bordersChanged() { peaceful[0].clear(); peaceful[1].clear(); }
    void topologyChanged() { physical[0].clear(); physical[1].clear(); bordersChanged(); clearCities(); }
    void reset() { enabled = false; topologyChanged(); }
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
        if (civilian && to.isOwned() && atWar(g.getTeam(), to.getTeam())) return false;
        if (g.canMoveAllTerrain()) return true;
        if (civilian)
        {
            // A worker already abroad must retain a way home.
            if (!from->isOwned() || !atWar(g.getTeam(), from->getTeam()))
                return peaceful[sea].joins(*from, to, sea, g.getTeam());
        }
        return physical[sea].joins(*from, to, sea, -1);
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
