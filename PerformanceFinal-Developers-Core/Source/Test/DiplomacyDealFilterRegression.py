"""Exercise the production partner/deal guard against an independent oracle."""
from NativeRegression import ROOT, compile_and_run, function

text=function((ROOT/'Sources/CvPlayerAI.cpp').read_text('latin1'),'void CvPlayerAI::AI_doDiplo(')
start=text.index('foreach_(CvDeal & kLoopDeal, GC.getGame().deals())')
guard=text[start:text.index('bool bCancelDeal = false;',start)]
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
typedef int PlayerTypes;
#define foreach_(decl,range) for(decl:range)
long cancelChecks=0;
struct CvDeal{int id,a,b,born;bool cancel;
 int getFirstPlayer()const{return a;}int getSecondPlayer()const{return b;}int getInitialGameTurn()const{return born;}
 bool isCancelable(int){++cancelChecks;return cancel;}};
struct Game{int turn;std::vector<CvDeal> entries;int getGameTurn()const{return turn;}std::vector<CvDeal>&deals(){return entries;}}game;
struct Globals{Game&getGame(){return game;}}GC;
struct CvPlayerAI{int owner,length;int getID()const{return owner;}int getTreatyLength()const{return length;}
 std::vector<int> accepted;void scan(int iI);};
void CvPlayerAI::scan(int iI){
'''+guard+r'''
 accepted.push_back(kLoopDeal.id);
 }}}
unsigned seed=73;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
int main(){long baselineChecks=0,filteredChecks=0;
 for(int test=0;test<10000;++test){CvPlayerAI player;player.owner=rnd(16);player.length=1+rnd(35);int partner=rnd(16);game.turn=rnd(300);
  game.entries.clear();std::vector<int> expected;long expectedChecks=0;
  for(int i=0;i<100;++i){CvDeal d={i,rnd(16),rnd(16),rnd(350),rnd(2)!=0};game.entries.push_back(d);
   bool pair=(d.a==player.owner&&d.b==partner)||(d.a==partner&&d.b==player.owner);
   if(pair&&game.turn-d.born>=2*player.length){++expectedChecks;if(d.cancel)expected.push_back(i);}}
  cancelChecks=0;player.scan(partner);assert(player.accepted==expected);assert(cancelChecks==expectedChecks);
  baselineChecks+=100;filteredChecks+=cancelChecks;
 }
 assert(filteredChecks<baselineChecks/20);
 printf("PASS deal filter: 10000 live-order comparisons, reversed parties, young/future deals and cancellation results. Expensive checks %ld -> %ld\n",baselineChecks,filteredChecks);
}
'''
if __name__=='__main__':compile_and_run(fixture,'diplomacy_deal_filter')
