#pragma once

#include <algorithm>
#include <cmath>
#include <cstring>
#include <map>

// Read-only input caches: compare the actual dependencies, not a turn number or
// a hash. Changes during a turn, loading another game, and modifier recalculation
// cannot leave a matching key with an out-of-date result. Not serialized.
namespace TechDiffusion
{
inline unsigned short scoreControlWord()
{
#if defined(_M_IX86)
	unsigned short value;
	__asm fnstcw value
	return value;
#else
	return 0;
#endif
}

struct ScoreSettings
{
	double freeFraction;
	int factor[4];
	unsigned short control;
	bool valid;
	ScoreSettings() : freeFraction(0), control(0), valid(false) {}
};

inline ScoreSettings& scoreSettings() { static ScoreSettings settings; return settings; }

// Called once by CvGameUtils.__init__, inside the real Python arithmetic
// context. Preserve its already-rounded free fraction and x87 precision.
inline void initializeScore(double freeFraction, int population, int land, int tech, int wonders)
{
	ScoreSettings& settings = scoreSettings();
	settings.freeFraction = freeFraction;
	settings.factor[0] = population;
	settings.factor[1] = land;
	settings.factor[2] = tech;
	settings.factor[3] = wonders;
	settings.control = scoreControlWord();
	settings.valid = true;
}

class ScorePrecision
{
	unsigned short m_previous;
	bool m_changed;
public:
	explicit ScorePrecision(unsigned short control) : m_previous(scoreControlWord()), m_changed(m_previous != control)
	{
#if defined(_M_IX86)
		if (m_changed) { __asm fldcw control }
#endif
	}
	~ScorePrecision()
	{
#if defined(_M_IX86)
		if (m_changed) { unsigned short control = m_previous; __asm fldcw control }
#endif
	}
private:
	ScorePrecision(const ScorePrecision&);
	ScorePrecision& operator=(const ScorePrecision&);
};

// Python 2.4's x86 float operators use x87, then store a double in a PyFloat.
// SSE double arithmetic is observably different when the EXE selects PC_24.
// Explicit stores also retain Python's per-operation rounding with PC_64.
inline double scoreAdd(double a, double b)
{
#if defined(_M_IX86)
	double result;
	__asm {
		fld a
		fadd b
		fstp result
	}
	return result;
#else
	return a + b;
#endif
}
inline double scoreMultiply(double a, double b)
{
#if defined(_M_IX86)
	double result;
	__asm {
		fld a
		fmul b
		fstp result
	}
	return result;
#else
	return a * b;
#endif
}
inline double scoreDivide(double a, double b)
{
#if defined(_M_IX86)
	double result;
	__asm {
		fld a
		fdiv b
		fstp result
	}
	return result;
#else
	return a / b;
#endif
}

struct ScoreInput
{
	int raw[4], maximum[4], factor[4], endTurn;
	double freeFraction;
	unsigned short control;
};

inline int score(const ScoreInput& input)
{
	if (!input.endTurn) return 0;
	ScorePrecision precision(input.control);
	double total = 0.0;
	// A zero denominator leaves Python's component as an int. Preserve integer
	// additions until the first floating component, including the all-zero case.
	long long integerTotal = 0;
	bool floating = false;
	for (int component = 0; component < 4; ++component)
	{
		const double free = scoreMultiply(input.maximum[component], input.freeFraction);
		const double divisor = scoreAdd(free, input.maximum[component]);
		if (divisor)
		{
			const double value = scoreMultiply(input.factor[component], scoreDivide(scoreAdd(input.raw[component], free), divisor));
			if (!floating) total = static_cast<double>(integerTotal);
			total = scoreAdd(total, value);
			floating = true;
		}
		else if (floating) total = scoreAdd(total, input.factor[component]);
		else integerTotal += input.factor[component];
	}
	// CvGameUtils.calculateScore(False, False) truncates only after summing all
	// four doubles. The old getScoreComponent() truncates each component instead.
	return floating ? static_cast<int>(total) : static_cast<int>(integerTotal);
}

template<int Players, int Teams, int PcPlayers, int PcTeams>
struct ScoreSnapshot
{
	// Player: alive, team, raw population, raw land, tech, wonders.
	int players[Players][6];
	// Team: members, alive. Vassal rows also include NPC teams.
	int teams[Teams][2];
	bool vassals[Teams][Teams];
	int maximum[4], factor[4], endTurn;
	double freeFraction;
	unsigned short control;
	ScoreSnapshot() : endTurn(0), freeFraction(0), control(0)
	{
		std::memset(players, 0, sizeof(players));
		std::memset(teams, 0, sizeof(teams));
		std::memset(vassals, 0, sizeof(vassals));
		std::memset(maximum, 0, sizeof(maximum));
		std::memset(factor, 0, sizeof(factor));
	}
	bool operator==(const ScoreSnapshot& rhs) const
	{
		return freeFraction == rhs.freeFraction && control == rhs.control && endTurn == rhs.endTurn
			&& !std::memcmp(players, rhs.players, sizeof(players))
			&& !std::memcmp(teams, rhs.teams, sizeof(teams))
			&& !std::memcmp(vassals, rhs.vassals, sizeof(vassals))
			&& !std::memcmp(maximum, rhs.maximum, sizeof(maximum))
			&& !std::memcmp(factor, rhs.factor, sizeof(factor));
	}
	int calculate(int player) const
	{
		const int team = players[player][1];
		if (!players[player][0] || !teams[team][0]) return 0;
		ScoreInput input;
		for (int i = 0; i < 4; ++i)
		{
			input.raw[i] = players[player][i + 2];
			input.maximum[i] = maximum[i];
			input.factor[i] = factor[i];
		}
		input.freeFraction = freeFraction;
		input.control = control;
		input.endTurn = endTurn;
		bool isVassal = false;
		for (int master = 0; master < PcTeams; ++master)
			if (master != team && teams[master][1] && vassals[team][master]) isVassal = true;
		if (isVassal)
		{
			input.raw[0] /= 2;
			input.raw[1] /= 2;
		}
		else
		{
			int population = 0, land = 0;
			for (int other = 0; other < PcPlayers; ++other)
			{
				if (other != player && players[other][0] && vassals[players[other][1]][team])
				{
					population += players[other][2] / 2;
					land += players[other][3] / 2;
				}
			}
			input.raw[0] += population / std::max(1, teams[team][0]);
			input.raw[1] += land / std::max(1, teams[team][0]);
		}
		return score(input);
	}
};

template<class Snapshot, int Players>
class ScoreCache
{
	Snapshot m_input;
	int m_scores[Players];
	bool m_valid;
public:
	ScoreCache() : m_valid(false) {}
	bool update(const Snapshot& input)
	{
		if (m_valid && input == m_input) return false;
		m_input = input;
		for (int i = 0; i < Players; ++i) m_scores[i] = input.calculate(i);
		m_valid = true;
		return true;
	}
	int get(int player) const { return m_scores[player]; }
	int bestOther(int owner) const
	{
		int best = 0;
		for (int i = 0; i < Players; ++i)
			if (i != owner && m_input.players[i][0]) best = std::max(best, m_scores[i]);
		return best;
	}
};

struct Input
{
	double contactWeight, welfareContactNorm;
	float ratioCap;
	int teams, metTeams, techTeams, techScorePercent, knownModifier;
	int welfareThreshold, welfareModifier, ourScore, bestScore;
	bool operator==(const Input& rhs) const
	{
		return contactWeight == rhs.contactWeight && welfareContactNorm == rhs.welfareContactNorm
			&& ratioCap == rhs.ratioCap && teams == rhs.teams && metTeams == rhs.metTeams
			&& techTeams == rhs.techTeams && techScorePercent == rhs.techScorePercent
			&& knownModifier == rhs.knownModifier && welfareThreshold == rhs.welfareThreshold
			&& welfareModifier == rhs.welfareModifier && ourScore == rhs.ourScore && bestScore == rhs.bestScore;
	}
};

inline int modifier(const Input& input)
{
	double weight = input.contactWeight;
	if (weight > 0.0)
	{
		if (input.techTeams * 3 < input.teams) weight /= 100;
		else if (input.techTeams * 3 > 2 * input.teams) weight *= 3;
	}
	weight *= input.metTeams;
	if (!input.teams) return 0;
	weight /= input.teams;
	if (!(weight > 0.0)) return 0;
	int result = std::max(0, input.knownModifier - static_cast<int>(input.knownModifier * std::pow(0.85, weight) + 0.5));
	if (input.techScorePercent < input.welfareThreshold && input.ourScore > 0 && input.ourScore < input.bestScore)
	{
		int welfare = std::max(0, input.welfareModifier - static_cast<int>(input.welfareModifier
			* std::pow(0.98, input.welfareThreshold - input.techScorePercent) + 0.5));
		const double contact = std::min(input.contactWeight / input.welfareContactNorm, 1.0);
		welfare = static_cast<int>(welfare * contact);
		const float ratio = std::min(input.bestScore / static_cast<float>(input.ourScore), input.ratioCap);
		result += static_cast<int>(welfare * ratio);
	}
	return result;
}

class ModifierCache
{
	struct Entry { Input input; int value; };
	std::map<int, Entry> m_entries;
public:
	int get(int tech, const Input& input, bool& hit)
	{
		std::map<int, Entry>::iterator it = m_entries.find(tech);
		hit = it != m_entries.end() && it->second.input == input;
		if (hit) return it->second.value;
		Entry& entry = m_entries[tech];
		entry.input = input;
		entry.value = modifier(input);
		return entry.value;
	}
};
}
