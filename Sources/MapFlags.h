#pragma once

class CvMap;
class CvPlot;
namespace MapFlags
{
    bool active();
    void mark(const CvPlot& plot);
    void remove(const CvPlot& plot);
    bool flush(CvMap& map);
    bool supply(const CvPlot& plot, PlayerTypes main, PlayerTypes offset);
}
