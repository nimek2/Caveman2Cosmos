// Included once by CvUnitAI.cpp after the map and distance helpers.
#include "SmartDispatch.h"
#include <algorithm>
namespace Dispatch
{
    const int side = 8;
    void Index::add(int id, int x, int y)
    {
        sectors[std::make_pair(x/side,y/side)][id] = std::make_pair(x,y);
    }
    void Index::erase(int id, int x, int y)
    {
        Sectors::iterator it = sectors.find(std::make_pair(x/side,y/side));
        if (it == sectors.end()) return;
        it->second.erase(id);
        if (it->second.empty()) sectors.erase(it);
    }

    // Clip or wrap in plot coordinates before converting to sector numbers.
    // The last sector can be narrower than eight plots.
    struct Span
    {
        int lo[2], hi[2], count;
        int size() const { return hi[0]-lo[0]+1+(count==2 ? hi[1]-lo[1]+1 : 0); }
        bool contains(int value) const
        {
            return (value>=lo[0] && value<=hi[0]) || (count==2 && value>=lo[1] && value<=hi[1]);
        }
        Span(int centre, int radius, int length, bool wrap) : count(1)
        {
            const int a = centre-radius, b = centre+radius;
            lo[0] = std::max(0,a)/side;
            hi[0] = std::min(length-1,b)/side;
            if (!wrap || (a>=0 && b<length)) return;
            if (2*radius+1 >= length)
            {
                lo[0] = 0; hi[0] = (length-1)/side;
                return;
            }
            if (a<0)
            {
                lo[1] = std::max(hi[0]+1,(length+a)/side);
                hi[1] = (length-1)/side;
            }
            else
            {
                lo[1] = 0;
                hi[1] = std::min(lo[0]-1,(b-length)/side);
            }
            if (lo[1]<=hi[1]) ++count;
        }
    };

    void Search::start(const Index& index, int x0, int y0, const Index* extra, int range)
    {
        first = &index; second = extra;
        x = x0; y = y0;
        radius = -1; preferredID = -1; position = 0; ring.clear();
        limit = std::max(GC.getMap().getGridWidth(),GC.getMap().getGridHeight())-1;
        if (range >= 0) limit = std::min(range,limit);
    }
    void Search::collect(Index::Sectors::const_iterator sector, int previous)
    {
        const int a=sector->first.first, b=sector->first.second;
        // A sector already contained in the inner square cannot contribute.
        if (previous>=0 && std::max(abs(a*side-x),abs(b*side-y))+side-1<=previous) return;
        const Index::Bucket& bucket = sector->second;
        for (Index::Bucket::const_iterator it=bucket.begin(); it!=bucket.end(); ++it)
        {
            const int d = stepDistance(x,y,it->second.first,it->second.second);
            if (d>previous && d<=radius) ring.push_back(std::make_pair(d,it->first));
        }
    }
    void Search::gather(const Index& index, int previous)
    {
        if (index.empty()) return;
        const Span xs(x,radius,GC.getMap().getGridWidth(),GC.getMap().isWrapX());
        const Span ys(y,radius,GC.getMap().getGridHeight(),GC.getMap().isWrapY());
        // Sparse queues (often just one passenger) should never pay for
        // enumerating hundreds of empty sectors in the outer rings.
        if (index.sectors.size() < (size_t)(xs.size()*ys.size()))
        {
            for (Index::Sectors::const_iterator it=index.sectors.begin(); it!=index.sectors.end(); ++it)
                if (xs.contains(it->first.first) && ys.contains(it->first.second)) collect(it,previous);
            return;
        }
        for (int i=0; i<xs.count; ++i)
        for (int j=0; j<ys.count; ++j)
        for (int a=xs.lo[i]; a<=xs.hi[i]; ++a)
        for (int b=ys.lo[j]; b<=ys.hi[j]; ++b)
        {
            const Index::Sectors::const_iterator sector = index.sectors.find(std::make_pair(a,b));
            if (sector==index.sectors.end()) continue;
            collect(sector,previous);
        }
    }
    int Search::next(bool found)
    {
        while (position==ring.size())
        {
            if (found || radius>=limit || (first->empty() && (!second || second->empty()))) return -1;
            const int previous = radius;
            radius = std::min(limit,radius<0 ? 2 : radius*2);
            position = 0; ring.clear();
            gather(*first,previous);
            if (second) gather(*second,previous);
            std::sort(ring.begin(),ring.end());
            // A posted offer wins equal distances only, never a nearer job.
            if (preferredID>=0)
            {
                for (size_t i=0; i<ring.size(); ++i)
                {
                    if (ring[i].second!=preferredID) continue;
                    while (i && ring[i-1].first==ring[i].first)
                    {
                        std::swap(ring[i-1],ring[i]);
                        --i;
                    }
                    break;
                }
            }
        }
        return ring[position++].second;
    }
}
