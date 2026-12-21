#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <map>
#include <random>
#include "TravelCache.h"

#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define FAssert(x) assert(x)
#define FAssertMsg(x,msg) assert(x)
#define foreach_(decl,range) for (decl : range)
#define GET_PLAYER(i) player
#define GET_TEAM(i) ::team
namespace stdext { template<class K,class V> using hash_map = std::map<K,V>; }
enum { W=147, H=94, MAX_TEAMS=51, NO_PLAYER=-1, NO_FEATURE=-1, NO_TERRAIN=-1,
       DOMAIN_LAND, DOMAIN_SEA, DOMAIN_AIR, DOMAIN_IMMOBILE, MISSION_MOVE_TO,
       MISSIONAI_BLOCKADE, MISSIONAI_PILLAGE, MISSIONAI_CLAIM_TERRITORY };
enum { MOVE_IGNORE_DANGER=1, MOVE_SAFE_TERRITORY=2, MOVE_NO_ENEMY_TERRITORY=4,
       MOVE_OUR_TERRITORY=8, MOVE_NO_LAND_UNITS_ACROSS_WATER=16, MOVE_AVOID_ENEMY_UNITS=32,
       MOVE_WITH_CAUTION=64, MOVE_HEAL_AS_NEEDED25=128, MOVE_RECONSIDER_ON_LEAVING_OWNED=256,
       MOVE_THROUGH_ENEMY=512 };
using RouteTypes = int;
constexpr int NO_ROUTE=-1;
using MissionAITypes = int;
struct MissionData { int eMissionType=MISSION_MOVE_TO, iPushTurn=1; };
template<class T> struct CLLNode { T m_data; };
int stepDistance(int a,int b,int x,int y) {
    return std::max(std::min(abs(a-x), W-abs(a-x)), abs(b-y));
}
int reads=0;
struct CvRouteInfo {
    int value;
    int getMovementCost() const { ++reads; return value; }
    int getFlatMovementCost() const { return value/2; }
};
struct CvUnit {
    int id=7, profile=1, moves=2, damage=0, domain=DOMAIN_LAND, discount=0;
    bool cargo=false, loaded=false, human=false;
    int getID() const { return id; }
    int getOwner() const { return 0; }
    int getMovementCharacteristicsHash() const { return profile; }
    int maxMoves() const { return moves*120; }
    int baseMoves() const { return moves; }
    int getDamagePercent() const { return damage; }
    bool isCargo() const { return cargo; }
    bool hasCargo() const { return loaded; }
    bool isHuman() const { return human; }
    bool flatMovementCost() const { return profile & 128; }
    int getDomainType() const { return domain; }
    int getTeam() const { return 1; }
    bool ignoreTerrainCost() const { return profile & 1; }
    bool isFeatureDoubleMove(int) const { return profile & 2; }
    bool isTerrainDoubleMove(int) const { return profile & 4; }
    bool isHillsDoubleMove() const { return profile & 8; }
    bool isRiverMoveIgnore() const { return profile & 16; }
    int getExtraMoveDiscount() const { return discount; }
};
namespace SmartPath {
    bool enabled=true;
    bool use(const CvUnit& u) { return !u.human && !u.cargo; }
}
struct Team {
    bool bridge=false, fast=false;
    int change=0;
    bool isBridgeBuilding() const { return bridge; }
    bool isMoveFastPeaks() const { return fast; }
    int getRouteChange(int route) const { return route*change; }
} team;
struct CvSelectionGroup;
std::map<int,int> legacy;
auto m_resultHashMap=&legacy;
struct CvPlot {
    int index=0, route=-1, terrain=0, feature=-1, damage=0;
    bool enemy=false, danger=false, revealed=true, valid=true, river=false, hills=false, peak=false;
    static void NextCachePathEpoch() {}
    int getX() const { return index%W; }
    int getY() const { return index/W; }
    int getOwner() const { return NO_PLAYER; }
    int getMovementCharacteristicsHash() const { return 1; }
    bool isVisibleEnemyUnit(int) const { return enemy; }
    bool isRevealed(int,bool) const { return revealed; }
    bool isValidDomainForLocation(const CvUnit&) const { return valid; }
    bool isValidDomainForAction(const CvUnit&) const { return valid; }
    bool isRiverCrossing(int) const { return river; }
    bool isValidRoute(const CvUnit*) const { return route>=0; }
    int getRouteType() const { return route; }
    int getRoadRouteType() const { return route; }
    int getRailRouteType() const { return NO_ROUTE; }
    int routeMovementCost(const CvUnit*,const CvPlot*)const;
    int getFeatureType() const { return feature; }
    int getTerrainType() const { return terrain; }
    int getTotalTurnDamage(const CvSelectionGroup*) const { return damage; }
    bool isAsPeak() const { return peak; }
    bool isHills() const { return hills; }
    int movementCost(const CvUnit*,const CvPlot*) const;
} tiles[W*H];
int directionXY(const CvPlot*,const CvPlot*) { return 0; }
struct Player {
    int getZobristValue() const { return 12; }
    bool AI_getAnyPlotDanger(const CvPlot* p) const { return p->danger; }
} player;
struct Globals {
    int turn=1, denominator=120;
    Globals& getGame() { return *this; }
    Globals& getMap() { return *this; }
    int getGameTurn() const { return turn; }
    int getGridWidth() const { return W; }
    int getGridHeight() const { return H; }
    int plotNum(int x,int y) const { return y*W+x; }
    CvPlot* plotByIndex(int i) { assert(i>=0 && i<W*H); return tiles+i; }
    CvPlot* plot(int x,int y) { return plotByIndex(plotNum(x,y)); }
    int getMOVE_DENOMINATOR() const { return denominator; }
    int getHILLS_EXTRA_MOVEMENT() const { return 2; }
    int getRIVER_EXTRA_MOVEMENT() const { return 1; }
    int getPEAK_EXTRA_MOVEMENT() const { return 2; }
    CvRouteInfo getRouteInfo(int i) const { return {30+5*i}; }
    CvRouteInfo getTerrainInfo(int i) const { return {1+i}; }
    CvRouteInfo getFeatureInfo(int i) const { return {2+i}; }
} GC;

