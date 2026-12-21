#pragma once
#include <vector>
#include <cstddef>

// The former per-call changeAdjacentSight geometry buffer, shared across units
// and groups. Only ray geometry is retained: all visibility counters, spotting
// intensities, unit IDs and callbacks still run in their native order.
class SightGeometryCache
{
    struct Row
    {
        const void* origin;
        unsigned __int64 revision;
        int range, map;
        bool water;
        std::vector<unsigned char> cells;
        Row() : origin(NULL), revision(0), range(-1), map(-1), water(false) {}
    };
    static unsigned __int64& revision() { static unsigned __int64 value = 1; return value; }
    const void* m_origin;
    int m_range, m_map;
    Row* m_row;
public:
    static void invalidate() { ++revision(); }
    class Change
    {
        bool m_active;
        Change(const Change&); Change& operator=(const Change&);
    public:
        explicit Change(bool active = true) : m_active(active) { if (m_active) invalidate(); }
        ~Change() { if (m_active) invalidate(); }
    };
    SightGeometryCache(const void* origin, int range, int map)
        : m_origin(origin), m_range(range), m_map(map)
    {
        enum { SLOTS = 128 };
        static Row rows[SLOTS];
        m_row = &rows[((reinterpret_cast<size_t>(origin) >> 4) ^ (map * 17u)) & (SLOTS - 1)];
    }
    template<class Evaluate> bool visible(int dx, int dy, bool water, const Evaluate& evaluate)
    {
        // Recheck after every visibility callback: terrain changes or nested
        // sight updates can invalidate or replace this row during the scan.
        Row& row = *m_row;
        if (row.revision != revision() || row.origin != m_origin || row.map != m_map || row.water != water)
        {
            row.origin = m_origin; row.range = m_range; row.map = m_map;
            row.water = water; row.revision = revision();
            row.cells.assign((2 * m_range + 1) * (2 * m_range + 1), 2);
        }
        else if (row.range < m_range)
        {
            // A longer-sighted arrival adds only the outer ring. A departure,
            // or a unit with shorter sight, reuses the existing inner cells.
            const int oldWidth = 2 * row.range + 1, width = 2 * m_range + 1;
            std::vector<unsigned char> larger(width * width, 2);
            for (int x = -row.range; x <= row.range; ++x)
                for (int y = -row.range; y <= row.range; ++y)
                    larger[(x + m_range) * width + y + m_range] = row.cells[(x + row.range) * oldWidth + y + row.range];
            row.cells.swap(larger);
            row.range = m_range;
        }
        unsigned char& value = row.cells[(dx + row.range) * (2 * row.range + 1) + dy + row.range];
        if (value == 2) value = evaluate() ? 1 : 0;
        return value != 0;
    }
};
