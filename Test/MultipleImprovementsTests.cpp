#include "CvGameCoreDLL.h"
#include "CvAdditionalImprovements.h"
#include "CvTaggedSaveFormatWrapper.h"
#include "CvPlot.h"
#include "VisibilityUnderTest.inc"

MockContext GC;
enum { FARM = 0, MILL = 1, DAM = 2, WOOD_TOWER = 3, STONE_TOWER = 4, WINDMILL = 5, WELL = 6, EARLY_MILL = 7 };

void configure(bool reverse)
{
	GC.infos.assign(65, CvImprovementInfo());
	for (int bit = 0; bit < 64; ++bit)
	{
		const int type = reverse ? 64 - bit : bit + 1;
		GC.infos[type].bit = bit;
		CvAdditionalImprovements::registerType(bit, type);
	}
	GC.infos[MILL].upgrade = DAM;
	GC.infos[DAM].pillage = MILL;
	GC.infos[WOOD_TOWER].upgrade = STONE_TOWER;
	GC.infos[STONE_TOWER].pillage = WOOD_TOWER;
	GC.infos[EARLY_MILL].upgrade = MILL;
	GC.infos[WOOD_TOWER].visibility = 2;
	GC.infos[WOOD_TOWER].seeFrom = 1;
	GC.infos[STONE_TOWER].visibility = 3;
	GC.infos[STONE_TOWER].seeFrom = 1;
	GC.infos[MILL].visibility = 1;
}

