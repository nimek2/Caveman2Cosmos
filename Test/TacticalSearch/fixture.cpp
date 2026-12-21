#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include <map>
#include <optional>
#include <set>
#include <vector>
#include "UnitWork.h"
#include "SmartPath.h"
namespace bst = std;
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define PROFILE(x)
#define FAssert(x) assert(x)
#define FAssertMsg(x,y) assert(x);
#define OutputDebugString(x)
#define foreach_(decl,seq) for (decl : seq)
#define GET_PLAYER(i) players[i]
#define GET_TEAM(i) players[i]
using TeamTypes=int;
using PlayerTypes=int;
using UnitTypes=int;
using MissionAITypes=int;
enum { MAX_PLAYERS=2, DOMAIN_LAND, DOMAIN_SEA, DOMAIN_AIR, MOVE_IGNORE_DANGER,
       MOVE_AVOID_ENEMY_WEIGHT_3=16, MOVE_ALLOW_ADJACENT_COASTAL=32, MISSION_MOVE_TO,
       MISSION_AMBUSH, MISSIONAI_GROUP=7, NO_TEAM=-1, NO_PLAYER=-1, NO_MISSIONAI=-1,
       NO_BONUS=-1, NO_WARPLAN=-1, PUF_isEnemy, PUF_isVisible, AREAAI_DEFENSIVE,
       AREAAI_OFFENSIVE, W=64, N=W*W };
