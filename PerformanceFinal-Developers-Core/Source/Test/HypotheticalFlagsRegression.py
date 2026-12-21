from NativeRegression import ROOT,function,compile_and_run
hypo=function((ROOT/'Sources/CvPathGenerator.cpp').read_text(encoding='latin1'),'bool CvPathGenerator::generatePathForHypotheticalUnit(')
body=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include "AssignmentSearchPerf.h"
#define AI_PERF_SCOPE(x)
#define PROFILE_FUNC()
#define FErrorMsg(x)
typedef int PlayerTypes;typedef int UnitTypes;const int NO_UNIT=-1,MOVE_NO_LAND_UNITS_ACROSS_WATER=4,DOMAIN_LAND=0;
struct CvPlot{int x,y;int getX()const{return x;}int getY()const{return y;}};
struct Group{};struct CvUnit{Group g;bool finished;void finishMoves(){finished=true;}Group* getGroup(){return &g;}int getDomainType()const{return DOMAIN_LAND;}};
struct Player{CvUnit unit;int borrowed,released;CvUnit* getTempUnit(int,int,int){++borrowed;unit.finished=false;return &unit;}void releaseTempUnit(){++released;}} player;
#define GET_PLAYER(x) player
bool connected=true, fitsDeadline=true;
namespace UnitTravelConnectivity{bool landUnitCanReach(const CvUnit*,const CvPlot*){return connected;}}
namespace ContractTravel{bool mayArrive(const CvUnit*,const CvPlot*,int){return fitsDeadline;}}
struct TenderPathTerrain{TenderPathTerrain(void*,bool land){assert(land);}};
struct CvSelectionGroup{static int clears;static void setGroupToCacheFor(void* group){assert(!group);++clears;}};
int CvSelectionGroup::clears=0;
struct Corridor{int setups;Corridor():setups(0){}void setGuide(const TenderPathTerrain&,const std::vector<int>& guide){assert(!guide.empty());++setups;}};
struct CvPathGenerator{int m_currentGroupMembershipChecksum,seenFlags,seenLimit,normal,restricted,resets;bool allowed,m_limitRoadCorridor;void* m_map;Corridor m_roadCorridor;
 CvPathGenerator():normal(0),restricted(0),resets(0),allowed(true),m_limitRoadCorridor(false),m_map(NULL){}
 void reset(){++resets;}
 bool generatePath(const CvPlot*,const CvPlot*,Group*,int flags,int limit){++normal;seenFlags=flags;seenLimit=limit;assert(player.unit.finished);return allowed;}
 bool generatePathInternal(const CvPlot*,const CvPlot*,Group*,int flags,int limit,int optimize,int budget){++restricted;assert(player.unit.finished&&m_limitRoadCorridor);assert(optimize==0&&budget==1024);seenFlags=flags;seenLimit=limit;return allowed;}
 bool generatePathForHypotheticalUnit(const CvPlot*,const CvPlot*,PlayerTypes,UnitTypes,int,int,const std::vector<int>* = NULL);};
'''+hypo+r'''
int main(){CvPathGenerator p;CvPlot a={1,2},b={3,4};p.allowed=true;
 for(int flags=0;flags<256;++flags){assert(p.generatePathForHypotheticalUnit(&a,&b,0,1,flags,7));assert(p.seenFlags==(flags|4)&&p.seenLimit==7&&p.m_currentGroupMembershipChecksum==0);}
 p.allowed=false;assert(!p.generatePathForHypotheticalUnit(&a,&b,0,1,32,4));int borrowed=player.borrowed;assert(!p.generatePathForHypotheticalUnit(&a,&b,0,NO_UNIT,32,4));assert(player.borrowed==borrowed&&player.borrowed==player.released);
 std::vector<int> guide(2,4);int nativeCalls=p.normal;
 assert(!p.generatePathForHypotheticalUnit(&a,&b,0,1,32,8,&guide));
 assert(p.normal==nativeCalls&&p.restricted==1&&!p.m_limitRoadCorridor&&p.resets==2);
 p.allowed=true;assert(p.generatePathForHypotheticalUnit(&a,&b,0,1,32,10,&guide));
 assert(p.seenFlags==32&&p.seenLimit==10&&p.restricted==2&&p.m_roadCorridor.setups==2&&p.resets==4);
 connected=false;assert(!p.generatePathForHypotheticalUnit(&a,&b,0,1,32,8,&guide));
 connected=true;fitsDeadline=false;assert(!p.generatePathForHypotheticalUnit(&a,&b,0,1,32,8,&guide));
 assert(p.normal==nativeCalls&&p.restricted==2&&player.borrowed==player.released&&CvSelectionGroup::clears==4);
 printf("PASS hypothetical helper: 256 legacy flag combinations; tender turn/iteration limits, no wide fallback on failure, filter rejection and temporary unit release\n");}
'''
compile_and_run(body,'assignment_flags')
