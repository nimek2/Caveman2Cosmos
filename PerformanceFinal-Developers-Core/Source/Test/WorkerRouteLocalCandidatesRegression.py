"""Compare the worker's local route candidates with the old territory scan."""
from NativeRegression import ROOT, compile_and_run, function

source = (ROOT / 'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
collect = function(source, 'static void collectLocalWorkerRoutePlots(')
selector = function(source, 'bool CvUnitAI::AI_routeTerritory(')
assert selector.index('localPathReady=true;break;') < selector.index('getOwnedPlotIndices()')
assert 'band == 0 ? localPlots : GET_PLAYER(ePlayer).getOwnedPlotIndices()' in selector

fixture = r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <vector>
#define foreach_(decl, range) for (size_t ix=0; ix<(range).size(); ++ix) for (bool once=true; once;) for (decl=(range)[ix]; once; once=false)
typedef int PlayerTypes;
struct CvPlot {
 int x,y,owner;
 int getX() const {return x;}
 int getY() const {return y;}
 int getOwner() const {return owner;}
 const std::vector<const CvPlot*>& rect(int,int) const;
};
struct CvMap {
 int width,height;
 bool wrapX,wrapY;
 std::vector<CvPlot> plots;
 int plotNum(int x,int y) const {return y*width+x;}
 const CvPlot* plot(int x,int y) const {
  if(wrapX)x=(x%width+width)%width;
  if(wrapY)y=(y%height+height)%height;
  return x>=0&&x<width&&y>=0&&y<height ? &plots[plotNum(x,y)] : NULL;
 }
} map;
std::vector<const CvPlot*> rectangle;
const std::vector<const CvPlot*>& CvPlot::rect(int xRange,int yRange) const {
 assert(xRange==2&&yRange==2);
 return rectangle;
}
int stepDistance(int x,int y,int a,int b) {
 int dx=abs(x-a),dy=abs(y-b);
 if(map.wrapX)dx=std::min(dx,map.width-dx);
 if(map.wrapY)dy=std::min(dy,map.height-dy);
 return std::max(dx,dy);
}
COLLECT
static unsigned seed=337;
int draw(int n) {seed=1664525U*seed+1013904223U;return (seed>>8)%n;}
int main() {
 long oldVisits=0,newVisits=0;
 for(int trial=0;trial<6000;++trial) {
  map.width=1+draw(80);map.height=1+draw(60);
  map.wrapX=draw(2)!=0;map.wrapY=draw(2)!=0;
  map.plots.resize(map.width*map.height);
  for(int i=0;i<(int)map.plots.size();++i) {
   CvPlot& p=map.plots[i];p.x=i%map.width;p.y=i/map.width;p.owner=draw(5)-1;
  }
  const int owner=draw(4);
  const CvPlot& origin=map.plots[draw((int)map.plots.size())];
  rectangle.clear();
  for(int dx=-2;dx<=2;++dx)for(int dy=-2;dy<=2;++dy) {
   const CvPlot* p=map.plot(origin.x+dx,origin.y+dy);
   if(p)rectangle.push_back(p);
  }
  std::vector<int> expected,actual;
  for(int i=(int)map.plots.size()-1;i>=0;--i) {
   const CvPlot& p=map.plots[i];
   if(p.owner!=owner)continue;
   ++oldVisits;
   if(stepDistance(origin.x,origin.y,p.x,p.y)<=2)expected.push_back(i);
  }
  collectLocalWorkerRoutePlots(map,origin,owner,actual);
  std::reverse(actual.begin(),actual.end());
  assert(actual==expected);
  newVisits+=(long)rectangle.size();
 }
 assert(newVisits*5<oldVisits);
 printf("PASS 6000 identical local worker route sequences, including wrapped maps and tie order; examined plots %ld -> %ld\n",oldVisits,newVisits);
}
'''
compile_and_run(fixture.replace('COLLECT', collect), 'worker_route_local_candidates')