int paths, trainChecks, connections, airChecks, visits, turn, roll, destination;
int stepDistance(int x,int y,int a,int b){return std::max(abs(x-a),abs(y-b));}
int plotDistance(int x,int y,int a,int b){return stepDistance(x,y,a,b)+std::min(abs(x-a),abs(y-b))/2;}
bool atWar(int a,int b){return a!=b;}
struct CvCity;
struct CvPlotGroup {} links[3];
struct CvArea {
    bool isLake() const {return false;}
    int getAreaAIType(int) const {return 0;}
    CvCity* getTargetCity(int) const {return nullptr;}
} regions[2];
struct CvPlot {
    int id=0,owner=0,region=0,network=0,defense=0,damage=0,troops=0,turns=3;
    bool sea=false, coastal=false, seen=true, legal=true;
    CvCity* city=nullptr;
    int getX() const {return id%W;}
    int getY() const {return id/W;}
    int getOwner() const {return owner;}
    int getTeam() const {return owner;}
    bool isOwned() const {return owner>=0;}
    bool isNPC() const {return false;}
    bool isVisible(int,bool) const {return seen;}
    bool isWater() const {return sea;}
    bool isCoastalLand() const {return coastal;}
    CvArea* area() const {return &regions[region];}
    CvArea* waterArea() const {return area();}
    CvCity* getPlotCity() const {return city;}
    CvPlotGroup* getPlotGroup(int) const {return network==2?nullptr:&links[network];}
    bool isConnectedTo(const CvCity*) const;
    int getNumVisiblePotentialEnemyDefenders(const CvUnit*) const {return troops;}
    int getNumVisibleEnemyUnits(const CvUnit*) const {return troops;}
    int getNumUnits() const {return troops;}
    int getNumDefenders(int) const {return 0;}
    int getBonusType(int) const {return -1;}
    bool isAdjacentTeam(int,bool) const {return false;}
    int plotCount(int,int,int,void*,int,int,int,int) const {return troops;}
    bool isVisibleEnemyUnit(const CvUnit*) const {return seen && troops;}
    int defenseModifier(int,bool) const {return defense;}
    int getTotalTurnDamage(const CvSelectionGroup*) const {return damage;}
    std::vector<CvUnit*> units() const {return {};}
    // All tested rectangles are strictly inside the map.
    struct rect_iterator {
        int left,right,bottom,id;
        bool operator==(const rect_iterator& it) const {return id==it.id;}
        bool operator!=(const rect_iterator& it) const {return id!=it.id;}
        CvPlot* operator*() const;
        void operator++(){if(id==bottom)id=-1;else if(id%W==right)id+=W+left-right;else ++id;}
    };
    static rect_iterator endRect(){return {0,0,0,-1};}
    struct Rect {
        rect_iterator start;
        rect_iterator begin()const{return start;}
        rect_iterator end()const{return endRect();}
    };
    Rect rect(int r,int) const {return {{getX()-r,getX()+r,id+r*W+r,id-r*W-r}};}
} tiles[N];
CvPlot* CvPlot::rect_iterator::operator*() const {++airChecks;return &tiles[id];}
struct CvCity {
    int id=0, mask=15;
    CvPlot* p=nullptr;
    CvPlot* plot() const {return p;}
    int getOwner() const {return p->owner;}
    int getIndex() const {return id;}
    int getX() const {return p->getX();}
    int getY() const {return p->getY();}
    CvArea* area() const {return p->area();}
    CvArea* waterArea() const {return area();}
    bool canTrain(int t,bool,bool,bool,bool,bool,int) const {++trainChecks;return mask&(1<<t);}
    CvPlotGroup* plotGroup(int o) const {++connections;return p->getPlotGroup(o);}
    bool isVisible(int,bool) const {return true;}
    int getPopulation() const {return 8;}
    bool isBombardable(const CvUnit*) const {return true;}
    bool AI_isDanger() const {return false;}
} cities[100];
bool CvPlot::isConnectedTo(const CvCity* c)const{return getPlotGroup(0)==c->plotGroup(0);}
struct Engine {
    Engine& getMap(){return *this;}
    Engine& getGame(){return *this;}
    int getGameTurn() const {return turn;}
    int numPlots() const {return N;}
    int getGridWidth() const {return W;}
    int getGridHeight() const {return W;}
    bool isWrapX() const {return false;}
    bool isWrapY() const {return false;}
    int getBBAI_SKIP_BOMBARD_BASE_STACK_RATIO() const {return 2;}
    int plotNum(int x,int y) const {return x+W*y;}
    CvPlot* plotByIndex(int i) const {++airChecks;return &tiles[i];}
    int getSorenRandNum(int n,const char*) const {return n ? roll%n : 0;}
    int calculatePathDistance(const CvPlot*,const CvPlot*) const {return -1;}
    CvCity* findCity(int,int,int,int,bool) const;
} GC;
#include "SmartSectors.inl"
struct CvSelectionGroup {
    int movesLeft()const{return 1;}
    int id=0,mission=0;
    CvPlot* start=nullptr;
    CvPlot* target=nullptr;
    CvUnit* head=nullptr;
    CvUnit* passenger=nullptr;
    int getID() const {return id;}
    CvPlot* plot() const {return start;}
    CvUnit* getHeadUnit() const {return head;}
    int getNumUnits() const {return 3;}
    bool canBombard(CvPlot*,bool) const {return false;}
    bool canAllMove() const {return id%3!=0;}
    bool canMoveAllTerrain() const {return false;}
    int getHeadUnitAI() const {return 0;}
    int getNumUnitCargoVolumeTotal() const {return 13;}
    int AI_attackOdds(CvPlot*,bool) const {return 90;}
    int AI_getMissionAIType() const {return mission;}
    CvUnit* AI_getMissionAIUnit() const {return passenger;}
    CvPlot* AI_getMissionAIPlot() const {return target;}
    bool generatePath(const CvPlot*,const CvPlot*,int,bool,int* turns,int max=MAX_INT) const {
        ++paths;*turns=id%5; if(*turns<=max)return true;*turns=MAX_INT;return false;
    }
    void clearMissionQueue(){mission=-1;}
    bool pushMissionInternal(int,int x,int y,int=0){destination=x+W*y;return true;}
} groups[120];
struct CvPlayerAI {
    std::vector<CvCity*> list;
    const std::vector<CvCity*>& cities()const{return list;}
    CvSelectionGroup* getSelectionGroup(int i)const{return groups+i;}
    bool isAliveAndTeam(int)const{return true;}
    int AI_getOurPlotStrength(CvPlot*,int,bool,bool,bool)const{return 8;}
    int AI_getEnemyPlotStrength(CvPlot*,int,bool,bool)const{return 2;}
    int AI_getWarPlan(int) const {return 1;}
    int AI_bonusVal(int) const {return 50;}
    bool AI_isPrimaryArea(CvArea*) const {return true;}
    bool AI_getAnyPlotDanger(const CvPlot*,int,bool=false)const{return false;}
    int AI_countNumLocalNavy(CvPlot*,int)const{return 0;}
    bool isMinorCiv()const{return false;}
    bool isHumanPlayer(bool)const{return false;}
    bool isNPC()const{return false;}
    int AI_cityTargetUnitsByPath(const CvCity*,const CvSelectionGroup*,int
#if !BEFORE
        ,int=MAX_INT
#endif
        )const;
    int AI_unitTargetMissionAIs(const CvUnit*,int*,int,const CvSelectionGroup*,int,bool)const;
} players[2];
using CvPlayer=CvPlayerAI;
CvCity* Engine::findCity(int x,int y,int o,int,bool)const{
    int best=MAX_INT; CvCity* c=nullptr;
    for(auto q:players[o].cities()){
        int d=plotDistance(x,y,q->getX(),q->getY());
        if(q->area()==tiles[x+y*W].area() && d<best){c=q;best=d;}
    }
    return c;
}
struct targetInfo {int iValue; CvCity* pCity;};
struct CvUnit {
    int id=0,m_eUnitType=0,domain=DOMAIN_LAND;
    CvPlot* home=&tiles[32*W+32];
    mutable CvPlot* end=nullptr;
    int getID()const{return id;}
    int getOwner()const{return 0;}
    int getTeam()const{return 0;}
    int getX()const{return home->getX();}
    int getY()const{return home->getY();}
    int getDomainType()const{return domain;}
    int getUnitType()const{return 0;}
    int AI_getUnitAIType()const{return 0;}
    bool isHuman()const{return false;}
    int getDamagePercent()const{return 15;}
    bool flatMovementCost()const{return false;}
    int baseMoves()const{return 1;}
    CvPlot* plot()const{return home;}
    CvArea* area()const{return home->area();}
    CvSelectionGroup* getGroup()const{return groups+id;}
    bool isNPC()const{return false;}
    bool isWaiting()const{return false;}
    bool canMove()const{return true;}
    bool canDefend()const{return true;}
    int currEffectiveStr(const CvPlot*,void*)const{return 1;}
    bool atPlot(const CvPlot* p)const{return home==p;}
    bool generatePath(const CvPlot* p,int,bool,int* turns=nullptr,int max=MAX_INT)const{
        ++paths;end=&tiles[p->id];if(turns)*turns=p->turns;return p->legal&&p->turns<=max;
    }
    CvPlot* getPathEndTurnPlot()const{return end;}
    bool canAirBomb()const{return true;}
    bool canAirBombAt(const CvPlot*,int,int)const{return false;}
    int airRange()const{return 10;}
    bool canAmbush(CvPlot*)const{return true;}
    bool isPotentialEnemy(int t,CvPlot*)const{return t==1;}
};
struct CvUnitAI : CvUnit {
    int AI_searchRange(int r)const{return r;}
    bool exposedToDanger(CvPlot*,int)const{return false;}
    int AI_finalOddsThreshold(CvPlot*,int n)const{return n;}
    bool AI_reachHome(bool,int)const;
    void AI_safetyEval(const CvPlot*,int,int,bool,int&,const CvPlot**);
    bool AI_protect(int,int);
    bool AI_seaAreaAttack();
    CvCity* siege(std::multimap<int,targetInfo>& possibleTargets);
    int air(CvPlot*,bool);
    int beaches();
    CvCity* upgrade(int,int*);
};

