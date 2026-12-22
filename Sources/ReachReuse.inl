// A land flood without zone-of-control or water-edge exclusions always adds
// each first neighbor at least as a terminal (ContextFreeNewPathValidFunc).
// Only its decision to expand changes the next ring. Replay those decisions
// for the CURRENT group, including failures. The final ring needs no tests.
namespace ReachReuse
{
    enum { MAX_RANGE = 12, SLOTS = 32 };
    struct Step
    {
        int plot, parent;
        unsigned char depth, outside;
        bool expand;
    };

    struct Plan
    {
        int width, height, wraps, team, turn, range, flags, border;
        std::vector<Step> steps;

        bool check(const CvSelectionGroup* group, const CvPlot* from, const CvPlot* to, int outside) const
        {
            if (border != -1 && outside >= border && outside > 0) return false;
            bool terminal = false;
            return ContextFreeNewPathValidFunc(group, from->getX(), from->getY(), to->getX(), to->getY(),
                flags, false, false, 0, NULL, &terminal) && to->isRevealed(group->getTeam(), false);
        }

        bool valid(const CvSelectionGroup* group, const CvMap& map) const
        {
            for (size_t i = 1; i < steps.size(); ++i)
            {
                const Step& step = steps[i];
                const Step& parent = steps[step.parent];
                const CvPlot* from = map.plotByIndex(parent.plot);
                const int outside = from->getTeam() == team ? 0 : parent.outside + 1;
                if (outside != step.outside) return false;
                if (step.depth < range && step.expand != check(group, from, map.plotByIndex(step.plot), outside))
                    return false;
            }
            return true;
        }

        void build(const CvSelectionGroup* group, const CvMap& map, int origin)
        {
            steps.erase(steps.begin(), steps.end());
            const int diameter = 2 * range + 1;
            steps.reserve(diameter * diameter);
            std::vector<unsigned> seen((map.numPlots() + 31) / 32, 0);
            seen[origin >> 5] |= 1U << (origin & 31);
            const Step root = { origin, 0, 0, 0, true };
            steps.push_back(root);
            for (size_t i = 0; i < steps.size(); ++i)
            {
                const Step parent = steps[i];
                if (parent.depth >= range) break;
                if (!parent.expand) continue;
                const CvPlot* from = map.plotByIndex(parent.plot);
                const int outside = from->getTeam() == team ? 0 : parent.outside + 1;
                foreach_(const CvPlot* to, from->adjacent())
                {
                    const int id = to->getY() * width + to->getX();
                    const unsigned bit = 1U << (id & 31);
                    if (seen[id >> 5] & bit) continue;
                    seen[id >> 5] |= bit;
                    const int depth = parent.depth + 1;
                    const Step step = { id, (int)i, (unsigned char)depth, (unsigned char)outside,
                        depth < range && check(group, from, to, outside) };
                    steps.push_back(step);
                }
            }
        }
    };

    static bool populate(const CvSelectionGroup* group, int flags, int range, int border, ReachablePlotMap& plots)
    {
        if (range < 1 || range > MAX_RANGE || (flags & MOVE_NO_LAND_UNITS_ACROSS_WATER)
            || group->getDomainType() != DOMAIN_LAND || group->plot()->getNumUnits() < 2
            || GC.getGame().isOption(GAMEOPTION_UNSUPPORTED_ZONE_OF_CONTROL) || group->isHuman()) return false;

        // IDs only. Equal geometry fixes the neighbor order, while fresh checks
        // cover team borders, terrain, reveals and unit-specific permissions.
        const CvMap& map = GC.getMap();
        const int origin = group->plot()->getY() * map.getGridWidth() + group->plot()->getX();
        if (map.plotByIndex(origin) != group->plot()) return false;
        const int turn = GC.getGame().getGameTurn();
        const int wraps = map.isWrapX() + 2 * map.isWrapY();
        static Plan plans[SLOTS];
        static bool busy = false;
        if (busy) return false;
        busy = true;
        Plan& plan = plans[(unsigned(origin) * 31u + range * 13u + flags) % SLOTS];
        if (plan.steps.empty() || plan.steps[0].plot != origin || plan.turn != turn || plan.team != group->getTeam()
            || plan.range != range || plan.flags != flags || plan.border != border
            || plan.width != map.getGridWidth() || plan.height != map.getGridHeight() || plan.wraps != wraps
            || !plan.valid(group, map))
        {
            plan.width = map.getGridWidth();
            plan.height = map.getGridHeight();
            plan.wraps = wraps;
            plan.team = group->getTeam();
            plan.turn = turn;
            plan.range = range;
            plan.flags = flags;
            plan.border = border;
            plan.build(group, map, origin);
        }
        // Reinsert in original BFS order to preserve hash-map iteration and
        // start with private, empty activity annotations for each group.
        CvReachablePlotInfo info = {};
        plots[group->plot()] = info;
        for (size_t i = 1; i < plan.steps.size(); ++i)
        {
            const Step& step = plan.steps[i];
            info.iStepDistance = step.depth;
            info.iOutsideOwnedDistance = step.outside;
            plots.insert(std::make_pair(map.plotByIndex(step.plot), info));
        }
        busy = false;
        return true;
    }
}
