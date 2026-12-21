"""Actual improveCity and worker decision fragments: no stale negative plans."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
old=subprocess.check_output(['git','show','b260d5d8e:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
def fragments(text,old_mode=False):
    worker=function(text,'void CvUnitAI::AI_workerMove(')
    start=worker.index('CvCity* pCity = NULL;')
    end=worker.index('if (AI_improveLocalPlot(2, pCity))',start)
    home=worker[start:end]
    fallback=function(worker,'if (pCity != NULL && AI_improveCity(pCity))')
    result=home+'\nintervene();\n'+fallback
    return result.replace('AI_improveCity(', 'improveCityBefore(') if old_mode else result
prefix=r'''
#include <cassert>
#include <cstdio>
#define AI_PERF_SCOPE(x)
#define PROFILE_FUNC()
#define FAssertMsg(x,y)
#define FASSERT_BOUNDS(a,b,c)
typedef int BuildTypes;typedef int MissionTypes;
enum{NO_BUILD=-1,NO_ROUTE=-1,NO_FEATURE=-1,MISSION_ROUTE_TO=1,MISSION_MOVE_TO=2,MISSION_BUILD=3,MISSIONAI_BUILD=4,MOVE_WITH_CAUTION=8};
struct CvCity;
struct CvPlot{int x;CvCity*city;int getX()const{return x;}int getY()const{return 0;}
 CvCity*getPlotCity()const{return city;}CvCity*getWorkingCity()const{return city;}bool isCity()const{return true;}
 int getRouteType()const{return 0;}int getTerrainType()const{return 0;}int getFeatureType()const{return NO_FEATURE;}
 bool isHills()const{return false;}bool isAsPeak()const{return false;}
};
struct CvCity{bool proposal;CvPlot field;int AI_getWorkersNeeded()const{return 1;}int getNumWorkers()const{return 0;}}city;
struct Info{int getRoute()const{return 1;}int getMovementCost()const{return 1;}};
struct Globals{Info info;int getNumBuildInfos()const{return 1;}const Info&getBuildInfo(int)const{return info;}
 const Info&getTerrainInfo(int)const{return info;}const Info&getFeatureInfo(int)const{return info;}
 int getHILLS_EXTRA_MOVEMENT()const{return 0;}int getPEAK_EXTRA_MOVEMENT()const{return 0;}}GC;
struct Team{bool isMoveFastPeaks()const{return true;}}team;
#define GET_TEAM(x) team
namespace CvWorkerService{bool ShouldImproveCity(const CvCity*){return true;}}
struct Group{bool success;int attempts,orders;Group():success(false),attempts(0),orders(0){}
 bool pushMissionInternal(int,int,int,int,bool,bool,int,const CvPlot*){++attempts;if(success)++orders;return success;}
 void pushMission(int,int,int,int,bool,bool,int,const CvPlot*){++orders;}
 int getLengthMissionQueue()const{return orders;}
};
struct CvUnitAI{CvPlot origin,other;CvPlot*position;Group group;int evals,moves,groupID;bool changeDuringPlan,makeWorkLater;
 CvUnitAI():position(&origin),evals(0),moves(2),groupID(1),changeDuringPlan(false),makeWorkLater(false){origin.x=0;other.x=1;origin.city=other.city=&city;city.field.x=2;city.field.city=&city;}
 CvPlot*plot()const{return position;}int movesLeft()const{return moves;}int getGroupID()const{return groupID;}
 int getTeam()const{return 0;}bool isHuman()const{return false;}Group*getGroup(){return &group;}
 bool AI_bestCityBuild(const CvCity*c,CvPlot**p,int*b,const CvPlot*,const CvUnitAI*){++evals;if(changeDuringPlan&&evals==1)position=&other;if(!c->proposal)return false;*p=const_cast<CvPlot*>(&c->field);*b=0;return true;}
 bool generatePath(const CvPlot*,int,bool,int*t){*t=1;return true;}int getPathMovementRemaining()const{return 1;}
 int AI_betterPlotBuild(const CvPlot*,int b)const{return b;}
 void intervene(){if(makeWorkLater)city.proposal=true;}
 bool AI_improveCity(CvCity*,bool* =NULL);bool improveCityBefore(CvCity*);void exercise();void exerciseBefore();
};
'''
actual=function(old,'bool CvUnitAI::AI_improveCity(').replace('AI_improveCity(','improveCityBefore(')
actual+='\n'+function(source,'bool CvUnitAI::AI_improveCity(')
actual+='\nvoid CvUnitAI::exerciseBefore(){bool bAbroad=false;'+fragments(old,True)+'}\n'
actual+='\nvoid CvUnitAI::exercise(){bool bAbroad=false;'+fragments(source)+'}\n'
body=r'''
int main(){city.proposal=false;CvUnitAI a,b;a.exerciseBefore();b.exercise();assert(a.evals==3&&b.evals==2);assert(a.group.orders==0&&b.group.orders==0);
 // Failure to publish a real proposal is not cached as no work.
 city.proposal=true;CvUnitAI c,d;c.exerciseBefore();d.exercise();assert(c.evals==3&&d.evals==3&&c.group.attempts==d.group.attempts);
 // A later stage may change eligibility without moving the worker: retain it.
 city.proposal=false;CvUnitAI e;e.makeWorkLater=true;e.group.success=true;e.exercise();assert(e.evals==2&&e.group.orders==2);
 // Position changed during planning: even the immediate retry stays enabled.
 city.proposal=false;CvUnitAI f;f.changeDuringPlan=true;f.exercise();assert(f.evals==3);
 // The next decision starts fresh and can take newly available work.
 city.proposal=true;b.group.success=true;b.exercise();assert(b.evals==3&&b.group.orders==2);
 bool none=false;city.proposal=false;CvUnitAI g;assert(!g.AI_improveCity(&city,&none)&&none);
 none=true;city.proposal=true;assert(!g.AI_improveCity(&city,&none)&&!none);
 puts("PASS actual city-build planner and worker branches: immediate duplicate no-proposal evaluation 3 -> 2; later changed eligibility, moved context, failed publication, next decision and success remain live; no global negative cache");
}
'''
compile_and_run(prefix+actual+body,'worker_city_retry')
