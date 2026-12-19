#pragma once
class CvUnit;
class CvPlot;
class CvSelectionGroup;
namespace Rescue
{
    extern bool enabled;
    void beginRound(bool on);
    void reset();
    void changed();
    bool use(const CvUnit& unit);
    bool post(CvUnit& passenger);
    bool wait(CvUnit& passenger);
    CvUnit* carrier(const CvSelectionGroup& ship, const CvUnit& passenger);
    CvPlot* pickupPlot(const CvSelectionGroup& ship, const CvUnit& passenger);
}