struct CvPathGenerator {
    int m_iFlags=0, m_iTurn=0, resets=0, m_pathOwner=-1, m_pathGroupID=-1;
    uint32_t m_currentGroupMembershipChecksum=0;
    bool groupMatches(const CvSelectionGroup*,int,uint32_t&);
    void reset() { ++resets; }
};
struct CvPath {
    std::vector<CvPlot*> data;
    struct const_iterator {
        std::vector<CvPlot*>::const_iterator it;
        CvPlot* plot() const { return *it; }
        bool operator!=(const const_iterator& o) const { return it!=o.it; }
        void operator++() { ++it; }
    };
    const_iterator begin() const { return {data.begin()}; }
    const_iterator end() const { return {data.end()}; }
};
bool war=false, blocked=false;
bool NewPathDestValid(const CvSelectionGroup*,int,int,int,bool& out) { out=war; return true; }
bool NewPathValidFunc(const CvSelectionGroup*,int,int,int,int,int,bool,bool,int,bool&) { return !blocked; }
bool moveToValid(const CvSelectionGroup*,const CvPlot*,int) { return !blocked; }
struct CvSelectionGroup {
    CvUnit unit;
    CvPlot* pos=tiles;
    CvPath path;
    CvPathGenerator generator;
    CLLNode<MissionData> order;
    int calls=0, owner=1, id=1, mission=0;
    bool fail=false, amphib=false, enter=true, shortcut=false;
    int getOwner() const { return owner; }
    int getHeadTeam() const { return 1; }
    int getID() const { return id; }
    int getNumUnits() const { return 1; }
    std::vector<const CvUnit*> units() const { return {&unit}; }
    CvUnit* getHeadUnit() { return &unit; }
    int getDomainType() const { return unit.domain; }
    int AI_getMissionAIType() const { return mission; }
    CvPlot* plot() const { return pos; }
    bool at(int x,int y) const { return pos==GC.plot(x,y); }
    bool isBusy() const { return false; }
    bool canAllMove() const { return true; }
    bool canEnterOrAttackPlot(CvPlot*) const { return enter; }
    bool canEnterPlot(CvPlot*) const { return enter; }
    bool groupAmphibMove(CvPlot*,int) const { return false; }
    bool groupDeclareWar(CvPlot*,bool) const { return false; }
    bool isAmphibPlot(CvPlot*) const { return amphib; }
    void groupMove(CvPlot* to,bool,CvUnit*,bool) { pos=to; }
    const CLLNode<MissionData>* headMissionQueueNode() const { return &order; }
    CvPathGenerator* getPathGenerator() { return &generator; }
    const CvPath& getPath() const { return path; }
    CvPlot* getPathFirstPlot() { return path.data.at(1); }
    bool generatePath(CvPlot* start,CvPlot* goal,int) {
        ++calls;
        if (fail) return false;
        assert(start<goal);
        path.data.clear();
        for (; start<=goal; ++start) path.data.push_back(start);
        if (shortcut) path.data[1]+=W;
        return true;
    }
    bool groupPathTo(int,int,int);
    bool step(int flags=0,int x=12) { return groupPathTo(x,0,flags); }
};
#include "TravelCache.inl"
using CvTeam=Team;
#include "methods.inc"

