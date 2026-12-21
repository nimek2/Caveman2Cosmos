
"""Exercise the actual upgrade-city selector, including its hard land limit."""
from NativeRegression import ROOT, function, compile_and_run

source = (ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
selector = function(source, 'CvCity* CvUnit::getUpgradeCity(UnitTypes')
fixture = r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <vector>
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define AI_PERF_SCOPE(scope)
#define AI_PERF_COUNT(counter, amount)
#define foreach_(item, list) for (size_t i=0; i<(list).size(); ++i) for (bool once=true; once; once=false) for (item=(list)[i]; once; once=false)
typedef int UnitTypes; typedef int TeamTypes;
enum { NO_UNIT=-1, NO_SPECIALUNIT=-1, NO_DOMAIN=-1, NO_PLAYER=-1, DOMAIN_LAND, DOMAIN_SEA, DOMAIN_AIR };
enum { MAX_PLAYERS=1, GAMEOPTION_COMBAT_SIZE_MATTERS };
struct CvUnit;
struct CvPlot {
    int x, y, optimisticTurns, exactTurns, searches;
    bool connected;
    const std::vector<const CvUnit*>& units() const {
        static std::vector<const CvUnit*> occupants;
        return occupants;
    }
};
struct CvCity {
    CvPlot tile;
    bool eligible;
    CvPlot* plot() { return &tile; }
    int getX() const { return tile.x; }
    int getY() const { return tile.y; }
    bool canTrain(int,bool,bool,bool,bool,bool,int) const { return eligible; }
};
struct CvUnitInfo {
    int getSMCargoSpace() const { return 0; }
    int getCargoSpace() const { return 0; }
    int getSpecialCargo() const { return NO_SPECIALUNIT; }
    int getDomainCargo() const { return NO_DOMAIN; }
};
struct Game { bool isOption(int) const { return false; } };
struct Map {
    CvCity* findCity(int,int,int,int,bool,bool) { return NULL; }
};
struct Globals {
    Game game;
    Map map;
    CvUnitInfo info;
    Game& getGame() { return game; }
    Map& getMap() { return map; }
    const CvUnitInfo& getUnitInfo(int) const { return info; }
} GC;
struct Player {
    std::vector<CvCity*> citiesList;
    const std::vector<CvCity*>& cities() const { return citiesList; }
    bool canTrain(int,bool,bool,bool,bool,int) const { return true; }
    bool isAliveAndTeam(int) const { return true; }
} player;
#define GET_PLAYER(owner) player
int plotDistance(int x,int y,int a,int b) {
    return std::max(std::abs(x-a),std::abs(y-b));
}
struct CvUnit {
    CvPlot origin;
    int domain, m_eUnitType;
    int getDomainType() const { return domain; }
    int getTeam() const { return 0; }
    int getOwner() const { return 0; }
    int getX() const { return origin.x; }
    int getY() const { return origin.y; }
    int SMgetCargo() const { return 0; }
    int getCargo() const { return 0; }
    bool upgradeAvailable(int,int) const { return true; }
    const CvUnit* getTransportUnit() const { return NULL; }
    const CvPlot* plot() const { return &origin; }
    bool generatePath(CvPlot* target,int,bool,int*,int limit) const {
        ++target->searches;
        return target->exactTurns >= 0 && target->exactTurns <= limit;
    }
    CvCity* getUpgradeCity(UnitTypes,bool,int*,int) const;
};
namespace UnitTravelConnectivity {
    bool landUnitCanReach(const CvUnit*,const CvPlot* p) { return p->connected; }
    bool seaUnitCanReach(const CvUnit*,const CvPlot* p) { return p->connected; }
}
namespace ContractTravel {
    bool mayArrive(const CvUnit*,const CvPlot* p,int limit) { return p->optimisticTurns <= limit; }
}

SELECTOR

int main() {
    CvUnit unit = {};
    unit.domain = DOMAIN_LAND;
    CvCity disconnected = {{1,0,1,1,0,false},true};
    CvCity tooFar = {{2,0,9,10,0,true},true};
    CvCity longDetour = {{3,0,3,9,0,true},true};
    CvCity reachable = {{4,0,5,8,0,true},true};
    CvCity tie = {{4,1,3,5,0,true},true};
    CvCity worse = {{5,0,3,5,0,true},true};
    CvCity unavailable = {{1,1,1,1,0,true},false};
    player.citiesList.push_back(&disconnected);
    player.citiesList.push_back(&tooFar);
    player.citiesList.push_back(&longDetour);
    player.citiesList.push_back(&unavailable);
    player.citiesList.push_back(&reachable);
    player.citiesList.push_back(&tie);
    player.citiesList.push_back(&worse);
    int score = -1;
    assert(unit.getUpgradeCity(1,true,&score,8)==&reachable && score==4);
    assert(longDetour.tile.searches==1 && reachable.tile.searches==1);
    assert(disconnected.tile.searches==0 && tooFar.tile.searches==0 && unavailable.tile.searches==0);
    assert(tie.tile.searches==0 && worse.tile.searches==0);
    assert(unit.getUpgradeCity(1,true,&score,7)==&tie);
    player.citiesList.resize(3);
    assert(unit.getUpgradeCity(1,true,&score,8)==NULL);
    assert(unit.getUpgradeCity(1,true,&score,-1)==&tooFar && score==2);
    unit.domain = DOMAIN_SEA;
    assert(unit.getUpgradeCity(1,true,&score,8)==&tooFar && score==2);
    puts("PASS land connectivity and optimistic ETA before A*, exact 8-turn limit, no-winner fallback, stable ties, unrestricted callers");
}
'''
compile_and_run(fixture.replace('SELECTOR',selector), 'upgrade_city_travel')
