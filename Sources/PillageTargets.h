#pragma once
#include "TargetDecisionDiagnostics.h"

// Necessary conditions only. Keep value, reservations, flood order, path
// bounds, danger, opaque-info and tie handling in the existing selector.
inline bool hasPotentialPillageTarget(const CvUnit& unit, int range)
{
    TARGET_DIAG_TIMER(PILLAGE_PREFLIGHT);
    TARGET_DIAG_COUNT(PILLAGE_CALLS, 1);
    if (range < 0 || range == MAX_INT) return true;
    TARGET_DIAG_LOCAL(visited);
    const CvCity* areaTarget = unit.area()->getTargetCity(unit.getOwner());
    const bool avoidNPC = GET_PLAYER(unit.getOwner()).isModderOption(MODDEROPTION_AUTO_PILLAGE_AVOID_BARBARIAN_CITIES);
    foreach_(const CvPlot* target, unit.plot()->rect(range, range))
    {
        TARGET_DIAG_VISIT(visited);
        if ((!target->isNPC() || !avoidNPC) && unit.potentialWarAction(target))
        {
            const CvCity* city = target->getWorkingCity();
            if (city && city != areaTarget && unit.getGroup()->canPillage(target)
                && !target->isVisibleEnemyUnit(&unit))
            {
                TARGET_DIAG_COUNT(PILLAGE_PLOTS, visited);
                return true;
            }
        }
    }
    TARGET_DIAG_COUNT(PILLAGE_PLOTS, visited);
    TARGET_DIAG_COUNT(PILLAGE_REJECTS, 1);
    return false;
}
