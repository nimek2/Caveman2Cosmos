#pragma once
#include "PathQueryMemo.h"

// A single residual is sufficient for the legacy search until a group
// boards a train. Rail uses a fraction of each member's own full turn.
// Keep exact residuals through disembarkation until the next turn starts.
namespace PathRailMovement
{
    inline int beforeBoarding(const CvPathNode* node, const CvUnit* unit)
    {
        int spent = 0;
        while (node->m_parent)
        {
            spent += node->m_plot->movementCost(unit, node->m_parent->m_plot);
            node = node->m_parent;
            if (!node->m_iMovementRemaining) return std::max(0, unit->maxMoves() - spent);
        }
        return std::max(0, unit->movesLeft() - spent);
    }

    // For an ordinary AI land stack, combat owner and treaty access are
    // identical for every member. Check this invariant once per query.
    inline bool commonAccess(const CvSelectionGroup* group)
    {
        PathQueryMemo::Scope* scope = PathQueryMemo::current();
        if (!scope || !scope->bank || scope->group != group) return false;
        if (scope->commonRail >= 0) return scope->commonRail != 0;
        scope->commonRail = 0;
        if (PeacekeepingMissions::enabled()) return false;
        foreach_(const CvUnit* unit, group->units())
        {
            if (unit->getOwner()!=group->getHeadOwner() || unit->isHuman()
                || unit->flatMovementCost() || unit->getDomainType()!=DOMAIN_LAND
                || unit->isHiddenNationality() || unit->isAlwaysHostile(NULL)) return false;
        }
        scope->commonRail = 1;
        return true;
    }

    inline bool advance(const CvSelectionGroup* group, const CvPlot* from, const CvPlot* to,
        const CvPathNode* parent, std::vector<int>& next, int& remaining, int& low, int& high)
    {
        next.clear();
        if ((!PathQueryMemo::mayHaveRails() && parent->m_memberMoves.empty())
            || group->getNumUnits() < 2 || group->getDomainType() != DOMAIN_LAND) return false;
        const bool continuing = parent->m_iMovementRemaining > 0 && !parent->m_memberMoves.empty();
        int rate = 0;
        const CvUnit* head = group->getHeadUnit();
        const bool check = PathQueryMemo::mayHaveRails() && from->isRoute() && to->isRoute()
            && !(from->isRiverCrossing(directionXY(from,to)) && !GET_TEAM(head->getTeam()).isBridgeBuilding());
        const bool together = check && !from->isWater() && !to->isWater() && commonAccess(group);
        if (together) rate = to->sharedRailRate(*from,*head);
        else if (check)
        {
            foreach_(const CvUnit* unit, group->units())
            {
                if (unit->flatMovementCost() || unit->getDomainType()!=DOMAIN_LAND
                    || (unit->isHuman() && !to->isRevealed(unit->getTeam(), false))
                    || !from->isValidDomainForLocation(*unit) || !to->isValidDomainForAction(*unit)) continue;
                if (!PathQueryMemo::railAccess(from,unit) || !PathQueryMemo::railAccess(to,unit)) continue;
                rate = to->sharedRailRate(*from,*unit);
                break;
            }
        }
        if (!rate && !continuing) return false;
        next.reserve(group->getNumUnits());
        foreach_(const CvUnit* unit, group->units())
        {
            const int start = !parent->m_iMovementRemaining ? unit->maxMoves() :
                continuing && next.size() < parent->m_memberMoves.size()
                ? parent->m_memberMoves[next.size()] : beforeBoarding(parent,unit);
            const bool usesRail = rate && (together || (unit->getTeam()==head->getTeam()
                && !unit->flatMovementCost() && unit->getDomainType()==DOMAIN_LAND
                && (!unit->isHuman() || to->isRevealed(unit->getTeam(),false))
                && from->isValidDomainForLocation(*unit) && to->isValidDomainForAction(*unit)
                && PathQueryMemo::railAccess(from,unit) && PathQueryMemo::railAccess(to,unit)));
            const int cost = usesRail ? rate * unit->baseMoves() : to->movementCost(unit,from);
            const int left = std::max(0,start-cost);
            next.push_back(left);
            remaining = std::min(remaining,left);
            low = std::min(low,cost);
            high = std::max(high,cost);
        }
        if (!remaining) next.clear();
        return true;
    }
}
