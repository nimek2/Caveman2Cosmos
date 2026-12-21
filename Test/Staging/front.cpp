#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#include <vector>
#include <map>
#include <set>
#include "UnitWork.h"
#define PROFILE_FUNC()
#define PROFILE(x)
#define OutputDebugString(x)
#define foreach_(decl,range) for(decl:range)
#define MAX_INT INT_MAX
using TeamTypes=int;
using PlayerTypes=int;
using UnitAITypes=int;
enum {NO_TEAM=-1, NO_INDEX=-1, MAX_TEAMS=3, MAX_PC_PLAYERS=3,
    AREAAI_ASSAULT, AREAAI_ASSAULT_MASSING, PUF_isAvailableUnitAITypeGroupie,
    PUF_isUnitAIType, UNITAI_ATTACK_CITY, UNITAI_ASSAULT_SEA, UNITAI_ESCORT_SEA,
    GAMEOPTION_COMBAT_SIZE_MATTERS, MISSIONAI_PICKUP, MOVE_IGNORE_DANGER,
    MISSION_SKIP, MISSION_MOVE_TO, MISSIONAI_GROUP, UNITAI_COLLATERAL, UNITAI_ATTACK, UNITAI_COUNTER, UNITAI_HEALER,
    UNITAI_SEE_INVISIBLE, UNITAI_PARADROP, AREAAI_ASSAULT_ASSIST, MOVE_NO_ENEMY_TERRITORY,
    NO_MISSIONAI, DOMAIN_SEA, DOMAIN_LAND};
