"""Execute actual border preflight: don't move between already-suitable edges."""
from NativeRegression import ROOT,function,compile_and_run
body=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),'bool CvUnitAI::AI_moveToBorders(')
owned=function(body,'if (plot()->getOwner() != getOwner())')
edge=function(body,'foreach_(const CvPlot* borderPlot, plot()->adjacent())')
assert body.index(edge)<body.index('\tdo\n'), 'preflight must precede the perimeter/path scan'
fixture=r'''
#include <vector>
#include <cstdio>
#include <cassert>
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
struct CvPlot {int owner;bool water;std::vector<const CvPlot*> nearby;int getOwner()const{return owner;}
 bool isWater()const{return water;}const std::vector<const CvPlot*>& adjacent()const{return nearby;}};
struct Unit {CvPlot center;int getOwner()const{return 3;}const CvPlot* plot()const{return &center;}bool needsSearch()const;};
bool Unit::needsSearch()const {
'''+owned+'\n'+edge+r'''
 return true;
}
int main(){int cases=0;
 for(int current=0;current<3;++current)for(int water=0;water<256;++water)for(int foreign=0;foreign<256;++foreign){
  Unit u;CvPlot p[8];u.center.owner=current==0?3:current==1?7:-1;
  bool expected=current==0;
  for(int i=0;i<8;++i){p[i].owner=(foreign&(1<<i))?7:3;p[i].water=(water&(1<<i))!=0;
   u.center.nearby.push_back(&p[i]);if(!p[i].water&&p[i].owner!=3)expected=false;}
  assert(u.needsSearch()==expected);++cases;
 }
 Unit lone;lone.center.owner=3;assert(lone.needsSearch());
 puts("PASS actual border preflight: internal/foreign/unowned origins, every eight-neighbour land/water/ownership combination, coast alone remains distinct from land border");
 printf("PASS %d cases; no path/RNG query or new persistent state\n",cases);
}
'''
compile_and_run(fixture,'border_positioning')
