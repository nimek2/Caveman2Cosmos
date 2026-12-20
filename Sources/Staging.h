#pragma once
class CvCity;
class CvUnitAI;
class CvPlayerAI;

namespace Staging
{
    void reset();
    void beginRound();
    void changed();
    int threat(CvCity& city, TeamTypes target);
    bool port(CvCity& city, TeamTypes team);
    void prepare(CvPlayerAI& player);
    bool serve(CvUnitAI& unit);
    bool managed(const CvUnitAI& unit);
    CvCity* objective(const CvUnitAI& unit);
}
