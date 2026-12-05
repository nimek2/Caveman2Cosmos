"""Exercise the actual A* map rebind and plot-index ownership checks."""
from NativeRegression import ROOT, compile_and_run, function

source = (ROOT / 'Sources/CvPathGenerator.cpp').read_text()
group = (ROOT / 'Sources/CvSelectionGroup.cpp').read_text()
maps = (ROOT / 'Sources/CvMap.cpp').read_text()
map_header = (ROOT / 'Sources/CvMap.h').read_text()
globals_source = (ROOT / 'Sources/CvGlobals.cpp').read_text()
set_map = function(source, 'void CvPathGenerator::setMap(')
assert set_map.index('resetPathQueue(') < set_map.index('m_nodeAllocationPool->reset();')
uninit = function(maps, 'void CvMap::uninit(')
assert uninit.index('invalidatePathGeneratorForMap(this)') < uninit.index('SAFE_DELETE_ARRAY(m_pMapPlots)')
switch = function(globals_source, 'void cvInternalGlobals::switchMap(')
assert switch.index('setCurrentMap(eMap)') < switch.index('setPathGeneratorMap(&getMap())') < switch.index('getMap().afterSwitch()')
globals_init = function(globals_source, 'void cvInternalGlobals::init(')
assert globals_init.index('m_maps[i] = new CvMap') < globals_init.index('setPathGeneratorMap(&getMap())')
globals_uninit = function(globals_source, 'void cvInternalGlobals::uninit(')
assert globals_uninit.index('setPathGeneratorMap(NULL)') < globals_uninit.index('SAFE_DELETE(m_game)')

store = '\n'.join(function(source, signature) + ';' for signature in
                  ('class CvPathGeneratorPlotInfo', 'class CvPathPlotInfoStore'))
