#pragma once

#include "AIPlotCandidateIndex.h"

// Transient, map-local rows of currently visible plots, in ascending plot order.
// Counters and detection remain on CvPlot; only visibility transitions are queued.
class VisiblePlotIndex
{
    bool m_ready;
    int m_map;
    std::vector<AIPlotCandidateIndex> m_teams;
public:
    VisiblePlotIndex() : m_ready(false), m_map(-1) {}
    bool ready() const { return m_ready; }
    void clear()
    {
        m_ready = false;
        std::vector<AIPlotCandidateIndex>().swap(m_teams);
    }
    void begin(int map, int teams)
    {
        m_ready = false;
        m_map = map;
        m_teams.resize(teams);
        for (int team = 0; team < teams; ++team) m_teams[team].begin(map);
    }
    void append(int index, int team) { m_teams[team].append(index); }
    void complete()
    {
        for (size_t team = 0; team < m_teams.size(); ++team) m_teams[team].complete();
        m_ready = true;
    }
    void setVisible(int index, int team, bool visible)
    {
        if (m_ready) m_teams[team].setMembership(m_map, index, visible);
    }
    const std::vector<int>& visible(int team) const { return m_teams[team].get(); }
};