int stepDistance(int a,int,int b,int){return abs(a-b);}
int paths=0,floods=0,valuations=0,offset=0,scans=0;
struct CvArea {int mode=0;int id=0;int getID()const{return id;}int getAreaAIType(int)const{return mode;}} land, island{0,1}, ocean{0,2};
struct CvCity;
struct CvPlot {
    int x=0, owner=0;
    CvArea* region=&land;
    CvCity* city=nullptr;
    bool coast=false;
    bool isWater()const{return region==&ocean;}
    int getArea()const{return region->id;}
    CvArea* waterArea()const{return coast?&ocean:nullptr;}
    CvCity* getPlotCity()const{return city;}
    int getOwner()const{return owner;}
    int getX()const{return x;}
    int getY()const{return 0;}
    int plotCount(int,int,int,void*,int)const{return 0;}
} tiles[80];
struct CvCity {
    int x;
    bool known=true;
    int getTeam()const{return getOwner();}
    int getPopulation()const{return 5;}
    int getOwner()const{return plot()->owner;}
    bool isRevealed(int,bool)const{return known;}
    int getX()const{return x;} int getY()const{return 0;}
    CvPlot* plot()const{return tiles+x;}
    CvArea* area()const{return plot()->region;}
    CvArea* waterArea()const{return plot()->waterArea();}
    int AI_cityThreat(int){++valuations;return 100;}
    bool isVisible(int,bool)const{return false;}
};
struct CvTeam {
    bool war=false;
    bool isAtWar(int i)const{return war&&i==1;}
    bool AI_isSneakAttackReady(int)const{return false;}
    bool isAlive()const{return true;}
    bool AI_isSneakAttackPreparing(int i)const{return i==1 || (i==2 && war);}
    bool AI_isWaterAreaRelevant(CvArea*)const{return true;}
} team;
#define GET_TEAM(x) ::team
struct Game {
    int turn=0;
    int getGameTurn()const{return turn;}
    Game& getWorldInfo(int){return *this;}
    int getWorldSize()const{return 0;}
    int getOceanMinAreaSize()const{return 0;}
    int getNumCultureLevelInfos()const{return 0;}
    Game& getMap(){return *this;}
    int plotNum(int x,int)const{return x;}
    CvArea* findBiggestArea(bool)const{++scans;return &ocean;}
    CvPlot* plotByIndex(int i){return &tiles[i];}
    Game& getGame(){return *this;}
    bool isOption(int)const{return false;}
} GC;
struct CvUnitAI;
struct CvSelectionGroup {
    int id=1,army=-1,goal=-1;
    int n=1,queue=0;
    bool cargo=false,guard=false;
    int getLengthMissionQueue()const{return queue;}
    bool hasCargo()const{return cargo;}
    int AI_getMissionAIType()const{return NO_MISSIONAI;}
    CvUnitAI* AI_getMissionAIUnit()const{return nullptr;}
    bool AI_isCityGarrison(CvCity*)const{return guard;}
    int getNumUnits()const{return n;}
    int movesLeft()const{return 1;}
    bool isBusy()const{return false;}
    bool isCargoBusy()const{return false;}
    bool canAllMove()const{return true;}
    CvUnitAI* head=nullptr;
    int getID()const{return id;}
    int getArmyID()const{return army;}
    void setArmyID(int a){army=a;}
    CvUnitAI* getHeadUnit()const{return head;}
    void pushMission(int){goal=0;}
    bool pushMissionInternal(int,int x,int,int,bool,bool,int,CvPlot*){goal=x;return true;}
};
struct CvArmy {
    std::vector<int> m_groupIDs;
    int m_iID=42,m_iLeaderGroupID=9;
    int getOwner()const{return 0;}
    CvSelectionGroup* getLeader()const;
    void setLeader(CvSelectionGroup*);
    void disband();
    void addGroup(CvSelectionGroup*);
    void removeGroup(CvSelectionGroup*);
};
struct CvPlayerAI {
    int team=0;
    bool danger=false;
    int getID()const{return team;}
    bool isAlive()const{return true;}
    int getTeam()const{return team;}
    bool isAliveAndTeam(int other)const{return other==team;}
    int getCurrentEra()const{return 1;}
    bool AI_isDoVictoryStrategy(int)const{return false;}
    int pressure=0;
    bool isNPC()const{return false;}
    bool isHumanPlayer(bool)const{return false;}
    int AI_getPlotDanger(CvPlot*,int,bool)const{return pressure;}
    bool AI_getAnyPlotDanger(CvPlot*,int)const{return danger;}
    std::vector<CvSelectionGroup*> units;
    const std::vector<CvSelectionGroup*>& groups()const{return units;}
    CvSelectionGroup* getSelectionGroup(int id)const{
        for(auto* g:units)if(g->id==id)return g;
        return nullptr;
    }
    std::vector<CvCity*> towns;
    const std::vector<CvCity*>& cities()const{return towns;}
    int AI_plotTargetMissionAIs(CvPlot*,int)const{return 0;}
    int AI_plotTargetMissionAIsinCargoVolume(CvPlot*,int)const{return 0;}
} players[3];
using CvPlayer=CvPlayerAI;
#define GET_PLAYER(x) players[x]
CvPlayerAI& player=players[0];
CvSelectionGroup* CvArmy::getLeader()const{return player.getSelectionGroup(m_iLeaderGroupID);}
#include "army.inc"
enum {MAX_PLAYERS=3, DEFAULT_PLAYER_CLOSENESS=1, AI_VICTORY_CULTURE3, COMMERCE_CULTURE};
struct CvCityAI : CvCity {
    int m_iCityThreat=-1,m_iCityThreatModifier=0;
    int AI_cityThreat(int,int*);
    int evaluateDanger()const{return 90;}
    int AI_playerCloseness(int,int)const{return 20;}
    int getPlayerDangerPercentage(int,int& mod)const{mod=7;return 100;}
    bool isCoastal(int)const{return false;}
    int getNumActiveWorldWonders()const{return 0;}
    int getTotalCommerceRateModifier(int)const{return 0;}
    int getCultureLevel()const{return 0;}
    int getRevolutionIndex()const{return 0;}
};
namespace Garrison {bool enabled=false;}
#include "threat.inc"
struct CvReachablePlotSet {
    CvReachablePlotSet(CvSelectionGroup*,int,int range){if(range!=-1)++floods;}
    struct const_iterator {
        int dist;
        bool operator==(const_iterator b)const{return dist==b.dist;}
        bool operator!=(const_iterator b)const{return dist!=b.dist;}
        int stepDistance()const{return dist;}
    };
    const_iterator find(CvPlot* p)const{return {p->x};}
    const_iterator end()const{return {-1};}
};
struct CvUnitAI {
    int m_iX=0,m_iY=0,ai=UNITAI_ATTACK_CITY,domain=DOMAIN_LAND,fail=-1;
    bool danger=false,contract=false;
    int getX()const{return m_iX;}
    int getY()const{return m_iY;}
    int getID()const{return group.id+100;}
    int getDomainType()const{return domain;}
    int AI_getUnitAIType()const{return ai;}
    bool isGroupHead()const{return true;}
    bool isDelayedDeath()const{return false;}
    bool isCargo()const{return false;}
    bool isAutomated()const{return false;}
    bool AI_isAwaitingContract()const{return contract;}
    CvSelectionGroup* getGroup()const{return const_cast<CvSelectionGroup*>(&group);}
    CvPlot* step=nullptr;
    CvSelectionGroup group;
    CvUnitAI(){group.head=this;}
    int getOwner()const{return 0;}
    int getTeam()const{return 0;}
    int baseMoves()const{return 1;}
    CvSelectionGroup* getGroup(){return &group;}
    CvPlot* plot()const{return tiles+m_iX;}
    CvArea* area()const{return plot()->region;}
    bool isNPC()const{return false;}
    bool atPlot(CvPlot* p)const{return p==plot();}
    bool exposedToDanger(CvPlot*,int)const{return danger;}
    CvPlot* getPathEndTurnPlot()const{return step;}
    bool generatePath(CvPlot* p,int,bool,int* turns,int limit){
        ++paths;step=p;*turns=std::max(0,abs(p->x-m_iX)-offset);return p->x!=fail && *turns<=limit;
    }
    bool AI_moveToStagingCity();
};
using CvUnit=CvUnitAI;
namespace TurnIndexes {
    bool mapEnabled=true;
    int epoch=1;
    int stamp(int,int,int,int){return epoch;}
}
namespace Support {bool enabled=true;bool use(int){return enabled;}}
namespace SmartPath {
    bool enabled=true;
    bool use(const CvUnit&){return enabled;}
    int component(const CvPlot& p,bool sea){return sea?2:p.getArea();}
    bool connected(const CvSelectionGroup& g,const CvPlot& p){
        return g.head->domain==DOMAIN_SEA || g.head->area()==p.region;
    }
}
namespace AIPlans {bool enabled=true;}
namespace UnitWork {void stalled(int,int){}}
#include "Staging.inl"
#include "selector.inc"

