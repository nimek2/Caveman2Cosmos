"""Check the production camera gate against repeated input and delayed rendering."""
from NativeRegression import compile_and_run
compile_and_run(r'''
#include <cassert>
#include <cstdio>
#include "ViewportUnitNavigation.h"
int main(){
 ViewportUnitNavigation::Gate gate;assert(!gate.pending());
 gate.begin(10);assert(gate.pending()&&!gate.renderedSinceStart(11));
 for(int i=0;i<100;++i)gate.observe(10,true,false);
 assert(gate.pending()); // Re-entrant input cannot count as render frames.
 gate.observe(11,true,false);assert(gate.pending());
 gate.observe(12,true,true);gate.observe(13,true,true);assert(gate.pending());
 gate.observe(14,true,false);assert(gate.pending());
 for(int i=0;i<100;++i)gate.observe(14,true,false);assert(gate.pending());
 gate.observe(15,false,false);assert(gate.pending()); // Terrain/selection is not ready.
 gate.observe(16,true,false);assert(gate.pending());
 gate.observe(17,true,false);assert(!gate.pending());
 gate.begin(20);gate.observe(22,true,false);gate.observe(23,true,true);
 gate.observe(24,true,false);assert(gate.pending());gate.observe(25,true,false);assert(!gate.pending());
 gate.begin(30);gate.clear();assert(!gate.pending());
 gate.begin(~0u-1);assert(!gate.renderedSinceStart(~0u));assert(gate.renderedSinceStart(0));
 gate.observe(0,true,false);assert(gate.pending());gate.observe(1,true,false);assert(!gate.pending());
 puts("PASS actual unit navigation gate: repeated input, same-frame callbacks, moving camera, terrain readiness, interrupted settling, lifecycle and frame rollover");
}
''', 'ViewportUnitNavigation')
