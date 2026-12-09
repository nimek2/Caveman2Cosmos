#pragma once
#include <vector>
#include <iterator>
#include <cstddef>
#include <algorithm>

class CvPlot;
class CvUnit;

// One AI_anyAttack preflight and selector, before any orders are issued.
// Existing group odds caching remains authoritative; this also avoids repeated
// target counts, thresholds and eligibility checks. Never survives a decision.
class AttackCandidateMemo
{
    struct Entry { const CvPlot* plot; int value, threshold; };
    enum { CAPACITY = 8 };
    Entry m_values[CAPACITY];
    int m_size;
public:
    AttackCandidateMemo() : m_size(0) {}
    void remember(const CvPlot* plot, int value, int threshold)
    {
        // A full memo only means recomputation; never discard a candidate.
        if (m_size == CAPACITY) return;
        Entry& entry = m_values[m_size++];
        entry.plot = plot; entry.value = value; entry.threshold = threshold;
    }
    bool contains(const CvPlot* plot) const
    {
        for (int i = 0; i < m_size; ++i) if (m_values[i].plot == plot) return true;
        return false;
    }
    bool get(const CvPlot* plot, int& value, int& threshold) const
    {
        for (int i = 0; i < m_size; ++i) if (m_values[i].plot == plot)
        { value = m_values[i].value; threshold = m_values[i].threshold; return true; }
        return false;
    }
};


// Conservative target membership shared by the repeated range-one barbarian
// attacks in ONE AI_barbAttackMove call. Occupancy cannot change between failed
// order attempts. Odds, visibility, entry and fort eligibility are checked live.
// An empty vector is also the cached negative result; ambush/ranged fire still
// run before this preflight on every attempt. Nothing is serialized.
class AttackCandidatePlots
{
    unsigned __int64 m_revision;
    bool m_frozen;
    static unsigned __int64& revision() { static unsigned __int64 value = 1; return value; }
    static unsigned __int64& positionRevision() { static unsigned __int64 value = 1; return value; }
    static int& decisions() { static int value = 0; return value; }
public:
    std::vector<CvPlot*> plots;
    const CvPlot* origin;
    int range;
    bool includeForts;
    AttackCandidatePlots() : m_revision(0), m_frozen(false), origin(NULL), range(-1), includeForts(false) {}
    // Experimental end-of-civilization snapshot, extending this target cache.
    // Rows retain IDs, never unit pointers. Columns skip empty plots without
    // probing every neighboring tile; x/y ordering matches CvPlot::rect.
    struct PositionIndex
    {
        struct UnitID { int owner, id; UnitID(int owner_, int id_) : owner(owner_), id(id_) {} };
        struct Row { std::vector<UnitID> units; };
        int width, height;
        bool wrapX, wrapY, ready;
        std::vector<Row> rows;
        std::vector<std::vector<int> > columns[2];
        PositionIndex() : width(0), height(0), wrapX(false), wrapY(false), ready(false) {}
        void begin(int w, int h, bool wx, bool wy)
        {
            ready = false; width = w; height = h; wrapX = wx; wrapY = wy;
            rows.resize(w * h);
            for (size_t i = 0; i < rows.size(); ++i) rows[i].units.clear();
            for (int f = 0; f < 2; ++f)
            {
                columns[f].resize(w);
                for (int x = 0; x < w; ++x) columns[f][x].clear();
            }
        }
        void target(int plot, bool city, bool improvement)
        {
            const bool occupied = !rows[plot].units.empty();
            if (occupied || city) columns[0][plot % width].push_back(plot / width);
            if (occupied || city || improvement) columns[1][plot % width].push_back(plot / width);
        }
        void select(int x, int y, int radius, bool forts, std::vector<int>& result) const
        {
            result.clear();
            if (!ready || width <= 0 || height <= 0) return;
            for (int dx = -radius; dx <= radius; ++dx)
            {
                int column = x + dx;
                if (wrapX) column = (column % width + width) % width;
                else if (column < 0 || column >= width) continue;
                const std::vector<int>& values = columns[forts ? 1 : 0][column];
                // Split wrapped intervals, preserving duplicate visits on tiny
                // maps exactly as the native rectangle iterator does.
                int first = y - radius, remaining = 2 * radius + 1;
                if (!wrapY)
                {
                    const int end = std::min(height, first + remaining);
                    first = std::max(0, first); remaining = std::max(0, end - first);
                }
                while (remaining > 0)
                {
                    const int low = wrapY ? (first % height + height) % height : first;
                    const int count = std::min(remaining, height - low);
                    std::vector<int>::const_iterator it = std::lower_bound(values.begin(), values.end(), low);
                    for (; it != values.end() && *it < low + count; ++it)
                        result.push_back(*it * width + column);
                    first += count; remaining -= count;
                }
            }
        }
    };
    static AttackCandidatePlots* sharedPositions(const CvPlot* origin, int range, bool forts);
    static void refreshPositions();
    static void forgetPositions(const void* map = NULL);
    bool visibleEnemy(const CvPlot* target, const CvUnit* observer) const;
    // Raw target membership is independent of group composition and sight.
    // Share it only during serialized AI decisions; all native visibility,
    // hostility, target-class and movement predicates still execute live.
    class ScanScope
    {
        ScanScope(const ScanScope&); ScanScope& operator=(const ScanScope&);
    public:
        ScanScope() { ++decisions(); }
        ~ScanScope() { --decisions(); }
    };
    class Change
    {
        bool m_active;
        Change(const Change&); Change& operator=(const Change&);
    public:
        explicit Change(bool active = true) : m_active(active) { if (m_active) ++revision(); }
        ~Change() { if (m_active) ++revision(); }
    };
    static AttackCandidatePlots* shared(const CvPlot* origin, int range, bool forts, bool frozen = false)
    {
        if (!decisions() || !origin || range < 0 || range > 8) return NULL;
        enum { SLOTS = 64 };
        static AttackCandidatePlots entries[SLOTS];
        const size_t slot = ((reinterpret_cast<size_t>(origin) >> 4) ^ (range * 131u) ^ (forts ? 17u : 0u)) & (SLOTS - 1);
        AttackCandidatePlots& entry = entries[slot];
        const unsigned __int64 currentRevision = frozen ? positionRevision() : revision();
        if (entry.m_revision != currentRevision || entry.m_frozen != frozen)
        {
            entry.origin = NULL;
            entry.range = -1;
            entry.m_revision = currentRevision;
            entry.m_frozen = frozen;
        }
        return &entry;
    }
};

