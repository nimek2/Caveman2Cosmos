"""Execute real protection/captive gates; signed balance is not enemy presence."""
import re
from NativeRegression import ROOT, function, compile_and_run

source = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
protect = function(source, 'bool CvUnitAI::AI_protectTarget(')
start = protect.index('// The signed balance')
end = protect.index('//Lots of Danger', start)
gate = protect[start:end] + ' return true;'
capture = (ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
start = capture.index('if (pPlot && !pPlot->isCity(false)')
end = capture.index('\n\t\t\t\t\t{', start)
capture_gate = capture[start:end] + ' return true; return false;'
assert 'isHumanPlayer()' in capture[start-150:start]

fixture = r'''
#include <cassert>
#include <cstdio>
struct Plot {int danger;bool threat,city;bool isCity(bool){return city;}};
struct Target {Plot tile;Plot* plot(){return &tile;}};
struct Player {
 int numeric,boolean;
 int AI_getPlotDanger(Plot* p,int=0,bool=true){++numeric;return p->danger;}
 bool AI_getAnyPlotDanger(Plot* p,int range,bool moves){assert(range==1&&!moves);++boolean;return p->threat;}
} player;
#define GET_PLAYER(x) player
struct Globals {bool disband;bool getDefineINT(const char*){return disband;}} GC;
int getOwner(){return 0;}
bool protect(Target* pTarget){PROTECT}
bool discard(Plot* pPlot){int eCapturingPlayer=0;CAPTURE}
int main(){int cases=0;
 for(int repeat=0;repeat<100;++repeat)for(int danger=-100;danger<=100;++danger)
 for(int threat=0;threat<2;++threat){
  Target t;t.tile.danger=danger;t.tile.threat=threat!=0;
  player.numeric=player.boolean=0;
  assert(protect(&t)==(threat!=0));assert(player.boolean==1);
  assert(player.numeric==(threat?1:0));
  // Negative/zero balance must not conceal real threats; friend-only plots
  // must not trigger the expensive numeric scan and offensive fallback.
  for(int city=0;city<2;++city)for(int enabled=0;enabled<2;++enabled){
   t.tile.city=city!=0;GC.disband=enabled!=0;
   assert(discard(&t.tile)==(!city&&enabled&&danger>0));
   assert(!discard(0));++cases;
  }
 }
 printf("PASS %d actual signed-danger gates: friendly captives retained, positive danger unchanged, protection respects threats at every signed balance; empty protection skips numeric query\n",cases);
}
'''.replace('PROTECT', gate).replace('CAPTURE', capture_gate)
compile_and_run(fixture, 'signed_danger_consumers')
