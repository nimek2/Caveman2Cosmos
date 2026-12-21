#include <cassert>
#include <algorithm>
#include <chrono>
#include <climits>
#include <cstdio>
#include <cstring>
#include <unordered_map>
#include <vector>
#include <memory>
namespace bst = std;
namespace stdext {
    template<class K, class V, class H=std::hash<K> > using hash_map = std::unordered_map<K,V,H>;
}
#define PROFILE_EXTRA_FUNC()
#define PROFILE_FUNC()
#define SAFE_DELETE(p) do { delete (p); (p) = NULL; } while (0)
#define foreach_(decl,range) for (decl : range)
#include <cstdlib>
#include "DangerSectors.h"
#include "TravelCache.h"
using TeamTypes=int;
enum { MAX_TEAMS=4, NO_TEAM=-1, DOMAIN_LAND, DOMAIN_SEA, DOMAIN_AIR,
       GAMEOPTION_UNSUPPORTED_ZONE_OF_CONTROL, MAX_INT=INT_MAX };
enum { MOVE_THROUGH_ENEMY=2, MOVE_IGNORE_DANGER=4, MOVE_NO_ENEMY_TERRITORY=8,
       MOVE_SAFE_TERRITORY=16, MOVE_OUR_TERRITORY=32, MOVE_NO_LAND_UNITS_ACROSS_WATER=64,
       MOVE_ALLOW_ADJACENT_COASTAL=128, MOVE_DECLARE_WAR=256, MOVE_WITH_CAUTION=512 };
#define FAssert(a) assert(a)
#include "reachable.h"

enum { W=53, H=37 };
struct CvPlot {
    int id=0,team=NO_TEAM,occupants=0;
    bool revealed=true,city=false,peak=false,blocked=false,leader=false,enemy=false;
    std::vector<CvPlot*> neighbors;
    int getX()const{return id%W;}
    int getY()const{return id/W;}
    int getTeam()const{return team;}
    bool isRevealed(int,bool)const{return revealed;}
    bool isCity(bool)const{return city;}
    bool isImpassable(int)const{return peak;}
    int getNumUnits()const{return occupants;}
    const std::vector<CvPlot*>& adjacent()const{return neighbors;}
} line[8],tiles[W*H];
struct CvUnit {
    int owner=1,type=2,role=3,movement=4,domain=DOMAIN_LAND;
    bool cargo=false,automated=false,hidden=false,climb=false,ignore=false,attacked=false;
    int getOwner()const{return owner;}
    int getUnitType()const{return type;}
    int AI_getUnitAIType()const{return role;}
    int getMovementCharacteristicsHash()const{return movement;}
    int getDomainType()const{return domain;}
    bool isTempUnit()const{return false;}
    bool hasCargo()const{return cargo;}
    bool isSpy()const{return false;}
    bool isExcile()const{return false;}
    bool isHominid()const{return false;}
    bool isAnimal()const{return false;}
    bool isNoRevealMap()const{return false;}
    const CvUnit& getUnitInfo()const{return *this;}
    bool canMoveAllTerrain()const{return false;}
    bool canMoveImpassable()const{return false;}
    bool isCanMovePeaks()const{return climb;}
    bool canIgnoreZoneofControl()const{return ignore;}
    bool canIgnoreNoEntryLevel()const{return false;}
    bool isRivalTerritory()const{return false;}
    bool isPassage()const{return false;}
    bool isHiddenNationality()const{return hidden;}
    bool alwaysInvisible()const{return false;}
    bool isMadeAttack()const{return attacked;}
    bool isBlitz()const{return false;}
    int getID()const{return 0;}
    int maxMoves()const{return 3;}
    int getDamagePercent()const{return 0;}
};
struct CvSelectionGroup {
    CvPlot* origin=line;
    CvUnit head;
    int members=1,team=1;
    CvPlot* plot()const{return origin;}
    int getTeam()const{return team;}
    int getNumUnits()const{return members;}
    const CvUnit* getHeadUnit()const{return &head;}
};
struct Engine {
    bool zoc=false,open=false;
    Engine& getMap(){return *this;}
    Engine& getGame(){return *this;}
    int getGridWidth()const{return W;}
    int getGridHeight()const{return H;}
    bool isWrapX()const{return true;}
    bool isWrapY()const{return true;}
    bool isOption(int)const{return zoc;}
    int plotNum(int x,int y)const{return y*W+x;}
    CvPlot* plotByIndex(int i){assert(i>=0 && i<W*H);return tiles+i;}
    void logMsg(const char*,const char*,bool,bool){assert(false);}
} GC;
Engine* gDLL=&GC;
namespace TurnIndexes {
    bool mapEnabled=false;
    DangerSectors sectors;
    void localChange(const CvPlot&,int team=-1);
    #include "local.inc"
}
namespace SmartUnits {bool enabled=false;}
namespace SmartPath {bool enabled=false; bool use(const CvUnit& u){return enabled && !u.automated;}}
#include "versions.inc"
static int edges=0, terminal=-1;
static bool ContextFreeNewPathValidFunc(const CvSelectionGroup* g,int,int,int x,int y,
                                        int flags,bool,bool,int,bool*,bool* end) {
    ++edges;
    int id=GC.plotNum(x,y);
    if(!SmartUnits::enabled && g->origin==line)return id!=terminal;
    auto& p=tiles[id];
    if(p.blocked)return false;
    *end=true;
    if(p.peak && !p.leader && !g->head.climb)return false;
    if(p.team==2 && (!GC.open || (flags&MOVE_OUR_TERRITORY)))return false;
    return !p.enemy && p.revealed && id!=terminal;
}
static bool NewPathDestValid(const CvSelectionGroup*,int x,int y,int,bool&){
    return GC.plotNum(x,y)==terminal;
}
