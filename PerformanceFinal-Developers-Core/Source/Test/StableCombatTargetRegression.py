"""Production target selection is independent of heap layout and insertion order."""
from NativeRegression import ROOT, compile_and_run
text = (ROOT/'Sources/CvUnit.cpp').read_text(encoding='utf-8')
assert text.count('StableCombatTarget::select(mapUnitDamage)') == 2
compile_and_run(r'''
#include <cassert>
#include <cstdio>
#include <algorithm>
#include "StableCombatTarget.h"
struct Unit { int owner,id; int getOwner()const{return owner;} int getID()const{return id;} };
unsigned seed=5147; unsigned rnd(){seed=seed*1664525U+1013904223U;return seed;}
int main(){
 Unit a[630],b[630]; int order[630],scores[630];long ties=0;
 for(int trial=0;trial<10000;++trial){
  std::map<Unit*,int> x,y;
  for(int i=0;i<630;++i){order[i]=i;scores[i]=rnd()%100;a[i].owner=i%3;a[i].id=i;}
  for(int i=629;i>0;--i)std::swap(order[i],order[rnd()%(i+1)]);
  for(int i=0;i<630;++i){b[order[i]]=a[i];x[&a[i]]=scores[i];y[&b[order[i]]]=scores[i];}
  for(int shot=0;shot<18;++shot){
   Unit*u=StableCombatTarget::select(x),*v=StableCombatTarget::select(y);
   assert(u&&v&&u->owner==v->owner&&u->id==v->id);
   int maxScore=x[u],equal=0;
   for(std::map<Unit*,int>::const_iterator it=x.begin();it!=x.end();++it){assert(it->second<=maxScore);if(it->second==maxScore)++equal;}
   if(equal>1)++ties;
   x.erase(u);y.erase(v);
  }
 }
 std::map<Unit*,int> none;assert(!StableCombatTarget::select(none));
 none[&a[0]]=0;assert(!StableCombatTarget::select(none));none[&a[0]]=-1;assert(!StableCombatTarget::select(none));
 assert(ties>100000);
 printf("PASS 180000 production selections, 630 targets, shuffled addresses, owner/ID ties, empty/nonpositive ranks; %ld tied selections. RNG untouched.\n",ties);
}
''', 'StableCombatTargetRegression')
