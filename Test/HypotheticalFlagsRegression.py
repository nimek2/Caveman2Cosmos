from NativeRegression import ROOT,function,compile_and_run
hypo=function((ROOT/'Sources/CvPathGenerator.cpp').read_text(encoding='latin1'),'bool CvPathGenerator::generatePathForHypotheticalUnit(')
body=r'''
#include <cassert>
#include <cstdio>
#include "AssignmentSearchPerf.h"
#define AI_PERF_SCOPE(x)
#define PROFILE_FUNC()
#define FErrorMsg(x)
typedef int PlayerTypes;typedef int UnitTypes;const int NO_UNIT=-1,MOVE_NO_LAND_UNITS_ACROSS_WATER=4;
struct CvPlot{int x,y;int getX()const{return x;}int getY()const{return y;}};
struct Group{};struct CvUnit{Group g;bool finished;void finishMoves(){finished=true;}Group* getGroup(){return &g;}};
struct Player{CvUnit unit;int borrowed,released;CvUnit* getTempUnit(int,int,int){++borrowed;unit.finished=false;return &unit;}void releaseTempUnit(){++released;}} player;
#define GET_PLAYER(x) player
struct CvPathGenerator{int m_currentGroupMembershipChecksum,seenFlags,seenLimit;bool allowed;
 bool generatePath(const CvPlot*,const CvPlot*,Group*,int flags,int limit){seenFlags=flags;seenLimit=limit;assert(player.unit.finished);return allowed;}
 bool generatePathForHypotheticalUnit(const CvPlot*,const CvPlot*,PlayerTypes,UnitTypes,int,int);};
'''+hypo+r'''
int main(){CvPathGenerator p;CvPlot a={1,2},b={3,4};p.allowed=true;
 for(int flags=0;flags<256;++flags){assert(p.generatePathForHypotheticalUnit(&a,&b,0,1,flags,7));assert(p.seenFlags==(flags|4)&&p.seenLimit==7&&p.m_currentGroupMembershipChecksum==0);}
 p.allowed=false;assert(!p.generatePathForHypotheticalUnit(&a,&b,0,1,32,4));int borrowed=player.borrowed;assert(!p.generatePathForHypotheticalUnit(&a,&b,0,NO_UNIT,32,4));assert(player.borrowed==borrowed&&player.borrowed==player.released);
 printf("PASS actual hypothetical helper: 256 flag combinations, water guard, turn limits, success/failure, temporary unit release and invalid type\n");}
'''
compile_and_run(body,'assignment_flags')