// With no cache, iterate the original rectangle directly, without allocating.
// The cache keeps occupied plots, cities and potential fort sites in the exact
// original order, including empty enemy cities and empty claimable forts.
template<class Range>
class AttackCandidateRange
{
    mutable Range m_range;
    AttackCandidatePlots* m_cache;
public:
    class iterator
    {
        typename Range::iterator m_current;
        AttackCandidatePlots* m_cache;
        size_t m_index;
    public:
        typedef std::forward_iterator_tag iterator_category;
        typedef CvPlot* value_type;
        typedef std::ptrdiff_t difference_type;
        typedef CvPlot** pointer;
        typedef CvPlot* reference;
        iterator(typename Range::iterator current, AttackCandidatePlots* cache, size_t index)
            : m_current(current), m_cache(cache), m_index(index) {}
        CvPlot* operator*() const { return m_cache ? m_cache->plots[m_index] : *m_current; }
        iterator& operator++() { if (m_cache) ++m_index; else ++m_current; return *this; }
        bool operator==(const iterator& other) const
        { return m_cache ? m_index == other.m_index : m_current == other.m_current; }
        bool operator!=(const iterator& other) const { return !(*this == other); }
    };
    typedef iterator const_iterator;
    AttackCandidateRange(Range range, AttackCandidatePlots* cache, const CvPlot* origin,
                         int searchRange, bool includeForts) : m_range(range), m_cache(cache)
    {
        if (!cache || (cache->origin == origin && cache->range == searchRange
            && cache->includeForts == includeForts)) return;
        cache->plots.clear();
        for (typename Range::iterator it = m_range.begin(); it != m_range.end(); ++it)
        {
            typename std::iterator_traits<typename Range::iterator>::value_type plot = *it;
            if (plot->getNumUnits() > 0 || plot->isCity(true)
                || (includeForts && plot->getImprovementType() != -1))
                cache->plots.push_back(plot);
        }
        cache->origin = origin;
        cache->range = searchRange;
        cache->includeForts = includeForts;
    }
    iterator begin() const { return iterator(m_range.begin(), m_cache, 0); }
    iterator end() const { return iterator(m_range.end(), m_cache, m_cache ? m_cache->plots.size() : 0); }
};
