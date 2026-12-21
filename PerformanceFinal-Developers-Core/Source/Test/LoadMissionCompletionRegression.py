"""Actual AI_load dispatch tail must board on arrival and retain partial reservations."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
def block(source):
    f=function(source,'bool CvUnitAI::AI_load(')
    return function(f[f.rindex('if (pSplitGroup != NULL)'):],'if (pSplitGroup != NULL)')
old=block(subprocess.check_output(['git','show','b6ad07da4:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1'))
new=block((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'))
fixture=r'''
#include <cassert>
#include <cstdio>
enum{MISSION_MOVE_TO_UNIT=2,MISSION_SKIP=3};
#include "NavalCommitment.h"
struct CvPlot{};struct CvUnit;struct Unit;
struct CvSelectionGroup{Unit* actor;CvPlot* tile;int mode,queue,mission;CvUnit* reserved;bool held;
 CvPlot* plot()const{return tile;}int getLengthMissionQueue()const{return queue;}
 void pushMission(int,int=-1,int=-1,int=0,bool=false,bool=false,int=-1,const CvPlot*=0,const CvUnit*=0);
 void setTransportUnit(CvUnit*);
};
struct CvUnit{CvPlot* tile;int space,cargo;int getOwner()const{return 7;}int getID()const{return 8725;}CvPlot* plot()const{return tile;}};
static CvUnit* target;static CvPlot middle;static int walked,boarded;
struct Unit{CvSelectionGroup group;bool loaded,rejoined;int volume;
 int m_aiNavalCommitment[NavalCommitment::COUNT];
 void AI_rememberNavalCommitment(int kind,const CvPlot*,int,int,const CvUnit*){m_aiNavalCommitment[NavalCommitment::KIND]=kind;}
 CvSelectionGroup* getGroup(){return &group;}bool isCargo()const{return loaded;}
 bool atPlot(const CvPlot* p)const{return group.tile==p;}
 bool canLoadOntoUnit(CvUnit* t,const CvPlot*)const{return !loaded&&t->space-t->cargo>=volume;}
 void joinGroup(CvSelectionGroup*){rejoined=true;}
 bool before(CvSelectionGroup* pSplitGroup,CvSelectionGroup* pOtherGroup,CvUnit* bestTransportUnit,int iFlags,int eMissionAI){OLD return false;}
 bool after(CvSelectionGroup* pSplitGroup,CvSelectionGroup* pOtherGroup,CvUnit* bestTransportUnit,int iFlags,int eMissionAI){NEW return false;}
};
void CvSelectionGroup::pushMission(int m,int,int,int,bool,bool,int ai,const CvPlot*,const CvUnit* t){
 mission=ai;reserved=const_cast<CvUnit*>(t);
 if(m==MISSION_MOVE_TO_UNIT){if(mode){tile=mode==1?&middle:target->plot();++walked;}queue=mode==3?1:0;}
 else{assert(m==MISSION_SKIP);held=true;queue=0;}
}
void CvSelectionGroup::setTransportUnit(CvUnit* t){if(actor->canLoadOntoUnit(t,t->plot())){t->cargo+=actor->volume;actor->loaded=true;++boarded;}}
static void setup(Unit& u,CvPlot* origin,int mode,int volume=1){u.loaded=u.rejoined=false;u.volume=volume;u.group.actor=&u;u.group.tile=origin;u.group.mode=mode;u.group.queue=0;u.group.mission=-1;u.group.reserved=0;u.group.held=false;}
int main(){int cases=0;CvPlot home,port;CvUnit ship={&port,9,3};target=&ship;CvSelectionGroup remainder;
 for(int r=0;r<1000;++r)for(int mode=0;mode<4;++mode)for(int volume=1;volume<4;++volume){
  Unit u;setup(u,&home,mode,volume);ship.cargo=3;walked=boarded=0;
  bool result=u.after(&u.group,&remainder,&ship,2,2);
  if(mode>=2){assert(result&&u.loaded&&boarded==1&&!u.rejoined&&!u.group.held);assert(u.m_aiNavalCommitment[NavalCommitment::KIND]==NavalCommitment::NONE);}
  else if(mode==1){assert(result&&!u.loaded&&u.group.held&&u.group.reserved==&ship&&u.group.mission==2&&!u.rejoined);}
  else{assert(!result&&!u.loaded&&u.rejoined&&!u.group.held);}
  ++cases;
 }
 // Original observed failure: all800 reach the same port, none boards,
 // then guarding replaces their load reservation. Correct dispatch fills
 // six remaining seats and stops selection before moving the other794.
 int oldMoves=0,newMoves=0;
 for(int version=0;version<2;++version){ship.cargo=3;walked=boarded=0;
  for(int i=0;i<800;++i){Unit u;setup(u,&home,2);
   if(!u.canLoadOntoUnit(&ship,ship.plot()))continue;
   if(version)u.after(&u.group,0,&ship,2,2);else u.before(&u.group,0,&ship,2,2);
  }
  if(version){newMoves=walked;assert(boarded==6&&ship.cargo==9);}else{oldMoves=walked;assert(boarded==0&&ship.cargo==3);}
 }
 assert(oldMoves==800&&newMoves==6);
 // Partial journey with an empty queue: only six groups can reserve seats.
 ship.cargo=3;int reserved=0;walked=boarded=0;
 for(int i=0;i<800;++i){Unit u;setup(u,&home,1);if(ship.space-ship.cargo-reserved<1)continue;
  assert(u.after(&u.group,0,&ship,2,2)&&u.group.held);reserved+=u.volume;
 }
 assert(walked==6&&reserved==6&&boarded==0);
 // Existing queued continuation must survive; capacity exhaustion must not
 // invent a reservation or a successful boarding.
 Unit queued;setup(queued,&home,3);ship.cargo=9;
 assert(queued.after(&queued.group,0,&ship,2,2)&&!queued.loaded&&!queued.group.held&&queued.group.queue==1);
 printf("PASS %d actual dispatch branches; 800 unboarded marches -> %d completed boardings; 800 partial marches -> %d reserved journeys; normal/Size Matters volumes, failed moves, rejoin and queued continuation\n",cases,newMoves,reserved);
}
'''.replace('const CvPlot*=0,const CvUnit*=0','const CvPlot* =0,const CvUnit* =0').replace('OLD',old).replace('NEW',new)
compile_and_run(fixture,'LoadMissionCompletionRegression')
