#pragma once
class CvPlot;
class CvUnit;
namespace Support
{
    extern bool enabled;
    void beginRound(bool on);
    void reset();
    void forget(int owner);
    bool use(PlayerTypes owner);
    bool use(const CvUnit& unit);
    void changed(PlayerTypes owner, const CvPlot& plot);
    void removed(const CvUnit& unit, const CvPlot& plot);
    void invalidate(const CvUnit& unit);
    int shortage(PlayerTypes owner, const CvPlot& p, UnitCombatTypes combat, DomainTypes domain, bool request);
    void cityChanged(const CvPlot& plot);
    void productionChanged(PlayerTypes owner);
    bool assign(CvUnit& unit);
    bool requestTreatment(const CvUnit& patient);
    bool shelter(CvUnit& unit);
    bool propertyCovered(PlayerTypes owner, const CvPlot& target, PropertyTypes property);
    bool healerCovered(PlayerTypes owner, const CvPlot& target, UnitCombatTypes combat, DomainTypes domain);
}
