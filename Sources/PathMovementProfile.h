#pragma once

#include <algorithm>
#include <climits>
#include <vector>

class CvUnit;
class CvPlot;
struct PathGroupHead;

class PathMovementProfile
{
public:
	struct Entry
	{
		const CvUnit* unit;
		int maximum;
	};

	enum Passage { Direct, Single, Small, LargeLand };
	PathMovementProfile() : m_minimum(INT_MAX), m_ready(false), m_checkRail(false), m_commonDomain(true), m_valid(0), m_passage(Direct), m_head(NULL) {}

	void preparePassage(int count, bool land, const PathGroupHead* head)
	{
		m_head = head;
		m_passage = count == 1 ? Single : count >= 2 && count < 16 ? Small
			: count >= 16 && land ? LargeLand : Direct;
	}
	Passage passage() const { return m_passage; }
	const PathGroupHead* head() const { return m_head; }

	void add(const CvUnit* unit, int maximum)
	{
		m_minimum = std::min(m_minimum, maximum);
		const Entry entry = {unit, maximum};
		m_entries.push_back(entry);
	}

	void finish(bool hostile) { m_checkRail = hostile; m_ready = true; }
	bool ready() const { return m_ready; }
	int minimum() const { return m_minimum; }
	const std::vector<Entry>& entries() const { return m_entries; }
	void collectCostEntries();
	struct Cost
	{
		int least, most, freshLeft;
	};
	Cost stepCost(const CvPlot& from, const CvPlot& to);
	const std::vector<Entry>& costEntries() const { return m_costEntries; }

	// Tile entry and edge costs have different equivalence rules.
	std::vector<const CvUnit*>& passageUnits() { return m_passageUnits; }

private:
	std::vector<const CvUnit*> m_passageUnits;
	int m_minimum;
	bool m_ready, m_checkRail, m_commonDomain;

	// Per search only. A slot represents every member, including the minimum
	// of (individual maximum - individual cost) when a new turn starts.
	struct Step
	{
		int roadFrom, roadTo, railFrom, railTo, hostFrom, hostTo;
		int terrain, feature, flags;
		Cost cost;
	};
	enum { Slots = 16 };
	unsigned m_valid;
	Step m_steps[Slots];
	Step* findStep(const CvPlot& from, const CvPlot& to, bool rail, bool& hit);
	Passage m_passage;
	const PathGroupHead* m_head;
	std::vector<Entry> m_entries;
	std::vector<Entry> m_costEntries;
};
