// Exercise the production cache and expansion on a line of eight plots.
#include <cassert>
#include <climits>
#include <cstdio>
#include <cstring>
#include <unordered_map>
#include <vector>
namespace stdext {
    template<class K, class V> using hash_map = std::unordered_map<K,V>;
}
#define PROFILE_EXTRA_FUNC()
#define PROFILE_FUNC()
#define SAFE_DELETE(p) do { delete (p); (p) = NULL; } while (0)
#define foreach_(decl,range) for (decl : range)
enum { MOVE_THROUGH_ENEMY = 2, MAX_INT = INT_MAX };
#include "reachable.h"

struct CvPlot {
    int id;
    bool revealed = true;
    std::vector<CvPlot*> neighbors;
    int getX() const { return id; }
    int getY() const { return 0; }
    int getTeam() const { return id == 0 ? 1 : 2; }
    bool isRevealed(int, bool) const { return revealed; }
    const std::vector<CvPlot*>& adjacent() const { return neighbors; }
} line[8];
struct CvSelectionGroup {
    CvPlot* plot() const { return line; }
    int getTeam() const { return 1; }
};
static int edges = 0, terminal = -1;
static bool ContextFreeNewPathValidFunc(const CvSelectionGroup*, int, int, int x, int,
                                        int, bool, bool, int, bool*, bool*) {
    ++edges;
    return x != terminal;
}
static bool NewPathDestValid(const CvSelectionGroup*, int x, int, int, bool&) {
    return x == terminal;
}
#include "reachable.inc"

int main() {
    for (int i=0; i<8; ++i) {
        line[i].id=i;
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
    std::puts("PASS independent border limits, cache reuse, terminal and fog boundaries, uncached rebuild");
}
