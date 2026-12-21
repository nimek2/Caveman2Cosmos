#include "CvGameCoreDLL.h"
#include "FaunaMultitask.h"
#include "FaunaMultitaskKernel.h"
#include "FaunaPersistentWorker.h"
#include "CvGameAI.h"
#include "CvMap.h"
#include "CvPlot.h"
#include "CvPlayerAI.h"
#include "CvSelectionGroupAI.h"
#include "CvUnitAI.h"
#include "CvInfos.h"
#include "CvCity.h"
#include <process.h>
#include <map>

namespace FaunaMultitask
{
    typedef std::pair<int,int> Key;
    // BUG refreshes on the main thread. Do not call Python from hot queries
    // or the worker, and never change the execution mode of an active job.
    static bool requestedMultitasking = true;
    static int roundMode = 2;
    void setUseMultitasking(bool enabled) { requestedMultitasking = enabled; }
    static int environmentMode()
    {
        const char* text = getenv("C2C_FAUNA_MULTITASK");
        // Exact developer override preserves reproducible 0/1/2 comparisons.
        if (text && text[0] >= '0' && text[0] <= '2' && text[1] == 0)
            return text[0] - '0';
        return -1;
    }
    static int mode()
    {
        // Fluid releases retain the original NPC AI, RNG consumption and turn
        // order. Old BUG preferences and developer environment variables must
        // not reactivate the experimental packet planner in a player build.
        return 0;
    }
    static void latchMode() { roundMode = requestedMultitasking ? 2 : 1; }
    static __int64 clockNow() { LARGE_INTEGER q; QueryPerformanceCounter(&q); return q.QuadPart; }
    struct Job
    {
        FaunaKernel::Packet packet;
        HANDLE thread;
        bool persistentDispatch;
        __int64 workerTicks, launchedAt, finishedAt;
        unsigned threadId;
        bool ready, valid;
        std::map<Key,unsigned> index;
        std::map<int,unsigned> ruleIndex;
        std::vector<bool> consumed;
        Job() : thread(NULL), persistentDispatch(false), workerTicks(0), launchedAt(0), finishedAt(0), threadId(0), ready(false), valid(false) {}
    };
    static Job animals;
    static FaunaPersistentWorker persistentWorker;
    static bool usePersistentWorker()
    {
        // Exact developer A/B override only; BUG ON uses the persistent worker.
        static const bool perRound = getenv("C2C_FAUNA_WORKER_PER_ROUND")
            && !strcmp(getenv("C2C_FAUNA_WORKER_PER_ROUND"), "1");
        return !perRound;
    }
    struct Pending { int from, group; Pending(int f=0,int g=0):from(f),group(g){} };
    static std::map<Key,Pending> pending;
    static int pendingTurn = -1;
    static std::vector<int> deferredSpawns;
    static std::vector<int> deferredPlayers;
    static bool merging = false, active = false;
    static bool queuedBarbarianCreation = false;
    static int entryOwner = -1, entryUnit = -1, entryGroup = -1, entryPlot = -1;
    struct FrozenEntry
    {
        FrozenEntry(const CvUnit& u,int to){entryOwner=u.getOwner();entryUnit=u.getID();entryGroup=u.getGroupID();entryPlot=to;}
        ~FrozenEntry(){entryOwner=entryUnit=entryGroup=entryPlot=-1;}
    };
    static unsigned deferred = 0, staleSpawnSnapshots = 0, readyBeforeMerge = 0;
    static __int64 mergeAt = 0;
    static __int64 ticketTicks=0,maintenanceTicks=0,classicCaptureTicks=0,effectTicks=0;
    static unsigned animalGroups=0,barbarianGroups=0,coveredUnits=0,plannedAttacks=0,committedAttacks=0;
    static unsigned staticRevision = 0, spawnRevision = 0;
    void staticPlotChanged() { if (mode()) ++staticRevision; }
    static __int64 captureTicks = 0, waitTicks = 0, applyTicks = 0, workerTicks = 0;
    static unsigned planned = 0, applied = 0, held = 0, rejected = 0, spawnUses = 0, invalidations = 0;
    static unsigned animalHash = 0, spawnHash = 0;
    static unsigned threadLaunches = 0, inlineFallbacks = 0, workerDispatches = 0;
    static __int64 dispatchTicks = 0;
    static unsigned __stdcall execute(void* context)
    {
        Job& job = *static_cast<Job*>(context);
        job.threadId = GetCurrentThreadId();
        const __int64 begin = clockNow();
        FaunaKernel::run(job.packet);
        job.finishedAt = clockNow();
        job.workerTicks = job.finishedAt - begin;
        return 0;
    }
    static void wait(Job& job)
    {
        if (job.persistentDispatch)
        {
            const __int64 begin = clockNow();
            persistentWorker.wait();
            waitTicks += clockNow() - begin;
            job.persistentDispatch = false;
        }
        if (job.thread)
        {
            const __int64 begin = clockNow();
            WaitForSingleObject(job.thread, INFINITE);
            waitTicks += clockNow() - begin;
            CloseHandle(job.thread); job.thread = NULL;
        }
        if (!job.ready && job.valid)
        {
            job.ready = true; workerTicks += job.workerTicks;
            if (FaunaKernel::resultChecksum(job.packet) != job.packet.checksum)
            { job.valid = false; ++invalidations; }
        }
    }
    static void start(Job& job)
    {
        const __int64 allocationBegin = clockNow();
        FaunaKernel::prepareStorage(job.packet);
        captureTicks += clockNow() - allocationBegin;
        job.ready = false; job.valid = true; job.workerTicks = 0;
        job.launchedAt = clockNow(); job.finishedAt = 0;
        if (mode() == 2)
        {
            if (usePersistentWorker())
            {
                bool created = false;
                job.persistentDispatch = persistentWorker.submit(execute, &job, created);
                if (created) ++threadLaunches;
            }
            else
            {
                job.thread = reinterpret_cast<HANDLE>(_beginthreadex(NULL, 0, execute, &job, 0, NULL));
                if (job.thread) ++threadLaunches;
            }
            if (job.persistentDispatch || job.thread) ++workerDispatches; else ++inlineFallbacks;
        }
        dispatchTicks += clockNow() - job.launchedAt;
        if (!job.thread && !job.persistentDispatch) execute(&job);
    }
    static void reset(Job& job)
    {
        wait(job); job.packet = FaunaKernel::Packet();
        job.index.clear(); job.ruleIndex.clear(); job.consumed.clear();
        job.ready = job.valid = false;
    }
    void shutdown()
    {
        reset(animals);
        persistentWorker.shutdown();
        pending.clear(); pendingTurn = -1;
        deferredSpawns.clear(); deferredPlayers.clear();
        merging = active = queuedBarbarianCreation = false;
        entryOwner = entryUnit = entryGroup = entryPlot = -1;
        planned=applied=held=rejected=spawnUses=invalidations=0;
        captureTicks=workerTicks=waitTicks=applyTicks=dispatchTicks=0;
        threadLaunches=inlineFallbacks=workerDispatches=0;
        deferred=staleSpawnSnapshots=readyBeforeMerge=0;
        ticketTicks=maintenanceTicks=classicCaptureTicks=effectTicks=0;
        animalGroups=barbarianGroups=coveredUnits=plannedAttacks=committedAttacks=0;
    }
    static int plotIndex(const CvPlot& plot) { return GC.getMap().plotNum(plot.getX(), plot.getY()); }
    bool frozenAnimalEntry(const CvUnit& u,const CvPlot& p)
    { return entryOwner==u.getOwner() && (entryUnit==u.getID() || entryGroup==u.getGroupID()) && entryPlot==plotIndex(p); }
    static FaunaKernel::Plot readPlot(const CvPlot& p)
    {
        FaunaKernel::Plot out;
        out.terrain = p.getTerrainType(); out.feature = p.getFeatureType(); out.bonus = p.getBonusType();
        out.latitude = p.getLatitude(); out.rawLatitude = p.getLatitudeRaw(); out.longitude = p.getLongitudeMinutes()/60;
        out.hills = p.isHills(); out.flat = p.isFlatlands(); out.peak = p.isAsPeak(); out.fresh = p.isFreshWater();
        out.owner=p.getOwner();out.x=p.getX();out.y=p.getY();out.water=p.isWater();
        out.area=p.getArea();out.impassable=p.isImpassable();out.visible=p.isVisibleToCivTeam();out.adjacentLand=p.isAdjacentToLand();
        out.siteValue=p.getYield(YIELD_FOOD)*3+p.getYield(YIELD_PRODUCTION)*2+p.getYield(YIELD_COMMERCE);
        if(p.getPlotCity()){out.cityOwner=p.getPlotCity()->getOwner();out.cityId=p.getPlotCity()->getID();}
        int at=0;foreach_(const CvPlot* q,p.adjacent())out.neighbours[at++]=plotIndex(*q);
        return out;
    }
    static bool enabledForNpc()
    {
        return mode() && GC.getMap().getType()==MAP_EARTH && !GC.getGame().isNetworkMultiPlayer() &&
            !GC.getGame().isMPOption(MPOPTION_SIMULTANEOUS_TURNS) && !GC.getGame().isSimultaneousTeamTurns() &&
            !GC.getGame().isPbem() && !GC.getGame().isHotSeat();
    }
    static void captureAnimals(int turn)
    {
        const __int64 begin=clockNow();
        FaunaKernel::Packet& p=animals.packet;
        p.animals.reserve(pending.size());
        p.expanded=true;p.width=GC.getMap().getGridWidth();p.height=GC.getMap().getGridHeight();
        p.civilizationPlayers=MAX_PC_PLAYERS;
        p.wrapX=GC.getMap().isWrapX();p.wrapY=GC.getMap().isWrapY();
        p.seed=GC.getGame().getMapRand().getSeed()^unsigned(turn)*2246822519u;
        p.occupancy.assign(GC.getMap().numPlots(),0);
        for(int owner=0;owner<MAX_PLAYERS;++owner)
        {
            CvPlayer& player=GET_PLAYER((PlayerTypes)owner);
            if(!player.isAlive())continue;
            foreach_(CvCity* city,player.cities())
            {
                p.targets.push_back(FaunaKernel::Target(owner,plotIndex(*city->plot()),city->plot()->isCoastalLand()?-1:DOMAIN_LAND,true));
                p.cityPlots.push_back(plotIndex(*city->plot()));
            }
            foreach_(CvUnit* raw,player.units())
            {
                if(!raw->plot() || raw->isDead())continue;
                p.allUnitPlots.push_back(plotIndex(*raw->plot()));
                if(player.isNPC())++p.occupancy[plotIndex(*raw->plot())];
                else p.targets.push_back(FaunaKernel::Target(owner,plotIndex(*raw->plot()),raw->getDomainType(),false));
            }
        }
        for(unsigned at=0;at<p.plots.size();++at)
        {
            const FaunaKernel::Plot& plot=p.plots[at];
            if(plot.water || plot.impassable || plot.cityOwner>=0)continue;
            if(plot.owner>=MAX_PC_PLAYERS && GC.getMap().plotByIndex(at)->getImprovementType()==NO_IMPROVEMENT)
                p.targets.push_back(FaunaKernel::Target(plot.owner,at,DOMAIN_LAND,false,2));
            if(plot.owner<0 && plot.x%3==0 && plot.y%3==0)
                p.targets.push_back(FaunaKernel::Target(-1,at,DOMAIN_LAND,false,3));
        }
        for(std::map<Key,Pending>::const_iterator ticket=pending.begin();ticket!=pending.end();++ticket)
        {
            CvUnitAI* u=static_cast<CvUnitAI*>(GET_PLAYER((PlayerTypes)ticket->first.first).getUnit(ticket->first.second));
            if(!u || u->isDead() || !u->plot() || u->getGroupID()!=ticket->second.group ||
                plotIndex(*u->plot())!=ticket->second.from)continue;
            FaunaKernel::Animal actor;
            actor.owner=u->getOwner();actor.id=u->getID();actor.group=u->getGroupID();actor.from=ticket->second.from;
            actor.kind=u->isAnimal()?(u->canAttack()?1:0):2;
            if(!u->isAnimal() && (u->AI_getUnitAIType()==UNITAI_WORKER || u->AI_getUnitAIType()==UNITAI_WORKER_SEA))actor.kind=3;
            if(!u->isAnimal() && u->AI_getUnitAIType()==UNITAI_SETTLE)actor.kind=4;
            actor.domain=u->getDomainType();actor.strength=u->baseCombatStr();actor.hp=u->getHP();actor.maxHp=u->getMaxHP();
            const bool refresh=std::find(deferredPlayers.begin(),deferredPlayers.end(),int(u->getOwner()))!=deferredPlayers.end();
            actor.hold=(refresh ? u->maxMoves()<=0 || u->getImmobileTimer()>1 : !u->canMove()) || u->isFighting();
            if(actor.kind==0 && !u->isHurt() && !u->plot()->isVisibleToCivTeam() &&
                (unsigned(turn)+unsigned(actor.owner)+unsigned(actor.id))%3!=0)actor.hold=true;
            actor.heal=u->isHurt() && u->canHeal(u->plot());
            actor.pillage=!u->isAnimal() && u->canPillage(u->plot());
            actor.found=actor.kind==4 && u->canFound(u->plot());
            actor.guard=!u->isAnimal() && u->plot()->isCity() && u->plot()->getOwner()==u->getOwner() &&
                (u->AI_getUnitAIType()==UNITAI_CITY_DEFENSE || u->AI_getUnitAIType()==UNITAI_CITY_COUNTER);
            if(actor.kind==3 && !actor.hold)
                for(int build=0;build<GC.getNumBuildInfos();++build)
                    if(u->canBuild(u->plot(),(BuildTypes)build)) {actor.build=build;break;}
            if(!actor.hold)
                foreach_(const CvPlot* q,u->plot()->adjacent())
                {
                    const int target=plotIndex(*q);
                    FrozenEntry entry(*u,target);
                    int strength=0,victimOwner=-1,victimId=-1;
                    foreach_(CvUnit* other,q->units())
                        if(!other->isDead() && u->isEnemy(other->getTeam(),q,other))
                        {
                            const int value=std::max(1,other->baseCombatStr())*other->getHP()/std::max(1,other->getMaxHP());
                            if(value>=strength){strength=value;victimOwner=other->getOwner();victimId=other->getID();}
                        }
                    const bool enemyCity=q->getPlotCity() && u->isEnemy(q->getTeam(),q);
                    if(actor.domain==DOMAIN_SEA && u->getCargo()>0 && enemyCity && !q->isWater())actor.guard=true;
                    const bool attack=(refresh?u->canAttack():u->canAttackNow()) && (victimOwner>=0 || enemyCity) &&
                        u->canEnterPlot(q,MoveCheck::Attack|MoveCheck::IgnoreAttack);
                    if(!attack && !u->canEnterPlot(q,MoveCheck::IgnoreLoad))continue;
                    const int n=actor.count++;
                    actor.destinations[n]=target;actor.costs[n]=q->movementCost(u,u->plot());
                    actor.bonuses[n]=5000+(!q->isAdjacentOwned()?2500:0);
                    actor.attacks[n]=attack?1:0;actor.enemies[n]=strength;
                    actor.victimOwner[n]=victimOwner;actor.victimId[n]=victimId;
                }
            animals.index[Key(actor.owner,actor.id)]=p.animals.size();p.animals.push_back(actor);
            if(u->isAnimal())++animalGroups;else ++barbarianGroups;
            coveredUnits+=u->getGroup()->getNumUnits();
        }
        animals.consumed.assign(p.animals.size(),true);planned+=p.animals.size();
        captureTicks+=clockNow()-begin;
    }
    bool deferAnimal(CvUnitAI& u)
    {
        if(!enabledForNpc() || active || merging || !u.isNPC() || !u.plot() || u.isDead() || u.isFighting())return false;
        const int turn=GC.getGame().getGameTurn();
        if(pendingTurn!=turn){pending.clear();pendingTurn=turn;}
        pending[Key(u.getOwner(),u.getID())]=Pending(plotIndex(*u.plot()),u.getGroupID());
        u.getGroup()->clearMissionQueue();u.getGroup()->setActivityType(ACTIVITY_HOLD);
        return true;
    }
    bool deferNpcMoves(CvPlayer& player)
    {
        if(!enabledForNpc() || active || merging || !player.isNPC() || player.isHumanPlayer() || player.hasBusyUnit())return false;
        const __int64 begin=clockNow();
        foreach_(CvUnit* raw,player.units())
            if(raw->isGroupHead())deferAnimal(*static_cast<CvUnitAI*>(raw));
        ticketTicks+=clockNow()-begin;
        return true;
    }
    bool deferPlayerTurn(CvPlayer& player)
    {
        if(!enabledForNpc() || active || merging || !player.isNPC() || player.isHumanPlayer() || player.hasBusyUnit())return false;
        const int turn=GC.getGame().getGameTurn();
        if(pendingTurn!=turn){pending.clear();deferredPlayers.clear();pendingTurn=turn;}
        if(std::find(deferredPlayers.begin(),deferredPlayers.end(),int(player.getID()))==deferredPlayers.end())
            deferredPlayers.push_back(player.getID());
        return true;
    }
    static void applyAnimal(CvUnitAI& u,const FaunaKernel::Result& r)
    {
        const __int64 begin=clockNow();
        if(!u.plot() || u.isDead() || u.isFighting() || u.getGroupID()!=r.group || plotIndex(*u.plot())!=r.from)
        {++rejected;applyTicks+=clockNow()-begin;return;}
        CvPlot* target=GC.getMap().plotByIndex(r.to);
        bool done=false;
        {
            FrozenEntry entry(u,r.to);
            switch(r.action)
            {
                case FaunaKernel::HOLD:++held;done=true;break;
                case FaunaKernel::MOVE:
                    if(u.canMove() && u.canEnterPlot(target,MoveCheck::IgnoreLoad))
                    {
                        if(u.getGroup()->getNumUnits()==1)u.move(target,false);
                        else u.getGroup()->groupMove(target,false,NULL,true);
                        ++applied;done=true;
                    }
                    break;
                case FaunaKernel::ATTACK:
                    if(u.canMove() && u.canAttackNow() && u.canEnterPlot(target,MoveCheck::Attack))
                    {
                        bool failed=false;const bool issued=u.getGroup()->groupAttack(target->getX(),target->getY(),MOVE_DIRECT_ATTACK,failed);
                        if(issued && !failed){++applied;++committedAttacks;done=true;}
                    }
                    break;
                case FaunaKernel::HEAL:
                    u.getGroup()->setActivityType(ACTIVITY_HEAL);++held;done=true;break;
                case FaunaKernel::PILLAGE:
                    if(u.canPillage(u.plot())){done=u.pillage();if(done)++applied;}break;
                case FaunaKernel::FOUND:
                    if(u.canFound(u.plot())){done=u.found();if(done)++applied;}break;
                case FaunaKernel::BUILD:
                    if(r.argument>=0 && r.argument<GC.getNumBuildInfos() && u.canBuild(u.plot(),(BuildTypes)r.argument))
                    {u.build((BuildTypes)r.argument);done=true;++applied;}break;
            }
        }
        if(!done)++rejected;
        applyTicks+=clockNow()-begin;
    }
    static void captureSpawns()
    {
        if (!mode() || GC.getMap().getType()!=MAP_EARTH) return;
        const __int64 begin=clockNow();
        FaunaKernel::Packet& p=animals.packet;
        p.plots.reserve(GC.getMap().numPlots());p.rules.reserve(GC.getNumSpawnInfos());
        for (int i=0;i<GC.getMap().numPlots();++i) p.plots.push_back(readPlot(*GC.getMap().plotByIndex(i)));
        for (int i=0;i<GC.getNumSpawnInfos();++i)
        {
            const CvSpawnInfo& s=GC.getSpawnInfo((SpawnTypes)i);
            if (s.getPlayer()<0 || s.getPlayer()>=MAX_PLAYERS || !GET_PLAYER(s.getPlayer()).isNPC() || !s.getRateOverride()) continue;
            FaunaKernel::Rule r;
            r.owner=s.getPlayer();r.neutralOnly=s.getNeutralOnly() || GET_PLAYER(s.getPlayer()).isAnimal();
            r.id=i; r.minLat=s.getMinLatitude(); r.maxLat=s.getMaxLatitude(); r.absoluteLat=s.getLatitudeAbs();
            r.minLong=s.getMinLongitude(); r.maxLong=s.getMaxLongitude();
            // Freshwater can change through city/improvement effects. Keep it
            // in the main-thread exact filter rather than exclude new sources.
            r.hills=s.getHills(); r.flat=s.getFlatlands(); r.peaks=s.getPeaks(); r.freshOnly=false;
            foreach_(const BonusTypes v,s.getBonuses()) r.bonuses.push_back(v);
            foreach_(const TerrainTypes v,s.getTerrain()) r.terrains.push_back(v);
            foreach_(const FeatureTypes v,s.getFeatures()) r.features.push_back(v);
            foreach_(const TerrainTypes v,s.getFeatureTerrain()) r.featureTerrains.push_back(v);
            animals.ruleIndex[i]=p.rules.size();p.rules.push_back(r);
        }
        spawnRevision=staticRevision;captureTicks+=clockNow()-begin;
    }
    void beginRound(int turn)
    {
        if (!mode() || active || GC.getMap().getType()!=MAP_EARTH || GC.getGame().isNetworkMultiPlayer() ||
            GC.getGame().isMPOption(MPOPTION_SIMULTANEOUS_TURNS) || GC.getGame().isSimultaneousTeamTurns() ||
            GC.getGame().isPbem() || GC.getGame().isHotSeat()) return;
        latchMode();
        deferredSpawns.clear();queuedBarbarianCreation=false;
        if (pendingTurn!=turn) pending.clear();
        deferred = pending.size();
        const __int64 captureBegin=clockNow(),previousCapture=captureTicks;
        reset(animals); animals.packet.turn=turn;animals.packet.map=CURRENT_MAP;
        captureSpawns();captureAnimals(turn);
        const __int64 classicBegin=clockNow();captureClassicBarbarianInputs(animals.packet);
        classicCaptureTicks+=clockNow()-classicBegin;
        captureTicks=previousCapture+clockNow()-captureBegin;
        rejected += deferred-animals.packet.animals.size();
        pending.clear();
        active = true; start(animals);
    }
    bool deferBarbarianCreation()
    {
        if(!active || merging)return false;
        queuedBarbarianCreation=true;return true;
    }
    bool takeBarbarianCreation(){return active && merging && queuedBarbarianCreation;}
    const std::vector<FaunaKernel::Birth>* classicSpawnPlans()
    { return merging && animals.ready && animals.valid ? &animals.packet.births : NULL; }
    bool deferSpawns(int player)
    {
        if (!active || merging || animals.packet.turn!=GC.getGame().getGameTurn() ||
            CURRENT_MAP!=animals.packet.map || !GET_PLAYER((PlayerTypes)player).isNPC()) return false;
        deferredSpawns.push_back(player);
        return true;
    }
    const std::vector<int>* spawnCandidates(const CvSpawnInfo& rule)
    {
        if (!merging || !animals.ready || !animals.valid || animals.packet.map!=CURRENT_MAP ||
            animals.packet.turn!=GC.getGame().getGameTurn()) return NULL;
        // Frozen start-of-round eligibility. Live filters in enumSpawnPlots
        // still reject stale candidates; newly eligible plots wait one round.
        const __int64 begin=clockNow();
        int id=-1;
        for(int i=0;i<GC.getNumSpawnInfos();++i)
            if(&rule==&GC.getSpawnInfo((SpawnTypes)i)){id=i;break;}
        const std::map<int,unsigned>::const_iterator it=animals.ruleIndex.find(id);
        applyTicks+=clockNow()-begin;
        if(it==animals.ruleIndex.end())return NULL;
        ++spawnUses;spawnHash=animals.packet.checksum;return &animals.packet.spawnPlots[it->second];
    }
    void finishRound()
    {
        if (!active) return;
        mergeAt = clockNow();
        readyBeforeMerge = animals.persistentDispatch ? persistentWorker.ready()
            : !animals.thread || WaitForSingleObject(animals.thread,0)==WAIT_OBJECT_0;
        wait(animals);
        merging = true;
        const __int64 maintenanceBegin=clockNow();
        for(unsigned i=0;i<deferredPlayers.size();++i)
        {
            CvPlayer& player=GET_PLAYER((PlayerTypes)deferredPlayers[i]);
            if(player.isAlive()){player.doTurn();player.doTurnUnits();}
        }
        maintenanceTicks+=clockNow()-maintenanceBegin;
        if (animals.valid && CURRENT_MAP==animals.packet.map && animals.packet.turn==GC.getGame().getGameTurn())
        {
            animalHash = animals.packet.checksum;
            staleSpawnSnapshots = spawnRevision!=staticRevision ? 1 : 0;
            for (unsigned i=0;i<animals.packet.results.size();++i)
            {
                if (!animals.consumed[i]) continue;
                const FaunaKernel::Result& r=animals.packet.results[i];
                if(r.action==FaunaKernel::ATTACK)++plannedAttacks;
                CvUnitAI* u=static_cast<CvUnitAI*>(GET_PLAYER((PlayerTypes)r.owner).getUnit(r.id));
                if (u) applyAnimal(*u,r); else ++rejected;
            }
        }
        else ++invalidations;
    }
    bool takeDeferredSpawn(int player)
    {
        return active && merging &&
            std::find(deferredSpawns.begin(),deferredSpawns.end(),player)!=deferredSpawns.end();
    }
    void endRound()
    {
        if (!active) return;
        merging = false; active = false;
        effectTicks=clockNow()-mergeAt-waitTicks;
        flush(GC.getGame().getGameTurn());
        deferredPlayers.clear();
    }
    void flush(int turn)
    {
        if(!mode())return;
        wait(animals);
        const char* path=getenv("C2C_FAUNA_MULTITASK_LOG");
        static FILE* stream=NULL;
        if(path && *path)
        {
            if(!stream){stream=fopen(path,"w");if(stream)fprintf(stream,"turn\tmode\tplanned\tmoved\theld\trejected\tspawnUses\tinvalidations\tcaptureMs\tworkerMs\twaitMs\tapplyMs\tanimalHash\tspawnHash\tthreadLaunches\tinlineFallbacks\tmainThread\tanimalThread\tspawnThread\tdeferred\treadyBeforeMerge\tleadMs\tlaunchToMergeMs\tstaleSpawnSnapshots\tqueuedSpawnPlayers\tticketMs\tnpcMaintenanceMs\tclassicCaptureMs\tcommitEffectsMs\tanimalGroups\tbarbarianGroups\tcoveredUnits\tplannedAttacks\tcommittedAttacks\tnpcPlayers\tclassicBirthPlans\tworkerDispatches\tpersistentWorker\tdispatchMs\n");}
            if(stream){LARGE_INTEGER f;QueryPerformanceFrequency(&f);const double scale=1000.0/f.QuadPart;
                fprintf(stream,"%d\t%d\t%u\t%u\t%u\t%u\t%u\t%u\t%.6f\t%.6f\t%.6f\t%.6f\t%u\t%u\t%u\t%u\t%lu\t%u\t%u\t%u\t%u\t%.6f\t%.6f\t%u\t%u\t%.6f\t%.6f\t%.6f\t%.6f\t%u\t%u\t%u\t%u\t%u\t%u\t%u\t%u\t%u\t%.6f\n",turn,mode(),planned,applied,held,rejected,spawnUses,invalidations,captureTicks*scale,workerTicks*scale,waitTicks*scale,applyTicks*scale,animalHash,spawnHash,threadLaunches,inlineFallbacks,GetCurrentThreadId(),animals.threadId,animals.threadId,deferred,readyBeforeMerge,(mergeAt-animals.finishedAt)*scale,(mergeAt-animals.launchedAt)*scale,staleSpawnSnapshots,(unsigned)deferredSpawns.size(),ticketTicks*scale,maintenanceTicks*scale,classicCaptureTicks*scale,effectTicks*scale,animalGroups,barbarianGroups,coveredUnits,plannedAttacks,committedAttacks,(unsigned)deferredPlayers.size(),(unsigned)animals.packet.births.size(),workerDispatches,usePersistentWorker()?1:0,dispatchTicks*scale);fflush(stream);}
        }
        planned=applied=held=rejected=spawnUses=invalidations=0;
        captureTicks=workerTicks=waitTicks=applyTicks=0;animalHash=spawnHash=0;
        threadLaunches=inlineFallbacks=workerDispatches=0;dispatchTicks=0;
        deferred=staleSpawnSnapshots=readyBeforeMerge=0;
        ticketTicks=maintenanceTicks=classicCaptureTicks=effectTicks=0;
        animalGroups=barbarianGroups=coveredUnits=plannedAttacks=committedAttacks=0;
    }
}
