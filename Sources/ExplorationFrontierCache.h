#pragma once

#include "AIPlotCandidateIndex.h"
#include <algorithm>
#include <vector>

// Map/team-local frontier with the original first-read-per-turn snapshot.
// Reveals AND hides enqueue affected plots; they never mutate a published view.
class ExplorationFrontierCache
{
    AIPlotCandidateIndex m_members;
    int m_publishedTurn;
    std::vector<int> m_dirty;
    std::vector<unsigned char> m_dirtyFlags;
    std::vector<unsigned char> m_hidden;
public:
    ExplorationFrontierCache() : m_publishedTurn(-1) {}
    void begin(int plots)
    {
        m_members.begin(0);
        m_publishedTurn = -1;
        m_dirty.clear();
        m_dirtyFlags.assign(plots, 0);
        m_hidden.clear();
    }
    void append(int index) { m_members.append(index); }
    void complete() { m_members.complete(); }
    int publishedTurn() const { return m_publishedTurn; }
    std::vector<unsigned char>& visibility()
    {
        if (m_hidden.empty()) m_hidden.assign(m_dirtyFlags.size(), 255);
        return m_hidden;
    }
    void markDirty(int index)
    {
        if (!m_members.ready(0) || index < 0 || (size_t)index >= m_dirtyFlags.size()) return;
        // A dirty frontier may have been queried by several units since publication.
        if (!m_hidden.empty()) m_hidden[index] = 255;
        if (m_dirtyFlags[index]) return;
        m_dirtyFlags[index] = 1;
        m_dirty.push_back(index);
    }
    template<class Predicate>
    const std::vector<int>& get(int turn, const Predicate& include)
    {
        if (m_publishedTurn != turn)
        {
            // Compare with the previous vector before materializing any changes.
            // Hide/reveal reversals need no vector rebuild if membership matches.
            const std::vector<int>& previous = m_members.get();
            for (size_t i = 0; i < m_dirty.size(); ++i)
            {
                const int index = m_dirty[i];
                const bool member = include(index);
                if (member != std::binary_search(previous.begin(), previous.end(), index))
                    m_members.setMembership(0, index, member);
                m_dirtyFlags[index] = 0;
            }
            m_dirty.clear();
            m_publishedTurn = turn;
        }
        return m_members.get();
    }
};
