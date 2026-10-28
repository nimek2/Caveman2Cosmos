#pragma once
#include "CvAdditionalImprovements.h"
class CvPlot;
class CvPlotGroup
{
public:
	int resourceCount;
	CvPlotGroup() : resourceCount(0) {}
	void changeNumBonuses(int bonus, int delta)
	{
		assert(bonus == 0);
		resourceCount += delta;
		assert(resourceCount >= 0 && resourceCount <= 1); // one deposit in this fixture
	}
};
struct MockArea { int getFreeSpecialist(int) const { return 0; } };
class CvCity
{
public:
	bool worked, dirty;
	int yields[3];
	int freePerImprovement[65];
	std::vector<CvPlot*> cityPlots;
	CvCity() : worked(true), dirty(false) { for (int i = 0; i < 3; ++i) yields[i] = 0; for (int i = 0; i < 65; ++i) freePerImprovement[i] = 0; }
	int countNumImprovedPlots(ImprovementTypes type = NO_IMPROVEMENT, bool potential = false) const;
	int totalFreeSpecialists() const;
	const std::vector<CvPlot*>& plots() const { return cityPlots; }
	int getImprovementFreeSpecialists(int type) const { return freePerImprovement[type]; }
	int getPopulation() const { return 1; }
	int getFreeSpecialist() const { return 0; }
	int getOwner() const { return 0; }
	int getTeam() const { return 0; }
	const MockArea* area() const { static MockArea value; return &value; }
	int getNumWorldWonders() const { return 0; }
	int getNumNationalWonders() const { return 0; }
	int getNumTeamWonders() const { return 0; }
	bool isWorkingPlot(const CvPlot*) const { return worked; }
	int getFreeBonus(int) const { return 0; }
	bool isCapital() const { return false; }
	void changePlotYield(int yield, int delta) { yields[yield] += delta; }
	void AI_setAssignWorkDirty(bool value) { dirty = value; }
};
class CvPlot
{
public:
	int primary;
	int elevation;
	int owner, bonus;
	bool network;
	CvPlotGroup resources;
	CvAdditionalImprovements m_additionalImprovements;
	CvCity* city;
	int m_aiYield[3];
	CvPlot() : primary(-1), elevation(0), owner(0), bonus(NO_BONUS), network(true), city(NULL) { for (int i = 0; i < 3; ++i) m_aiYield[i] = 0; }
	bool isOwned() const { return owner != NO_PLAYER; }
	int getOwner() const { return owner; }
	int getTeam() const { return isOwned() ? 0 : NO_TEAM; }
	int getRevealedTeam(int, bool) const { return getTeam(); }
	int getBonusType() const { return bonus; }
	int getNonObsoleteBonusType(int) const { return mockTeam().obsolete ? NO_BONUS : bonus; }
	CvPlotGroup* getPlotGroup(int) { return &resources; }
	CvCity* getPlotCity() const { return NULL; }
	bool isCity(bool, int) const { return false; }
	bool isBonusNetwork(int) const { return network; }
	bool isBonusExtracted(int team = NO_TEAM) const;
	void updatePlotGroupBonus(bool add);
	bool hasImprovement(ImprovementTypes type) const;
	bool hasAnyImprovement() const;
	ImprovementTypes getPillageImprovementType() const;
	void pillageImprovement();
	void setImprovementType(ImprovementTypes type) { primary = type; }
	void setAdditionalImprovementType(ImprovementTypes type, ImprovementTypes old) { assert(m_additionalImprovements.set(old, type)); }
	bool canHaveImprovement(int, int) const { return false; }
	int getImprovementType() const { return primary; }
	int getNumAdditionalImprovements() const { return CvAdditionalImprovements::enabled() ? m_additionalImprovements.count() : 0; }
	int getAdditionalImprovementType(int slot) const { return m_additionalImprovements.get(slot); }
	int getTerrainElevation() const { return elevation; }
	int getImprovementVisibilityChange() const;
	int getImprovementSeeFrom() const;
	bool isImprovementBonusTrade(BonusTypes bonus) const;
	bool isImprovementBonusTradeWith(ImprovementTypes candidate, BonusTypes bonus) const;
	int getRevealedAdditionalImprovementType(int slot, int team) const { return m_additionalImprovements.getRevealed(slot, team); }
	int calculateImprovementYieldChange(int type, int yield, int) const { return GC.getImprovementInfo(type).yields[yield]; }
	int calculateAdditionalImprovementYield(int yield, int player, int replacement = NO_IMPROVEMENT, int team = NO_TEAM) const;
	int calculateYield(int yield) const { return (primary == NO_IMPROVEMENT ? 0 : calculateImprovementYieldChange(primary, yield, 0)) + calculateAdditionalImprovementYield(yield, 0); }
	void updateYield();
	const CvPlot* area() const { return this; }
	CvCity* getWorkingCity() const { return city; }
	void updateSymbols() {}
};
class CvUnit
{
public:
	CvPlot* currentPlot;
	int extraVisibility;
	CvUnit(CvPlot* value) : currentPlot(value), extraVisibility(0) {}
	const CvPlot* plot() const { return currentPlot; }
	int getExtraVisibilityRange() const { return extraVisibility; }
	int visibilityRange(const CvPlot* plot = NULL) const;
};
