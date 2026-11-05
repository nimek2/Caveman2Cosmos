#pragma once
class CvPlot;

// Shared lazy physical-route proofs, independent of logistics tiers and goods.
// A miss is inconclusive: retain the caller's exact native connectivity check.
namespace RoadConnectivity {
    bool connected(int owner,const CvPlot* from,const CvPlot* to);
    void invalidate(bool landChanged=true);
    void reset();
    void rebuild();
    // Basic land connectivity survives route-to-route upgrades. Crossed higher
    // thresholds are expired on the affected trade groups by the route setter.
    unsigned __int64 landGeneration();
    struct Change {
        explicit Change(bool landChanged=true):land(landChanged){invalidate(land);}
        ~Change(){invalidate(land);}
    private:bool land;Change(const Change&);Change& operator=(const Change&);
    };
}
