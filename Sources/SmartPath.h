#pragma once
class CvUnit;
class CvPlot;
class CvSelectionGroup;
namespace SmartPath
{
    extern bool enabled;
    void reset();
    void beginRound(bool on);
    void topologyChanged();
    void bordersChanged();
    bool use(const CvUnit& unit);
    bool connected(const CvSelectionGroup& group, const CvPlot& to, bool civilian = false);
    bool workArea(const CvUnit& unit, const CvPlot& to, bool original);
    // Strict integer comparison, including ties. A negative bound cannot win.
    inline int winningTurns(int best) { return 10000 / (best + 1) - 1; }
}
