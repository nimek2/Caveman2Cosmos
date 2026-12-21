#include <cstdio>
#include <climits>
#define MAX_INT INT_MAX
#define FAssert assert
#include <cassert>
#include <algorithm>
#include <cstring>
#include <fstream>
#include "SmartWorkerManagement.h"
enum { MAX_PLAYERS=51, MAX_PC_PLAYERS=40, NO_PLAYER=-1, NO_IMPROVEMENT=-1,
       NO_BUILD=-1, NO_BONUS=-1, UNITAI_WORKER=3, MISSIONAI_BUILD=1, MOVE_WITH_CAUTION=2,
       MAP_EARTH=0, MPOPTION_SIMULTANEOUS_TURNS=3, N=13824 };
typedef int BuildTypes;
struct CvCity{
    int score[4]={0,10,20,40};
    int getX()const{return 0;}
    int getY()const{return 0;}
    int getOwner()const{return 1;}
    int getID()const{return 3;}
    int getNumCityPlots()const{return 4;}
    int AI_getBestBuild(int i)const{return i;}
    int AI_getBestBuildValue(int i)const{return score[i];}
} town;
namespace TurnIndexes {bool mapEnabled=false;}
static int obsolete=-1;
struct CvPlot{
    int id,owner=-1,bonus=-1,improvement=-1,assigned=0,turns=1;
    bool enemy=false,known=true,radius=false,reachable=true;
    CvCity* city=NULL;
    int getX()const{return id%144;}
    int getY()const{return id/144;}
    int getOwner()const{return owner;}
    int getArea()const{return 0;}
    int getBonusType()const{return bonus;}
    int getNonObsoleteBonusType(int)const{return bonus==obsolete ? NO_BONUS : bonus;}
    int getImprovementType()const{return improvement;}
    bool isCityRadius()const{return radius;}
    bool isRevealed(int,bool)const{return known;}
    CvCity* getWorkingCity()const{return city;}
    bool isVisibleEnemyUnit(const void*)const{return enemy;}
    bool isCity()const{return false;}
} tiles[N];
int stepDistance(int x,int y,int a,int b){return std::max(std::min(abs(x-a),144-abs(x-a)),abs(y-b));}
CvPlot* plotCity(int,int,int i){return tiles+i;}
struct Engine{
    int blocked=0;bool human=false;
    Engine& getMap(){return *this;}
    int numPlots()const{return N;}
    int getGridWidth()const{return 144;}
    int getGridHeight()const{return 96;}
    bool isWrapX()const{return true;}
    bool isWrapY()const{return false;}
    int plotNum(int x,int y)const{return y*144+x;}
    CvPlot* plotByIndex(int id)const{return tiles+id;}
    bool isHumanPlayer(bool)const{return human;}
    int AI_plotTargetMissionAIs(CvPlot* p,int,int)const{return p->assigned;}
    bool isFinalInitialized()const{return blocked!=1;}
    bool isGameMultiPlayer()const{return blocked==2;}
    bool isMPOption(int)const{return blocked==3;}
    bool isSimultaneousTeamTurns()const{return blocked==4;}
    int getCurrentMap()const{return blocked==5;}
    bool GetWorldBuilderMode()const{return blocked==6;}
    bool isInAdvancedStart()const{return blocked==7;}
    bool getBugOptionBOOL(const char* k,bool d){assert(d&&!strcmp(k,"MainInterface__SmartWorkerManagement"));return true;}
    void begin();
} GC;
Engine* gDLL=&GC;
void Engine::begin(){
#include "guard.inc"
}
#define GET_PLAYER(x) GC
#include "SmartSectors.inl"
struct CvUnit {};
namespace Dispatch {
    int preferred(const CvUnit&,Duty){return -1;}
    bool defer(const CvUnit&,const CvPlot&,Duty,int,int,int,const CvUnit*){return false;}
}
namespace SmartPath {bool workArea(const CvUnitAI&,const CvPlot&,bool);}
struct CvUnitAI: CvUnit{
    int owner=1,x=0,y=0,calls=0;
    int getX()const{return x;}
    int getY()const{return y;}
    int getOwner()const{return owner;}
    int getTeam()const{return owner;}
    int getArea()const{return 0;}
    bool isAutomated()const{return false;}
    bool isNPC()const{return false;}
    bool isCargo()const{return false;}
    int getGroup()const{return 0;}
    int AI_getUnitAIType()const{return UNITAI_WORKER;}
    int AI_calculatePlotWorkersNeeded(CvPlot*,int)const{return 1;}
    bool AI_plotValid(CvPlot*)const{return true;}
    bool canBuild(CvPlot*,int)const{return true;}
    int getPathMovementRemaining()const{return 1;}
    bool generatePath(CvPlot* p,int,bool,int* n){*n=p->turns;++calls;return p->reachable;}
    bool isHuman()const{return false;}
    CvPlot* plot()const{return tiles;}
    bool choose(CvPlot** ppBestPlot, int* peBestBuild){
        const auto pUnit=this;auto pCity=&town; const CvPlot* pIgnorePlot=NULL;
        const int eRuins=2; const bool bSafeAutomation=true;auto& kOwner=GC;
#include "city.inc"
    }
};
// Path option disabled in this independent worker fixture.
namespace SmartPath {
    bool workArea(const CvUnitAI&,const CvPlot&,bool original){return original;}
}
namespace Diagnostics { void count(int,bool){} }
#include "SmartWorkerManagement.inl"
static int countJobs(const CvUnitAI& u,WorkerJobs::Kind kind){
    WorkerJobs::List list(u,kind);
    int n=0;
    while(list.next()>=0)++n;
    return n;
}
int main(int argc,char** argv){
    using namespace WorkerJobs;
    for(int i=0;i<N;++i)tiles[i].id=i;
    for(int i=1;i<=7;++i){GC.blocked=i;GC.begin();assert(!enabled);}
    GC.blocked=0;GC.begin();assert(enabled);
    CvUnitAI u;GC.human=true;assert(!List(u,ROAD).active);GC.human=false;
    for(int i:{1,2,3,12}){tiles[i].owner=1;tiles[i].bonus=2;}
    tiles[143].bonus=3;tiles[143].known=false;
    List local(u,CONNECTION);
    assert(countJobs(u,CONNECTION)==4 && local.next()==1 && local.next(true)==2 && local.next(true)==-1);
    assert(countJobs(u,RESOURCE)==4);
    TurnIndexes::mapEnabled=true;
    obsolete=2;
    for (Kind k:{RESOURCE,CONNECTION,LAND_BONUS}) assert(!countJobs(u,k));
    assert(countJobs(u,ROAD)==4);
    obsolete=-1;
    assert(countJobs(u,RESOURCE)==4);
    TurnIndexes::mapEnabled=false;
    tiles[143].known=true;
    List wrapped(u,RESOURCE);
    assert(wrapped.next()==1 && wrapped.next()==143 && wrapped.next()==2 && wrapped.next()==3 && wrapped.next()==12);
    tiles[12].owner=2;changed(tiles[12]);changed(tiles[12]);
    assert(countJobs(u,CONNECTION)==3);
    tiles[2].improvement=7;changed(tiles[2]);assert(countJobs(u,YIELD_ROAD)==1);
    tiles[2].improvement=-1;changed(tiles[2]);assert(!countJobs(u,YIELD_ROAD));
    for(int i:{1,2,3}){tiles[i].city=&town;changed(tiles[i]);}
    assert(!countJobs(u,IRRIGATION) && countJobs(u,LAND_BONUS)==1);
    CvPlot* target=NULL;int build=0;
    tiles[3].reachable=false;tiles[2].assigned=1;
    assert(u.choose(&target,&build) && build==1 && target==tiles+1 && u.calls==1);
    town.score[1]=0;changedCity(town);assert(!u.choose(&target,&build));
    tiles[2].assigned=0;assert(u.choose(&target,&build) && build==2);
    beginRound(false);assert(!enabled && entries.empty() && cities.empty());
    std::puts("PASS worker eligibility, reservations, blocked best job, city refresh, pillage, neutral resources, seams and resets");
    // Legacy city ranking prefers value. The spatial mode starts nearby
    // and keeps looking when the closest job is blocked or already taken.
    town.score[1]=10;
    for(int mode=0;mode<2;++mode) {
        beginRound(mode!=0);
        int calls=0;
        for(int blocked=0;blocked<8;++blocked) for(int taken=0;taken<8;++taken) {
            int expected=0;
            for(int i=1;i<=3;++i) {
                tiles[i].reachable=!(blocked & (1<<(i-1)));
                tiles[i].assigned=(taken>>(i-1))&1;
                if(tiles[i].reachable && !tiles[i].assigned && (!mode || !expected)) expected=i;
            }
            u.calls=0;
            bool found=u.choose(&target,&build);
            assert(found==(expected!=0));
            if(found) assert(target==tiles+expected && build==expected);
            assert(u.calls<=3);
            calls+=u.calls;
        }
        for(int i=1;i<=3;++i){tiles[i].assigned=0;tiles[i].reachable=true;}
        tiles[3].enemy=true;
        assert(u.choose(&target,&build) && target==tiles+(mode?1:2));
        if(!mode) {
            tiles[2].turns=5;
            assert(u.choose(&target,&build) && target==tiles+1);
            tiles[2].turns=1;
        }
        tiles[3].enemy=false;
        std::printf("PASS city mode %d: 64 combinations, %d path requests and enemy fallback checked\n",mode,calls);
    }
    beginRound(false);
    if(argc<2)return 0;
    std::ifstream in(argv[1],std::ios::binary);
    in.seekg(N*102);
    for(auto& p:tiles)in.read((char*)&p.owner,4);
    in.seekg((N+42)*4,std::ios::cur);
    for(auto& p:tiles){in.read((char*)&p.bonus,4);p.city=NULL;p.known=true;}
    beginRound(true);int roads=0,links=0,sea=0;
    for(int n=0;n<626;++n){
        int row[4];in.read((char*)row,16);assert(in);
        u.owner=row[0];u.x=row[1];u.y=row[2];
        if(row[3]==3){roads+=countJobs(u,ROAD);links+=countJobs(u,CONNECTION);}
        else sea+=countJobs(u,RESOURCE);
    }
    assert(roads==125208 && links==56552 && sea==92002);
    std::printf("Sunlight, one query per eligible role record, all plots revealed and one area: %d road, %d connection, %d sea candidates\n",roads,links,sea);
}
