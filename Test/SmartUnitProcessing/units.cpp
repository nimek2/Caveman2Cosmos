#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <utility>
#include <vector>
#include <map>
#include "SmartUnitProcessing.h"

#define foreach_(decl, range) for(decl : range)
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define FAssert(x) assert(x)
#define FErrorMsg(msg) assert(false)
#define FASSERT_NOT_NEGATIVE(x) assert((x)>=0)
enum { MAX_PLAYERS=51, NO_PLAYER=-1, FLTA_INDEX_MASK=8191, MAP_EARTH=0,
       ACTIVITY_SLEEP, ACTIVITY_MISSION, ACTIVITY_AWAKE, MPOPTION_SIMULTANEOUS_TURNS };
namespace FFreeList { const int INVALID_INDEX=-1; }
template<class T> struct CLLNode { T m_data; };
static int revisits;
static int visits, priorities, moved, deaths, missions, fights, checks;
static unsigned int digest;
static void event(int id, unsigned int type) { digest=digest*33u+type*65537u+unsigned(id); }
static bool checked;
static int blocked;
struct Engine {
    Engine* getInterfaceIFace() { return this; }
    Engine& getGame() { return *this; }
    bool isCombatFocus() { return false; }
    void setCombatFocus(bool) {}
    void releaseLockedCamera() {}
    void updateSelectionListInternal() {}
    void removeFromSelectionList(void*) {}
    bool isFinalInitialized() { return blocked!=1; }
    bool isGameMultiPlayer() { return blocked==2; }
    bool isMPOption(int) { return blocked==3; }
    bool isSimultaneousTeamTurns() { return blocked==4; }
    int getCurrentMap() { return blocked==5; }
    bool GetWorldBuilderMode() { return blocked==6; }
    bool isInAdvancedStart() { return blocked==7; }
    bool getBugOptionBOOL(const char* k, bool d) {
        assert(d && !std::strcmp(k,"MainInterface__SmartUnitProcessing")); return checked;
    }
    void begin();
} GC;
static Engine* gDLL=&GC;
void Engine::begin() {
#include "guard.inc"
}
struct CvUnit {
    int owner, gid, m_iCombatTimer=0;
    bool dying=false, fighting=false, temp=false;
    int getOwner() const { return owner; }
    int getGroupID() const { return gid; }
    bool isDelayedDeath() const {return dying;}
    bool isCombat() const {return fighting;}
    bool isAirCombat() const {return false;}
    bool IsSelected() const {return false;}
    bool canMove() const {return false;}
    int getCombatTimer() const {return m_iCombatTimer;}
    void setCombatTimer(int);
    void updateCombat() {++fights; event(gid,1); setCombatTimer(m_iCombatTimer-1); fighting=m_iCombatTimer>0;}
    void updateAirCombat() {updateCombat();}
    void doDelayedDeath() {++deaths; event(gid,2); dying=false;}
};
struct CvSelectionGroup {
    int owner, id, m_iMissionTimer=0, activity=ACTIVITY_MISSION;
    bool force=false, cargo=false, attack=false, split=false, action=false, stop=false, alive=true;
    std::vector<CvUnit*> members;
    CvSelectionGroup* trigger=NULL;
    int getID() const {return id;}
    int getOwner() const {return owner;}
    CvUnit* getHeadUnit() const {return members.empty()?NULL:members.front();}
    int getNumUnits() const {return int(members.size());}
    const std::vector<CvUnit*>& units() const {return members;}
    std::vector<CvUnit*> units_safe() const {return members;}
    bool isBusy() const;
    bool isCombat(const CvUnit* ignore=NULL) const;
    bool hasCargo() const {return cargo;}
    bool isCargoBusy() const {return cargo;}
    bool isForceUpdate() const {++revisits;return force;}
    bool AI_isGroupAttack() const {return attack;}
    bool AI_isForceSeparate() const {return split;}
    bool IsSelected() const {return false;}
    bool canAnyMove(bool=false) const {return action;}
    int getActivityType() const {return activity;}
    int getMissionTimer() const {return m_iMissionTimer;}
    void setMissionTimer(int);
    void changeMissionTimer(int);
    void updateTimers();
    void updateMission();
    bool doDelayedDeath();
    void kill() {alive=false; SmartUnits::removed(owner,id);}
    void continueMission() {++missions; event(id,3); if(trigger) trigger->setMissionTimer(1);}
    bool AI_update() {
        if (action) { ++moved; event(owner*1000+id,4); action=false; }
        if (split) {SmartUnits::changed(owner,id,true); split=false;}
        if (stop) {stop=false; return true;}
        return false;
    }
};
struct CvPlayer {
    int id=0;
    std::vector<CvSelectionGroup*> list;
    int getID() const {return id;}
    const std::vector<CvSelectionGroup*>& groups() const {return list;}
    CvSelectionGroup* getSelectionGroup(int group) const {
        size_t i=group&FLTA_INDEX_MASK;
        return i<list.size() && list[i]->alive ? list[i] : NULL;
    }
    bool isTempUnit(const CvUnit* unit) const {return unit->temp;}
    bool hasBusyUnit() const;
    void updateTimers();
};
struct CvPlayerAI : CvPlayer {
    bool human=false;
    std::vector<CLLNode<int> > nodes;
    bool isHumanPlayer(bool) const {return human;}
    CLLNode<int>* headGroupCycleNode() {return nodes.empty()?NULL:&nodes[0];}
    CLLNode<int>* nextGroupCycleNode(CLLNode<int>* node) {
        return node==&nodes.back()?NULL:node+1;
    }
    int AI_movementPriority(CvSelectionGroup* g) {++priorities; return (g->id*13)%17;}
};
static CvPlayerAI players[51];
#define GET_PLAYER(id) players[id]
#include "methods.inc"
#undef GET_PLAYER
namespace TurnRoster { void groupChanged(int,int){} }
#include "SmartUnitProcessing.inl"

