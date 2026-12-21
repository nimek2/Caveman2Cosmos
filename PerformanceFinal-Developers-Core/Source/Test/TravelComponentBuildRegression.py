"""Compare actual travel component rebuilds against the Phase 2 implementation."""
import subprocess

from NativeRegression import ROOT, compile_and_run


baseline = subprocess.check_output(
    ['git', 'show', '11197d77a:Sources/TravelComponentGraph.h'], cwd=ROOT, text=True
).replace('#pragma once', '').replace('TravelComponentGraph', 'BaselineGraph')

fixture = r'''
#include <cassert>
#include <cstdio>
#include "TravelComponentGraph.h"

struct Tile {
    int area, domain;
    bool passage, accessible;
};

unsigned randomState = 1229;
unsigned draw(unsigned range) {
    randomState = 1664525U * randomState + 1013904223U;
    return (randomState >> 8) % range;
}

struct Geography {
    int width, height;
    std::vector<Tile> tiles;
    mutable unsigned baseChecks;
    mutable std::vector<int> checkedEdges;

    Geography(int w, int h) : width(w), height(h), tiles(w*h), baseChecks(0) {
        for (size_t i = 0; i < tiles.size(); ++i) {
            Tile& tile = tiles[i];
            tile.area = draw(9);
            tile.domain = draw(2);
            tile.passage = draw(7) == 0;
            tile.accessible = draw(2) != 0;
        }
    }

    int size() const { return (int)tiles.size(); }
    int area(int i) const { return tiles[i].area; }
    bool base(int i, int domain) const { ++baseChecks; return tiles[i].domain == domain; }
    bool connector(int i, int, bool potential) const {
        return tiles[i].passage && (potential || tiles[i].accessible);
    }
    int neighbor(int i, int direction) const {
        static const int dx[8] = {-1, 0, 1, -1, 1, -1, 0, 1};
        static const int dy[8] = {-1,-1,-1,  0, 0,  1, 1, 1};
        checkedEdges.push_back(i*8 + direction);
        const int x = i % width + dx[direction];
        const int y = i / width + dy[direction];
        return x < 0 || x >= width || y < 0 || y >= height ? -1 : x + y*width;
    }
};

int main() {
    BaselineGraph before;
    TravelComponentGraph after;
    unsigned comparisons = 0;
    for (int trial = 0; trial < 500; ++trial) {
        Geography map(1 + draw(9), 1 + draw(7));
        for (int domain = 0; domain < 2; ++domain) {
            for (int potential = 0; potential < 2; ++potential) {
                map.checkedEdges.clear();
                before.build(map, domain, potential != 0);
                std::vector<int> edges = map.checkedEdges;
                map.checkedEdges.clear();
                after.build(map, domain, potential != 0);
                assert(map.checkedEdges == edges);
                for (int a = -1; a <= map.size(); ++a) {
                    assert(before.active(a) == after.active(a));
                    for (int b = -1; b <= map.size(); ++b) {
                        assert(before.connected(a,b) == after.connected(a,b));
                        ++comparisons;
                    }
                }
            }
        }
    }

    Geography large(320, 128);
    before.build(large, 0, true);
    const unsigned oldReads = large.baseChecks;
    const size_t retainedEdges = before.links.capacity() * sizeof(before.links[0]);
    large.baseChecks = 0;
    after.build(large, 0, true);
    assert(large.baseChecks == (unsigned)large.size() && large.baseChecks < oldReads);
    for (int i = 0; i < 100000; ++i) {
        const int a = draw(large.size()), b = draw(large.size());
        assert(before.connected(a,b) == after.connected(a,b));
        ++comparisons;
    }
    printf("PASS %u component comparisons and exact connector edge order\n", comparisons);
    printf("Cold 40960-plot build: %u -> %u base reads, %u -> 0 retained edge bytes\n",
           oldReads, large.baseChecks, (unsigned)retainedEdges);
}
'''

compile_and_run(baseline + fixture, 'travel_component_build')
