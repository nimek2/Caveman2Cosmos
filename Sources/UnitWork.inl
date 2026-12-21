// Included once in CvUnitAI.cpp. Keep group budgets across scheduler slices.
namespace UnitWork
{
    typedef std::pair<int,int> Key;
    typedef std::map<Key,Totals> Records;
    static Records records;
    static std::map<Key,int> retries;
    static int recordedTurn=-1;
    static bool pendingReset=false;

    void stalled(int owner, int group)
    {
        Records::iterator it=records.find(Key(owner,group));
        if (it!=records.end()) ++it->second.stalls;
    }
    Totals* planning(int owner)
    {
        return SmartUnits::enabled && !pendingReset ? &records[Key(owner,-1)] : NULL;
    }
    long long now()
    {
        LARGE_INTEGER counter;
        QueryPerformanceCounter(&counter);
        return counter.QuadPart;
    }
    static bool slower(const Records::value_type* a, const Records::value_type* b)
    {
        return a->second.ticks>b->second.ticks;
    }
    void clear()
    {
        // A map transition may be triggered by a mission callback.
        // Keep any live timers valid until the next boundary.
        invalidate();
        pendingReset=current()!=NULL;
        if (pendingReset) return;
        records.clear();
        retries.clear();
        recordedTurn=-1;
    }
    void round(int turn)
    {
        if (pendingReset) clear();
        if (current()) return;
        retries.clear();
        if (!records.empty())
        {
            std::vector<const Records::value_type*> slow;
            for (Records::const_iterator i=records.begin(); i!=records.end(); ++i)
            {
                slow.push_back(&*i);
                if (i->second.deferred) retries[i->first]=2*i->second.allowance;
            }
            const size_t n=std::min<size_t>(10,slow.size());
            std::partial_sort(slow.begin(),slow.begin()+n,slow.end(),slower);
            LARGE_INTEGER freq;
            QueryPerformanceFrequency(&freq);
            for (size_t i=0; i<n; ++i)
            {
                const Totals& t=slow[i]->second;
                const Key& k=slow[i]->first;
                Diagnostics::event("group",k.first,k.second,t.hits,t.cutoffs);
                Diagnostics::event("reach",t.reachHits,t.reachBuilds,t.reachSaved,t.reachMismatch);
                char line[768];
                sprintf(line,"turn=%d owner=%d group=%d head=%d role=%.96s xy=%d,%d ms=%.3f decisions=%d paths=%d iterations=%.0f hits=%d cutoffs=%d stalls=%d deferred=%d longest=%.64s section_ms=%.3f reach_hits=%d reach_builds=%d reach_live=%d reach_saved=%d reach_verified=%d reach_mismatch=%d\n",
                    recordedTurn,k.first,k.second,t.head,k.second==-1 ? "ARMY" : t.role<0 ? "unknown" : GC.getUnitAIInfo((UnitAITypes)t.role).getType(),
                    t.x,t.y,1000.0*t.ticks/freq.QuadPart,t.decisions,t.calls,(double)t.nodes,
                    t.hits,t.cutoffs,t.stalls,(int)t.deferred,t.section,1000.0*t.longest/freq.QuadPart,
                    t.reachHits,t.reachBuilds,t.reachLive,t.reachSaved,t.reachVerified,t.reachMismatch);
                gDLL->logMsg("UnitWork.log",line,false,false);
            }
            records.clear();
        }
        recordedTurn=turn;
    }
    static Totals* account(const CvUnit& u)
    {
        if (pendingReset && !current()) clear();
        if (pendingReset || !SmartUnits::enabled || !u.getGroup() || GET_PLAYER(u.getOwner()).isHumanPlayer(true) || u.isAutomated()) return NULL;
        const Key key(u.getOwner(),u.getGroupID());
        Totals& t=records[key];
        if (!t.decisions && retries.count(key)) t.allowance=retries[key];
        t.head=u.getID(); t.role=u.AI_getUnitAIType(); t.x=u.getX(); t.y=u.getY();
        return &t;
    }
}