void missions() {
    CvSelectionGroup off, on;
    for (int turn=1; turn<=4; ++turn) {
        GC.turn=turn;
        SmartPath::enabled=false;
        assert(off.step());
        SmartPath::enabled=true;
        assert(on.step() && on.pos==off.pos);
    }
    assert(off.calls==4 && on.calls==1);
    ++GC.turn;
    assert(on.step() && on.calls==2);
    for (int scenario=0; scenario<25; ++scenario) {
        TravelCache::reset();
        CvSelectionGroup g;
        if (scenario==0) g.unit.domain=DOMAIN_SEA;
        if (scenario==1) g.unit.human=true;
        if (scenario==2) g.unit.loaded=true;
        if (scenario==3) g.amphib=true;
        if (scenario==4) g.order.m_data.eMissionType=-1;
        int flags=scenario==5 ? MOVE_THROUGH_ENEMY : 0;
        int x=scenario==6 ? 66 : 12;
        assert(g.step(flags,x));
        ++GC.turn;
        switch (scenario) {
            case 0: TravelCache::changed(tiles[70*W+75]); TravelCache::teamChanged(2); break;
            case 7: g.shortcut=true; TravelCache::changed(tiles[W*5+6]); break; // off-path shortcut
            case 8: TravelCache::changed(tiles[W-1]); break; // wrapped sector
            case 9: TravelCache::teamChanged(1); break;
            case 10: TravelCache::diplomacy(); break;
            case 11: tiles[9].enemy=true; break;
            case 12: tiles[2].danger=true; break;
            case 13: tiles[2].damage=2; break;
            case 14: tiles[3].revealed=false; break;
            case 15: g.unit.damage=1; break;
            case 16: g.unit.id=3; break;
            case 17: g.pos=tiles+4; break;
            case 18: ++g.order.m_data.iPushTurn; break;
            case 19: flags=MOVE_SAFE_TERRITORY; break;
            case 20: war=true; break;
            case 21: blocked=true; g.fail=true; break;
            case 22: g.enter=false; break;
            case 23: TravelCache::reset(); break;
            case 24: ++g.mission; break;
        }
        const bool moved=g.step(flags,x);
        assert(moved==(scenario!=21 && scenario!=22));
        assert(g.calls==((scenario==0 || scenario==22) ? 1 : 2));
        if (scenario==7) assert(g.pos==tiles+W+2);
        if (scenario==21 || scenario==22) assert(g.pos==tiles+1);
        if (scenario>=7 && scenario<=17) assert(g.generator.resets==1);
        war=blocked=tiles[9].enemy=tiles[2].danger=false;
        tiles[2].damage=0;
        tiles[3].revealed=true;
    }
    TravelCache::reset();
    CvSelectionGroup g;
    assert(g.step());
    tiles[2].danger=true;
    assert(g.step() && g.calls==2); // even within one turn
    tiles[2].danger=false;
    assert(g.step() && g.calls==2);
    uint32_t sum=0;
    auto& gen=g.generator;
    assert(!gen.groupMatches(&g,0,sum) && sum);
    gen.m_currentGroupMembershipChecksum=sum;
    gen.m_iTurn=GC.turn;
    gen.m_pathOwner=g.owner;
    gen.m_pathGroupID=g.id;
    assert(gen.groupMatches(&g,0,sum));
    sum=0;
    assert(!gen.groupMatches(&g,1,sum) && sum==gen.m_currentGroupMembershipChecksum);
    ++g.unit.profile;
    assert(!gen.groupMatches(&g,0,sum));
    --g.unit.profile;
    ++g.id;
    assert(!gen.groupMatches(&g,0,sum));
    --g.id;
    ++g.owner;
    assert(!gen.groupMatches(&g,0,sum));
}

void movement() {
    CvPlot a,b;
    CvUnit u;
    u.profile=0;
    TravelCache::reset();
    const int cost=b.movementCost(&u,&a);
    assert(reads>0);
    reads=0;
    ++GC.turn;
    ++u.id;
    assert(b.movementCost(&u,&a)==cost && reads==0);
    std::mt19937 rand(4242);
    for (int i=0;i<30000;++i) {
        u.profile=rand()%32;
        u.moves=1+rand()%4;
        u.discount=rand()%3;
        u.human=i%17==0;
        u.domain=i%2;
        a.river=rand()%2;
        team.bridge=rand()%2;
        team.fast=rand()%2;
        team.change=int(rand()%7)-3;
        a.route=int(rand()%4)-1;
        b.route=int(rand()%4)-1;
        a.valid=i%27!=0;
        b.valid=i%21!=0;
        b.revealed=i%5!=0;
        b.hills=rand()%2;
        b.peak=rand()%2;
        b.terrain=rand()%4;
        b.feature=int(rand()%4)-1;
        GC.denominator=i%3 ? 120 : 180;
        legacy.clear();
        SmartPath::enabled=false;
        const int reference=b.movementCost(&u,&a);
        SmartPath::enabled=true;
        assert(reference==b.movementCost(&u,&a));
        ++GC.turn;
        assert(reference==b.movementCost(&u,&a));
    }
    assert(TravelCache::costs.size()==2048);
    TravelCache::reset();
    assert(TravelCache::costs.empty() && TravelCache::routes.empty());
}
int main() {
    for (int i=0;i<W*H;++i) tiles[i].index=i;
    missions();
    movement();
    puts("PASS 4 turns 4/1 path requests, 25 route cases, group checksums and 30000 movement comparisons");
}
