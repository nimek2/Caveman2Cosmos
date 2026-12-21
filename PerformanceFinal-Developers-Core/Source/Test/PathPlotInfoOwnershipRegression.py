"""Production allocation pool and plot metadata: colliding local generators."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvPathGenerator.cpp').read_text(encoding='latin1')
header=(ROOT/'Sources/CvPathGenerator.h').read_text(encoding='latin1')
old=subprocess.check_output(['git','show','fb1a828585a82b4d8578a2a8d65d5a38b8f8cfbc:Sources/CvPathGenerator.cpp'],cwd=ROOT).decode('latin1')
pool='template<class T>\n'+function(header,'class CvAllocationPool')+';\n'
info=function(source,'class CvPathGeneratorPlotInfo')+';\n'
store=function(source,'class CvPathPlotInfoStore')+';\n'
legacy=function(old,'class CvPathPlotInfoStore').replace('CvPathPlotInfoStore','LegacyPlotInfoStore')+';\n'
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define SAFE_DELETE(p) do {delete(p);(p)=NULL;}while(0)
int range(int value,int lo,int hi){return std::max(lo,std::min(hi,value));}
class CvPathGeneratorPlotInfo;
struct CvPlot {mutable int m_pathGenerationSeq=-1;mutable CvPathGeneratorPlotInfo* m_currentPathInfo=NULL;};
struct CvMap {};
struct CvPathNode {int id;};
POOL
INFO
LEGACY
STORE
int main(){
 CvMap map;CvPlot plot;CvPathNode a={1},b={2};
 {LegacyPlotInfoStore first(&map,0),second(&map,0);first.reset();second.reset();
  CvPathGeneratorPlotInfo* left=first.getPlotInfo(&plot);left->pNode=&a;
  assert(second.getPlotInfo(&plot)==left); // confirmed pre-fix sequence collision
 }
 // The old plot slot now points into a destroyed pool. New stores ignore it.
 plot.m_currentPathInfo=reinterpret_cast<CvPathGeneratorPlotInfo*>(0x212d);plot.m_pathGenerationSeq=1;
 CvPathPlotInfoStore first(&map,0);first.reset();
 CvPathGeneratorPlotInfo* left=first.getPlotInfo(&plot);assert(!left->pNode);left->pNode=&a;
 {CvPathPlotInfoStore second(&map,0);second.reset();
  CvPathGeneratorPlotInfo* right=second.getPlotInfo(&plot);assert(right!=left&&!right->pNode);right->pNode=&b;
  assert(first.getPlotInfo(&plot)==left&&left->pNode==&a);
  first.clearPlotInfo(&plot);assert(!left->pNode&&right->pNode==&b);left->pNode=&a;
  second.reset();assert(second.getPlotInfo(&plot,false)==NULL);
  assert(first.getPlotInfo(&plot)->pNode==&a);
 }
 assert(first.getPlotInfo(&plot)->pNode==&a);
 CvPlot plots[1000];
 for(int i=0;i<1000;++i){CvPathGeneratorPlotInfo* entry=first.getPlotInfo(&plots[i]);entry->m_iEdgesValidated=i+1;}
 for(int i=0;i<1000;++i)assert(first.getPlotInfo(&plots[i])->m_iEdgesValidated==i+1);
 first.reset();assert(first.getPlotInfo(&plot,false)==NULL);
 for(int i=0;i<1000;++i){CvPathPlotInfoStore local(&map,0);local.reset();
  CvPathGeneratorPlotInfo* entry=local.getPlotInfo(&plot);assert(!entry->pNode&&!entry->m_iEdgesValidated&&!entry->bKnownInvalidNode);entry->pNode=&b;
 }
 CvPlot* destroyed=new CvPlot;first.getPlotInfo(destroyed);delete destroyed;
 first.reset(); // reset/destruction never dereference borrowed plots
 puts("PASS production plot-info ownership: reproduces old collision, ignores freed plot slots, interleaved live stores, independent clear/reset/destruction, bucket collisions and pool reuse");
}
'''
compile_and_run(fixture.replace('POOL',pool).replace('INFO',info).replace('LEGACY',legacy).replace('STORE',store),'PathPlotInfoOwnership')