int main()
{
	configure(false);
	assert(CvAdditionalImprovements::CAPACITY == 1);
	assert(!CvAdditionalImprovements::usesSecondaryLayer(MILL));
	GC.game.enabled = true;
	assert(CvAdditionalImprovements::usesSecondaryLayer(MILL));
	assert(!CvAdditionalImprovements::usesSecondaryLayer(FARM));
	CvPlot pillaged;
	pillaged.primary = FARM;
	assert(pillaged.m_additionalImprovements.set(NO_IMPROVEMENT, DAM));
	assert(pillaged.getPillageImprovementType() == DAM);
	pillaged.pillageImprovement();
	assert(pillaged.primary == FARM && pillaged.m_additionalImprovements.has(MILL));
	assert(pillaged.getPillageImprovementType() == MILL);
	pillaged.pillageImprovement();
	assert(pillaged.primary == FARM && pillaged.getNumAdditionalImprovements() == 0);
	assert(pillaged.getPillageImprovementType() == FARM);
	pillaged.pillageImprovement();
	assert(pillaged.primary == NO_IMPROVEMENT);
	assert(pillaged.getPillageImprovementType() == NO_IMPROVEMENT);
	pillaged.primary = FARM;
	assert(pillaged.m_additionalImprovements.set(NO_IMPROVEMENT, DAM));
	GC.game.enabled = false;
	assert(pillaged.getPillageImprovementType() == FARM);
	GC.game.enabled = true;
	CvAdditionalImprovements layer;
	assert(layer.set(NO_IMPROVEMENT, MILL));
	assert(layer.count() == 1 && layer.has(MILL));
	assert(!layer.canAdd(WOOD_TOWER) && !layer.set(NO_IMPROVEMENT, WOOD_TOWER));
	assert(!layer.canAdd(WINDMILL) && !layer.set(NO_IMPROVEMENT, WINDMILL));
	assert(!layer.canAdd(MILL) && !layer.set(NO_IMPROVEMENT, MILL));
	assert(!layer.canAdd(EARLY_MILL));
	assert(layer.canAdd(DAM));
	layer.setProgress(MILL, 123);
	assert(layer.getProgress(MILL) == 123);
	assert(layer.set(MILL, DAM));
	assert(layer.count() == 1 && !layer.has(MILL) && layer.has(DAM));
	assert(layer.getProgress(DAM) == 0);
	assert(!layer.canAdd(MILL));
	assert(layer.set(DAM, MILL)); // pillage may downgrade at full capacity
	assert(layer.count() == 1 && layer.has(MILL));
	assert(layer.get(1) == NO_IMPROVEMENT && layer.get(-1) == NO_IMPROVEMENT);
	assert(layer.set(MILL, NO_IMPROVEMENT));
	assert(layer.canAdd(WOOD_TOWER) && layer.set(NO_IMPROVEMENT, WOOD_TOWER));
	assert(layer.canAdd(STONE_TOWER) && layer.set(WOOD_TOWER, STONE_TOWER));
	layer.clear();
	assert(layer.set(NO_IMPROVEMENT, 64)); // highest bit: no signed/32-bit shift
	assert(layer.has(64) && layer.get(0) == 64);
	layer.clear();
	assert(layer.set(NO_IMPROVEMENT, MILL));
	layer.reveal(0);
	assert(layer.getRevealed(0, 1) == NO_IMPROVEMENT);
	assert(layer.set(MILL, DAM));
	assert(layer.getRevealed(0, 0) == MILL); // fog remembers, never sees live changes
	layer.copyRevealed(2, 0);
	assert(layer.getRevealed(0, 2) == MILL);
	layer.forget(2);
	assert(layer.getRevealed(0, 2) == NO_IMPROVEMENT);
	layer.setProgress(DAM, 333);
	CvTaggedSaveFormatWrapper save;
	layer.write(save);
	assert(save.fields["CvAdditionalImprovements::types"].size() == 2);
	assert(save.fields["CvAdditionalImprovements::types"][1] == NO_IMPROVEMENT);
	assert(save.fields["CvAdditionalImprovements::progress"][1] == 0);
	assert(save.fields["CvAdditionalImprovements::m_revealed"].size() == 2 * MAX_TEAMS);
	configure(true); // reorder all XML bit assignments before loading
	CvAdditionalImprovements loaded;
	loaded.read(save);
	assert(loaded.count() == 1 && loaded.has(DAM));
	assert(loaded.getProgress(DAM) == 333);
	assert(loaded.getRevealed(0, 0) == MILL);
	CvTaggedSaveFormatWrapper oldSave;
	CvAdditionalImprovements legacy;
	legacy.read(oldSave);
	assert(legacy.count() == 0 && legacy.getRevealed(0, 0) == NO_IMPROVEMENT);
	save.remap[DAM] = MILL;
	CvAdditionalImprovements remapped;
	remapped.read(save);
	assert(remapped.has(MILL) && remapped.getProgress(MILL) == 333);
	// Original two-addition saves must use their original array sizes and team stride.
	CvTaggedSaveFormatWrapper twoSlotSave;
	short types[2] = { WOOD_TOWER, WINDMILL };
	int progress[2] = { 123, 222 };
	bool revealed = true;
	short remembered[2 * MAX_TEAMS];
	std::fill(remembered, remembered + 2 * MAX_TEAMS, (short)NO_IMPROVEMENT);
	remembered[0] = MILL;
	remembered[1] = WOOD_TOWER;
	remembered[3] = WINDMILL; // team 1 only knew the second entry
	twoSlotSave.write("CvAdditionalImprovements::types", 2, types);
	twoSlotSave.write("CvAdditionalImprovements::progress", 2, progress);
	twoSlotSave.write("CvAdditionalImprovements::revealed", 1, &revealed);
	twoSlotSave.write("CvAdditionalImprovements::m_revealed", 2 * MAX_TEAMS, remembered);
	loaded.read(twoSlotSave); // also resets an already populated layer
	assert(loaded.count() == 1 && loaded.has(WOOD_TOWER) && !loaded.has(WINDMILL));
	assert(loaded.getProgress(WOOD_TOWER) == 123);
	assert(loaded.getRevealed(0, 0) == MILL); // keep remembered, not live data
	assert(loaded.getRevealed(0, 1) == WINDMILL);
	assert(loaded.getRevealed(0, 2) == NO_IMPROVEMENT);
	twoSlotSave.remap[WOOD_TOWER] = NO_IMPROVEMENT;
	loaded.read(twoSlotSave);
	assert(loaded.count() == 1 && loaded.has(WINDMILL) && loaded.getProgress(WINDMILL) == 222);
	loaded.write(save);
	assert(save.fields["CvAdditionalImprovements::types"][1] == NO_IMPROVEMENT);
	assert(save.fields["CvAdditionalImprovements::m_revealed"][2] == WINDMILL);
	assert(save.fields["CvAdditionalImprovements::m_revealed"][3] == NO_IMPROVEMENT);
	GC.infos[STONE_TOWER].upgrade = WOOD_TOWER; // corrupt/cyclic XML terminates
	assert(!CvAdditionalImprovements::isUpgrade(WOOD_TOWER, WELL));
	configure(false);
	GC.infos[MILL].upgrade = NO_IMPROVEMENT; // beacon/lighthouse: pillage link only
	CvAdditionalImprovements beaconLayer;
	assert(beaconLayer.set(NO_IMPROVEMENT, MILL));
	assert(beaconLayer.canAdd(DAM) && !beaconLayer.canAdd(WINDMILL));
	assert(beaconLayer.set(MILL, DAM) && !beaconLayer.canAdd(MILL));
	configure(false);
    // Upgrade-query cache retains graph semantics and resets with XML registration.
    GC.infos[DAM].upgrade = FARM;
    GC.infos[FARM].upgrade = WELL; // path through an untagged improvement
    assert(CvAdditionalImprovements::isUpgrade(MILL, WELL));
    assert(CvAdditionalImprovements::isUpgrade(MILL, WELL));
    assert(!CvAdditionalImprovements::isUpgrade(MILL, WINDMILL));
    configure(false);
    assert(!CvAdditionalImprovements::isUpgrade(MILL, WELL));
    GC.infos[64].upgrade = DAM;
    assert(CvAdditionalImprovements::isUpgrade(64, DAM));
    assert(CvAdditionalImprovements::isUpgrade(64, DAM));
    configure(false);
    assert(!CvAdditionalImprovements::isUpgrade(64, DAM));
	CvPlot towerPlot;
	CvUnit observer(&towerPlot);
	towerPlot.primary = WOOD_TOWER;
	const int originalSight = observer.visibilityRange();
	const int originalHeight = towerPlot.getImprovementSeeFrom();
	towerPlot.primary = FARM;
	assert(towerPlot.m_additionalImprovements.set(NO_IMPROVEMENT, WOOD_TOWER));
	assert(observer.visibilityRange() == originalSight);
	assert(towerPlot.getImprovementSeeFrom() == originalHeight);
	assert(!towerPlot.m_additionalImprovements.set(NO_IMPROVEMENT, MILL));
	assert(observer.visibilityRange() == originalSight);
	assert(towerPlot.m_additionalImprovements.set(WOOD_TOWER, STONE_TOWER));
	assert(observer.visibilityRange() == originalSight + 1);
	GC.infos[FARM].visibility = 1; // independent primary bonus, e.g. a fort
	assert(observer.visibilityRange() == originalSight + 2);
	GC.infos[FARM].visibility = 0;
	assert(towerPlot.m_additionalImprovements.set(STONE_TOWER, NO_IMPROVEMENT));
	assert(observer.visibilityRange() == 1 && towerPlot.getImprovementSeeFrom() == 0);
	towerPlot.elevation = 2;
	observer.extraVisibility = 10;
	assert(observer.visibilityRange() == GC.getMAX_UNIT_VISIBILITY_RANGE());
	GC.game.enabled = false;
	observer.extraVisibility = 0;
	towerPlot.elevation = 0;
	assert(observer.visibilityRange() == 1); // dormant layer adds no effects
	GC.game.enabled = true;
	CvPlot workedPlot;
	CvCity city;
	workedPlot.city = &city;
	workedPlot.primary = FARM;
	GC.infos[FARM].tradesBonus = true;
	GC.infos[FARM].yields[0] = 3;
	GC.infos[WINDMILL].yields[1] = 2;
	GC.infos[WOOD_TOWER].yields[2] = 1;
	workedPlot.updateYield();
	assert(city.yields[0] == 3 && city.yields[1] == 0);
	assert(workedPlot.m_additionalImprovements.set(NO_IMPROVEMENT, WINDMILL));
	assert(!workedPlot.m_additionalImprovements.set(NO_IMPROVEMENT, WOOD_TOWER));
	workedPlot.updateYield();
	assert(city.yields[0] == 3 && city.yields[1] == 2 && city.yields[2] == 0 && city.dirty);
	workedPlot.updateYield();
	assert(city.yields[1] == 2); // unchanged totals are not counted again
	assert(workedPlot.isImprovementBonusTradeWith(STONE_TOWER, 0)); // retained primary provider
	assert(workedPlot.isImprovementBonusTradeWith(NO_IMPROVEMENT, 0));
	assert(workedPlot.m_additionalImprovements.set(WINDMILL, NO_IMPROVEMENT));
	workedPlot.updateYield();
	assert(city.yields[0] == 3 && city.yields[1] == 0 && city.yields[2] == 0);
	assert(workedPlot.m_additionalImprovements.set(NO_IMPROVEMENT, WOOD_TOWER));
	workedPlot.updateYield();
	assert(city.yields[0] == 3 && city.yields[1] == 0 && city.yields[2] == 1);
	GC.infos[WOOD_TOWER].tradesBonus = true;
	assert(GC.getImprovementInfo(FARM).isImprovementBonusTrade(0) && GC.getImprovementInfo(WOOD_TOWER).isImprovementBonusTrade(0));
	assert(workedPlot.isImprovementBonusTrade(0)); // two providers still expose one resource connection
	assert(workedPlot.isImprovementBonusTradeWith(STONE_TOWER, 0)); // primary retains access during secondary upgrade
	assert(workedPlot.m_additionalImprovements.set(WOOD_TOWER, NO_IMPROVEMENT));
	assert(workedPlot.isImprovementBonusTrade(0)); // removing secondary retains primary provider
	assert(workedPlot.m_additionalImprovements.set(NO_IMPROVEMENT, WOOD_TOWER));
	GC.infos[FARM].tradesBonus = false;
	assert(workedPlot.isImprovementBonusTrade(0));
	assert(!workedPlot.isImprovementBonusTradeWith(STONE_TOWER, 0)); // replacing sole provider loses resource
	assert(workedPlot.isImprovementBonusTradeWith(FARM, 0)); // changing primary keeps secondary provider
	city.worked = false;
	assert(workedPlot.m_additionalImprovements.set(WOOD_TOWER, STONE_TOWER));
	workedPlot.updateYield();
	assert(city.yields[2] == 1); // unworked plots do not affect a city's totals
	GC.game.enabled = false;
	assert(!workedPlot.isImprovementBonusTrade(0));
	// Exercise the production extraction predicate and plot-group update, not a sum of providers.
	GC.game.enabled = true;
	GC.infos[FARM].tradesBonus = true;
	GC.infos[MILL].tradesBonus = true;
	CvPlot resourcePlot;
	resourcePlot.bonus = 0;
	for (int cycle = 0; cycle < 100; ++cycle)
	{
		resourcePlot.updatePlotGroupBonus(false);
		resourcePlot.primary = FARM;
		resourcePlot.updatePlotGroupBonus(true);
		assert(resourcePlot.resources.resourceCount == 1);
		resourcePlot.updatePlotGroupBonus(false);
		assert(resourcePlot.m_additionalImprovements.set(NO_IMPROVEMENT, MILL));
		resourcePlot.updatePlotGroupBonus(true);
		assert(resourcePlot.resources.resourceCount == 1); // both providers, one deposit
		resourcePlot.updatePlotGroupBonus(false);
		resourcePlot.primary = NO_IMPROVEMENT;
		resourcePlot.updatePlotGroupBonus(true);
		assert(resourcePlot.resources.resourceCount == 1); // secondary provider survives
		resourcePlot.updatePlotGroupBonus(false);
		resourcePlot.primary = FARM;
		resourcePlot.updatePlotGroupBonus(true);
		assert(resourcePlot.resources.resourceCount == 1);
		resourcePlot.updatePlotGroupBonus(false);
		assert(resourcePlot.m_additionalImprovements.set(MILL, NO_IMPROVEMENT));
		resourcePlot.updatePlotGroupBonus(true);
		assert(resourcePlot.resources.resourceCount == 1); // primary provider survives
		resourcePlot.updatePlotGroupBonus(false);
		resourcePlot.primary = NO_IMPROVEMENT;
		resourcePlot.updatePlotGroupBonus(true);
		assert(resourcePlot.resources.resourceCount == 0);
	}
	assert(!resourcePlot.isBonusExtracted());
	resourcePlot.primary = FARM;
	mockTeam().tradeTech = false;
	assert(!resourcePlot.isBonusExtracted());
	mockTeam().tradeTech = true;
	mockTeam().obsolete = true;
	assert(!resourcePlot.isBonusExtracted());
	mockTeam().obsolete = false;
	resourcePlot.network = false;
	assert(!resourcePlot.isBonusExtracted());
	resourcePlot.network = true;
	resourcePlot.owner = NO_PLAYER;
	assert(!resourcePlot.isBonusExtracted());
	resourcePlot.updatePlotGroupBonus(true);
	assert(resourcePlot.resources.resourceCount == 0);
	std::puts("PASS: production extraction and plot-group counters count one deposit once with two providers across 100 cycles / 600 mutations, retain either surviving provider, remove the last provider, and handle missing tech, obsolete resources, disconnection and no owner without a crash.");
	CvCity specialistCity;
	CvCity otherCity;
	CvPlot specialistPlot;
	CvPlot otherPlot;
	specialistCity.cityPlots.push_back(&specialistPlot);
	specialistCity.cityPlots.push_back(&otherPlot);
	specialistPlot.city = &specialistCity;
	otherPlot.city = &otherCity;
	otherPlot.primary = FARM; // belongs to another city's workforce; must not count
	specialistPlot.primary = FARM;
	specialistCity.freePerImprovement[FARM] = 1; // e.g. Marina's Fishing Boats bonus
	assert(specialistCity.countNumImprovedPlots() == 1);
	assert(specialistCity.totalFreeSpecialists() == 1);
	assert(specialistPlot.m_additionalImprovements.set(NO_IMPROVEMENT, WOOD_TOWER));
	assert(specialistCity.countNumImprovedPlots() == 1); // two improvements, one tile
	assert(specialistCity.countNumImprovedPlots(FARM) == 1);
	assert(specialistCity.countNumImprovedPlots(WOOD_TOWER) == 1);
	assert(specialistCity.totalFreeSpecialists() == 1); // extra does not double Fishing Boats
	specialistCity.freePerImprovement[WOOD_TOWER] = 2; // building with a secondary-type bonus
	assert(specialistCity.totalFreeSpecialists() == 3);
	specialistPlot.primary = NO_IMPROVEMENT;
	assert(specialistCity.countNumImprovedPlots() == 1);
	assert(specialistCity.countNumImprovedPlots(FARM) == 0);
	assert(specialistCity.totalFreeSpecialists() == 2); // secondary-only building bonus survives
	assert(specialistPlot.m_additionalImprovements.set(WOOD_TOWER, NO_IMPROVEMENT));
	assert(specialistCity.countNumImprovedPlots() == 0 && specialistCity.totalFreeSpecialists() == 0);
	std::puts("PASS: production city improvement counts and building specialist calculations count each plot once, retain primary bonuses with an extra, include secondary-specific bonuses and secondary-only plots, exclude other cities, and remove exactly the lost bonus.");
	std::puts("PASS: single secondary slot, duplicate/capacity rejection, family upgrades, pillage, progress, bit 63, fog, legacy two-slot saves, XML reorder and enum remapping.");
	std::puts("PASS: production plot/unit sight functions preserve migrated watchtower effects, combine primary/secondary bonuses, update after upgrades/removal and respect the sight cap.");
	std::puts("PASS: production yield summation and city updates include both improvements, reject a third, handle removal and unworked plots, and retain the other layer's resource connections.");
	return 0;
}
