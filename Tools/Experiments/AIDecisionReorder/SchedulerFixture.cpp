
#include <cassert>
#include <cstdio>
enum {MAX_PC_PLAYERS=4};
#include "SerialCivPhases.h"
int main(){using namespace SerialCivPhases;
 for(int turn=0;turn<10000;++turn){
  assert(state().phase==Normal);for(int p=3;p>=0;--p){assert(queue(turn,p,(p+turn)%2!=0));assert(!queue(turn,p,false));}
  assert(!queue(turn,-1,false));assert(!queue(turn,4,false));assert(deferAssignments(turn,0)==enabled());assert(!deferAssignments(turn,4));assert(!deferAssignments(turn+1,0));
  {Scope prep(PrepareMoves,0);assert(preparing(0)==enabled());assert(!settling(0));preparedCity(0,99);}
  finishMoves(turn);assert(!deferAssignments(turn,0));for(int p=0;p<4;++p){assert(take(turn)==p);assert(wasGolden(p)==((p+turn)%2!=0));Scope settle(SettleEconomy,p);assert(settling(p)==enabled());assert(cityPrepared(p,99)==(enabled()&&p==0));
   {Scope nested(PrepareMoves,3);assert(preparing(3)==enabled());assert(!settling(p));}assert(settling(p)==enabled());assert(!queue(turn,p,false));}
  assert(take(turn)==-1);assert(state().phase==Normal);assert(take(turn+1)==-1);
 }
 reset();assert(state().turn==-1&&state().cities.empty());for(int p=0;p<4;++p)assert(state().work[p]==0);
 puts("PASS 10000 rounds: once-only accounting, ascending settlement, NPC bounds, golden-age snapshot, nested scopes, city owner identity, epoch and load reset.");
}
