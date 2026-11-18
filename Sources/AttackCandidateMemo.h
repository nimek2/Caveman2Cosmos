#pragma once
#include <vector>
#include <iterator>
#include <cstddef>

class CvPlot;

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
public:
    std::vector<CvPlot*> plots;
    const CvPlot* origin;
    int range;
    bool includeForts;
    AttackCandidatePlots() : origin(NULL), range(-1), includeForts(false) {}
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
                || (includeForts && plot->getMilitaryImprovementType() != -1))
                cache->plots.push_back(plot);
        }
        cache->origin = origin;
        cache->range = searchRange;
        cache->includeForts = includeForts;
    }
    iterator begin() const { return iterator(m_range.begin(), m_cache, 0); }
    iterator end() const { return iterator(m_range.end(), m_cache, m_cache ? m_cache->plots.size() : 0); }
};
