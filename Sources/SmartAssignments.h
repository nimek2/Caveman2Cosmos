#pragma once
#include <vector>
class CvUnit;
class CvPlot;
class CvCity;
class CvSelectionGroup;
namespace Assignments
{
    void beginRound(bool on);
    void reset();
    void forget(int owner);
    void changed(const CvUnit& unit);
    void cityChanged(const CvPlot& plot, bool ownership=false);
    bool detects(const CvUnit& unit, InvisibleTypes type);
    bool cityRequest(const CvCity& city, InvisibleTypes type = NO_INVISIBLE);
    bool request(const CvUnit& target, UnitAITypes role, InvisibleTypes type, int strength);
    void contractGroups(PlayerTypes owner, const CvPlot& plot, std::vector<int>& ids);
}
