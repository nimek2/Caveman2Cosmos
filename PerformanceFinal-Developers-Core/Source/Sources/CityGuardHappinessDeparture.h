#pragma once

// AI_isAdequateHappinessMilitary counts permanent city-role guards only.
// Field troops are already excluded: their departure must not subtract them
// a second time or peel an assembling assault army back into the garrison.
inline int cityGuardHappinessDeparture(const CvSelectionGroup* group, const CvPlot* center)
{
    int count=0;
    foreach_(const CvUnit* unit,group->units())
        if(!unit->isDead() && unit->atPlot(center)
            && PUF_isMilitaryHappiness(unit,-1,-1,NULL) && PUF_isCityAIType(unit,-1,-1,NULL)) ++count;
    return count;
}