namespace TurnIndexes {
    int generation=1, groupCount=0;
    bool mapEnabled=true;
    unsigned long long stamp(int,int,int,int){return generation;}
    enum {VISIBLE_UNITS};
    struct Plots {
        Plots(int,int,int){}
        int next(int i){
            while(i<N && (!tiles[i].seen||!tiles[i].troops))++i;
            return i;
        }
    };
    struct Candidates {
        int pos=0;
        Candidates(const CvPlayer&,int,const CvUnit*,const CvPlot*){}
        CvSelectionGroup* next(){return pos<groupCount?&groups[pos++]:nullptr;}
    };
    void missionGroups(int,int type,std::vector<int>& ids){
        for(int i=0;i<groupCount;++i)if(groups[i].mission==type)ids.push_back(i);
    }
}
namespace SmartPath {
    bool enabled=true;
    Dispatch::Index index[2];
    const Dispatch::Index& citiesOf(int o){return index[o];}
    bool use(const CvUnit&){return enabled;}
    bool connected(const CvSelectionGroup&,const CvPlot& p,bool){return p.legal;}
    bool canApproachCoast(const CvSelectionGroup&,const CvPlot& p){return p.legal;}
}
namespace SmartPlots {
    using IDs=std::vector<int>;
    IDs shore;
    const IDs& coast(){return shore;}
    bool regions(){return true;}
}
namespace Support {bool use(int){return true;}}
namespace Staging {
    unsigned revision=1;
    int number(const CvPlot& p){return p.id;}
    struct Order {int head,goal;};
    using Orders=std::map<int,Order>;
    struct Front {int city,goal;bool naval;};
    struct Board {std::vector<Front> fronts; Orders orders;} boards[2];
    bool managed(const CvUnitAI&){return true;}
    CvCity* target(const Front& f,const CvUnitAI&){return tiles[f.goal].city;}
}
struct CvReachablePlotSet {
    // Open map with no detours. Respect the native reachable radius.
    std::vector<int> ids;
    CvPlot* center;
    struct const_iterator {
        std::vector<int>::const_iterator pos;
        CvPlot* plot()const{return tiles+*pos;}
        void operator++(){++pos;}
        bool operator==(const const_iterator& b)const{return pos==b.pos;}
        bool operator!=(const const_iterator& b)const{return pos!=b.pos;}
    };
    CvReachablePlotSet(CvSelectionGroup* g,int,int r=-1):center(g->plot()){if(r>=0)Populate(r);}
    void Populate(int range){
        ids.clear();
        for(auto& p:tiles)
            if(stepDistance(center->getX(),center->getY(),p.getX(),p.getY())<=range)ids.push_back(p.id);
    }
    const_iterator begin()const{return {ids.begin()};}
    const_iterator end()const{return {ids.end()};}
};
#include "UpgradeSearch.inl"
#include "TacticalSearch.inl"
#include "missions.inc"
#include "CvSafetyPruning.h"
const int NUM_DOMAIN_TYPES=DOMAIN_AIR+1;
#include "methods.inc"

