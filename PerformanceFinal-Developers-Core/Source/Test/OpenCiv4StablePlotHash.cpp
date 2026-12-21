#include <hash_map>
#include <vector>
#include <cstdio>
#include "StablePlotHash.h"

struct PlotProbe
{
    int x, y;
    int getX() const { return x; }
    int getY() const { return y; }
};
int main()
{
    if (sizeof(unsigned int) != 4) return 1;
    const int count = 8192;
    typedef stdext::hash_map<PlotProbe*, int, StablePlotHash<PlotProbe> > Table;
    std::vector<PlotProbe> first(count), second(count);
    Table left, right;
    for (int i = 0; i < count; ++i)
    {
        const int position = (i * 37) % count;
        first[i].x = position % 128; first[i].y = position / 128;
        second[count - 1 - i] = first[i];
        left[&first[i]] = i;
    }
    for (int i = count - 1; i >= 0; --i) right[&second[count - 1 - i]] = i;
    PlotProbe duplicate = first[0];
    if (left.find(&duplicate) != left.end() || left.find(NULL) != left.end()) return 2;
    unsigned int digest = 2166136261u;
    Table::const_iterator a = left.begin(), b = right.begin();
    int visited = 0;
    for (; a != left.end() && b != right.end(); ++a, ++b, ++visited)
    {
        if (a->second != b->second || a->first->x != b->first->x || a->first->y != b->first->y) return 3;
        digest = (digest ^ static_cast<unsigned int>(a->second)) * 16777619u;
    }
    if (visited != count || a != left.end() || b != right.end()) return 4;
    std::printf("Stable reachable hash: %d entries, reversed allocation/insertion, digest=%08X\n", visited, digest);
    return 0;
}
