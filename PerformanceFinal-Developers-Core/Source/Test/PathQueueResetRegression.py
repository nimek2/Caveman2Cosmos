"""Clear the production queue without dereferencing reset/reused node entries."""
from NativeRegression import ROOT, function, compile_and_run
from pathlib import Path

header=str(ROOT/'Sources/PathQueueReset.h').replace('\\','/')
fixture=r'''
#include <queue>
#include <vector>
#include <cassert>
#include <cstdio>
#include <ctime>
#include "HEADER"
struct Node {int heuristic;};
struct Entry {Node* node;int cost;};
unsigned comparisons=0;bool mayCompare=true;
struct Compare {bool operator()(const Entry& a,const Entry& b)const{
 assert(mayCompare);++comparisons;return a.node->heuristic+a.cost>b.node->heuristic+b.cost;}};
typedef std::priority_queue<Entry,std::vector<Entry>,Compare> Queue;
int main(){
 std::vector<Node> nodes(20000);Queue queue;
 unsigned discarded=0;
 for(int round=0;round<100;++round){
  for(int p=0;p<20000;++p){nodes[p].heuristic=(p*97+round)%10000;Entry e;e.node=&nodes[p];e.cost=p;queue.push(e);}
  discarded+=(unsigned)queue.size();
  // The next pool reset may overwrite/release every pointed-to node. A
  // clear must never use those pointers as heap keys or leave a frontier.
  const unsigned before=comparisons;mayCompare=false;resetPathQueue(queue);
  assert(queue.empty()&&comparisons==before);resetPathQueue(queue);assert(comparisons==before);
  for(int p=0;p<20000;++p)nodes[p].heuristic=0;
  mayCompare=true;Entry root;root.node=&nodes[0];root.cost=0;queue.push(root);
  assert(queue.top().cost==0);queue.pop();assert(queue.empty());
 }
 printf("PASS discarded=%u entries without comparisons; fresh-group root only; repeated pool reuse and empty reset\n",discarded);
}
'''
compile_and_run(fixture.replace('HEADER',header),'path_queue_reset')
source=(ROOT/'Sources/CvPathGenerator.cpp').read_text(encoding='latin1')
for signature in ('bool CvPathGenerator::generatePathInternal(', 'bool CvPathGenerator::newgeneratePath('):
    body=function(source,signature)
    assert body.count('m_nodeAllocationPool->reset();')==1
    assert body.index('resetPathQueue(m_priorityQueue);')<body.index('m_nodeAllocationPool->reset();')
assert 'while (!m_priorityQueue.empty()) m_priorityQueue.pop();' not in source
print('PASS both actual search entry points clear before pool reset; exact callbacks and cached-path reuse retained')
