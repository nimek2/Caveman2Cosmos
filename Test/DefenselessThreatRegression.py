"""Run the production danger checks before and after the noncombatant shortcut."""
import subprocess

from NativeRegression import ROOT, compile_and_run, function

old = subprocess.check_output(
    ['git', 'show', '3fcb8b976:Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
units = (ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')


def checks(text):
    return (function(text, 'bool CvUnitAI::getThreateningUnit(') + '\n' +
            function(text, 'bool CvUnitAI::exposedToDanger('))


fixture = r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <algorithm>
#ifdef NDEBUG
#error This test requires assertions
#endif
#define PROFILE_EXTRA_FUNC()
#define FAssert assert
#define foreach_(decl, range) for(decl : range)
#define GET_PLAYER(id) player
enum { NO_PLAYER=-1, NUM_DIRECTION_TYPES=8, UNITVALUE_FLAGS_DEFENSIVE=1, UNITVALUE_FLAGS_OFFENSIVE=2 };
typedef int DirectionTypes;
struct Counts { long long visits, odds, defenders, values, attackers, plots, groups; };
Counts stats;
#ifdef COUNT_WORK
#define HIT(k) (++stats.k)
#else
#define HIT(k) ((void)0)
#endif
struct CvPlot;
struct Group;
struct CvUnit {
    int team=0, m_iBaseCombat=0, attackOdds=99;
    bool defensive=false, animal=false, crosses=false;
    unsigned hidden=0;
    Group* group;
    int getTeam() const {return team;}
    int getOwner() const {return team;}
    bool isOnlyDefensive() const {return defensive;}
    bool canFight() const;
    bool canAttack() const;
    bool canAnimalIgnoresBorders() const {return crosses;}
    bool isAnimal() const {return animal;}
    bool isEnemy(int t,const CvPlot*,const CvUnit*) const {HIT(visits);return t!=team;}
    bool isInvisible(int t,bool) const {return hidden & (1u<<t);}
    int AI_genericUnitValueTimes100(int) const {HIT(values);return m_iBaseCombat*100;}
    __declspec(noinline) int AI_attackOddsAtPlot(const CvPlot*,CvUnit* defender) const {
        HIT(odds);return defender ? attackOdds : 100;
    }
    Group* getGroup() const {return group;}
};
struct CvPlot {
    int owner=0, danger=1;
    bool valid=true, enemyOnPlot=false;
    std::vector<CvUnit*> stack;
    std::vector<CvPlot*> neighbors;
    int getX() const {return 0;}
    int getY() const {return 0;}
    int getOwner() const {return owner;}
    bool isVisibleEnemyUnit(const CvUnit*) const {return enemyOnPlot;}
    typedef std::vector<CvUnit*>::const_iterator unit_iterator;
    unit_iterator beginUnits() const {return stack.begin();}
    unit_iterator endUnits() const {return stack.end();}
    const std::vector<CvUnit*>& units() const {return stack;}
    const std::vector<CvPlot*>& adjacent() const {return neighbors;}
} home, target, tile, other;
CvPlot* plotDirection(int,int,int i){return i<(int)target.neighbors.size()?target.neighbors[i]:NULL;}
struct Player {
    int AI_getPlotDanger(const CvPlot* p,int,bool) const {HIT(plots);return p->danger;}
} player;
struct Group {
    std::vector<CvUnit*> members;
    int getNumUnits() const {return (int)members.size();}
    bool canFight() const {
        HIT(groups);
        for(const CvUnit* u:members) if(u->canFight()) return true;
        return false;
    }
    CvUnit* AI_getBestGroupAttacker(const CvPlot*,bool,int&) const {
        HIT(attackers);
        for(CvUnit* u:members) if(u->canAttack()) return u;
        return NULL;
    }
    CvUnit* AI_findBestDefender(const CvPlot*,bool) const {
        HIT(defenders);
        for(CvUnit* u:members) if(u->canFight()) return u;
        return members.front();
    }
} group;
typedef Group CvSelectionGroupAI;
struct CvUnitAI: CvUnit {
    CvPlot* plot() const {return &home;}
    bool AI_plotValid(const CvPlot* p) const {return p->valid;}
    bool getThreateningUnit(const CvPlot*,CvUnit*&,const CvPlot*,CvPlot::unit_iterator&,bool) const;
    bool legacyThreat(const CvPlot*,CvUnit*&,const CvPlot*,int&,bool) const;
    bool exposedToDanger(const CvPlot*,int,bool) const;
    bool legacyDanger(const CvPlot*,int,bool) const;
} worker, escort, foe, hiddenFoe, animal, friendly, civilian;
''' + function(units, 'bool CvUnit::canFight() const') + '\n' + function(units, 'bool CvUnit::canAttack() const') + '\n' + (
    checks(old).replace('getThreateningUnit', 'legacyThreat').replace('exposedToDanger', 'legacyDanger')
    + '\n' + function(new, 'static bool isThreateningAttacker(') + '\n' + checks(new)
)

tests = r'''
void reset(){
    home=CvPlot();target=CvPlot();tile=CvPlot();other=CvPlot();
    worker=CvUnitAI();escort=CvUnitAI();foe=CvUnitAI();
    worker.group=&group;group.members={&worker};target.neighbors={&tile};
    escort.m_iBaseCombat=20;escort.defensive=true;
    foe.m_iBaseCombat=5;foe.team=1;
    hiddenFoe=foe;hiddenFoe.team=2;
    animal=foe;animal.animal=true;
    tile.stack={&foe};
}
int main(){
    int comparisons=0;
    for(bool worst:{false,true}) {
        reset();
        auto danger=[&](int threshold=80){
            stats=Counts();
            return worker.exposedToDanger(&target,threshold,worst);
        };
        assert(danger() && stats.visits==1 && !stats.odds && !stats.defenders && !stats.values);
        assert(!danger(0));
        target.danger=0;assert(!danger() && !stats.visits);
        target.danger=1;tile.stack.clear();assert(!danger());
        target.enemyOnPlot=true;assert(danger() && stats.attackers==1);
        target.enemyOnPlot=false;tile.stack={&animal};assert(!danger());
        target.owner=NO_PLAYER;assert(danger());target.owner=0;
        animal.crosses=true;assert(danger());
        animal.crosses=false;worker.hidden=1u<<2;
        tile.stack={&friendly,&animal,&hiddenFoe};assert(!danger() && stats.visits==3);
        tile.stack.push_back(&foe);assert(danger() && stats.visits==4 && !stats.odds);
        // A team that cannot see us must not mask a later team that can.
        if(worst) assert(!worker.legacyDanger(&target,80,true));
        tile.valid=false;assert(!danger() && !stats.visits);
        target.neighbors.push_back(&other);other.stack={&foe};
        group.members.push_back(&civilian);assert(danger() && stats.groups==1 && !stats.odds);
        group.members.back()=&escort;foe.attackOdds=1;
        assert(!danger() && stats.odds>0 && stats.defenders==1);
        group.members={&worker};worker.m_iBaseCombat=20;worker.defensive=true;
        assert(!danger() && stats.odds>0 && stats.defenders==1);
        for(int mode=0;mode<3;++mode)for(int mask=0;mask<256;++mask){
            reset();
            if(mode==0)group.members.push_back(&escort);
            else {worker.m_iBaseCombat=20;worker.defensive=mode==1;}
            target.enemyOnPlot=mask&1;target.stack={&foe};
            target.danger=(mask&2)?0:1;target.owner=(mask&4)?NO_PLAYER:0;
            worker.hidden=(mask&8)?2:0;tile.valid=!(mask&16);
            tile.stack={&friendly,&animal,&hiddenFoe,&foe};foe.attackOdds=1+mask%99;
            int threshold=(mask&32)?60:80;
            bool old=worker.legacyDanger(&target,threshold,worst);
            assert(worker.exposedToDanger(&target,threshold,worst)==old);++comparisons;
        }
    }
    reset();
    worker.m_iBaseCombat=20;
    tile.stack.assign(741,&foe);
    stats=Counts();
    assert(worker.exposedToDanger(&target,80,false));
    assert(stats.visits==741 && stats.odds==741);
    target.enemyOnPlot=true;
    target.stack=tile.stack;
    tile.stack.clear();
    stats=Counts();
    worker.exposedToDanger(&target,80,false);
    assert(stats.visits==741 && stats.odds==741);
    assert(comparisons==1536);
    puts("PASS noncombatant cases and 1536 armed/escorted comparisons");
}
'''

if __name__ == '__main__':
    compile_and_run('#define COUNT_WORK\n' + fixture + tests, 'DefenselessThreat', 'x86')
