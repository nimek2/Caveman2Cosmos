#include <cassert>
#include <climits>
#include <cstdlib>
#include <cstdio>
#include <vector>
#include "SmartPath.h"
namespace UnitProgress { void citiesChanged() {} }
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define FErrorMsg(msg)
#define foreach_(decl,range) for(decl : range)
typedef int PlayerTypes;
enum { MAX_PLAYERS=4, MOVE_IGNORE_DANGER=1, MISSION_MOVE_TO=2 };
struct CvCity;
struct CvPlot {
    int x=0;
    bool connected=true, legal=true;
    CvCity* city=NULL;
    int getX()const{return x;}
    int getY()const{return 0;}
    CvCity* getPlotCity()const{return city;}
} tiles[41];
struct CvCity {
    int x,owner;
    int getX()const{return x;}
    int getY()const{return 0;}
    int getOwner()const{return owner;}
    int area()const{return 1;}
    CvPlot* plot()const{return tiles+x;}
};
struct CvPlayer {
    typedef std::vector<CvCity*>::const_iterator city_iterator;
    std::vector<CvCity*> list;
    city_iterator beginCities()const{return list.begin();}
    city_iterator endCities()const{return list.end();}
    const std::vector<CvCity*>& cities()const{return list;}
} players[MAX_PLAYERS];
#define GET_PLAYER(x) players[x]
struct Map {
    Map& getMap(){return *this;}
    int getGridWidth()const{return 41;}
    int getGridHeight()const{return 1;}
    bool isWrapX()const{return true;}
    bool isWrapY()const{return false;}
    CvPlot* plotByIndex(int i){return tiles+i;}
    int plotNum(int x,int)const{return x;}
} GC;
int stepDistance(int x,int,int a,int){return std::min(abs(x-a),41-abs(x-a));}
#include "SmartSectors.inl"
struct CvUnit {
    bool canAttack()const{return false;}
    bool isBlendIntoCity()const{return false;}
    CvPlot* plot()const{return tiles;}
} head;
struct CvSelectionGroup {
    std::vector<int> paths;
    int dest=-1;
    CvUnit* getHeadUnit()const{return &head;}
    int area()const{return 1;}
    bool generatePath(const CvPlot*,const CvPlot* p,int,bool){paths.push_back(p->x);return p->legal;}
    bool pushMissionInternal(int,int x,int,int){dest=x;return true;}
    bool isHasPathToAreaPlayerCity(PlayerTypes,int,bool);
} group;
static int floods=0;
struct CvReachablePlotSet {
    CvReachablePlotSet(CvSelectionGroup*,int,int,bool){}
    void Populate(int){++floods;}
    int find(const CvPlot*)const{return 1;}
    int end()const{return 0;}
};
namespace SmartPath {
    bool enabled=false;
    bool use(const CvUnit&){return enabled;}
    bool connected(const CvSelectionGroup&,const CvPlot& p,bool){return p.connected;}
}
#include "city-search.inc"
int main(){
    for(int i=0;i<41;++i)tiles[i].x=i;
    CvCity a={19,1},b={40,1},c={4,1};
    players[1].list={&a,&c,&b};
    for(auto city:players[1].list)city->plot()->city=city;
    assert(group.isHasPathToAreaPlayerCity(1,1,true) && group.dest==19);
    SmartPath::enabled=true;
    assert(group.isHasPathToAreaPlayerCity(1,1,true) && group.dest==40);
    b.plot()->legal=false;group.paths.clear();
    assert(group.isHasPathToAreaPlayerCity(1,1,true) && group.dest==4);
    assert((group.paths==std::vector<int>{40,4}));
    c.owner=2;players[1].list={&a,&b};players[2].list={&c};
    SmartPath::clearCities();
    assert(group.isHasPathToAreaPlayerCity(2,1,true) && group.dest==4);
    a.plot()->connected=b.plot()->connected=false;
    floods=0;
    assert(!group.isHasPathToAreaPlayerCity(1,1,true) && !floods);
    puts("PASS nearest cities, wrap, failed route, ownership transfer and no flood for disconnected cities");
}