fixture = r'''
#include <cassert>
#include <cstdio>
#include <queue>
#include "PathQueueReset.h"
#define PROFILE_FUNC()

struct CvPathNode {};
class CvPathGeneratorPlotInfo;
struct CvPlot {
 int x,y;mutable int m_pathGenerationSeq;mutable CvPathGeneratorPlotInfo* m_currentPathInfo;
 CvPlot():x(0),y(0),m_pathGenerationSeq(-1),m_currentPathInfo(NULL){}
 int getX()const{return x;}int getY()const{return y;}
};
class CvMap {
 CvPlot* m_pMapPlots;
 int width,height;
public:
 CvMap(CvPlot* plots,int w,int h):m_pMapPlots(plots),width(w),height(h){}
 bool isPlot(int x,int y)const{return x>=0&&x<width&&y>=0&&y<height;}
 int plotNum(int x,int y)const{return y*width+x;}
 OWNED_INDEX
};
template<class T> struct CvAllocationPool {
 T nodes[16];int used;
 CvAllocationPool():used(0){}
 void reset(){used=0;}
 T* allocateNode(){assert(used<16);return &nodes[used++];}
};
ACTUAL_STORE
struct CvPath {
 CvPathNode* first;
 void Set(CvPathNode* node){first=node;}
};
struct CvPathGenerator {
 CvMap* m_map;
 int m_iSeq,m_iTurn,m_currentGroupMembershipChecksum,m_iTerminalNodeCost;
 unsigned long long m_nextQueueOrder;
 CvPathNode *m_pReplacedNonTerminalNode,*m_pBestTerminalNode;
 const CvPlot *m_pFrom,*m_pTerminalPlot;
 CvPath m_generatedPath;
 bool m_bFoundRoute,m_limitRoadCorridor;
 std::priority_queue<CvPathNode*> m_priorityQueue;
 CvAllocationPool<CvPathNode>* m_nodeAllocationPool;
 CvPathPlotInfoStore* m_plotInfo;
 CvPathGenerator(CvMap* map):m_map(map),m_nodeAllocationPool(new CvAllocationPool<CvPathNode>()),
  m_plotInfo(new CvPathPlotInfoStore(map,0)){reset();m_generatedPath.Set(NULL);}
 ~CvPathGenerator(){delete m_nodeAllocationPool;delete m_plotInfo;}
 void reset();void setMap(CvMap* map);const CvMap* getMap()const{return m_map;}
 void prime(const CvPlot& plot){
  CvPathNode* node=m_nodeAllocationPool->allocateNode();
  m_plotInfo->getPlotInfo(&plot)->pNode=node;
  m_pBestTerminalNode=node;m_pFrom=m_pTerminalPlot=&plot;
  m_generatedPath.Set(node);m_priorityQueue.push(node);
  m_bFoundRoute=m_limitRoadCorridor=true;m_iTurn=20;m_iTerminalNodeCost=100;
 }
};
struct CvSelectionGroup {
 struct CachedPathGenerator {
  CvPathGenerator generator;int clearCalls;
  CachedPathGenerator(CvMap* map):generator(map),clearCalls(0){}
  CvPathGenerator* get(){return &generator;}
  void clear(){++clearCalls;}
 };
 static CachedPathGenerator* m_cachedPathGenerator;
 static const CvSelectionGroup* m_pCachedMovementGroup;
 static void setPathGeneratorMap(CvMap*);
 static void invalidatePathGeneratorForMap(CvMap*);
};
CvSelectionGroup::CachedPathGenerator* CvSelectionGroup::m_cachedPathGenerator=NULL;
const CvSelectionGroup* CvSelectionGroup::m_pCachedMovementGroup=NULL;
ACTUAL_BINDING

int main(){
 CvPlot earthPlots[6],moonPlots[6],foreign;
 CvMap earth(earthPlots,3,2),moon(moonPlots,2,3),uninitialized(NULL,3,2);
 for(int i=0;i<6;++i){
  earthPlots[i].x=i%3;earthPlots[i].y=i/3;
  moonPlots[i].x=i%2;moonPlots[i].y=i/2;
 }
 assert(earth.plotIndexIfOwned(&earthPlots[4])==4&&moon.plotIndexIfOwned(&moonPlots[3])==3);
 assert(earth.plotIndexIfOwned(&moonPlots[3])==-1&&moon.plotIndexIfOwned(&earthPlots[4])==-1);
 assert(earth.plotIndexIfOwned(&foreign)==-1&&uninitialized.plotIndexIfOwned(&earthPlots[0])==-1);
 assert(earth.plotIndexIfOwned(NULL)==-1);

 CvSelectionGroup group;
 CvSelectionGroup::CachedPathGenerator cache(&earth);
 CvSelectionGroup::m_cachedPathGenerator=&cache;
 CvPathGenerator& generator=cache.generator;
 CvPathPlotInfoStore* store=generator.m_plotInfo;
 generator.prime(earthPlots[4]);CvSelectionGroup::m_pCachedMovementGroup=&group;
 CvSelectionGroup::setPathGeneratorMap(&moon);
 assert(generator.getMap()==&moon&&generator.m_plotInfo==store);
 assert(!generator.m_generatedPath.first&&!generator.m_pTerminalPlot&&!generator.m_bFoundRoute&&generator.m_iTerminalNodeCost==0);
 assert(!generator.m_limitRoadCorridor&&generator.m_priorityQueue.empty()&&generator.m_nodeAllocationPool->used==0);
 assert(!CvSelectionGroup::m_pCachedMovementGroup&&cache.clearCalls==1);
 assert(!store->getPlotInfo(&earthPlots[4],false));
 generator.prime(moonPlots[3]);
 CvSelectionGroup::setPathGeneratorMap(&earth);
 assert(generator.getMap()==&earth&&generator.m_plotInfo==store&&cache.clearCalls==2);
 assert(!store->getPlotInfo(&earthPlots[4],false)&&!store->getPlotInfo(&moonPlots[3],false));

 generator.prime(earthPlots[4]);
 CvSelectionGroup::invalidatePathGeneratorForMap(&moon);
 assert(generator.m_generatedPath.first&&cache.clearCalls==2);
 CvSelectionGroup::invalidatePathGeneratorForMap(&earth);
 assert(generator.getMap()==&earth&&generator.m_plotInfo==store&&cache.clearCalls==3);
 assert(!generator.m_generatedPath.first&&!store->getPlotInfo(&earthPlots[4],false));

 generator.prime(earthPlots[4]);
 CvSelectionGroup::setPathGeneratorMap(NULL);
 assert(!generator.getMap()&&!generator.m_generatedPath.first);
 CvSelectionGroup::setPathGeneratorMap(&moon);
 assert(generator.getMap()==&moon&&generator.m_plotInfo==store&&cache.clearCalls==5);
 assert(!store->getPlotInfo(&earthPlots[4],false));
 puts("PASS actual plot ownership and path context, different map widths, switch back, inactive uninit, same-map reload, and globals teardown without reusing plot generations");
}
'''
binding = '\n'.join((function(source, 'void CvPathGenerator::reset('), set_map,
                     function(group, 'void CvSelectionGroup::setPathGeneratorMap('),
                     function(group, 'void CvSelectionGroup::invalidatePathGeneratorForMap(')))
fixture = fixture.replace('OWNED_INDEX', function(map_header, 'inline int plotIndexIfOwned('))
fixture = fixture.replace('ACTUAL_STORE', store).replace('ACTUAL_BINDING', binding)
compile_and_run(fixture, 'path_map_context')
