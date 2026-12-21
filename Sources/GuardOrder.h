#pragma once

// A move can run synchronously, including combat and group deletion.
// Capture the return decision before activation and resolve IDs for rollback.
namespace GuardOrder
{
    inline bool send(CvUnit* actor, CvSelectionGroup* original, CvUnit* defender,
        const CvPlot* step, const CvPlot* destination)
    {
        const PlayerTypes owner = defender->getOwner();
        const int id = defender->getID(), parentId = original->getID();
        CvSelectionGroup* assigned = defender->getGroup();
        const int assignedId = assigned->getID();
        const bool handled = actor == defender || assigned == original;
        if (assigned->pushMissionInternal(MISSION_MOVE_TO, step->getX(), step->getY(),
            0, false, false, MISSIONAI_GUARD_CITY, destination))
        {
            return handled;
        }

        CvUnit* live = GET_PLAYER(owner).getUnit(id);
        if (!live || live->isDelayedDeath()) return true;
        if (assignedId != parentId && live->getGroup() && live->getGroup()->getID() == assignedId)
        {
            CvSelectionGroup* parent = GET_PLAYER(owner).getSelectionGroup(parentId);
            if (parent && parent->plot() && live->atPlot(parent->plot())) live->joinGroup(parent);
        }
        return false;
    }
}
