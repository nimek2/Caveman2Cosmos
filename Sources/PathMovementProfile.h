#pragma once

#include <algorithm>
#include <climits>
#include <vector>

class CvUnit;

class PathMovementProfile
{
public:
	enum { TRACKED_CATEGORIES = 3 };
	struct Entry
	{
		const CvUnit* unit;
		int maximum;
		int category;
		bool first;
	};

	enum Passage { Direct, Single, Small, LargeLand };
	PathMovementProfile() : m_minimum(INT_MAX), m_categories(0), m_ready(false), m_passage(Direct) {}

	void preparePassage(int count, bool land)
	{
		m_passage = count == 1 ? Single : count >= 2 && count < 16 ? Small
			: count >= 16 && land ? LargeLand : Direct;
	}
	Passage passage() const { return m_passage; }

	void add(const CvUnit* unit, int maximum, int characteristics)
	{
		m_minimum = std::min(m_minimum, maximum);
		int category = 0;
		while (category < m_categories && m_characteristics[category] != characteristics)
			++category;

		const bool first = category == m_categories;
		if (first && category < TRACKED_CATEGORIES)
		{
			m_characteristics[category] = characteristics;
			++m_categories;
		}
		// An untracked type always used the full edge calculation. For a
		// tracked duplicate, the edge can only reduce its stored moves.
		if (first || maximum < m_lowestMaximum[category])
		{
			if (category < TRACKED_CATEGORIES) m_lowestMaximum[category] = maximum;
			const Entry entry = {unit, maximum, category, first};
			m_entries.push_back(entry);
		}
	}

	void finish() { m_ready = true; }
	bool ready() const { return m_ready; }
	int minimum() const { return m_minimum; }
	const std::vector<Entry>& entries() const { return m_entries; }

	// Tile entry and edge costs have different equivalence rules.
	std::vector<const CvUnit*>& passageUnits() { return m_passageUnits; }

private:
	std::vector<const CvUnit*> m_passageUnits;
	int m_minimum, m_categories;
	bool m_ready;
	Passage m_passage;
	int m_characteristics[TRACKED_CATEGORIES];
	int m_lowestMaximum[TRACKED_CATEGORIES];
	std::vector<Entry> m_entries;
};
