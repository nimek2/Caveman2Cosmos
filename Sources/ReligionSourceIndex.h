#pragma once
#include "CvEnums.h"
#include <vector>

class CvCity;

namespace ReligionSourceIndex
{
    struct Source
    {
        const CvCity* city;
        int owner, slot;
        Source(const CvCity* value, int player, int index) : city(value), owner(player), slot(index) {}
        bool operator<(const Source& other) const
        { return owner < other.owner || (owner == other.owner && slot < other.slot); }
    };
    // Current map, in the original player/free-list iteration order.
    const std::vector<Source>& cities(ReligionTypes religion);
    void changed(const CvCity& city, ReligionTypes religion, bool positive);
    void remove(const CvCity* city);
    void identityChanged(const CvCity& city);
    void reset();
}
