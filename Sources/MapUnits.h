#pragma once

class CvUnit;
class CvPlot;
class CvMap;

namespace MapUnits
{
    void configure(bool enable);
    void reset();
    void update(const CvMap& map, bool show);
    void mark(const CvPlot* plot);
    void wake(CvUnit& unit);
    bool execute(CvUnit& unit,float seconds,bool combat);
    void forget(const CvUnit& unit);
}
