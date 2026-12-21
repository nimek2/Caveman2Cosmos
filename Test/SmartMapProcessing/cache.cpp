#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <vector>
#include "SmartMap.h"
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define PROFILE(label)
#define OutputDebugString(x)
#define foreach_(item,seq) for(item:seq)
enum {NO_PLAYER=-1, NO_INVISIBLE=-1, DOMAIN_AIR=1, DANGER_RANGE=4,
      GAMEOPTION_COMBAT_HIDE_SEEK=1, MPOPTION_SIMULTANEOUS_TURNS=2, PUF_canDefend=0, MAP_EARTH=0};
typedef int InvisibleTypes,TeamTypes,PlayerTypes;
namespace TurnIndexes {
    bool mapEnabled=false;
    DangerSectors sectors;
    void beginRound(bool,bool,bool enabled){mapEnabled=enabled;}
}
namespace SmartUnits {bool enabled=false;}
namespace EmpireAI {bool enabled=false;}
struct Engine {
    int blocked=0;
    bool checked=true;
    Engine& getGame(){return *this;}
    bool isMPOption(int) const{return blocked==3;}
    bool isOption(int) const{return true;}
    int getNumInvisibleInfos() const{return 5;}
    bool isFinalInitialized() const{return blocked!=1;}
    bool isGameMultiPlayer() const{return blocked==2;}
    bool isSimultaneousTeamTurns() const{return blocked==4;}
    int getCurrentMap() const{return blocked==5;}
    bool GetWorldBuilderMode() const{return blocked==6;}
    bool isInAdvancedStart() const{return blocked==7;}
    bool getBugOptionBOOL(const char* key,bool fallback){
        assert(!fallback&&!std::strcmp(key,"MainInterface__SmartMapProcessing"));return checked;
    }
    void begin();
} GC;
Engine* gDLL=&GC;
void Engine::begin(){
#include "guard.inc"
}
struct CvArea {} land;
struct CvUnit {
    int value=1, domain=0;
    int getID()const{return 7;}
    int getDomainType()const{return domain;}
    int getNumSeeInvisibleTypes()const{return 0;}
    int getSeeInvisibleType(int)const{return 0;}
    int visibilityIntensityRangeTotal(int)const{return 2;}
    int visibilityIntensityTotal(int)const{return 3;}
    int visibilityIntensitySameTileTotal(int)const{return 1;}
};
static int geometry, walks;
static std::vector<int> trace;
struct CvPlot {
#include "fields.inc"
    bool borders[3]={};
    int x=0, y=0, team=-1, memory=0;
    std::vector<CvUnit*> stack;
    std::vector<CvPlot*> nearby;
    CvPlot(){m_borderDangerCache=borders;m_activeDangerEpoch=m_iCachePathEpoch=0;}
    int getNumUnits()const{return int(stack.size());}
    int getTeam()const{return team;}
    int getRevealedOwner(int,bool)const{return team;}
    bool isVisible(int,bool)const{return true;}
    bool isCity(bool=false)const{return false;}
    int getDangerCount(int)const{return memory;}
    const std::vector<CvUnit*>& units()const{return stack;}
    const std::vector<CvPlot*>& rect(int,int)const{++walks;return nearby;}
    int getX()const{return x;}
    int getY()const{return y;}
    CvArea* area()const{return &land;}
    bool plotCheck(int,int,int,void*,int)const{return true;}
    bool canSeePlot(CvPlot* p,int)const{++geometry;return p->x!=1;}
    void changeVisibilityCount(int,int amount,int detector,bool,int intensity,int id){
        trace.insert(trace.end(),{x,y,amount,detector,intensity,id});
    }
    void changeAdjacentSight(int,int,bool,CvUnit*,bool);
    void invalidateActivePlayerPlotCache();
    bool HaveCachedPathValidityResult(void*,bool,bool&)const;
    void CachePathValidityResult(void*,bool,bool);
    static void NextCachePathEpoch();
};
unsigned long long CvPlot::m_iGlobalCachePathEpoch=1;
static CvPlot tiles[25];
CvPlot* plotXY(int x,int y,int dx,int dy){
    x+=dx;y+=dy;
    return x<0||y<0||x>=5||y>=5?NULL:tiles+x+y*5;
}
struct CvMap{
    int touched=0;
    int numPlots()const{return 25;}
    CvPlot* plotByIndex(int i){++touched;return tiles+i;}
    void invalidateActivePlayerPlotCache();
} world;
int stepDistance(int x,int y,int a,int b){return std::max(abs(x-a),abs(y-b));}
bool atWar(int a,int b){return a!=b;}
#include "lru.inc"
struct CvPlayerAI{
    int m_eID=0;
    mutable struct plotDangerCache plotDangerCache;
    mutable int plotDangerCacheReads=0,plotDangerCacheHits=0;
    int getID()const{return m_eID;}
    int getTeam()const{return 0;}
    bool isHumanPlayer()const{return false;}
    bool isTurnActive()const{return true;}
    int AI_plotDangerUnitCheck(const CvPlot*,const CvPlot*,const CvUnit* u,int,int=0,bool=false)const{return u->value;}
    int AI_getPlotDanger(const CvPlot*,int,bool)const;
    int AI_getPlotDangerInternal(const CvPlot*,int,bool)const;
    bool AI_getAnyPlotDanger(const CvPlot*,int,bool)const;
};
namespace PeacekeepingMissions { bool theatre(int,int){return false;} }
#include "methods.inc"
int main(){
    TurnIndexes::DangerSectors grid;
    grid.reset(145,95,3,true,true);
    auto start=grid.global;
    grid.touch(0,0,1);
    assert(grid.read(141,91,1,4)>start && grid.read(144,94,1,4)>start);
    assert(grid.read(0,0,2,4)==start && grid.read(32,32,1,4)==start);
    assert(grid.read(32,32,1,5)>start);
    grid.touch(8,7,-1);
    assert(grid.read(4,11,2,4)>start);
    grid.reset(145,95,3,false,false);
    grid.touch(0,0,-1);
    assert(grid.read(144,94,1,4)==grid.global);
    for(int i=0;i<25;++i){tiles[i].x=i%5;tiles[i].y=i/5;}
    for(GC.blocked=1;GC.blocked<=7;++GC.blocked){GC.begin();assert(!TurnIndexes::mapEnabled);}
    GC.blocked=0;GC.checked=false;GC.begin();assert(!TurnIndexes::mapEnabled);
    CvPlot& p=tiles[12];CvPlot& q=tiles[13];CvUnit u;
    p.nearby={&p,&q};
    world.invalidateActivePlayerPlotCache();assert(world.touched==25);
    p.changeAdjacentSight(0,2,true,&u,true);
    auto baseline=trace;assert(geometry==150);
    trace.clear();geometry=0;GC.checked=true;GC.begin();assert(TurnIndexes::mapEnabled);
    p.changeAdjacentSight(0,2,true,&u,true);assert(trace==baseline&&geometry==25);
    u.domain=DOMAIN_AIR;geometry=0;p.changeAdjacentSight(0,2,false,&u,true);assert(geometry==0);
    CvPlayerAI ai;
    assert(!ai.AI_getAnyPlotDanger(&p,4,true));assert(walks==1);
    assert(!ai.AI_getAnyPlotDanger(&p,2,true));assert(walks==1);
    assert(ai.AI_getPlotDanger(&p,2,true)==0 && walks==1);
    assert(!ai.AI_getAnyPlotDanger(&p,2,false)&&walks==2);
    p.memory=21;assert(ai.AI_getAnyPlotDanger(&p,2,true));p.memory=0;
    p.borders[0]=true;assert(ai.AI_getAnyPlotDanger(&p,2,true));p.borders[0]=false;
    q.stack.push_back(&u);TurnIndexes::tacticalChange();
    assert(ai.AI_getAnyPlotDanger(&p,2,true));
    assert(ai.AI_getPlotDanger(&p,2,true)==1);
    q.stack.clear();TurnIndexes::tacticalChange();
    assert(ai.AI_getPlotDanger(&p,2,true)==0);
    q.team=1;TurnIndexes::tacticalChange();assert(ai.AI_getAnyPlotDanger(&p,2,true));
    q.team=-1;p.borders[0]=false;u.value=-1;p.stack.push_back(&u);TurnIndexes::tacticalChange();
    assert(ai.AI_getPlotDanger(&p,2,true)==-1 && p.getActivePlayerSafeRangeCache(true)==-1);
    p.stack.clear();TurnIndexes::tacticalChange();
    bool result=false;
    for(int slot=0;slot<2;++slot){
        p.CachePathValidityResult(&u,slot!=0,true);
        assert(p.HaveCachedPathValidityResult(&u,slot!=0,result)&&result);
        p.setActivePlayerSafeRangeCache(3,true);p.setActivePlayerHasDangerCache(true,false);
        world.touched=0;world.invalidateActivePlayerPlotCache();assert(world.touched==0);
        p.CachePathValidityResult(&u,slot==0,true);
        assert(!p.HaveCachedPathValidityResult(&u,slot!=0,result));
        assert(p.getActivePlayerSafeRangeCache(true)==-1&&!p.getActivePlayerHasDangerCache(false));
    }
    std::puts("PASS BUG exclusions, sight order (150 to 25 geometry tests), danger, both path cache slots and generation reset");
}
