#include <cassert>
#include <cstdio>
#include <ctime>
#include <map>
#include <memory>
#include <vector>
#include "CombatProfileCache.h"
// Use the DLL's real class and modifier setters. Ignore graphics and work queues.
#define PROFILE_FUNC()
struct CvUnit;
namespace Support { bool enabled=false; void invalidate(CvUnit&) {} }
namespace UnitProgress { void unitChanged(CvUnit&) {} }
struct CvUnitCombatInfo { bool isEnemyRoute() const { return false; } };
struct Globals {
	CvUnitCombatInfo info;
	int getNumUnitCombatInfos() const { return 96; }
	const CvUnitCombatInfo& getUnitCombatInfo(int) const { return info; }
	const Globals& getGame() const { return *this; }
	bool isValidByGameOption(const CvUnitCombatInfo&) const { return true; }
	bool isSS_ENABLED() const { return false; }
} GC;
enum { SelectionButtons_DIRTY_BIT, InfoPane_DIRTY_BIT };
struct Graphics {
	Graphics* getInterfaceIFace() { return this; }
	Graphics* getEntityIFace() { return this; }
	void setDirty(int, bool) { assert(false); }
	void updatePromotionLayers(int) { assert(false); }
} graphics, *gDLL=&graphics;
#define FASSERT_BOUNDS(a,b,c) ((void)0)
typedef int UnitCombatTypes;
namespace SmartUnits { bool enabled = false; }
namespace WorldTurn { bool busy=false; bool pending() { return busy; } }
namespace CombatDisplayQuery { bool display=false; bool active() { return display; } }
static unsigned calls;
struct Info {
	int mods[96];
	int getUnitCombatModifier(int i) const { ++calls; return mods[i]; }
};
struct UnitCombatKeyedInfo {
	bool m_bHasUnitCombat = false;
	int m_iExtraUnitCombatModifier = 0;
	bool Empty() const { return !m_bHasUnitCombat && !m_iExtraUnitCombatModifier; }
};
struct CvUnit {
	Info info = {};
	const Info* m_pUnitInfo = &info;
	mutable std::map<int,UnitCombatKeyedInfo> m_unitCombatKeyedInfo;
	CvUnit *general = NULL, *admiral = NULL;
	int stack = 0;
	bool commander = false, commodore = false, fighter = true;
	bool canFight() const { return fighter; }
	bool isCommander() const { return commander; }
	bool isCommodore() const { return commodore; }
	const CvUnit* getCommander() const { return general; }
	const CvUnit* getCommodore() const { return admiral; }
	const UnitCombatKeyedInfo* findUnitCombatKeyedInfo(int) const;
	int unitCombatModifier(int) const;
	int getExtraUnitCombatModifier(int, bool, bool) const;
	bool isHasUnitCombat(int) const;
	mutable std::unique_ptr<CombatProfileCache::Unit> m_combatProfile;
	bool m_combatProfileSuspended=false;
	const CombatProfileCache::Classes* combatClasses() const;
	int intrinsicCombatModifier(const CombatProfileCache::Classes&, bool) const;
	bool isSpy() const { return false; }
	bool IsSelected() const { return false; }
	bool isUsingDummyEntities() const { return true; }
	bool isInViewport() const { return false; }
	int getUnitEntity() const { return 0; }
	void processUnitCombat(int, bool, bool) {}
	void AI_flushValueCache() {}
	UnitCombatKeyedInfo* findOrCreateUnitCombatKeyedInfo(int, bool=true);
	void setHasUnitCombat(int, bool, bool=true);
	void changeExtraUnitCombatModifier(int, int);
	int reference(const CvUnit& other) const {
		int total=0;
		for (const auto& entry: other.m_unitCombatKeyedInfo)
			if (entry.second.m_bHasUnitCombat) total+=unitCombatModifier(entry.first);
		return total;
	}
	int combatModifierAgainstClasses(const CvUnit&) const;
};
namespace StackPromotions {
	bool active = false;
	bool enabled() { return active; }
	int versus(const CvUnit& u, int c) { return active ? u.stack*(c%3-1) : 0; }
}
#include "methods.inc"
unsigned seed=39371;
unsigned rnd(unsigned n) { seed=seed*1664525U+1013904223U; return (seed>>8)%n; }

