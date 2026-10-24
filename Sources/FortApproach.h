#pragma once

// Query-local necessary reachability test. Walk incoming edges from the fort,
// never movement costs. Unknown geography, a large component or finding the
// origin means "let the normal pathfinder decide". Only exhausting a small
// closed component proves failure. No persistent cache or new save fields.
template<class Graph> bool mightReachFort(Graph& graph,
    const typename Graph::Plot* origin, const typename Graph::Plot* target)
{
    typedef typename Graph::Plot Plot;
    enum { budget = 128 };
    const Plot* queue[budget];
    if(origin==target || !graph.known(target)) return true;
    int count=1; queue[0]=target;
    for(int head=0;head<count;++head)
        for(int direction=0;direction<8;++direction)
        {
            const Plot* previous=graph.neighbor(queue[head],direction);
            if(!previous) continue;
            if(previous==origin || !graph.known(previous)) return true;
            bool visited=false;
            for(int i=0;i<count;++i) if(queue[i]==previous) {visited=true;break;}
            if(visited || !graph.edge(previous,queue[head],target)) continue;
            if(count==budget) return true;
            queue[count++]=previous;
        }
    return false;
}
