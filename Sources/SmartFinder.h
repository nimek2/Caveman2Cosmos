#pragma once
#include "SmartPath.h"
#include <vector>
class FAStarNode;

namespace SmartPath
{
    // A search lives only for the duration of one caller's candidate loop.
    enum Kind { Steps, TeamSteps, Routes, Borders, Region, Areas, Irrigation, TradeGroup };
    struct Workspace;
    class Finder
    {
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
        // key is a team for TeamSteps, a player for Routes/Borders/TradeGroup,
        // or the excluded plot index (-1 if none) for Steps/Region.
        Finder(Kind mode, const CvPlot* origin, int key = -1, int allowedTeam = -1);
        ~Finder();
        bool reaches(const CvPlot& goal);
        // Reuse a single breadth-first traversal for nearby step queries.
        int distanceWithin(const CvPlot& goal, int limit);
        int distance(const CvPlot& goal, std::vector<CvPlot*>* reversePath = NULL);
        const std::vector<int>& flood();
    };

    int cityDistance(const CvPlot& from, const CvPlot& to);

    // Both consumers walk from destination back to the starting tile.
    class StepPath
    {
        std::vector<CvPlot*> reversePath;
        const FAStarNode* legacy;
        int cursor;
    public:
        StepPath(const CvPlot& from, const CvPlot& to, bool resetFirst);
        int length() const;
        CvPlot* current() const;
        const CvPlot* towardGoal() const;
        void advance();
    };
    void irrigate(const CvPlot& origin, bool add);
}
