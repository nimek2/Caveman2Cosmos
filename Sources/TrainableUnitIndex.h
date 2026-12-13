#pragma once
#include "CvEnums.h"
#include <boost155/shared_ptr.hpp>
#include <vector>

namespace TrainableUnitIndex
{
    // Only default manual training prerequisites: cost and team technologies.
    // All other player/city requirements remain live in CvCity::canTrain.
    struct Snapshot
    {
        boost155::shared_ptr<const std::vector<UnitTypes> > units;
        TeamTypes team;
        const volatile long* epoch;
        long version;
        Snapshot() : team(NO_TEAM), epoch(NULL), version(0) {}
        bool current(TeamTypes value) const
        { return value == team && epoch != NULL && *epoch == version; }
    };

    Snapshot candidates(TeamTypes team);
    void invalidate(TeamTypes team);
    void reset();
}