static std::vector<CvUnit> units;
static std::vector<CvSelectionGroup> groups;
static void setup() {
    const int rows[][3]={
#include "groups.inc"
    };
    groups.reserve(10603); units.reserve(14630);
    for(auto& row:rows) {
        auto& p=players[row[0]];
        p.id=row[0];
        for(int j=0;j<row[2];++j){
            groups.emplace_back();
            auto& g=groups.back();
            g.id=int(p.list.size()); g.owner=p.id;
            p.list.push_back(&g); p.nodes.push_back({g.id});
            for(int k=0;k<row[1];++k){
                units.push_back({p.id,g.id});
                g.members.push_back(&units.back());
            }
        }
    }
    assert(groups.size()==10603 && units.size()==14630);
}
static bool ordinary(CvPlayerAI& p) {
    std::vector<std::pair<int,int> > order;
    for(auto* g:p.list) order.push_back({p.AI_movementPriority(g),g->id});
    std::sort(order.begin(),order.end());
    for(auto item:order) if(p.getSelectionGroup(item.second)->AI_update()) return true;
    return false;
}
static void start(bool on) {
    checked=on; GC.begin();
    visits=priorities=moved=deaths=missions=fights=checks=0; digest=0;
}
// Synthetic timer events on the real owner/group-size distribution. Model
// interruptions with a successful retry. Keep score and mission work cheap.
static void inject(bool on,int turn,int stride) {
    for(size_t i=turn%stride;i<groups.size();i+=stride){
        auto& g=groups[i]; auto* u=g.getHeadUnit();
        if(i%3==0) {u->fighting=true; u->setCombatTimer(2);}
        else if(i%3==1) g.setMissionTimer(3);
        else {u->dying=true; if(on)SmartUnits::changed(g.owner,g.id);}
    }
}
static unsigned int roundWork(bool on,int turn,int stride,int sweeps) {
    start(on);
    inject(on,turn,stride);
    for(auto& p:players) if(!p.list.empty()){
        if(p.id>0 && p.id<40) {
            for(auto g:p.list) g->action=true;
            auto& barrier=*p.list[(turn*7+3)%p.list.size()];
            // Quiet timing runs include an uninterrupted movement pass.
            barrier.stop=(sweeps!=42);
            int passes=barrier.stop?2:1;
            for(int i=0;i<passes;++i){
                if(!SmartUnits::resume(p)) ordinary(p);
            }
        }
        bool b=p.hasBusyUnit(); event(p.id,b?5:6); ++checks;
    }
    for(int s=0;s<sweeps;++s){
        // Renew combat, delayed death and mission events throughout the
        // run. Leave enough time for all final callbacks to complete.
        if(s && s%3==0 && s+3<=sweeps) inject(on,turn+s/3,stride);
        for(auto& p:players) if(!p.list.empty()) p.updateTimers();
        // Enqueue new events after the first sweep as well as before indexing.
        if(s==0) for(auto& p:players) if(!p.list.empty()) p.list.back()->setMissionTimer(2);
    }
    for(auto& p:players) if(!p.list.empty()) {assert(!p.hasBusyUnit()); ++checks;}
    assert(moved==8690 && missions && fights && deaths);
    for(const auto& unit:units) assert(!unit.dying && !unit.m_iCombatTimer);
    for(const auto& g:groups) assert(!g.m_iMissionTimer && !g.stop && !g.action);
    return digest;
}
int main(){
    setup();
    using namespace SmartUnits;
    checked=true;
    for(blocked=1;blocked<=7;++blocked){ GC.begin(); assert(!enabled); }
    blocked=0;
    for(int turn=0;turn<12;++turn) {
        auto expected=roundWork(false,turn,17,12);
        int baseline=visits, sorts=priorities;
        assert(roundWork(true,turn,17,12)==expected);
        assert(visits<baseline && priorities<sorts);
    }
    CvPlayerAI& p=players[1];
    auto a=p.list[0], b=p.list[1], c=p.list[2];
    start(true); p.updateTimers(); assert(!visits);
    a->trigger=b; a->setMissionTimer(1); p.updateTimers();
    assert(missions==2 && visits==2);
    a->trigger=NULL; b->trigger=a; b->setMissionTimer(1); p.updateTimers();
    assert(a->getMissionTimer()==1); b->trigger=NULL; p.updateTimers();
    auto u=a->getHeadUnit();
    u->dying=true; u->fighting=true; changed(p.id,a->id);
    assert(p.hasBusyUnit()); timers(p,true); assert(u->dying);
    u->fighting=false; timers(p,true); assert(!u->dying && deaths==1);
    a->setMissionTimer(2); timers(p,true); assert(a->getMissionTimer()==2);
    a->kill(); a->alive=true; a->id+=8192; a->m_iMissionTimer=0;
    changed(p.id,0); p.updateTimers(); assert(!p.hasBusyUnit());
    a->id=0; a->setMissionTimer(1); forget(p.id); p.updateTimers();
    assert(a->getMissionTimer()==0);
    auto members=c->members; c->members.clear(); changed(p.id,c->id,true);
    p.updateTimers(); assert(!c->alive); c->members=members; c->alive=true;
    p.human=true; assert(!resume(p)); p.human=false;
    a->action=true; b->stop=true; resume(p);
    b->stop=true; resume(p);
    revisits=0; b->stop=true; resume(p); assert(revisits==0);
    a->action=true; wake(p.id,a->id); wake(p.id,a->id);
    assert(work[p.id].wakeups.size()==1);
    int before=priorities; resume(p); assert(!a->action && priorities>before);
    a->split=true; b->action=true; resume(p); assert(!b->action);
    reset(); assert(!enabled && !timers(p,false) && !resume(p));
    std::puts("PASS timer order, busy/death, ID reuse, queue restart, split, exclusions and Sunlight parity");
}
