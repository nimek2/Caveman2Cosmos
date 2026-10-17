#pragma once
#include <algorithm>

// Integer-score upper bounds only. A path that cannot strictly beat the
// incumbent is irrelevant; tie order and the original safety checks remain.
inline int navalCityPathLimit(int baseValue, int bestValue, int range)
{
    if (baseValue <= bestValue) return -1;
    if (bestValue <= 0) return range;
    return std::min(range, baseValue / (bestValue + 1) - 1);
}

inline int navalRetreatPathLimit(int range, int pass, int bestValue)
{
    const int acceptedRange = pass == 2 ? 1 : range;
    // The settler transport multiplier is at least one, so raw path turns
    // are a lower bound for its final score too. Zero-turn paths still work.
    return std::min(acceptedRange, bestValue - 1);
}
