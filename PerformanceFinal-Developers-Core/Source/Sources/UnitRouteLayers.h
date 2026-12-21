#pragma once

// Route-restricted units inspect the independent road first. Hostile units
// never inspect the rail layer, including units with hidden nationality.
namespace UnitRouteLayers
{
    template<class UnitInfo, class Plot, class Unit>
    bool allows(const UnitInfo& info, const Plot& plot, const Unit& unit)
    {
        if (!info.hasPassableRouteNeeded()) return true;
        const RouteTypes road = plot.getRoadRouteType();
        if (road != NO_ROUTE && info.getPassableRouteNeeded(road)) return true;
        if (unit.isHiddenNationality() || !plot.mayUseRail(&unit)) return false;
        const RouteTypes rail = plot.getRailRouteType();
        return rail != NO_ROUTE && info.getPassableRouteNeeded(rail);
    }
}
