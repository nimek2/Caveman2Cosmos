"""Check the actual staging-city route loop against exhaustive selection."""
from NativeRegression import ROOT, function, compile_and_run

text = (ROOT / 'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
body = function(text, 'bool CvUnitAI::AI_moveToStagingCity()')
loop = function(body, 'for (std::multimap<int, std::pair<CvCity*, int> >::reverse_iterator')

source = r"""
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include <map>
#include <utility>
#define PROFILE(x)
enum { MOVE_IGNORE_DANGER = 1 };
struct CvPlot { int turns, lower; bool reachable, safe; };
struct CvCity {
 CvPlot target;
 CvPlot* plot() { return &target; }
};
typedef std::multimap<int, std::pair<CvCity*, int> > Candidates;
struct Probe {
 int calls;
 CvPlot* last;
 CvPlot intermediate;
 bool generatePath(CvPlot* p, int flags, bool reuse, int* turns, int limit) {
  assert(flags == MOVE_IGNORE_DANGER && reuse && limit >= 0);
  ++calls;
  last = p;
  *turns = p->turns;
  return p->reachable && *turns <= limit;
 }
 CvPlot* getPathEndTurnPlot() { return last->safe ? last : &intermediate; }
 bool exposedToDanger(CvPlot* p, int) { return p == &intermediate; }
 CvCity* choose(Candidates& orderedTargets);
};
namespace ContractTravel {
 bool mayArrive(const Probe*, const CvPlot* p, int limit) { return p->lower <= limit; }
}

CvCity* Probe::choose(Candidates& orderedTargets) {
 CvCity* pBestCity = NULL;
 CvPlot* pBestPlot = NULL;
 CvPlot* endTurnPlot = NULL;
 int iBestValue = 0, iValue, iPathTurns;
 SELECT
 assert((pBestCity == NULL) == (pBestPlot == NULL));
 return pBestCity;
}

CvCity* exhaustive(const Candidates& cities) {
 CvCity* best = NULL;
 int bestScore = 0;
 for (Candidates::const_iterator it = cities.begin(); it != cities.end(); ++it) {
  CvCity* city = it->second.first;
  const int score = it->second.second / (5 + city->target.turns);
  if (city->target.reachable && city->target.safe && score > bestScore) {
   bestScore = score;
   best = city;
  }
 }
 return best;
}

void add(Candidates& set, CvCity& city, int rank, int value, int turns, int lower, bool reachable, bool safe) {
 city.target.turns = turns;
 city.target.lower = lower;
 city.target.reachable = reachable;
 city.target.safe = safe;
 set.insert(std::make_pair(rank, std::make_pair(&city, value)));
}
unsigned state = 1461;
int sample(int n) {
 state = state * 1664525U + 1013904223U;
 return (state >> 8) % n;
}
int main() {
 Probe probe;
 CvCity cities[64];
 {
  Candidates set;
  for (int i=0; i<48; ++i) add(set,cities[i],i,100+i,2,1,true,true);
  add(set,cities[48],55,5000,1,1,true,false);
  add(set,cities[49],54,5000,1,1,false,true);
  add(set,cities[50],53,600,0,0,true,true);
  add(set,cities[51],52,720,1,1,true,true);
  add(set,cities[52],51,960,4,4,true,true);
  probe.calls=0;
  assert(probe.choose(set)==&cities[51]); // zero-turn tie goes to earlier legacy rank
  assert(probe.calls==4); // unsafe, unreachable, winner and tie. Roads reject the last challenger.
  assert(exhaustive(set)==&cities[51]);
 }
 long pathCalls=0;
 for (int trial=0; trial<40000; ++trial) {
  Candidates set;
  for (int i=0; i<64; ++i) {
   const int turns=sample(24);
   const int lower=sample(turns+1);
   add(set,cities[i],sample(12),sample(500),turns,lower,sample(4)!=0,sample(5)!=0);
  }
  probe.calls=0;
  assert(probe.choose(set)==exhaustive(set));
  pathCalls+=probe.calls;
 }
 assert(pathCalls < 40000L*64);
 printf("PASS 40000 actual staging selections against exhaustive reference; legacy ties, turn zero, unsafe/unreachable fallback and bounds. Native path calls %ld of 2560000 possible\n",pathCalls);
}
"""
compile_and_run(source.replace('SELECT', loop), 'staging_city_choice')
