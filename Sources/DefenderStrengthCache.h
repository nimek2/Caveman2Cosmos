#pragma once

class CvPlot;
class CvUnit;

// Only predicted HP and attack flags change within a group forecast.
// A collision evicts one pair, never substitutes a different opponent.
class DefenderStrengthCache
{
public:
	DefenderStrengthCache(const CvPlot* plot, bool enabled);
	~DefenderStrengthCache();
	static int maximum(const CvUnit& defender, const CvPlot* plot, const CvUnit* attacker);

private:
	DefenderStrengthCache(const DefenderStrengthCache&);
	DefenderStrengthCache& operator=(const DefenderStrengthCache&);
	struct Entry
	{
		const CvUnit* defender;
		const CvUnit* attacker;
		int strength;
		bool detailed;
	};
	enum { CAPACITY = 512 };
	static __declspec(thread) DefenderStrengthCache* active;
	DefenderStrengthCache* previous;
	const CvPlot* target;
	Entry* entries;
};
