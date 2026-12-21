#pragma once

#include <algorithm>
#include <utility>
#include <vector>

// Stores only values that differ from the array's default.
class SparseSaveArray
{
public:
	typedef std::pair<int, int> Entry;
	typedef std::vector<Entry>::const_iterator const_iterator;

	SparseSaveArray() : m_default(0) {}

	void reset(int defaultValue = 0)
	{
		m_entries.clear();
		m_default = defaultValue;
	}

	void release()
	{
		std::vector<Entry>().swap(m_entries);
		m_default = 0;
	}

	int get(int index) const
	{
		const_iterator it = std::lower_bound(m_entries.begin(), m_entries.end(), index, CompareIndex());
		return it != m_entries.end() && it->first == index ? it->second : m_default;
	}

	void set(int index, int value)
	{
		std::vector<Entry>::iterator it = std::lower_bound(m_entries.begin(), m_entries.end(), index, CompareIndex());
		if (it != m_entries.end() && it->first == index)
		{
			if (value == m_default)
			{
				m_entries.erase(it);
			}
			else
			{
				it->second = value;
			}
		}
		else if (value != m_default)
		{
			m_entries.insert(it, Entry(index, value));
		}
	}

	void change(int index, int delta)
	{
		set(index, get(index) + delta);
	}

	void readRow(int start, const int* values, int size)
	{
		for (int i = 0; i < size; ++i)
		{
			if (values[i] != m_default)
			{
				set(start + i, values[i]);
			}
		}
	}

	void writeRow(int start, int* values, int size) const
	{
		std::fill(values, values + size, m_default);
		for (const_iterator it = std::lower_bound(m_entries.begin(), m_entries.end(), start, CompareIndex());
			it != m_entries.end() && it->first < start + size; ++it)
		{
			values[it->first - start] = it->second;
		}
	}

	int defaultValue() const { return m_default; }
	const std::vector<Entry>& entries() const { return m_entries; }

private:
	struct CompareIndex
	{
		bool operator()(const Entry& entry, int index) const { return entry.first < index; }
	};

	int m_default;
	std::vector<Entry> m_entries;
};
