"""Actual city-defense boarding branch must keep its existing cargo hold."""
from NativeRegression import ROOT, function, compile_and_run
s=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
body=function(s,'void CvUnitAI::AI_cityDefenseMove(')
start=body.index('if (!bDanger',body.index('AI_travelToUpgradeCity()'))
block=function(body[start:],'if (!bDanger')
assert 'isCargo() || canSpareCityFerryEscort(this)' in block
fixture=r'''
#include <cassert>
#include <cstdio>
enum {UNITAI_SETTLER_SEA, MISSIONAI_LOAD_SETTLER, UNITAI_SETTLE, MOVE_SAFE_TERRITORY,
 GAMEOPTION_COMBAT_SIZE_MATTERS};
struct Plot{int owner;int getOwner(){return owner;}};
struct CvUnitAI {Plot tile;bool cargo,ready,accept;int loads,holds,reviews;
 Plot*plot(){return &tile;}int getOwner(){return 0;}bool isCargo()const{return cargo;}
 int SMCargoVolume(){return 100;}
 bool AI_load(int,int,int,int,int,int,int,int,int){
  if(cargo){++holds;return true;}
  if(accept){++loads;return true;}return false;
 }
 void review(bool bDanger);
};
bool canSpareCityFerryEscort(const CvUnitAI*u){return u->ready&&!u->cargo;}
struct Game{bool sm;bool isOption(int){return sm;}};
struct Globals{Game g;Game&getGame(){return g;}}GC;
'''
fixture+='void CvUnitAI::review(bool bDanger){'+block+'++reviews;}\n'
fixture+=r'''
int main(){
 for(int bits=0;bits<64;++bits){CvUnitAI u;u.tile.owner=(bits&1)?1:0;
  u.cargo=(bits&2)!=0;u.ready=(bits&4)!=0;u.accept=(bits&8)!=0;
  bool danger=(bits&16)!=0;GC.g.sm=(bits&32)!=0;u.loads=u.holds=u.reviews=0;
  u.review(danger);
  bool entered=!danger&&u.tile.owner==0;
  assert(u.holds==(entered&&u.cargo));assert(u.loads==(entered&&!u.cargo&&u.ready&&u.accept));
  assert(u.reviews==!(u.holds||u.loads));
 }
 puts("PASS 64 actual boarding branches: existing passengers hold before land guard/recruitment decisions; ordinary/Size Matters, owner, danger, surplus and failed loading preserved");
}
'''
compile_and_run(fixture,'escorted_passenger_hold')
