#pragma once
#include <vector>
// Both XML indexes are sorted, unique and rebuilt on XML/replacement refresh.
// The source index covers building/bonus dependencies. The global list adds
// dynamic expressions, which must still execute in their original order.
template<class Building> class BuildingEnablementCandidates
{
    typedef typename std::vector<Building>::const_iterator Iterator;
    Iterator m_enabled, m_endEnabled, m_conditional, m_endConditional;
    int m_visited;

public:
    BuildingEnablementCandidates(const std::vector<Building>& enabled, const std::vector<Building>& conditional)
        : m_enabled(enabled.begin()), m_endEnabled(enabled.end()), m_conditional(conditional.begin()),
          m_endConditional(conditional.end()), m_visited(0) {}

    bool next(Building& building)
    {
        if (m_enabled == m_endEnabled && m_conditional == m_endConditional) return false;
        if (m_conditional == m_endConditional || (m_enabled != m_endEnabled && *m_enabled < *m_conditional))
            building = *m_enabled++;
        else
        {
            building = *m_conditional++;
            if (m_enabled != m_endEnabled && *m_enabled == building) ++m_enabled;
        }
        ++m_visited;
        return true;
    }

    int visited() const { return m_visited; }
};
