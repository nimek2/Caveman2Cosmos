#pragma once
class CvPlot;

// Shared lazy physical-route proofs, independent of logistics tiers and goods.
// A miss is inconclusive: retain the caller's exact native connectivity check.
namespace RoadConnectivity {
    bool connected(int owner,const CvPlot* from,const CvPlot* to);
    void invalidate();
    void reset();
    void rebuild();
    struct Change {
        Change(){invalidate();}
        ~Change(){invalidate();}
    private:Change(const Change&);Change& operator=(const Change&);
    };
}
