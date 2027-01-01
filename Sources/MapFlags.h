#pragma once

class CvMap;
class CvPlot;
namespace MapFlags
{
    bool hud(int x,int y,int width,int height);
    bool active();
    bool needsHeight();
    void mark(const CvPlot& plot);
    void remove(const CvPlot& plot);
    bool flush(CvMap& map);
    bool supply(const CvPlot& plot, PlayerTypes main, PlayerTypes offset);
}
