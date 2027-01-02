"""Replay large-stack sacrifice selection with extracted DLL functions (no game required).

Run with python Test/GroupSacrificeBenchmark.py. The fixture compares the
production code with an unguarded reference and an experimental eight-unit
shortlist. Defender visibility and unit attributes are synthetic. Timings
apply only to this fixture.
"""
from NativeRegression import ROOT, compile_and_run, function

score = function((ROOT / 'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),
                 'int CvUnitAI::AI_sacrificeValue(')
pick = function((ROOT / 'Sources/CvSelectionGroupAI.cpp').read_text(encoding='latin1'),
                'CvUnit* CvSelectionGroupAI::AI_getBestGroupSacrifice(')
damage = function((ROOT / 'Sources/CvUnit.h').read_text(encoding='latin1'),
                  'int collateralDamageForAI() const')
capped = 'pPlot->countDefendersForCollateral(this) - 1'
full = 'std::min(pPlot->getNumVisiblePotentialEnemyDefenders(this) - 1, collateralDamageMaxUnits())'
assert score.count(capped) == 1 and score.count('if (iCollateral > 0)') == 1
assert pick.count('const int iValue = unitX->AI_sacrificeValue(pPlot);') == 1

fixture = r'''
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <string>
#include <vector>
#ifdef NDEBUG
#error Enable assertions for this benchmark
#endif
#define PROFILE_EXTRA_FUNC()
#define foreach_(var, list) for (var : list)
enum { LAND, DOMAIN_AIR };
namespace MoveCheck { enum flags { Attack }; }
struct CvPlot;
struct Info {
    int price = 30;
    int getNukeRange() const { return -1; }
    int getProductionCost() const { return price; }
};
struct Stats {
    int scores = 0, scans = 0, visits = 0, entries = 0;
} work;
struct CvUnitAI {
    Info info;
    int strength = 100, damage = 0, limit = 0, xp = 0, hp = 100;
    bool mobile = true, dead = false, attacked = false, blitz = false;
    bool allowed = true, air = false;
    int getDomainType() const { return air ? DOMAIN_AIR : LAND; }
    bool isDead() const { return dead; }
    bool canAirAttack() const { return air; }
    bool canAttack() const { return strength > 0; }
    bool isBlitz() const { return blitz; }
    bool isMadeAttack() const { return attacked; }
    bool canMove() const { return mobile; }
    bool canEnterPlot(const CvPlot*, MoveCheck::flags) const { ++work.entries; return allowed; }
    int currEffectiveStr(const CvPlot*, const CvUnitAI*) const { return strength * hp / 100; }
    int currInterceptionProbability() const { return 20; }
    int getMaxHP() const { return 100; }
    int getDamage() const { return 100 - hp; }
    int collateralDamage() const { return damage; }
    int collateralDamageMaxUnits() const { return limit; }
    ''' + damage + r'''
    int withdrawalProbability() const { return xp % 30; }
    int earlyWithdrawTotal() const { return 25; }
    int knockbackTotal() const { return 10; }
    int knockbackRetriesTotal() const { return 1; }
    int cityDefenseModifier() const { return 20; }
    int getExperience() const { return xp; }
    int combatLimit() const { return xp % 2 ? 80 : 100; }
    int reference(const CvPlot*) const;
    int AI_sacrificeValue(const CvPlot*) const;
};
using CvUnit = CvUnitAI;
struct CvPlot {
    std::vector<int> defenders;
    int countDefendersForCollateral(const CvUnit* u) const {
        ++work.scans;
        int n = 0;
        for (int mask : defenders) {
            ++work.visits;
            if ((mask & (1 << (u->xp % 3))) && ++n > u->collateralDamageMaxUnits()) break;
        }
        return n;
    }
    int getNumVisiblePotentialEnemyDefenders(const CvUnit* u) const {
        ++work.scans;
        int n = 0;
        for (int mask : defenders) {
            ++work.visits;
            if (mask & (1 << (u->xp % 3))) ++n;
        }
        return n;
    }
};
struct CvSelectionGroupAI {
    std::vector<CvUnit*> members;
    const std::vector<CvUnit*>& units() const { return members; }
    CvUnit* reference(const CvPlot*, bool=false, bool=false) const;
    CvUnit* AI_getBestGroupSacrifice(const CvPlot*, bool=false, bool=false) const;
    CvUnit* shortlist(const CvPlot*, bool=false, bool=false) const;
};
#define FASSERT_NOT_NEGATIVE(x) assert((x) >= 0)
#define m_pUnitInfo (&info)
'''
score = score.replace('PROFILE_EXTRA_FUNC();', '++work.scores;')
fixture += (score.replace(capped, full).replace('collateralDamageForAI()', 'collateralDamage()')
            .replace('if (iCollateral > 0)', 'if (pPlot != NULL)')
            .replace('AI_sacrificeValue', 'reference'))
fixture += score
fixture += pick.replace('AI_getBestGroupSacrifice', 'reference').replace('AI_sacrificeValue', 'reference')
fixture += pick
# Deliberately lossy comparison. Retain all collateral attackers after the
# first eight eligible units. Run the original ranking and tie rule on them.
fixture += (pick.replace('AI_getBestGroupSacrifice', 'shortlist')
            .replace('PROFILE_EXTRA_FUNC();', 'int considered = 0;')
            .replace('if (!unitX->isDead()', '''if (considered >= 8 && (!unitX->collateralDamageMaxUnits() ||
                !unitX->collateralDamage())) continue;
        if (!unitX->isDead()''')
            .replace('const int iValue = unitX->', '++considered; const int iValue = unitX->'))
fixture += r'''
struct Round {
    CvUnit attackers[389];
    CvSelectionGroupAI group;
    CvPlot plot;
    void init(int r) {
        // Match 64 passes and 19,280 legal candidates, six with collateral.
        const int eligible = 333 - r - (r >= 48);
        for (int i = 0; i < 389; ++i) {
            CvUnit& u = attackers[i];
            u.strength = 60 + (i * 17 + r) % 180;
            u.xp = (i * 13 + r) % 31;
            u.hp = 40 + (i + 7 * r) % 61;
            u.info.price = 10 + i % 53;
            u.mobile = (i + 11 * r) % 389 < eligible;
            u.damage = i % 2 ? 50 : 0;
            u.limit = i % 2 ? 0 : 4;
            if (r < 6 && i == 0) u.damage = 140;
            group.members.push_back(&u);
        }
        for (int j = 0; j < 91 - 2*r/3; ++j) plot.defenders.push_back((j+r) % 8);
    }
};
using Pick = CvUnit* (CvSelectionGroupAI::*)(const CvPlot*, bool, bool) const;
static Round rounds[64];
static int run(Pick pick) {
    int sum = 0;
    for (auto& r : rounds) {
        CvUnit* u = (r.group.*pick)(&r.plot, false, false);
        assert(u);
        sum += int(u - r.attackers);
    }
    return sum;
}
static Stats measure(const char* label, Pick pick) {
    using Clock = std::chrono::steady_clock;
    work = Stats();
    int sum = run(pick);
    Stats counts = work;
    std::vector<double> ms;
    for (int i=0; i<11; ++i) {
        auto start = Clock::now();
        int check = run(pick);
        ms.push_back(std::chrono::duration<double, std::milli>(Clock::now()-start).count());
        assert(sum == check);
    }
    std::sort(ms.begin(),ms.end());
    puts((std::string(label) + " - " + std::to_string(counts.entries) + " entries, " +
        std::to_string(counts.scores) + " scores, " + std::to_string(counts.scans) +
        " defender scans, " + std::to_string(counts.visits) + " visits, median " +
        std::to_string(int(ms[5]*1000)) + " us").c_str());
    return counts;
}
int main() {
    CvUnit a,b;
    CvPlot p;
    CvSelectionGroupAI g;
    g.members = {&a,&b};
    assert(g.reference(&p)==&b && g.AI_getBestGroupSacrifice(&p)==&b);
    b.allowed=false;
    assert(g.AI_getBestGroupSacrifice(&p)==&a && g.AI_getBestGroupSacrifice(&p,true)==&b);
    b.dead=true; a.blitz=true; a.attacked=true;
    assert(g.AI_getBestGroupSacrifice(&p)==&a && !g.AI_getBestGroupSacrifice(&p,false,true));
    for (int n : {0,1,2,8,91}) for (int cap : {0,1,6,100})
    for (int damage : {0,1,50,140}) for (bool air : {false,true}) {
        a.air=air; a.limit=cap; a.damage=damage;
        p.defenders.assign(n,7);
        assert(a.reference(nullptr)==a.AI_sacrificeValue(nullptr));
        int before=a.reference(&p);
        work=Stats();
        assert(a.AI_sacrificeValue(&p)==before);
        assert(work.scans==int(!air && cap && damage));
    }
    int changed=0, worse=0;
    for (int i=0;i<64;++i) {
        Round& r=rounds[i]; r.init(i);
        for (const auto& u:r.attackers)
            assert(u.reference(&r.plot)==u.AI_sacrificeValue(&r.plot));
        CvUnit* old=r.group.reference(&r.plot);
        assert(old && old==r.group.AI_getBestGroupSacrifice(&r.plot));
        CvUnit* approx=r.group.shortlist(&r.plot);
        assert(approx);
        changed += old != approx;
        worse += old->reference(&r.plot)>approx->reference(&r.plot);
    }
    Stats old=measure("Original",&CvSelectionGroupAI::reference);
    Stats fast=measure("Exact",&CvSelectionGroupAI::AI_getBestGroupSacrifice);
    measure("Shortlist",&CvSelectionGroupAI::shortlist);
    assert(old.scores==19280 && fast.scores==old.scores && old.scans==19280 && fast.scans==6);
    puts(("PASS - 24896 identical scores, 64 identical choices. Shortlist changed "
        + std::to_string(changed) + " choices, " + std::to_string(worse) + " lower scores.").c_str());
}
'''
compile_and_run(fixture, 'GroupSacrificeBenchmark', architecture='x86')
