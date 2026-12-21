"""Execute actual cross-city guard dispatch: eligibility, role, reservation and lifetime."""
from NativeRegression import ROOT, function, compile_and_run

source = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
guard = function(source, 'bool CvUnitAI::AI_guardCity(')
start = guard.rindex('if ((pBestPlot != NULL) && (pBestGuardPlot != NULL))')
dispatch = function(guard[start:], 'if ((pBestPlot != NULL) && (pBestGuardPlot != NULL))')
role_change=function(source,'void CvUnitAI::AI_setUnitAIType(')
assert 'joinGroup(NULL);' in role_change
fixture = r'''
#include <cassert>
#include <cstdio>
typedef int PlayerTypes;
enum {MISSION_MOVE_TO=0,MISSIONAI_GUARD_CITY=5,UNITAI_CITY_DEFENSE=10};
#define FAssert(x) assert(x)
struct CvUnitAI;typedef CvUnitAI CvUnit;
struct CvCity{int owner;int getOwner(){return owner;}};
struct CvPlot{int x,y;CvCity* city;int getX(){return x;}int getY(){return y;}CvCity* getPlotCity(){return city;}};
struct Player{CvUnit* alive;CvUnit* getUnit(int id){assert(id==7);return alive;}} player;
#define GET_PLAYER(x) player
struct CvSelectionGroup{CvUnit* chosen;CvPlot* goal;bool accepted,kill;int orders;
 CvUnit* AI_ejectBestDefender(const CvPlot*){return chosen;}
 bool pushMissionInternal(int mission,int x,int y,int flags,bool a,bool b,int ai,const CvPlot* target){
  assert(mission==MISSION_MOVE_TO&&x==9&&y==8&&flags==0&&!a&&!b&&ai==MISSIONAI_GUARD_CITY);
  goal=const_cast<CvPlot*>(target);++orders;if(kill)player.alive=0;return accepted;
 }};
struct CvUnitAI{CvSelectionGroup* group;CvCity* garrison;int role,joins;bool arrived;
 CvSelectionGroup* getGroup(){return group;}int getOwner(){return 0;}int getID(){return 7;}
 void AI_setAsGarrison(CvCity* c){garrison=c;}void AI_setUnitAIType(int r){if(role!=r){role=r;++joins;group->orders=0;group->goal=0;}}
 void joinGroup(CvSelectionGroup* g){group=g;++joins;}bool atPlot(const CvPlot* p){return p->x==100&&arrived;}
 bool dispatch(CvPlot* pBestPlot,CvPlot* pBestGuardPlot){BODY return false;}
};
int main(){int cases=0;
 for(int repeat=0;repeat<2000;++repeat)for(int bits=0;bits<256;++bits){
  CvCity city;city.owner=(bits&32)?1:0;CvPlot next={9,8,0},target={100,10,(bits&16)?0:&city};
  CvSelectionGroup main,split;main.orders=split.orders=0;main.goal=split.goal=0;
  main.accepted=split.accepted=(bits&2)!=0;main.kill=split.kill=(bits&4)!=0;
  CvUnitAI unit,other;unit.group=&main;other.group=(bits&8)?&split:&main;
  unit.garrison=other.garrison=0;const int initialRole=(bits&128)?UNITAI_CITY_DEFENSE:4;unit.role=other.role=initialRole;unit.joins=other.joins=0;unit.arrived=other.arrived=(bits&64)!=0;
  CvUnitAI* defender=(bits&8)?&other:&unit;main.chosen=(bits&1)?defender:0;
  player.alive=defender;bool handled=unit.dispatch(&next,&target);
  if(!(bits&1)){
   assert(!handled&&main.orders==0&&split.orders==0&&defender->role==initialRole&&defender->joins==0);
  }else{
   const bool converted=!(bits&4)&&(bits&2)&&(bits&64)&&target.city&&city.owner==0&&initialRole!=UNITAI_CITY_DEFENSE;
   assert(main.orders+split.orders==(converted?0:1));assert((bits&8?split.goal:main.goal)==(converted?0:&target));
   if(bits&4){assert(handled&&defender->joins==0&&defender->garrison==0);}
   else if(bits&2){
    assert(handled==!(bits&8));assert(defender->joins==(converted?1:0));
    bool mark=target.city&&city.owner==0;
    assert(defender->garrison==(mark?&city:0));assert(defender->role==(mark&&(bits&64)?UNITAI_CITY_DEFENSE:initialRole));
   }else{assert(!handled&&defender->group==&main&&defender->joins==1&&defender->garrison==0&&defender->role==initialRole);}
  }
  ++cases;
 }
 printf("PASS %d actual cross-city reinforcement branches: no incapable guard shuttles, final-city reservation, garrison only on success, travelling queue preserved, role conversion only on arrival, original-group continuation, rollback and synchronous unit death\n",cases);
}
'''.replace('BODY', dispatch)
compile_and_run(fixture, 'guard_reinforcement_contract')
