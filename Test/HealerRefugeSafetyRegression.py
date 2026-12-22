"""Real nearest-city fallback: healing targets share the evacuation threshold."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
src=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
old=subprocess.check_output(['git','show','1f136cbea:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
fixture=r'''
#include <vector>
#include <cassert>
#define MAX_INT 2147483647
#include <cstdio>
#define PROFILE_FUNC()
#define FAssert(x) assert(x)
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix)for(bool once=true;once;)for(decl=(vec)[ix];once;once=false)
enum{UNITAI_HEALER=47,UNITAI_HEALER_SEA=49,MISSION_MOVE_TO,MOVE_AVOID_ENEMY_UNITS,MISSIONAI_HEAL_SUPPORT};
struct CvCity;
struct CvPlot{int id,land,turns;bool city,valid,enter,reachable,unsafe;CvCity* town;
 bool isCity(bool=true)const{return city;}int getArea()const{return land;}CvCity* getPlotCity()const{return town;}
 int getX()const{return id;}int getY()const{return 0;}};
struct CvCity{CvPlot tile;int area()const{return tile.land;}const CvPlot* plot()const{return &tile;}};
struct Player{std::vector<CvCity*> list;const std::vector<CvCity*>& cities()const{return list;}}player;
#define GET_PLAYER(x) player
struct Group{int selected,flags,mission;Group():selected(-1),flags(0),mission(-1){}
 bool pushMissionInternal(int,int x,int,int f,bool=false,bool=false,int ai=-1,const CvPlot*=0);
};
bool Group::pushMissionInternal(int,int x,int,int f,bool,bool,int ai,const CvPlot*){selected=x;flags=f;mission=ai;return true;}
struct Base{CvPlot origin;const CvPlot* end;Group group;int role,paths;Base():end(0),paths(0){origin.city=false;origin.id=100;}
 bool canMove()const{return true;}CvPlot* plot(){return &origin;}int getOwner()const{return 0;}int area()const{return 0;}int getArea()const{return 0;}
 bool AI_plotValid(const CvPlot* p)const{return p->valid;}bool canEnterPlot(const CvPlot* p)const{return p->enter;}
 bool exposedToDanger(const CvPlot* p,int odds)const{assert(odds==80);return p->unsafe;}
 bool atPlot(const CvPlot* p)const{return p==&origin;}int AI_getUnitAIType()const{return role;}
 bool generatePath(const CvPlot* p,int,bool,int* turns,int limit=MAX_INT){++paths;if(!p->reachable||p->turns>limit)return false;*turns=p->turns;end=p;return true;}
 const CvPlot* getPathEndTurnPlot()const{return end;}Group* getGroup(){return &group;}
};
namespace ContractTravel {bool mayArrive(const Base*,const CvPlot* p,int t){return p->turns<=t;}}
namespace UnitTravelConnectivity {
 bool landUnitCanReach(Base* u,const CvPlot* p){return u->plot()->land==p->land;}
 bool seaUnitCanReach(Base*,const CvPlot*){return true;}
}
struct Old:Base{bool AI_moveIntoNearestOwnedCity();};struct New:Base{bool AI_moveIntoNearestOwnedCity();};
namespace scoring {HELPER}
OLD
NEW
unsigned seed=9712;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
int main(){int parity=0,safe=0;
 for(int trial=0;trial<16000;++trial){CvCity cities[24];player.list.clear();
  for(int i=0;i<24;++i){CvPlot& p=cities[i].tile;p.id=i;p.land=rnd(5)?0:1;p.turns=rnd(20);p.city=true;p.valid=rnd(8)!=0;p.enter=rnd(7)!=0;p.reachable=rnd(5)!=0;p.unsafe=rnd(3)==0;p.town=&cities[i];player.list.push_back(&cities[i]);}
  for(int mode=0;mode<3;++mode){Old a;New b;a.role=b.role=mode==0?0:mode==1?UNITAI_HEALER:UNITAI_HEALER_SEA;a.origin.city=b.origin.city=trial%7==0;
   bool previous=a.AI_moveIntoNearestOwnedCity(),got=b.AI_moveIntoNearestOwnedCity();
   if(mode==0){assert(previous==got&&a.group.selected==b.group.selected&&a.paths>=b.paths&&a.group.flags==b.group.flags);++parity;}
   else{int best=-1,turns=1000;
    if(!b.origin.city)for(int i=0;i<24;++i){const CvPlot& p=cities[i].tile;if(p.land==0&&p.valid&&p.enter&&p.reachable&&!p.unsafe&&p.turns<turns){best=i;turns=p.turns;}}
    assert(got==(best>=0)&&b.group.selected==best);++safe;
   }
  }
 }
 printf("PASS %d unchanged actual non-healer refuge selections and path order; %d healer/sea-healer fallback safety cases; occupied-city guard retained\n",parity,safe);
}
'''.replace('const CvPlot*=0','const CvPlot* = 0').replace('HELPER',function(src,'bool healerTargetSafe(').replace('const CvUnitAI* unit','const Base* unit')).replace('OLD',function(old,'bool CvUnitAI::AI_moveIntoNearestOwnedCity(').replace('CvUnitAI::','Old::')).replace('NEW',function(src,'bool CvUnitAI::AI_moveIntoNearestOwnedCity(').replace('CvUnitAI::','New::'))
compile_and_run(fixture,'HealerRefugeSafetyRegression')
