#pragma once
class CvPlot;
class CvUnit;
namespace Garrison
{
    extern bool enabled;
    void reset();
    void beginRound(bool on);
    bool use(const CvUnit& u);
    void changed(const CvPlot& p);
}
