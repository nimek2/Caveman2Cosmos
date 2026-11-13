"""Native regression for the adaptive graphics pager's spatial and pressure rules."""

from NativeRegression import compile_and_run


SOURCE = r'''
#include "GraphicsPagingWindow.h"
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <set>
#include <utility>

using namespace GraphicsPagingWindow;

int main()
{
    PlotRing scan;
    int dx = 0, dy = 0;
    for (int radius = 0; radius <= 24; ++radius)
    {
        scan.reset();
        std::set<std::pair<int, int> > visited;
        int previous = 0;
        while (scan.next(radius, dx, dy))
        {
            const int distance = std::max(std::abs(dx), std::abs(dy));
            assert(previous <= distance && distance <= radius);
            assert(visited.insert(std::make_pair(dx, dy)).second);
            previous = distance;
        }
        assert(visited.size() == (2 * radius + 1) * (2 * radius + 1));
        assert(!scan.next(radius, dx, dy));
    }
    scan.reset();
    assert(scan.next(0, dx, dy) && dx == 0 && dy == 0);
    assert(!scan.next(0, dx, dy));
    assert(scan.next(1, dx, dy) && dx == -1 && dy == -1);

    for (int length = 1; length <= 64; ++length)
    {
        for (int offset = -2 * length; offset <= 2 * length; ++offset)
        {
            const int wrapped = mapCoordinate(offset, length, true);
            assert(wrapped >= 0 && wrapped < length && (offset - wrapped) % length == 0);
            assert(mapCoordinate(offset, length, false) ==
                (offset >= 0 && offset < length ? offset : -1));
        }
        for (int from = 0; from < length; ++from)
        {
            for (int to = 0; to < length; ++to)
            {
                const int direct = std::abs(from - to);
                assert(axisDistance(from, to, length, false) == direct);
                assert(axisDistance(from, to, length, true) == std::min(direct, length - direct));
            }
        }
    }
    assert(withinDistance(3, 4, 6));
    assert(!withinDistance(3, 4, 5));
    assert(!withinDistance(0, 0, 0));
    assert(withinDistance(40000, 40000, 60000));

    OpeningViewBounds opening(7, 5);
    assert(opening.radius() == 7);
    assert(opening.contains(-7, -5) && opening.contains(7, 5));
    assert(!opening.contains(8, 0) && !opening.contains(0, -6));
    assert(opening.expandTo(OpeningViewBounds(500, 3)));
    assert(opening.minX() == -10 && opening.maxX() == 9 && opening.maxY() == 5);
    assert(opening.expandTo(OpeningViewBounds(3, 32)));
    assert(!opening.expandTo(OpeningViewBounds(500, 500)));
    assert(opening.minY() == -10 && opening.maxY() == 9);
    assert(opening.contains(-10, -10) && opening.contains(9, 9));
    assert(!opening.contains(10, 0) && !opening.contains(0, -11));
    scan.reset();
    int openingPlots = 0;
    while (scan.next(opening.radius(), dx, dy))
    {
        if (opening.contains(dx, dy))
        {
            ++openingPlots;
        }
    }
    assert(openingPlots == 400);

    const unsigned long long mib = 1024ULL * 1024;
    const unsigned long long limit = 2048 * mib;
    assert(!underPressure(false, limit, limit, false, 0, 0));
    assert(underPressure(false, limit + 1, limit, false, 0, 0));
    assert(underPressure(true, 2000 * mib, limit, false, 0, 0));
    assert(!underPressure(true, 1919 * mib, limit, false, 0, 0));
    assert(!underPressure(false, 1024 * mib, limit, true, 512 * mib, 384 * mib));
    assert(underPressure(false, 1024 * mib, limit, true, 512 * mib - 1, 384 * mib));
    assert(underPressure(false, 1024 * mib, limit, true, 800 * mib, 384 * mib - 1));
    assert(underPressure(true, 1024 * mib, limit, true, 767 * mib, 512 * mib));
    assert(!underPressure(true, 1024 * mib, limit, true, 768 * mib, 512 * mib));
    assert(!underPressure(false, 5000 * mib, 6000 * mib, false, 0, 0));
    puts("PASS: paging ring, map edges, distances and pressure hysteresis.");
}
'''


if __name__ == "__main__":
    compile_and_run(SOURCE, "GraphicsPagingWindowRegression")