int main(){
    players[1].team=1; players[2].team=2;
    CvCityAI defense;
    defense.x=0;
    int modifier=0;
    assert(defense.AI_cityThreat(NO_TEAM,&modifier)==90 && modifier==0);
    assert(defense.AI_cityThreat(1,&modifier)==20 && modifier==7);
    const int general=defense.AI_cityThreat(NO_TEAM,&modifier);
    printf("general threat after an enemy query: %d (modifier %d)\n",general,modifier);
#ifdef BEFORE
    assert(general==20 && modifier==7);
#else
    assert(general==90 && modifier==0);
#endif
#ifndef BEFORE
    int errors=0;
    for(int on=0;on<2;++on) for(int pressure=-50;pressure<=50;++pressure){
        Garrison::enabled=on;
        player.pressure=pressure;
        defense.m_iCityThreat=-1;
        const int expected=2*(on?std::max(0,pressure):pressure);
        errors+=defense.AI_cityThreat(1,&modifier)!=20+expected;
        errors+=defense.AI_cityThreat(NO_TEAM,&modifier)!=90+expected;
    }
    printf("PF18 pressure mismatches %d/404\n",errors);
#ifdef PF17_PRESSURE
    assert(errors==100);
#else
    assert(!errors);
#endif
    player.pressure=0;
    Garrison::enabled=false;
#endif
    CvCity cities[12];
    for(int i=0;i<80;++i)tiles[i].x=i;
    for(int i=0;i<12;++i){
        cities[i].x=i+1;tiles[i+1].city=cities+i;player.towns.push_back(cities+i);
    }
    CvUnitAI u;
    for(offset=0;offset<=1;++offset){
        CvArmy a;
        Staging::reset();
        paths=floods=valuations=0;
        for(int i=0;i<100;++i){
            assert(u.AI_moveToStagingCity());
            a.addGroup(&u.group);
        }
#ifdef BEFORE
        const char* label="before";
        assert(paths==1200-offset*100 && floods==100 && valuations==1200 && a.m_groupIDs.size()==100);
        assert(u.group.goal==1+offset);
#else
        const char* label="after";
        assert(paths==100 && !floods && valuations==12 && a.m_groupIDs.size()==1 && u.group.goal==1);
#endif
        printf("%s offset=%d 100 searches x 12 cities: paths=%d full requests=%d valuations=%d entries=%zu goal=%d\n",
            label,offset,paths,floods,valuations,a.m_groupIDs.size(),u.group.goal);
    }
#ifndef BEFORE
    using namespace Staging;
    CvArmy a,other;
    other.m_iID=87;
    a.addGroup(&u.group);
    other.addGroup(&u.group);
    other.removeGroup(&u.group);
    assert(other.m_groupIDs.empty() && u.group.army==42);
    a.m_groupIDs.push_back(1);
    a.removeGroup(&u.group);
    assert(a.m_groupIDs.empty() && u.group.army==-1);
    CvUnitAI leader;
    leader.group.id=9;
    player.units={&leader.group,&u.group};
    leader.group.army=42;
    a.addGroup(&u.group);
    a.setLeader(&u.group);
    assert(leader.group.army==-1 && u.group.army==42 && a.m_groupIDs.empty());
    other.setLeader(&u.group);
    assert(other.m_iLeaderGroupID==9);
    a.disband();
    assert(u.group.army==-1 && leader.group.army==-1 && a.m_iLeaderGroupID==-1);

    ++TurnIndexes::epoch;
    assert(threat(cities[0],1)==100 && valuations==13);
    assert(threat(cities[0],2)==100 && valuations==14);
    Support::enabled=SmartPath::enabled=TurnIndexes::mapEnabled=false;
    offset=0;
    paths=floods=0;
    assert(u.AI_moveToStagingCity() && paths==12 && floods==1);
    Support::enabled=SmartPath::enabled=TurnIndexes::mapEnabled=true;
    u.fail=1;
    assert(u.AI_moveToStagingCity() && u.group.goal==2);
    u.fail=-1;

    CvCity goal{15};
    tiles[15].city=&goal;
    tiles[15].owner=1;
    players[1].team=1;
    players[1].towns={&goal};
    CvUnitAI crowds[100];
    player.units.clear();
    for(int i=0;i<100;++i){
        crowds[i].group.id=i+10;crowds[i].m_iX=5;
        player.units.push_back(&crowds[i].group);
    }
    paths=floods=valuations=0;
    reset();prepare(player);
    assert(!paths && boards[0].orders.size()==8);
    int served=0;
    for(auto& group:crowds)served+=group.AI_moveToStagingCity();
    assert(served==8 && paths==8 && valuations==12 && !floods);
    printf("shared front: 100 groups, 8 open positions, paths=%d valuations=%d accepted=%d\n",paths,valuations,served);
    reset();
    CvUnitAI far,guard,stuck,waiting;
    u.m_iX=10;
    far.m_iX=6;far.group.id=2;far.group.n=8;
    guard.group.id=3;guard.group.guard=true;guard.m_iX=12;
    stuck.group.id=4;stuck.m_iX=13;tiles[13].region=&island;
    waiting.group.id=5;waiting.m_iX=12;waiting.group.n=2;
    player.units={&far.group,&guard.group,&stuck.group,&u.group,&waiting.group};
    Board& board=boards[0];
    paths=0;
    prepare(player);
    assert(!paths && board.fronts.size()==1 && board.fronts[0].city==12);
    assert(board.orders.size()==3 && !board.orders.count(3) && !board.orders.count(4));
    assert(!serve(stuck) && !serve(guard) && !paths);
    assert(serve(u) && paths==1 && u.group.goal==12);
    u.m_iX=11;
    assert(serve(waiting) && objective(waiting)==&goal);
    ++GC.turn; beginRound(); prepare(player);
    assert(board.orders.at(1).since==0 && !serve(waiting));
    assert(serve(u));
    ++GC.turn; beginRound(); prepare(player);
    assert(board.blocked.count(1) && !serve(u));
    reset();
    player.units={&u.group};
    prepare(player);
    u.fail=12;paths=0;
    {
        UnitWork::Frame decision(nullptr,&u,false,nullptr);
        assert(!serve(u) && !u.AI_moveToStagingCity() && paths==1 && board.orders.empty());
    }
    assert(!serve(u) && paths==1);
    reset();prepare(player);
    u.fail=-1;
    u.danger=true;
    assert(!serve(u) && board.orders.empty());
    u.danger=false;
    reset();prepare(player);
    u.contract=true;
    assert(!serve(u));
    u.contract=false;
    tiles[12].owner=2;
    assert(!serve(u));
    tiles[12].owner=0;
    goal.known=false;
    assert(!serve(u));
    goal.known=true;
    changed();
    assert(!managed(u));
    // Two fronts. On losing the closest staging city, choose the other
    // without spending a path on the captured city. Test without components.
    SmartPath::enabled=TurnIndexes::mapEnabled=false;
    CvCity west{0};
    tiles[0].city=&west;tiles[0].owner=2;
    players[2].towns={&west};team.war=true;
    u.m_iX=4;
    prepare(player);
    assert(board.fronts.size()==2 && board.orders.at(1).city==1);
    tiles[1].owner=2;
    paths=0;
    assert(serve(u) && u.group.goal==12 && paths==1);
    tiles[1].owner=0;
    players[2].towns.clear();team.war=false;
    SmartPath::enabled=TurnIndexes::mapEnabled=true;
    reset();
    land.mode=AREAAI_ASSAULT;
    tiles[15].region=&island;
    tiles[12].coast=tiles[15].coast=true;
    assert(port(cities[11],0) && port(cities[11],0) && scans==1);
    changed();
    assert(port(cities[11],0) && scans==2);
    CvUnitAI force[7];
    int roles[]={UNITAI_ATTACK_CITY,UNITAI_COLLATERAL,UNITAI_ATTACK,UNITAI_HEALER,
        UNITAI_SEE_INVISIBLE,UNITAI_ASSAULT_SEA,UNITAI_ESCORT_SEA};
    player.units.clear();
    for(int i=0;i<7;++i){
        force[i].group.id=10+i;force[i].ai=roles[i];force[i].m_iX=8;
        if(i>=5)force[i].domain=DOMAIN_SEA;
        player.units.push_back(&force[i].group);
    }
    prepare(player);
    assert(board.fronts.size()==1 && board.fronts[0].naval && board.orders.size()==7);
    for(auto& member:force)assert(serve(member) && member.group.goal==12);
    AIPlans::enabled=false;
    ++GC.turn;
    force[0].m_iX=9;
    force[5].group.cargo=true;
    beginRound();prepare(player);
    assert(!board.orders.count(15) && board.orders.at(10).since==GC.turn);
    Support::enabled=false;
    beginRound();
    assert(board.orders.empty() && !managed(u));
    puts("PASS membership, threat, fallback, distance, island, timeout, stale orders, ports and seven roles");
#endif
}
