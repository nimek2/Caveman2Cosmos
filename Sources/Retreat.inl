// Included once by CvUnitAI.cpp. Only the strategic objective can survive a turn.
namespace Refuge
{
    struct Safety { unsigned long long stamp; int danger; };
    static std::map<std::pair<int,int>,Safety> cities;
    void clear() { cities.clear(); }
    static int danger(const CvCity& city)
    {
        const CvPlot* p=city.plot();
        const CvPlayerAI& owner=GET_PLAYER(city.getOwner());
        if (!TurnIndexes::mapEnabled) return owner.AI_getPlotDanger(p);
        const std::pair<int,int> key(city.getOwner(),city.getID());
        const unsigned long long stamp=TurnIndexes::stamp(p->getX(),p->getY(),city.getTeam(),DANGER_RANGE);
        std::map<std::pair<int,int>,Safety>::const_iterator hit=cities.find(key);
        if (hit!=cities.end() && hit->second.stamp==stamp) return hit->second.danger;
        const Safety value={stamp,owner.AI_getPlotDanger(p)};
        cities[key]=value;
        return value.danger;
    }

    // An unsuccessful restricted search also exhausts its subset of a
    // subsequent broader search. Never reuse work after a mission or cutoff.
    struct Attempts
    {
        UnitWork::Frame* frame;
        unsigned generation, cutoffs;
        int horizon;
        Attempts(const CvUnitAI& u,int limit) : frame(UnitWork::current()), generation(0), cutoffs(0), horizon(limit)
        {
            if (!frame || !frame->totals || frame->actor!=&u) { frame=NULL; return; }
            generation=frame->generation;
            cutoffs=frame->cutoffs;
        }
        bool valid() const
        {
            return frame && frame->generation==generation && frame->cutoffs==cutoffs && !frame->totals->deferred;
        }
        bool missed(int filter) const
        {
            return valid() && frame->retreatMiss[filter]==horizon;
        }
        void remember(int filter)
        {
            if (valid()) frame->retreatMiss[filter]=horizon;
        }
    };
}

