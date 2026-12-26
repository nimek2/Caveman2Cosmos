#pragma once

#include <vector>
class CvPlot;
class CvMap;

namespace SmartPath
{
    // A search lives only for the duration of one caller's candidate loop.
    enum Kind { Steps, TeamSteps, Region, Areas, Irrigation, Routes, Borders };
    struct Workspace;
    class Finder
    {
        const CvMap& grid;
        Kind kind;
        const CvPlot* start;
        int key, allowed;
        Workspace* work;
        bool water;
        Finder(const Finder&);
        Finder& operator=(const Finder&);
        void begin();
        bool valid(const CvPlot& from, const CvPlot& to) const;
        void expand(int id);
    public:
        // Steps excludes the plot index in key. TeamSteps uses a moving and an allowed team.
        // Routes and Borders use the player ID. Region also accepts an exclusion.
        Finder(Kind mode, const CvPlot* origin, int key = -1, int allowedTeam = -1, const CvMap* map = NULL);
        ~Finder();
        const std::vector<int>& flood();
        bool reaches(const CvPlot& goal);
        int distanceWithin(const CvPlot& goal, int limit);
        int distance(const CvPlot& goal, std::vector<CvPlot*>* reversePath = NULL);
    };

    int cityDistance(const CvPlot& from, const CvPlot& to);
    void clearStepDistances();
    long stepRevision();

    void irrigate(const CvPlot& origin, bool add);
}