CvCity* CvUnitAI::siege(std::multimap<int,targetInfo>& possibleTargets){
    int iMaxPathTurns=MAX_INT,iFlags=0;
    CvCity* pBestCity=nullptr;
#include "siege.inc"
    assert(bVerifiedPathing);
    return pBestCity;
}
CvCity* CvUnitAI::upgrade(int eUnit,int* iSearchValue){
    const bool bSearch=true;
    const int m_eUnitType=0;
#include "upgrade.inc"
    *iSearchValue=iBestValue;
    return pBestCity;
}
int CvUnitAI::air(CvPlot* pPlot,bool bAssault){
    const int eTeam=0;
    int iValue=0;
#include "air.inc"
    return iValue;
}
int CvUnitAI::beaches(){
    const bool bBarbarian=false;
    int count=0;
#include "landing.inc"
            ++count;
        }
    }
    (void)endTurnPlot;
#if !BEFORE
    (void)goal;
#endif
    return count;
}
void report(const char* name,int result,int work){
    std::printf("%s %d %d\n",name,result,work);
}
int main(){
    CvUnitAI u;
    groups[0].head=&u;
    groups[0].start=u.home;
    std::multimap<int,targetInfo> targets;
    for(int i=0;i<N;++i)tiles[i].id=i;
    for(int i=0;i<100;++i){
        CvCity& c=cities[i];
        c.id=i;c.p=&tiles[(i*37+20)%N];c.p->city=&c;c.p->owner=i%2;
        c.mask=1+(i*13)%15;c.p->legal=(i%6)!=0;
        players[i%2].list.push_back(&c);
        SmartPath::index[i%2].add(c.p->id,c.getX(),c.getY());
        targets.insert({i/2,{100-i/2,&c}});
    }
    CvCity* winner=u.siege(targets);
    assert(winner==cities+1);
    report("siege.paths",winner->id,paths);
    paths=0;
    int checksum=0;
    for(int i=0;i<128;++i){
        u.home=&tiles[(i*137)%N];u.domain=i%2?DOMAIN_LAND:DOMAIN_SEA;
        UpgradeSearch routes(i%4 ? &cities[i%100] : nullptr);
        for(int t=0;t<4;++t){
            int score=0;
            CvCity* c=BEFORE ? u.upgrade(t,&score) : routes.choose(u,t,&score);
            assert(c);
            if(!BEFORE){
                const int work=paths;
                int original;
                assert(c==u.upgrade(t,&original) && original==score);
                paths=work;
            }
            checksum+=score+c->id;
        }
    }
    report("upgrade.paths",checksum,paths);
    u.home=tiles+32*W+32;u.domain=DOMAIN_LAND;
    TurnIndexes::groupCount=120;
    for(int i=0;i<120;++i){
        groups[i].id=i;groups[i].start=u.home;groups[i].passenger=&u;
        groups[i].target=cities[0].p;groups[i].mission=i%10;
    }
    paths=0;
    int types[]={1,2,1};
    int total=players[0].AI_unitTargetMissionAIs(&u,types,3,nullptr,3,true);
    int all[]={NO_MISSIONAI,1};
    assert(players[0].AI_unitTargetMissionAIs(&u,all,2,nullptr,-1,false)==396);
    int assault=players[0].AI_cityTargetUnitsByPath(cities,nullptr,3
#if !BEFORE
        ,6
#endif
    );
    assert(assault>6);
    report("missions.paths",total,paths);
    Tactical::releaseJoiners(u);
    assert(groups[MISSIONAI_GROUP].mission==-1 && groups[1].mission==1);
    for(auto& p:tiles){p.turns=1;p.network=p.city?0:p.id%3;}
    assert(u.AI_reachHome(false,8));
    report("home.city-network-checks",destination,connections);
    for(auto& p:tiles)if(p.owner==0)
        assert(Tactical::nearestHome(p,0)==GC.findCity(p.getX(),p.getY(),0,NO_TEAM,true));
    paths=0;
    for(int i=0;i<50;++i){
        int value=0;
        roll=i;
        const CvPlot* best=nullptr;
        for(int j=0;j<200;++j){
            tiles[j].defense=j?j%40:140;
            tiles[j].damage=(!j||j%4)?0:20;
            u.AI_safetyEval(tiles+j,0,2,false,value,&best);
        }
        assert(best==tiles);
    }
    report("safety.paths",50,paths);
    // Compare each upper bound with the exhaustive policy at a fixed roll.
    for(int i=0;i<5000;++i){
        CvPlot* p=tiles+i%200;
        p->turns=i%5;p->defense=i%170-20;p->damage=i%3?0:i%96;
        int value=i%160, expected=value;
        const CvPlot *best=nullptr,*reference=nullptr;
        roll=i%50;
        SmartPath::enabled=false;
        u.AI_safetyEval(p,i%2,3,i%7==0,expected,&reference);
        SmartPath::enabled=true;
        u.AI_safetyEval(p,i%2,3,i%7==0,value,&best);
        assert(value==expected && best==reference);
    }
    for(auto& p:tiles){p.troops=0;p.legal=true;p.owner=0;}
    tiles[u.home->id+2].troops=1;
    visits=0;
    assert(u.AI_protect(35,8));
    report("protect.candidates",destination,visits);
    visits=0;
    assert(u.AI_seaAreaAttack());
    report("navy.candidates",destination,visits);
    CvUnitAI other;
    other.id=3;
    groups[3].head=&other;
    groups[3].start=tiles+destination;
    assert(Tactical::respond(other,tiles+destination,tiles+destination));
    assert(Tactical::covered(u,tiles[destination],1));
    assert(!Tactical::covered(u,tiles[destination],4));
    ++turn;
    assert(!Tactical::covered(u,tiles[destination],1));
    for(int i=0;i<N;i+=32){
        SmartPlots::shore.push_back(i);tiles[i].coastal=true;tiles[i].owner=(i/32)%2;
    }
    visits=0;
    int beaches=u.beaches();
    report("landing.candidates",beaches,visits);
    Staging::boards[0].fronts.push_back({u.home->id,cities[1].p->id,true});
    assert(Tactical::landingGoal(u)==cities+1);
    assert(Tactical::landingTurns(u.home,u.home+4,2,true)==2);
    for(auto& p:tiles){
        p.sea=p.id%4==0;p.owner=p.id%17==0?1:p.id%3==0?-1:0;
        p.troops=(p.id%19==0);
    }
    // A cache miss visits the rectangle. A hit visits only the live plots.
    airChecks=0;checksum=0;
    for(int i=0;i<48;++i){
        if(i==16){u.home->seen=false;++TurnIndexes::generation;}
        if(i==32){u.home->troops=1;u.home->seen=true;++TurnIndexes::generation;}
        checksum+=u.air(u.home,i%2);
    }
    report("air.plot-checks",checksum,airChecks);
    // Check live visibility, occupancy, team changes and the uncached path.
    for(int i=0;i<64;++i){
        CvPlot& p=tiles[u.home->id+i%8+W*(i%6)];
        p.owner=i%3-1;p.troops=i%4;p.seen=i%5!=0;
        ++TurnIndexes::generation;
        TurnIndexes::mapEnabled=true;
        int score=u.air(u.home,i%2);
        assert(score==u.air(u.home,i%2));
        TurnIndexes::mapEnabled=false;
        assert(score==u.air(u.home,i%2));
    }
    for(auto& p:tiles){p.troops=0;p.owner=0;}
    tiles[u.home->id+2].troops=1;
    SmartPath::enabled=false;
    assert(u.AI_protect(35,8));
    assert(u.AI_seaAreaAttack());
}
