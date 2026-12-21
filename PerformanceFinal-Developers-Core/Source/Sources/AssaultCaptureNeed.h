#pragma once

namespace AssaultCaptureNeed
{
    inline bool enough(int captures, int members)
    { return captures > 5 || 3 * captures > members; }

    inline int count(const CvSelectionGroup* group)
    {
        int captures=0;
        foreach_(const CvUnit* unit,group->units())
            if(!unit->isDead() && !unit->isDelayedDeath() && unit->canAttack()
                && !unit->isOnlyDefensive() && !unit->isNoCapture() && unit->combatLimit()>=100)
                ++captures;
        return captures;
    }
}
