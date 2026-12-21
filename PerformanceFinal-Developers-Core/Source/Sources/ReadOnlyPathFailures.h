#pragma once
#include <map>
#include <set>
#include <algorithm>
#include <limits.h>
#include "ReadOnlyLandReachability.h"
#include "ContractPathSearch.h"
#include "ContractPropertyValues.h"

// Scratch state for ONE read-only assignment phase. The caller must destroy it
// before moving, regrouping, changing visibility or issuing any physical order.
// Full path calls publish their real path. Boolean probes can reuse successes.
class ReadOnlyPathFailures
{
    struct Key
    {
        int values[8];
        bool operator<(const Key& b) const
        { return std::lexicographical_compare(values,values+8,b.values,b.values+8); }
    };
    std::map<Key,int> failures;
    typedef std::pair<Key,int> ProbeKey;
    std::set<ProbeKey> successfulProbes;
    unsigned int reused;
    size_t capacity;
    ReadOnlyLandReachability landReach;
    ContractPathSearch::Phase m_contractPaths;
    ContractPropertyValues m_propertyValues;
    struct AllowAll {bool operator()() const{return true;}};
    template<class Unit,class Plot>
    static Key keyFor(const Unit* unit,const Plot* target,int flags)
    {
        const Key key={{unit->getID(),unit->getGroup()?unit->getGroup()->getID():-1,
            unit->getTeam(),unit->getX(),unit->getY(),target->getX(),target->getY(),flags}};
        return key;
    }
public:
    explicit ReadOnlyPathFailures(size_t maximumFailures=512):reused(0),capacity(maximumFailures){}
    void clear(){failures.clear();successfulProbes.clear();landReach.clear();m_contractPaths.clear();m_propertyValues.clear();}
    ReadOnlyLandReachability& landReachability(){return landReach;}
    ContractPathSearch::Phase& contractPaths(){return m_contractPaths;}
    ContractPropertyValues& propertyValues(){return m_propertyValues;}
    unsigned int hits() const {return reused;}
    size_t size() const {return failures.size();}
    template<class Unit,class Plot>
    bool path(const Unit* unit,const Plot* target,int flags,int* turns,int maxTurns)
    {
        AllowAll guard;
        return path(unit,target,flags,turns,maxTurns,guard);
    }
    template<class Unit,class Plot,class Guard>
    bool path(const Unit* unit,const Plot* target,int flags,int* turns,int maxTurns,Guard& guard)
    {
        if(maxTurns<0)return unit->generatePath(target,flags,true,turns,maxTurns);
        const Key key=keyFor(unit,target,flags);
        std::map<Key,int>::iterator old=failures.find(key);
        if(old!=failures.end() && maxTurns<=old->second)
        {++reused;if(turns)*turns=INT_MAX;return false;}
        // Existing failures are cheaper than a preflight. Positive queries
        // still run the native generator and publish the actual chosen path.
        const bool possible=guard();
        if(!possible && turns)*turns=INT_MAX;
        const bool found=possible && unit->generatePath(target,flags,true,turns,maxTurns);
        if(!found && maxTurns>=0)
        {
            if(old!=failures.end())old->second=std::max(old->second,maxTurns);
            else if(failures.size()<capacity)failures.insert(std::make_pair(key,maxTurns));
        }
        return found;
    }

    // The broker only needs a boolean. Reuse exact successful probes as well
    // as the phase's existing failed-path memo. Orders still use live paths.
    template<class Unit,class Plot,class Guard>
    bool canReach(const Unit* unit,const Plot* target,int flags,int maxTurns,Guard& guard)
    {
        const ProbeKey key(keyFor(unit,target,flags),maxTurns);
        if(successfulProbes.find(key)!=successfulProbes.end()){++reused;return true;}
        const bool found=path(unit,target,flags,NULL,maxTurns,guard);
        if(found && successfulProbes.size()<capacity)successfulProbes.insert(key);
        return found;
    }
};
