#pragma once
class CvUnit;
class CvPlot;
class CvSelectionGroup;
namespace Dispatch { class Index; }
namespace SmartPath
{
    extern bool enabled;
    void reset();
    void beginRound(bool on);
    int component(const CvPlot& plot, bool sea);
    void topologyChanged();
    void bordersChanged();
    void diplomacyChanged();
    void clearCities();
    const Dispatch::Index& citiesOf(int player);
    void clearStepDistances();
    // One edge costs at least one internal movement point, including on
    // routes. The starting turn is zero. Avoid multiplying a large limit.
    inline int earliestTurn(int distance, int remaining, int maximum)
    {
        if (distance<=remaining || remaining<0 || maximum<=0) return 0;
        return 1+(distance-remaining-1)/maximum;
    }
    bool use(const CvUnit& unit);
    bool connected(const CvSelectionGroup& group, const CvPlot& to, bool civilian = false);
    bool canApproachCoast(const CvSelectionGroup& group, const CvPlot& to);
    bool workArea(const CvUnit& unit, const CvPlot& to, bool original);
    // Strict integer comparison, including ties. A negative bound cannot win.
    inline int winningTurns(int best) { return 10000 / (best + 1) - 1; }
}
