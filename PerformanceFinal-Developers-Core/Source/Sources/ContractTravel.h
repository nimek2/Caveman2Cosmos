#pragma once

#include <algorithm>
#include <limits.h>

class CvPlot;
class CvUnit;

namespace ContractTravel
{
    inline int limit(bool urgent, int requested)
    {
        const int maximum = urgent ? 10 : 8;
        return requested < 0 ? maximum : std::min(requested, maximum);
    }

    // A positive remainder buys one last step, even if it costs more than
    // that remainder. Native path turn zero uses the current moves.
    inline bool withinBudget(int steps, int initial, int maximum, int edge, int turns)
    {
        if (steps <= 0 || initial < 0 || maximum <= 0 || edge <= 0 || turns < 0)
            return true;
        const __int64 first = ((__int64)initial + edge - 1) / edge;
        const __int64 later = ((__int64)maximum + edge - 1) / edge;
        return steps <= first + later * turns;
    }

    inline int routeCostFloor(int movement, int adjustment, int flat, int leastBase, int mostBase)
    {
        const __int64 adjusted = (__int64)movement + adjustment;
        if (adjusted <= 0 || adjusted > INT_MAX || flat <= 0 || leastBase <= 0 || (__int64)flat * mostBase > INT_MAX)
            return 1;
        return std::min((int)adjusted, flat * leastBase);
    }

    bool mayArrive(const CvUnit* unit, const CvPlot* target, int turns);
}
