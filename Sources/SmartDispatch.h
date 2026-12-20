#pragma once
#include <cstddef>
#include <map>
#include <vector>
#include <utility>
class CvUnit;
class CvPlot;

namespace Dispatch
{
    enum Duty { WORK, GUARD, PICKUP };
    void reset();
    void forget(int owner);
    void beginRound();
    void changed(const CvUnit& unit);
    int preferred(const CvUnit& unit, Duty duty);
    bool defer(const CvUnit& unit, const CvPlot& destination, Duty duty, int flags,
               int maxTurns, int build = -1, const CvUnit* passenger = NULL);

    // IDs are plot numbers, passenger IDs or available group head IDs.
    class Index
    {
        friend class Search;
        typedef std::map<int, std::pair<int,int> > Bucket;
        typedef std::map<std::pair<int,int>, Bucket> Sectors;
        Sectors sectors;
    public:
        void add(int id, int x, int y);
        void erase(int id, int x, int y);
        void clear() { sectors.clear(); }
        bool empty() const { return sectors.empty(); }
    };

    // No iterators into a live index survive a callback. Each radius has
    // a private snapshot, ordered by distance and then stable ID.
    class Search
    {
        const Index *first, *second;
        int x, y, radius, limit, preferredID;
        size_t position;
        std::vector<std::pair<int,int> > ring;
        void collect(Index::Sectors::const_iterator sector, int previous);
        void gather(const Index& index, int previous);
    public:
        Search() : first(NULL), second(NULL), x(0), y(0), radius(-1), limit(-1), preferredID(-1), position(0) {}
        void start(const Index& index, int x0, int y0, const Index* extra = NULL, int range = -1);
        void prefer(int id) { preferredID=id; }
        int next(bool found = false);
    };
}
