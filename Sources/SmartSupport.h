#pragma once
class CvPlot;
class CvUnit;
namespace Support
{
    extern bool enabled;
    // The ordered XML list is available when the support board is active.
    int healingCount();
    int healingClass(int index);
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
    bool canSupply(const CvUnit& unit, const CvPlot& target, PropertyTypes type);
    bool requestTreatment(const CvUnit& patient);
    bool shelter(CvUnit& unit);
    bool propertyCovered(PlayerTypes owner, const CvPlot& target, PropertyTypes property);
    bool healerCovered(PlayerTypes owner, const CvPlot& target, UnitCombatTypes combat, DomainTypes domain);
}
