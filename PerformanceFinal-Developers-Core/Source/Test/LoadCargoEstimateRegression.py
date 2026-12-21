"""Actual deferred estimate, with independent transport gates and fresh calls."""
from NativeRegression import ROOT, function, compile_and_run

source = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
load = function(source, 'bool CvUnitAI::AI_load(')
estimate = function(load, 'if (!minCargoSpaceReady)')
# Keep the estimate behind every original prerequisite, before capacity ranking.
gates = ['if (hasCargo())', 'if (isCargo())', 'area()->getNumAIUnits',
         'getUnitsByAIRole(eUnitAI)', 'canLoadOntoUnit(pLoopUnit',
         'if (iCargoSpaceAvailable > 0 && (!assaultTarget',
         'if (eTransportedUnitAI == NO_UNITAI', 'if (iMinCargo == -1',
         'if (!minCargoSpaceReady)', 'if (iMinCargoSpace == -1']
assert [load.index(x) for x in gates] == sorted(load.index(x) for x in gates)
assert 'bool minCargoSpaceReady = eMinCargoSpaceUnitAI == NO_UNITAI;' in load
assert source.count('getBestUnitTypeCargoVolume(UNITAI_ASSAULT_SEA)') == 0
assert ', MAX_INT, NULL, UNITAI_WORKER)' in source
assert ', 4, NULL, UNITAI_ASSAULT_SEA)' in source
assert ', 0, MAX_INT, NULL, UNITAI_ASSAULT_SEA)' in source

fixture = r'''
#include <cassert>
#include <cstdio>
#include <vector>
typedef int UnitAITypes;
enum { NO_UNITAI=-1 };
struct Player {
 int calls, volume;
 int getBestUnitTypeCargoVolume(int) { ++calls; return volume; }
} player;
#define GET_PLAYER(owner) player
int getOwner() { return 0; }
struct Ship { bool legal, requestedCargo; int space, cargo; };
bool select(const std::vector<Ship>& ships, bool carrying, bool loaded,
            bool sameArea, int minCargo, int minSpace, int estimateRole) {
 if (carrying) return false;
 if (loaded) return true;
 if (!sameArea) return false;
 bool minCargoSpaceReady = estimateRole == NO_UNITAI;
 int iMinCargoSpace = minSpace;
 UnitAITypes eMinCargoSpaceUnitAI = estimateRole;
 for (size_t i=0; i<ships.size(); ++i) {
  const Ship& ship = ships[i];
  if (!ship.legal || ship.space<=0 || !ship.requestedCargo ||
      (minCargo!=-1 && ship.cargo<minCargo)) continue;
  ESTIMATE
  if (iMinCargoSpace==-1 || ship.space>=iMinCargoSpace) return true;
 }
 return false;
}
unsigned state=2781;
int rnd(int n) {state=state*1664525U+1013904223U;return (state>>8)%n;}
int main() {
 long skipped=0, evaluated=0;
 for(int trial=0;trial<40000;++trial) {
  std::vector<Ship> ships(rnd(30));
  for(size_t i=0;i<ships.size();++i) {
   ships[i].legal=rnd(3)!=0;ships[i].requestedCargo=rnd(3)!=0;
   ships[i].space=rnd(120);ships[i].cargo=rnd(8);
  }
  bool carrying=rnd(8)==0,loaded=rnd(8)==0,sameArea=rnd(3)!=0;
  int minCargo=rnd(6)-1,volume=rnd(60);
  bool expected=false, needsEstimate=false;
  if (!carrying) {
   if (loaded) expected=true;
   else if (sameArea) for(size_t i=0;i<ships.size();++i) {
    const Ship& s=ships[i];
    if(s.legal&&s.space>0&&s.requestedCargo&&(minCargo==-1||s.cargo>=minCargo)) {
     needsEstimate=true;
     if(s.space>=2*volume) expected=true;
    }
   }
  }
  player.volume=volume;player.calls=0;
  assert(select(ships,carrying,loaded,sameArea,minCargo,-1,7)==expected);
  assert(player.calls==int(needsEstimate));
  if(needsEstimate) ++evaluated;else ++skipped;
  player.calls=0;
  assert(select(ships,carrying,loaded,sameArea,minCargo,2*volume,NO_UNITAI)==expected);
  assert(player.calls==0); // Existing explicit thresholds never select a unit.
 }
 // No stale turn cache: changed availability/valuation is read on the next call.
 std::vector<Ship> ships(20);for(size_t i=0;i<ships.size();++i) {
  ships[i].legal=ships[i].requestedCargo=true;ships[i].space=19;ships[i].cargo=3;
 }
 player.calls=0;player.volume=10;
 assert(!select(ships,false,false,true,-1,-1,7)&&player.calls==1);
 player.volume=9;
 assert(select(ships,false,false,true,-1,-1,7)&&player.calls==2);
 printf("PASS 40000 cargo-estimate selections: %ld skipped, %ld evaluated once; exact thresholds, cargo state, area, availability changes and many rejected ships\n",skipped,evaluated);
}
'''
compile_and_run(fixture.replace('ESTIMATE', estimate), 'load_cargo_estimate')
