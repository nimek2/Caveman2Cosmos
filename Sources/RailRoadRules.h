#pragma once
#include <algorithm>

// Engine-independent edge arithmetic used by production movement and fixtures.
namespace RailRoadRules
{
    inline int edgeCost(int fromMovement,int fromFlat,int toMovement,int toFlat,int moves,int denominator)
    {
        return std::min(denominator,std::min(std::max(fromMovement,toMovement),std::max(fromFlat,toFlat)*moves));
    }
    inline unsigned int roadHash(unsigned int routeHash)
    {
        return (routeHash<<13)|(routeHash>>19);
    }
    inline bool mayUseRail(int plotTeam,int unitTeam)
    {
        return plotTeam>=0 && plotTeam==unitTeam;
    }
}
