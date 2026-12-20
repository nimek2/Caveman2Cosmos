#include "../ReachReuse/world.h"
#include "reachable.inc"

// Synthetic frozen map. count=64 changes the group pointer on every
// activation. Compare the real 16-entry LRU with and without a boundary.
static int profile(int count, bool clear) {
    static CvPlot grid[32*32];
    static CvSelectionGroup groups[64];
    for (int i=0; i<1024; ++i) {
        grid[i].id=i;
        grid[i].neighbors.clear();
        for(int d : {-32,32,-1,1}) {
            const int j=i+d;
            if(j>=0 && j<1024 && (d*d!=1 || j/32==i/32)) grid[i].neighbors.push_back(grid+j);
        }
    }
    for(auto& g:groups) g.origin=grid+528;
    using Set = CvReachablePlotSet;
    Set::ClearCache();
    edges=0;
    int cold=0;
    long long samples[7];
    for(auto& sample:samples) {
        Set::ClearCache();
        edges=cold=0;
        const auto start=std::chrono::steady_clock::now();
        for(int n=0;n<1024;++n) {
            if(clear) Set::ClearCache();
            const int before=edges;
            Set s(groups+n%count,0,10);
            assert(s.find(grid+538)!=s.end());
            cold+=edges!=before;
            Set repeated(groups+n%count,0,10);
            assert(repeated.find(grid+539)==repeated.end());
        }
        sample=std::chrono::duration_cast<std::chrono::microseconds>(
            std::chrono::steady_clock::now()-start).count();
    }
    std::sort(samples,samples+7);
    std::printf("reachable groups=%d clear=%d expansions=%d edges=%d median_us=%lld\n",count,clear,cold,edges,samples[3]);
    Set::ClearCache();
    return cold;
}

int main() {
    for (int i=0; i<8; ++i) {
        line[i].id=i;
        line[i].team=i==0 ? 1 : 2;
        if (i<7) line[i].neighbors.push_back(line+i+1);
    }
    using Set = CvReachablePlotSet;
    CvSelectionGroup group;
    // First step starts on owned ground. Limit 3 ends expansion at plot 4.
    Set limited(&group, 0, 7, true, 3);
    assert(limited.find(line+4) != limited.end() && limited.find(line+5) == limited.end());
    Set unlimited(&group, 0, 7);
    assert(unlimited.find(line+7) != unlimited.end());
    const int initialEdges=edges;
    for (int i=0; i<7; ++i) {
        Set repeat(&group, 0, 7, true, 3);
        assert(repeat.find(line+5) == repeat.end());
    }
    assert(edges == initialEdges);
    Set narrower(&group, 0, 7, true, 1);
    assert(narrower.find(line+3) == narrower.end());
    Set::ClearCache();

    // Extending a cached search must follow the same frontier as a fresh search.
    for (int mode=0; mode<4; ++mode) {
        const int limit = mode==0 ? 2 : -1;
        line[3].revealed = mode!=1;
        terminal = mode==2 ? 3 : -1;
        Set partial(&group, 0, 3, true, limit);
        assert(partial.find(line+3) != partial.end());
        Set extended(&group, 0, 7, true, limit);
        Set fresh(&group, 0, 7, false, limit);
        for (auto& p : line) {
            assert((extended.find(&p)!=extended.end()) == (fresh.find(&p)!=fresh.end()));
        }
        assert((extended.find(line+7)!=extended.end()) == (mode==3));
        fresh.Populate(2);
        assert(fresh.find(line+2)!=fresh.end() && fresh.find(line+3)==fresh.end());
        Set::ClearCache();
    }
    terminal=-1;
    for(int n : {1,8,64}) {
        assert(profile(n,true)==1024);
        assert(profile(n,false)==(n>16 ? 1024 : n));
    }
    // A change of origin must isolate the scratch data even within one activation.
    Set first(&group,0,2);
    first.find(line+1).setOpaqueInfo(ACTIVITY_ID_EXPLORE,1);
    group.origin=line+4;
    Set shifted(&group,0,2);
    assert(shifted.find(line+1)==shifted.end());
    assert(shifted.find(line+6)!=shifted.end());
    Set::ClearCache();
    Set moved(&group,0,2);
    assert(moved.find(line+6)!=moved.end());
    Set::ClearCache();
    std::puts("PASS independent border limits, cache reuse, terminal and fog boundaries, uncached rebuild");
}
