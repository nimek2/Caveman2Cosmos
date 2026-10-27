#pragma once
#include <algorithm>
#include <cassert>
#include <map>
#include <string>
#include <vector>
#include <cstdio>
#include <boost155/foreach.hpp>
#define foreach_ BOOST_155_FOREACH
#define PROFILE_EXTRA_FUNC()
typedef unsigned __int64 uint64_t;
typedef int FeatureTypes;
typedef int ImprovementTypes;
typedef int TeamTypes;
typedef int YieldTypes;
typedef int PlayerTypes;
typedef int BonusTypes;
typedef int TechTypes;
enum { NO_TEAM = -1, NO_PLAYER = -1, NO_BONUS = -1, NUM_YIELD_TYPES = 3 };
#define PROFILE(name)
#define PROFILE_FUNC()
#define FASSERT_NOT_NEGATIVE(value) assert((value) >= 0)
enum { NO_IMPROVEMENT = -1, MAX_TEAMS = 4, GAMEOPTION_MAP_MULTIPLE_IMPROVEMENTS = 0, REMAPPED_CLASS_TYPE_IMPROVEMENTS = 0 };
#define FAssertMsg(condition, message) assert(condition)
#define SAFE_DELETE_ARRAY(value) { delete[] value; value = NULL; }

struct CvImprovementInfo
{
	int bit, upgrade, pillage, visibility, seeFrom;
	bool tradesBonus;
	int yields[3];
	std::vector<int> alternatives;
	CvImprovementInfo() : bit(-1), upgrade(-1), pillage(-1), visibility(0), seeFrom(0), tradesBonus(false) { for (int i = 0; i < 3; ++i) yields[i] = 0; }
	bool isImprovementBonusTrade(int) const { return tradesBonus; }
	int getVisibilityChange() const { return visibility; }
	int getSeeFrom() const { return seeFrom; }
	int getSecondaryLayerBit() const { return bit; }
	bool isSecondaryLayer() const { return bit >= 0; }
	int getImprovementUpgrade() const { return upgrade; }
	int getImprovementPillage() const { return pillage; }
	int getNumAlternativeImprovementUpgradeTypes() const { return (int)alternatives.size(); }
	int getAlternativeImprovementUpgradeType(int i) const { return alternatives[i]; }
};
struct MockGame
{
	bool enabled;
	MockGame() : enabled(false) {}
	bool isOption(int) const { return enabled; }
	bool isDebugMode() const { return false; }
};
struct MockTeam
{
	bool tradeTech, obsolete;
	MockTeam() : tradeTech(true), obsolete(false) {}
	bool isHasTech(int) const { return tradeTech; }
	bool isBonusObsolete(int) const { return obsolete; }
};
struct MockPlayer
{
	int getFreeSpecialist() const { return 0; }
	bool hasFreeSpecialistperWorldWonder() const { return false; }
	bool hasFreeSpecialistperNationalWonder() const { return false; }
	bool hasFreeSpecialistperTeamProject() const { return false; }
	int getBonusExport(int) const { return 0; }
	int getBonusImport(int) const { return 0; }
};
struct MockBonusInfo
{
	int getTechCityTrade() const { return 0; }
};
inline MockTeam& mockTeam() { static MockTeam team; return team; }
inline MockPlayer& mockPlayer() { static MockPlayer player; return player; }
#define GET_TEAM(team) mockTeam()
#define GET_PLAYER(player) mockPlayer()
struct MockContext
{
	MockGame game;
	std::vector<CvImprovementInfo> infos;
	MockGame& getGame() { return game; }
	const CvImprovementInfo& getImprovementInfo(int type) const { assert(type >= 0 && type < (int)infos.size()); return infos[type]; }
	int getNumImprovementInfos() const { return (int)infos.size(); }
	int getMAX_UNIT_VISIBILITY_RANGE() const { return 6; }
	int getNumBonusInfos() const { return 1; }
	MockBonusInfo getBonusInfo(int) const { return MockBonusInfo(); }
};
extern MockContext GC;
