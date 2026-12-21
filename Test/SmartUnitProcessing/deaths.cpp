// The fixture substitutes only the engine's ranges. Deletion changes the live
// list while the snapshot must retain the original callback order.
#include <cassert>
#include <cstdio>
#include <vector>
#include <algorithm>
#define PROFILE_EXTRA_FUNC()
#define FAssert(x) assert(x)
#define FErrorMsg(msg) ++errors
#define foreach_(decl, range) for(decl : range)
namespace SmartUnits { bool enabled; }
enum { NO_PLAYER=-1 };
static int walks, snapshots, errors;
static std::vector<int> removed;
struct CvUnit {
    int id;
    bool dying=false, temporary=false, combat=false;
    bool isCombat() const { return combat; }
    bool isDelayedDeath() const { return dying; }
    void doDelayedDeath();
};
struct CvPlayer {
    bool isTempUnit(const CvUnit* u) const { return u->temporary; }
} owner;
#define GET_PLAYER(id) owner
struct CvSelectionGroup {
    std::vector<CvUnit*> list;
    int timer=0, length=-1;
    bool killed=false;
    int getOwner() const { return 0; }
    int getNumUnits() const { return length<0 ? int(list.size()) : length; }
    int getMissionTimer() const { return timer; }
    const std::vector<CvUnit*>& units() const { ++walks; return list; }
    std::vector<CvUnit*> units_safe() const { ++snapshots; return list; }
    bool isCombat(const CvUnit* ignore=NULL) const;
    bool isBusy() const;
    bool doDelayedDeath();
    void kill() { assert(list.empty()); killed=true; }
} group;
void CvUnit::doDelayedDeath(){
    assert(dying && !temporary && !combat);
    removed.push_back(id);
    group.list.erase(std::find(group.list.begin(),group.list.end(),this));
    dying=false;
}
#include "death.inc"
int main(){
    for(int mode=0;mode<=1;++mode){
        SmartUnits::enabled=mode!=0;
        walks=snapshots=0;
        CvUnit a{1}, b{2}, c{3};
        group.list={&a,&b,&c};
        for(int i=0;i<10000;++i)assert(!group.doDelayedDeath());
        assert(!snapshots);
        const int clean=walks;
        b.dying=b.temporary=true;
        for(int i=0;i<10000;++i)assert(!group.doDelayedDeath());
        assert(removed.empty());
        printf("delayed death option=%d clean scans=%d temporary-only snapshots=%d\n",mode,clean,snapshots);
        assert(clean==(mode?10000:20000));
        assert(snapshots==(mode?0:10000));
        snapshots=0;
        a.dying=c.dying=true;
        c.combat=true;
        assert(!group.doDelayedDeath() && !snapshots);
        c.combat=false;
        group.timer=1;
        assert(!group.doDelayedDeath() && !snapshots);
        group.timer=0;
        assert(!group.doDelayedDeath() && snapshots==1);
        assert((removed==std::vector<int>{1,3}) && group.list.size()==1 && b.dying);
        b.temporary=false;
        assert(group.doDelayedDeath() && group.killed && snapshots==2);
        assert((removed==std::vector<int>{1,3,2}));
        removed.clear();group.killed=false;
    }
    assert(!errors);
    // Simulate a cycle by yielding the head again past the recorded length.
    CvUnit a{1}, b{2};
    a.dying=true;
    group.list={&a,&b,&a};
    group.length=2;
    snapshots=0;
    assert(!group.doDelayedDeath() && errors==1 && !snapshots && removed.empty());
    puts("PASS busy, temporary, snapshot mutation, deletion order and empty group");
}
