#pragma once
#include <algorithm>
#include <limits.h>
#include <map>
#include <vector>

// A dispatch pass does not move or retask units. Buckets preserve advertisement
// order, including ties, and the scorer still checks each live reservation.
class ContractCandidateBuckets
{
    struct Bucket
    {
        std::vector<int> indices;
        int firstSequence, lowestPriority;
        Bucket() : firstSequence(INT_MAX), lowestPriority(INT_MAX) {}
        void append(int index, int sequence, int priority)
        {
            indices.push_back(index);
            firstSequence = std::min(firstSequence, sequence);
            lowestPriority = std::min(lowestPriority, priority);
        }
    };
    typedef std::map<int, Bucket> Index;
    Index m_buckets;
    Bucket m_all;
    std::vector<int> m_empty;

public:
    bool empty() const { return m_all.indices.empty(); }
    void append(int key, int index, int sequence, int priority)
    {
        m_all.append(index, sequence, priority);
        m_buckets[key].append(index, sequence, priority);
    }
    const std::vector<int>& candidates(int key, int request, int priority, bool retry) const
    {
        const Bucket* bucket = &m_all;
        if (key >= 0)
        {
            const Index::const_iterator found = m_buckets.find(key);
            if (found == m_buckets.end()) return m_empty;
            bucket = &found->second;
        }
        return (retry || bucket->firstSequence < request) && bucket->lowestPriority <= priority
            ? bucket->indices : m_empty;
    }
};

// A makeContract call assigns work but never moves/adds advertising units.
// Keep original order; assignments made during that call are still checked
// by findBestUnit. Previously assessed units cannot serve any existing request.
// This scratch list is discarded on return, so it needs no invalidation.
template<class Advertisement>
void selectContractCandidates(const std::vector<Advertisement>& units,
 bool thisPlotOnly, int latestRequest, std::vector<int>& candidates)
{
 for(size_t i=0;i<units.size();++i)
 {
  const Advertisement& u=units[i];
  if(u.iUnitId>=0 && u.iContractedWorkRequest==-1
   && (thisPlotOnly ? u.iMatchedToRequestSeqThisPlot : u.iMatchedToRequestSeqAnyPlot)<latestRequest)
   candidates.push_back((int)i);
 }
}
