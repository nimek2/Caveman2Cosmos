"""Actual VC71 pool, actual nodes/initializer: objects must exist before indexing."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
current=(ROOT/'Sources/CvPathGenerator.h').read_text(encoding='latin1')
implementation=subprocess.check_output(['git','log','-1','--format=%H','-S','newBucket->resize(range','--','Sources/CvPathGenerator.h'],cwd=ROOT,text=True).strip()
base=implementation+'^' if implementation else 'HEAD'
old=subprocess.check_output(['git','show',base+':Sources/CvPathGenerator.h'],cwd=ROOT).decode('latin1')
def pool(s):return 'template<class T>\n'+function(s,'class CvAllocationPool\n{')+';'
node=function(current,'class CvPathNode\n{')+';'
assert node==function(old,'class CvPathNode\n{')+';'
cpp=(ROOT/'Sources/CvPathGenerator.cpp').read_text(encoding='latin1')
init=function(cpp,'CvPathNode*\tCvPathGenerator::allocatePathNode(')
assert init==function(subprocess.check_output(['git','show','HEAD:Sources/CvPathGenerator.cpp'],cwd=ROOT).decode('latin1'),'CvPathNode*\tCvPathGenerator::allocatePathNode('),'Exclude unrelated working changes'
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#include <ctime>
#define MAX_INT INT_MAX
#define PROFILE_EXTRA_FUNC()
#define SAFE_DELETE(p) {delete(p);(p)=NULL;}
int range(int n,int lo,int hi){return std::max(lo,std::min(n,hi));}
class CvPlot;
NODE
namespace Old{OLD}
namespace New{NEW}
struct Tracked{static int live,ctors,dtors;int magic,value;
 Tracked():magic(71823),value(0){++live;++ctors;}
 Tracked(const Tracked&o):magic(o.magic),value(o.value){assert(magic==71823);++live;++ctors;}
 ~Tracked(){assert(magic==71823);--live;++dtors;}
};int Tracked::live=0;int Tracked::ctors=0;int Tracked::dtors=0;
struct CvPathGenerator{New::CvAllocationPool<CvPathNode>*m_nodeAllocationPool;CvPathNode*allocatePathNode();};
INITIALIZER
int main(){
 {Old::CvAllocationPool<Tracked> p;for(int i=0;i<3000;++i)p.allocateNode();assert(Tracked::live==0&&Tracked::ctors==0);}
 assert(Tracked::dtors==0); // Legacy vector size is zero: no constructors/destructors ever run.
 int constructed=0;
 {New::CvAllocationPool<Tracked> p;std::vector<Tracked*> addresses;
  for(int i=0;i<3000;++i){Tracked*t=p.allocateNode();assert(t->magic==71823&&t->value==0);t->value=i+1;addresses.push_back(t);}
  assert(Tracked::live>=3000);constructed=Tracked::ctors;int live=Tracked::live;
  clock_t begin=clock();
  for(int pass=0;pass<3000;++pass){p.reset();
#ifdef DYNAMIC_PATH_STRUCTURE_VALIDATION
   assert(!p.isAllocated(addresses[0]));
#endif
   for(int i=0;i<3000;++i){Tracked*t=p.allocateNode();assert(t==addresses[i]&&t->value==i+1);
#ifdef DYNAMIC_PATH_STRUCTURE_VALIDATION
    assert(p.isAllocated(t));
#endif
   }
  }
  assert(Tracked::ctors==constructed&&Tracked::live==live);
  printf("Hot pool 9000000 reused allocations %.3fs; no new object construction after warmup; pool bytes %u/%u\n",double(clock()-begin)/CLOCKS_PER_SEC,unsigned(sizeof(Old::CvAllocationPool<Tracked>)),unsigned(sizeof(p)));
 }
 assert(Tracked::live==0&&Tracked::ctors==Tracked::dtors);
 {New::CvAllocationPool<CvPathNode> p;CvPathGenerator g;g.m_nodeAllocationPool=&p;
  for(int i=0;i<4000;++i){CvPathNode*n=g.allocatePathNode();assert(n->m_iModificationSeq==0&&n->m_iBestToEdgeCost==0&&n->m_iLowestPossibleCostFrom==0);assert(n->m_iPathSeq==-1&&n->m_iLowestDequeueCost==MAX_INT&&n->m_iRecalcThreshold==MAX_INT);assert(!n->m_parent&&!n->m_firstChild&&!n->m_plot&&!n->m_bIsKnownRoute);}
 }
 assert(sizeof(Old::CvAllocationPool<Tracked>)==sizeof(New::CvAllocationPool<Tracked>));
 printf("PASS real legacy constructor omission reproduced; %d constructed instances balanced with destruction; stable bucket growth/addresses, actual path-node defaults, cached reuse; no added instance fields\n",constructed);
}
'''.replace('NODE',node).replace('OLD',pool(old)).replace('NEW',pool(current)).replace('INITIALIZER',init)
compile_and_run(fixture,'path_allocation_lifetime')
compile_and_run('#define DYNAMIC_PATH_STRUCTURE_VALIDATION\n'+fixture,'path_allocation_lifetime_validation')
