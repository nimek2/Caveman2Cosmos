#pragma once

#include <vector>
#include <cassert>

// Scratch storage for one relaxation. The authoritative city cache remains a
// map; only repeated accesses inside the calculation use direct plot slots.
template<class Plot>
class DenseCultureDistances
{
public:
    void begin(size_t size)
    {
        assert(m_touched.empty());
        if (m_keys.size() < size)
        {
            m_keys.resize(size, NULL);
            m_values.resize(size);
        }
    }

    int& value(size_t index, const Plot* plot)
    {
        assert(index < m_keys.size() && plot != NULL);
        if (m_keys[index] == NULL)
        {
            m_keys[index] = plot;
            m_values[index] = 0; // std::map::operator[] default value
            m_touched.push_back(index);
        }
        assert(m_keys[index] == plot);
        return m_values[index];
    }

    template<class Cache>
    void publish(Cache& cache) const
    {
        for (size_t i = 0; i < m_touched.size(); ++i)
        {
            const size_t index = m_touched[i];
            cache[m_keys[index]] = m_values[index];
        }
    }

    void clear()
    {
        for (size_t i = 0; i < m_touched.size(); ++i)
            m_keys[m_touched[i]] = NULL;
        m_touched.clear();
    }

private:
    std::vector<const Plot*> m_keys;
    std::vector<int> m_values;
    std::vector<size_t> m_touched;
};
