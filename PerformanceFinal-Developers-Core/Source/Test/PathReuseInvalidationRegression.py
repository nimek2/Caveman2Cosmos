"""Execute both actual reuse-validation loops with live/cache disagreement."""
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvPathGenerator.cpp').read_text(encoding='latin1')
needle='for (CvPath::const_iterator itr = m_generatedPath.begin(); itr != m_generatedPath.end(); ++itr)'
main=function(source,'bool CvPathGenerator::generatePathInternal(')
alternate=function(source,'bool CvPathGenerator::newgeneratePath(')
assert main.index('PathDestinationCheck::validate(')<main.index(needle)
assert alternate.index('m_TerminusValidFunc(')<alternate.index(needle)
loops=[function(body,needle) for body in (main,alternate)]
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#define PATH_OPP_EDGE(x)
struct CvPlot {bool valid;static int epoch;static void NextCachePathEpoch(){++epoch;}};
int CvPlot::epoch=0;
struct CvSelectionGroup {
 static int clears;static CvSelectionGroup* cached;
 static void setGroupToCacheFor(CvSelectionGroup* group){if(cached!=group){++clears;cached=group;}}
};
int CvSelectionGroup::clears=0;CvSelectionGroup* CvSelectionGroup::cached=0;
struct CvPath {
 struct const_iterator {const CvPath* path;int pos;const_iterator(const CvPath* p,int n):path(p),pos(n){}
  const_iterator& operator++(){++pos;return *this;}bool operator!=(const const_iterator& b)const{return pos!=b.pos;}
  CvPlot* plot()const{return path->nodes[pos];}int turn()const{return 1;}};
 std::vector<CvPlot*> nodes;const_iterator begin()const{return const_iterator(this,0);}
 const_iterator end()const{return const_iterator(this,(int)nodes.size());}
};
static int liveChecks;
bool moveToValid(CvSelectionGroup*,CvPlot* plot,int){++liveChecks;return plot->valid;}
struct Engine {
 CvPath m_generatedPath;const CvPlot* m_pFrom;void* m_pBestTerminalNode;void* m_pReplacedNonTerminalNode;
 Engine():m_pFrom((CvPlot*)1),m_pBestTerminalNode((void*)1),m_pReplacedNonTerminalNode((void*)1){}
 bool mainLoop(CvPlot*,CvPlot*,CvSelectionGroup*,int);
 bool alternateLoop(CvPlot*,CvPlot*,CvSelectionGroup*,int);
};
'''
for name,loop in zip(('mainLoop','alternateLoop'),loops):
    fixture+='bool Engine::'+name+'(CvPlot* pFrom,CvPlot* pTo,CvSelectionGroup* pGroup,int iFlags){bool bExistingValid=true;\n'+loop+'\nreturn bExistingValid;}\n'
fixture+=r'''
int main(){int cases=0;
 for(int engine=0;engine<2;++engine)for(int size=1;size<=8;++size)
 for(int bits=0;bits<(1<<size);++bits)for(int flags=0;flags<16;++flags){
  Engine e;CvPlot nodes[8];CvSelectionGroup group;
  CvSelectionGroup::cached=&group;CvSelectionGroup::clears=0;CvPlot::epoch=0;liveChecks=0;
  bool expected=true;int expectedChecks=0;
  for(int i=0;i<size;++i){nodes[i].valid=(bits&(1<<i))!=0;e.m_generatedPath.nodes.push_back(&nodes[i]);}
  for(int i=1;i<size-1;++i){++expectedChecks;if(!nodes[i].valid){expected=false;break;}}
  bool actual=engine?e.alternateLoop(&nodes[0],&nodes[size-1],&group,flags):e.mainLoop(&nodes[0],&nodes[size-1],&group,flags);
  assert(actual==expected&&liveChecks==expectedChecks);
  assert((e.m_pFrom!=0)==expected&&(e.m_pBestTerminalNode!=0)==expected&&(e.m_pReplacedNonTerminalNode!=0)==expected);
  assert(CvPlot::epoch==(expected?0:1)&&CvSelectionGroup::clears==(expected?0:2));
  assert(CvSelectionGroup::cached==&group);++cases;
 }
 printf("PASS %d actual path reuse loops: origin/terminal distinction, live invalid intermediates drop frontier/validity/edge caches once; valid routes unchanged, group restored, no new state\n",cases);
}
'''
compile_and_run(fixture,'path_reuse_invalidation')
