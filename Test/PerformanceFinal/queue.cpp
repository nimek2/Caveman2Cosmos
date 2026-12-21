#include <cassert>
#include <cstdint>
#include <cstdio>
#include <ctime>
#include <queue>
#include <vector>
struct CvPathNode { int m_iCostFrom; };
static unsigned comparisons;
#include "queue.inc"
struct Probe : PathQueue {
    size_t capacity() const {return c.capacity();}
};
static unsigned simulate(bool fast) {
    Probe queue;
    std::vector<CvPathNode> nodes(20000);
    unsigned hash=1, discarded=0, work=0;
    clock_t elapsed=0;
    for(unsigned round=0;round<100;++round) {
        for(unsigned i=0;i<nodes.size();++i) {
            nodes[i].m_iCostFrom=(i*97+round)%101;
            queue.push({&nodes[i],int(i%13),i});
        }
        // Interrupt the search after a prefix. Equal scores use insertion order.
        int last=-1;
        unsigned order=0;
        for(unsigned j=0;j<round*3;++j) {
            priorityQueueEntry e=queue.top();
            queue.pop();
            int score=e.node->m_iCostFrom+e.iQueuedCost;
            assert(score>last || (score==last && e.order>order));
            last=score;
            order=e.order;
            hash=hash*33u+order;
        }
        unsigned before=comparisons;
        size_t capacity=queue.capacity();
        discarded+=queue.size();
        clock_t start=clock();
        queue.discard(fast);
        elapsed+=clock()-start;
        work+=comparisons-before;
        assert(queue.empty() && queue.capacity()==capacity);
        queue.discard(fast);
        // Reuse the node pool immediately. Only the new root may remain.
        nodes[0].m_iCostFrom=0;
        queue.push({&nodes[0],0,0});
        assert(queue.size()==1 && queue.top().node==&nodes[0]);
        queue.pop();
    }
    printf("queue option=%d discarded=%u comparisons=%u digest=%u CPU=%.3f ms\n",
           fast,discarded,work,hash,1000.*elapsed/CLOCKS_PER_SEC);
    assert(fast ? work==0 : work>0);
    return hash;
}
// Reuse one queue for successive short searches with eight neighbors. Check every
// chosen path, including equal-cost alternatives, empty and unreachable cases.
static std::vector<int> routes(bool fast) {
    const int width=19, count=width*width;
    CvPathNode nodes[count];
    Probe queue;
    std::vector<int> result;
    unsigned abandoned=0, work=0;
    for(int round=0;round<512;++round) {
        unsigned before=comparisons;
        abandoned+=queue.size();
        queue.discard(fast);
        assert(queue.empty());
        work+=comparisons-before;
        unsigned order=0;
        const int source=(37*round)%count, target=(71*round)%count;
        std::vector<int> parent(count,-1);
        parent[source]=source;
        nodes[source].m_iCostFrom=0;
        queue.push({nodes+source,0,order++});
        while(!queue.empty()) {
            const int u=int(queue.top().node-nodes);
            queue.pop();
            if(u==target)break;
            const int offsets[]={1,-1,width,-width,width-1,1-width,width+1,-width-1};
            for(int offset: offsets) {
                int v=u+offset;
                if(v<0 || v>=count || v%width-u%width>1 || u%width-v%width>1)continue;
                if(parent[v]!=-1 || (13*v+round)%11==0)continue;
                parent[v]=u;
                nodes[v].m_iCostFrom=nodes[u].m_iCostFrom+1;
                queue.push({nodes+v,0,order++});
            }
        }
        if(parent[target]!=-1)
            for(int v=target;v!=source;v=parent[v])result.push_back(v);
        result.push_back(parent[target]==-1 ? -1 : -2);
    }
    unsigned hash=0;
    for(int v:result)hash=hash*33u+unsigned(v);
    printf("grid option=%d discarded=%u comparisons=%u digest=%u\n",fast,abandoned,work,hash);
    assert(fast ? work==0 : work>0);
    return result;
}
int main(){
    unsigned reference=simulate(false);
    assert(reference==simulate(true));
    assert(routes(false)==routes(true));
    puts("PASS 512 ordered routes, ties, unreachable targets, empty reset and storage reuse");
}