// Search in increasing step distance. The normal and ignore-danger paths
// each cover two historical priority levels in one traversal.
CvPlot* CvUnitAI::AI_findRefuge(bool primary,bool airlift,int maxTurns,int danger,bool nearest,int& flags,const CvPlot*& destination)
{
    const CvPlayerAI& owner=GET_PLAYER(getOwner());
    const CvSelectionGroup* group=getGroup();
    const bool treat=Support::use(getOwner()) && isHurt() && !danger;
    const int range=nearest ? -1 : AI_searchRange(maxTurns);
    const int filter=int(primary)+2*int(airlift);
    const int policy=filter+4*int(nearest)+8*int(treat);
    Refuge::Attempts attempts(*this,maxTurns);
    if (!nearest && (attempts.missed(0) || attempts.missed(filter)))
    {
        ++attempts.frame->totals->hits;
        return NULL;
    }
    const CvCity* home=plot()->getPlotCity();
    const bool stay=home && home->getOwner()==getOwner() && (!primary || owner.AI_isPrimaryArea(home->area()))
        && (!airlift || home->getMaxAirlift()>0) && !plot()->isVisibleEnemyUnit(this);
    const bool firstOnly=nearest || stay || group->alwaysInvisible();
    const int left=group->movesLeft();
    int speed=0;
    foreach_(const CvUnit* member,group->units()) speed=std::max(speed,member->maxMoves());

    CvPlot* plan=NULL;
    if (AIPlans::enabled && !danger && m_plan.kind==AIPlans::RETREAT && m_plan.policy==policy)
    {
        plan=AI_planTarget(AIPlans::RETREAT,policy);
        if (plan && (!plan->getPlotCity() || plan->getPlotCity()->getID()!=m_plan.object
            || Refuge::danger(*plan->getPlotCity())>0)) plan=NULL;
    }
    for (int pass=0;pass<(firstOnly ? 1 : 2);++pass)
    {
        flags=nearest ? MOVE_AVOID_ENEMY_UNITS : (pass ? MOVE_IGNORE_DANGER : 0);
        Dispatch::Search search;
        search.start(SmartPath::citiesOf(getOwner()),getX(),getY(),NULL,range);
        CvPlot* best=NULL;
        CvPlot* step=NULL;
        bool secondary=true;
        long long score=0;
        // A previous target seeds the bound, but never bypasses current checks.
        bool seeded=plan!=NULL;
        for (;;)
        {
            const bool seed=seeded;
            seeded=false;
            CvPlot* p=plan;
            if (!seed)
            {
                const int id=search.next();
                if (id<0) break;
                p=GC.getMap().plotByIndex(id);
                if (p==plan) continue;
            }
            const int distance=stepDistance(getX(),getY(),p->getX(),p->getY());
            if (range>=0 && distance>range) continue;
            const int lower=SmartPath::earliestTurn(distance,left,speed);
            if (lower>maxTurns || (best && !secondary && lower+int(treat)>=score))
            {
                if (seed) continue;
                break; // every remaining city is at least this far away
            }
            const CvCity* city=p->getPlotCity();
            if (!city || city->getOwner()!=getOwner() || atPlot(p)) continue;
            if (primary && !owner.AI_isPrimaryArea(city->area())) continue;
            if (airlift && city->getMaxAirlift()<1) continue;
            if (!nearest && ((attempts.missed(1) && owner.AI_isPrimaryArea(city->area()))
                || (attempts.missed(2) && city->getMaxAirlift()>0))) continue;
            if (p->isVisibleEnemyUnit(this) || !SmartPath::connected(*group,*p)) continue;
            if (nearest && (!AI_plotValid(p) || !canEnterPlot(p))) continue;

            bool fallback=false;
            if (!pass && ((!nearest && !group->canDefend()) || treat))
            {
                const int risk=Refuge::danger(*city);
                fallback=risk>0 && !(risk<danger && risk<2*p->getNumDefenders(getOwner()));
                if (fallback && (firstOnly || (best && !secondary))) continue;
            }
            // healTurns returns both zero and MAX_INT for unavailable healing.
            // Keep such cities as escape routes when no better refuge exists.
            const int healing=treat ? healTurns(p) : 0;
            const int delay=treat && healing<=0 ? MAX_INT : healing;
            int factor=1;
            if (!nearest && AI_getUnitAIType()==UNITAI_SETTLER_SEA)
                factor+=std::max(0,owner.AI_totalAreaUnitAIs(city->area(),UNITAI_SETTLE)
                    -owner.AI_totalAreaUnitAIs(city->area(),UNITAI_SETTLER_SEA));
            int limit=maxTurns;
            if (best && !secondary && pass) limit=std::min(limit,1);
            if (best && (!secondary || (!pass && fallback)))
            {
                if (delay>=score) continue;
                const long long bound=(score-1-delay)/factor;
                if (bound<limit) limit=(int)bound;
            }
            if (lower>limit) continue;
            int turns=0;
            if (!UnitWork::probe(*this,p,flags,&turns,limit) || turns>limit) continue;
            if (pass) fallback=turns>1;
            const long long value=(long long)turns*factor+delay;
            if (best && (fallback>secondary || (fallback==secondary && value>=score))) continue;
            CvPlot* end=getPathEndTurnPlot();
            if (end && atPlot(end) && !nearest) end=group->getPathFirstPlot();
            if (!end || atPlot(end) || (end!=p && exposedToDanger(end,60))) continue;
            best=p;
            step=end;
            score=value;
            secondary=fallback;
            if (!secondary && (score==int(treat) || UnitWork::defer(this))) break;
        }
        if (!best) continue;
        if (AIPlans::enabled && !pass && !secondary && !danger && step!=best)
        {
            if (best==plan) AI_acceptPlan(AIPlans::RETREAT);
            else AI_recordPlan(AIPlans::RETREAT,best,best->getPlotCity()->getID(),policy);
        }
        destination=best;
        return step;
    }
    if (!nearest && !stay) attempts.remember(filter);
    return NULL;
}