int main() {
	CvUnit units[48], leaders[2];
	for (auto& u: units) for (int c=0;c<96;++c) {
		u.info.mods[c]=int(rnd(200))-100;
		if (!rnd(5)) u.setHasUnitCombat(c,true);
		if (!rnd(4)) u.changeExtraUnitCombatModifier(c,int(rnd(200))-100);
	}
	unsigned digest=0;
	for (int trial=0;trial<150000;++trial) {
		CvUnit &u=units[rnd(48)], &op=units[rnd(48)];
		const int c=rnd(96);
		SmartUnits::enabled=(trial%97)>4;
		WorldTurn::busy=trial%101==0;
		CombatDisplayQuery::display=trial%79==0;
		StackPromotions::active=(trial%3!=0);
		u.stack=rnd(12);
		u.general=rnd(3)?&leaders[0]:NULL;
		u.admiral=rnd(2)?&leaders[1]:NULL;
		u.commander=(trial%19==0);
		u.commodore=(trial%23==0);
		if (trial%11==0) u.changeExtraUnitCombatModifier(c,int(rnd(20))-10);
		if (trial%13==0) op.setHasUnitCombat(c,rnd(2)!=0);
		if (trial%17==0) leaders[rnd(2)].changeExtraUnitCombatModifier(c,int(rnd(30))-15);
		u.m_combatProfileSuspended=trial%41==0;
		op.fighter=trial%43!=0;
		const int got=u.combatModifierAgainstClasses(op);
		assert(got==u.reference(op));
		const auto* record=op.findUnitCombatKeyedInfo(c);
		assert(op.isHasUnitCombat(c)==bool(record && record->m_bHasUnitCombat));
		digest=digest*31u+unsigned(got);
	}
	printf("PF7: 150000 matchups, 150000 membership checks, digest %u\n",digest);
	assert(digest==577631263U);
	CvUnit attacker, army[30];
	for (int c=0;c<32;++c) {
		for (auto& defender:army) defender.setHasUnitCombat(c,true);
		attacker.info.mods[c]=c-14;
	}
	WorldTurn::busy=CombatDisplayQuery::display=StackPromotions::active=false;
	for (int on=0;on<=1;++on) {
		SmartUnits::enabled=on;
		calls=0;
		int sum=0;
		const clock_t t=clock();
		for (int i=0;i<120000;++i) sum+=attacker.combatModifierAgainstClasses(army[i%30]);
		printf("mode %d: %u base modifier reads, sum %d, %.3f s\n",on,calls,sum,double(clock()-t)/CLOCKS_PER_SEC);
		assert(sum==5760000);
		assert(calls==(on?32U:3840000U));
	}
	// Both preview and concurrent UI paths must stay read-only.
	CvUnit cold;
	cold.setHasUnitCombat(3,true);
	CombatDisplayQuery::display=true;
	assert(attacker.combatModifierAgainstClasses(cold)==-11 && !cold.m_combatProfile);
	CombatDisplayQuery::display=false;
	WorldTurn::busy=true;
	assert(attacker.combatModifierAgainstClasses(cold)==-11 && !cold.m_combatProfile);
	WorldTurn::busy=false;
	// Cache a value, mutate while OFF, then switch back ON.
	SmartUnits::enabled=false;
	attacker.changeExtraUnitCombatModifier(7,42);
	army[0].setHasUnitCombat(7,false);
	SmartUnits::enabled=true;
	assert(attacker.combatModifierAgainstClasses(army[1])==90);
	assert(attacker.combatModifierAgainstClasses(army[0])==55);
	assert(!army[0].isHasUnitCombat(-1) && !army[0].isHasUnitCombat(7));
	// Force a collision with a cached profile, then require revalidation.
	for (unsigned n=0;n<65536 && army[1].m_combatProfile->ready();++n) {
		CombatProfileCache::Classes key;
		for (int b=0;b<16;++b) if (n&(1u<<b)) key.types.push_back(b);
		CombatProfileCache::intern(key);
	}
	assert(!army[1].m_combatProfile->ready());
	assert(army[1].isHasUnitCombat(31));
	CvUnit newType;
	newType.setHasUnitCombat(95,true);
	attacker.changeExtraUnitCombatModifier(95,123);
	assert(newType.combatClasses());
	assert(attacker.combatModifierAgainstClasses(newType)==123);
	assert(attacker.combatModifierAgainstClasses(army[1])==90);
	printf("PF7: off/on mutations and registry replacement OK, %u bytes per active cache\n",
	       unsigned(sizeof(CombatProfileCache::Unit)));
}
