#pragma once

// A path search only reads the group. Cache its minimum maximum movement
// inside that one query, never across moves, promotions or group changes.
// Nested/hypothetical searches restore the previous context on exit.
class PathHeuristicContext
{
    const void* m_group;
    PathHeuristicContext* m_previous;
    int m_minimum;
    bool m_known, m_enabled;
    static PathHeuristicContext*& current()
    {
        static PathHeuristicContext* context = 0;
        return context;
    }
public:
    explicit PathHeuristicContext(const void* group, bool enabled = true)
        : m_group(group), m_previous(current()), m_minimum(0),
          m_known(false), m_enabled(enabled)
    { current() = this; }
    ~PathHeuristicContext() { current() = m_previous; }
    static bool lookup(const void* group, int& minimum)
    {
        const PathHeuristicContext* context = current();
        if (!context || !context->m_enabled || context->m_group != group || !context->m_known) return false;
        minimum = context->m_minimum;
        return true;
    }
    static void remember(const void* group, int minimum)
    {
        PathHeuristicContext* context = current();
        if (context && context->m_enabled && context->m_group == group)
        { context->m_minimum = minimum; context->m_known = true; }
    }
private:
    PathHeuristicContext(const PathHeuristicContext&);
    PathHeuristicContext& operator=(const PathHeuristicContext&);
};
