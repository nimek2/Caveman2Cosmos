#include "MapFlags.h"
#include "WorldUnitPreview.h"
#include "DynamicViewportOptions.h"
#include "CvArtFileMgr.h"
#include "UnitMotion.h"
#include "CvTalkingHeadMessage.h"
#include "Python.h"

// Handles stay game-owned. Only the graphics thread can publish a formation.
namespace MapUnits
{
    static DWORD graphicsThread;
    struct Formation
    {
        const CvEntity* entity;
        int owner, id, leader, team, x, y, type, era, facing, damage, figures, activity, sleep;
        bool promotionReady, invalid;

        bool matches(const CvUnit& u) const
        {
            return entity == u.getEntity() && owner == u.getOwner() && id == u.getID()
                && !invalid && team == GC.getGame().getActiveTeam()
                && leader == u.getLeaderUnitType() && sleep == u.getSleepType()
                && x == u.getX() && y == u.getY() && type == u.getUnitType()
                && era == GET_PLAYER(u.getOwner()).getCurrentEra() && facing == u.getFacingDirection(false)
                && damage == u.getDamage() && figures == u.getGroupSize()
                && activity == u.getGroup()->getActivityType() && promotionReady == u.isPromotionReady();
        }
    };
    struct Resident
    {
        Formation state;
        const CvPlot* plot;
        int x, y, n, visual, index, planes;
        bool fort, gpu;
        BuildTypes build;
        EntityEventTypes layoutEvent;
    };
    typedef std::map<const CvUnit*, Resident> Instances;
    static Instances instances;
    // Only a few formations have a live patrol loop. Suspending the map
    // should not visit every resident just to find those sounds.
    static std::map<const CvUnit*,int> patrolSounds;
    // Size Matters can change group rank after initial scene setup. The
    // engine caps the displayed survivors at the original formation size.
    static std::map<const CvUnit*,int> capacities;
    static int figures(const CvUnit& unit,int damage=-1)
    {
        const int alive=damage<0 ? unit.getSubUnitsAlive() : unit.getSubUnitsAlive(damage);
        const auto it=capacities.find(&unit);
        return it==capacities.end() ? alive : std::min(alive,it->second);
    }
    static const CvUnit* converting;

    static const CvMap* owner;
    // A sleeping scene still receives plot invalidations, but cannot accept
    // movement, combat or action orders through the active owner.
    static const CvMap* sleepingMap;
    static const CvViewport* sleepingView;
    typedef bool (__cdecl *Visibility)(bool);
    static Visibility visibility;
    static bool hidden;
    static int sleepingTurn;
    static bool sleepingSingle;
    static TeamTypes viewer = NO_TEAM;
    static UnitMotion::Place formation;
    static bool aircraft, restoring;
    static std::set<int> changes;
    // Workers publish plot indices only. The graphics thread owns the scene
    // and drains this fixed-size buffer after simulation has published.
    static std::vector<LONG> workerPlots;
    static volatile LONG workerPending;

    static bool active() { return graphicsThread && graphicsThread==GetCurrentThreadId(); }

    typedef std::map<const CvUnit*, DWORD> Moving;
    static Moving moving;

    struct Path : std::vector<const CvPlot*> {
        float heading;
        bool rejected;
        Path() : heading(0),rejected(false) {}
    };
    static std::map<const CvUnit*,Path> paths;
    struct Playback
    {
        PlayerTypes owner;
        int id;
        DWORD end;
        const CvEntity* handle;
        int x,y;
        Path path;
        bool route;
    };
    typedef std::map<const CvUnit*,Playback> Playing;
    static Playing playing;
    static UnitMotion::Submit motion;
    static UnitMotion::SubmitWithEvents motionEvents;
    static UnitMotion::Special special;
    static UnitMotion::Action action, exactAction;
    static UnitMotion::Bombard bombard,pillage;
    static UnitMotion::PollWork pollWork;
    static int siegeCombat=-1;
    static UnitMotion::ShowRings showRings;
    static UnitMotion::ShowPreview showPreview;

    static Order* order;
    Order::Order(const CvSelectionGroup& g) : group(active() ? &g : NULL),parent(NULL),submitted(false),native(false)
    {
        if (group) { parent=order; order=this; }
    }
    Order::~Order() { if (group) order=parent; }

    static bool fastScene()
    {
        // The flag bridge reports whether the live device uses native ground.
        // Local graphics choices must never change a multiplayer simulation.
        return motion && (owner || CvPlotPaging::landmarksOnly()) && DynamicViewportOptions::get().fastTerrainRedraw
            && MapFlags::active() && !MapFlags::needsHeight() && !GC.getGame().isGameMultiPlayer();
    }

    bool fluidGraphics()
    {
        return active() && motion && owner && !hidden && !CvPlotPaging::landmarksOnly();
    }

    // The renderer must own both layers. A suspended, paged, or native
    // scene still needs the ordinary engine updates. Never skip simulation,
    // selection handles, or destruction of an existing entity.
    static bool ownsScene()
    {
        return owner && !hidden && fastScene() && !GC.viewportsEnabled() && !GC.isGraphicalPaging()
            && !CvPlotPaging::landmarksOnly() && !CvMap::isSwitchInProgress();
    }

    static bool ownsTurnScene()
    {
        return (WorldTurn::engineRpcActive() || WorldTurn::pending()) && ownsScene();
    }

    // Calls are serialized by WorldTurn's handoff. Report once on publication,
    // never perform file I/O on a render request or a worker.
    static const char* graphicsLog()
    {
        static const char* path=getenv("C2C_WORLD_GRAPHICS_LOG");
        return path && *path ? path : NULL;
    }

    typedef std::map<std::string,unsigned> GraphicsCounts;
    static GraphicsCounts redirected, delivered;

    void nativeGraphics(const char* operation)
    {
        if (graphicsLog() && (WorldTurn::engineRpcActive() || WorldTurn::pending())) ++delivered[operation];
    }

    void reportGraphics(int turn)
    {
        const char* path=graphicsLog();
        if (!path) return;
        if (FILE* file=fopen(path,"a"))
        {
            for (const auto& item:redirected) fprintf(file,"%d\tfast\t%s\t%u\n",turn,item.first.c_str(),item.second);
            for (const auto& item:delivered) fprintf(file,"%d\tnative\t%s\t%u\n",turn,item.first.c_str(),item.second);
            fclose(file);
        }
        redirected.clear();
        delivered.clear();
    }

    // Ordinary player orders and synchronous AI turns can run without
    // WorldTurn's EXE proxy. Check scene ownership at the source as well.
    bool unitGraphics(const char* operation)
    {
        if (!ownsScene()) return false;
        if (graphicsLog()) ++redirected[operation];
        return true;
    }

    bool turnGraphics(const char* operation)
    {
        if (!ownsTurnScene()) return false;
        if (graphicsLog()) ++redirected[operation];
        return true;
    }

    bool turnTileArt(int x,int y)
    {
        if (!ownsTurnScene()) return false;
        CvPlot* plot=GC.getMap().plot(x,y);
        if (!plot || (!LandscapeOverlays::ownsModels(*plot) && !LandscapeOverlays::surfaceTileArt(*plot))) return false;
        LandscapeOverlays::invalidateSurface(*plot);
        if (graphicsLog()) ++redirected["RebuildTileArt"];
        return true;
    }

    static bool fluidReplay()
    {
        return WorldTurn::publishingMission() && fluidGraphics();
    }

    // The combat timer finishes on a later update, after the order FIFO
    // has been released. Keep only the identities and the legs already
    // accepted by the renderer. No order or combat-plan pointer survives.
    struct DuelMoves
    {
        const CvUnit *attacker,*defender;
        const CvPlot *origin,*target,*exitPlot;
        bool advanced,withdrew;
    };
    static std::map<const CvUnit*,DuelMoves> endings;
    static const DuelMoves* finishing;

    static void rememberMoves(const CvUnit& a,const CvUnit& d,const CvPlot* exitPlot)
    {
        const DuelMoves moves={&a,&d,a.plot(),d.plot(),exitPlot,
            WorldTurn::previewedMove(a,a.plot(),d.plot()),WorldTurn::previewedMove(d,d.plot(),exitPlot)};
        endings[&a]=moves;
    }

    struct FinishMoves
    {
        const DuelMoves* previous;
        DuelMoves moves;
        FinishMoves(const CvUnit& a,const CvUnit* d) : previous(NULL)
        {
            if (!active()) return;
            previous=finishing;
            finishing=NULL;
            if (endings.empty()) return;
            auto it=endings.find(&a);
            if (it==endings.end()) return;
            moves=it->second;
            endings.erase(it);
            if (d && d==moves.defender && moves.origin==a.plot() && moves.target==d->plot()) finishing=&moves;
        }
        ~FinishMoves() { if (active()) finishing=previous; }
    };

    // An AI attack can displace the player before any player order is
    // published. Share the fast sight path only for this real move. Do
    // not mark the retreat as previewed or skip its animation.
    static __declspec(thread) bool retreatSight;
    static void moveDefender(CvUnit& defender,CvPlot* destination)
    {
        struct Restore {
            bool previous;
            Restore() : previous(retreatSight) {}
            ~Restore() { retreatSight=previous; }
        } restore;
        retreatSight=defender.getTeam()==GC.getGame().getActiveTeam()
            && (fluidGraphics() || retainsPlots());
        defender.move(destination,true);
    }

    bool publishingMovement()
    {
        return retreatSight || ((WorldTurn::publishingMission() || (active() && finishing)) && fluidGraphics());
    }

    static bool fluidMove(const CvUnit& unit)
    {
        return fluidReplay() || (active() && finishing &&
            (finishing->attacker==&unit || finishing->defender==&unit) && fluidGraphics());
    }

    static bool shownLeg(const CvUnit& unit,const CvPlot* from,const CvPlot* to)
    {
        if (!from || !to) return false;
        if (finishing && finishing->attacker==&unit)
            return finishing->advanced && finishing->origin==from && finishing->target==to;
        if (finishing && finishing->defender==&unit)
            return finishing->withdrew && finishing->target==from && finishing->exitPlot==to;
        return WorldTurn::previewedMove(unit,from,to);
    }

    static bool runAhead()
    {
        return active() && fastScene() && (!WorldTurn::pending() || fluidReplay()) && !WorldTurn::inSimulation();
    }

    static void recordOrder(const CvSelectionGroup* group,bool native)
    {
        for (Order* o=order;o;o=o->parent)
            if (o->group==group)
            {
                if (native) o->native=true;
                else o->submitted=true;
            }
    }

    // Instant actions have an XML sound and duration, but no animation.
    void Order::complete() { if (group && runAhead()) recordOrder(group,false); }

    bool Order::needsTimer() const
    {
        if (native) return true;
        if (submitted) return false;
        if (!group || !runAhead()) return true;
        // Visibility to the team is not enough to queue an entity mission.
        const CvPlot* plot=group->plot();
        if (CvPlotPaging::landmarksOnly() || !plot || !plot->isInViewport()) return false;
        foreach_(const CvUnit* unit,group->units())
            if (CvUnit::isRealEntity(unit->getEntity())) return true;
        return false;
    }

    static void accepted(const CvUnit& u)
    {
        if (order && runAhead()) recordOrder(u.getGroup(),false);
    }

    static std::map<int,UnitMotion::Ring> enemyRings;
    static UnitMotion::Ring selection;
    static bool ringsDirty, noEnemyGlow;
    // Consumed great people, settlers and returning spies can outlive their
    // game entity on screen. Only XML art references survive submission.
    struct Notice {
        PlayerTypes player;
        bool force;
        CvTalkingHeadMessage message;
    };
    typedef std::vector<Notice> Notices;
    enum Blast { NonePending, Sabotage, Nuclear };
    struct Presentation {
        Notices results;
        PlayerTypes player;
        int id,x,y;
        const CvPlot* plot;
        unsigned category,start,duration;
        DWORD requested,retry;
        UnitMotion::Actor actor;
        std::vector<UnitMotion::Cue> cues;
        unsigned next;
        const CvPlot* opponent;
        const CvPlot* destination;
        const CvPlot* bombardTarget;
        MissionTypes strike;
        unsigned bombardTime,impact;
        Blast blast;
        bool advancing,captured,gesture;
    };
    static std::list<Presentation> presentations;

    // Only the last lookAt can own the camera. List nodes survive splice
    // and outlive the attacker, even if it dies during the first update.
    static const Presentation* battleCamera;

    bool holdsBattleCamera()
    {
        return active() && battleCamera;
    }

    static void releaseBattleCamera(const Presentation* finished)
    {
        if (!finished || finished!=battleCamera) return;
        battleCamera=NULL;
        // A manual camera change can already have cancelled combat focus.
        if (GC.getGame().isFinalInitialized() && gDLL->getInterfaceIFace()->isCombatFocus())
        {
            gDLL->getInterfaceIFace()->releaseLockedCamera();
            gDLL->getInterfaceIFace()->setCombatFocus(false);
        }
    }

    // Keep the engine's message payload (including the result sound) with
    // the clip. No simulation command, event or unit is held until delivery.
    struct Results;
    static Results* collecting;
    // The simulation and the graphics thread have independent nested scopes.
    static Results* workerResults;
    static void deliver(Notices& notices)
    {
        if (notices.empty()) return;
        Notices ready;
        notices.swap(ready);
        Results*& slot=WorldTurn::onWorker() ? workerResults : collecting;
        Results* previous=slot;
        slot=NULL;
        for (const auto& n:ready)
        {
            const CvTalkingHeadMessage& msg=n.message;
            AddDLLMessage(n.player,n.force,msg.getLength(),msg.getDescription(),msg.getSound().c_str(),
                msg.getMessageType(),msg.getIcon().c_str(),msg.getFlashColor(),msg.getX(),msg.getY(),
                msg.getOffScreenArrows(),msg.getOnScreenArrows());
        }
        slot=previous;
    }

    struct Results
    {
        Results* previous;
        Notices pending;
        const Presentation* clip;
        PlayerTypes player;
        int id;
        bool opportunity=false,spyAction=false;
        // Localization is a synchronous engine call too. Send the two name
        // keys with the shot and format the notices on the graphics thread.
        bool deferFire()
        {
            opportunity=WorldTurn::onWorker() && workerResults==this;
            return opportunity;
        }
        // A battle already has a clip at resolution. Other actions emit
        // their results before we know whether the renderer can play them.
        explicit Results(const CvUnit& u,MissionTypes type=NO_MISSION)
            : previous(NULL),clip(NULL),player(NO_PLAYER),id(-1)
        {
            if (WorldTurn::onWorker())
            {
                previous=workerResults;
                const bool supported=type==MISSION_PILLAGE ? pillage!=NULL
                    : (type==MISSION_BOMBARD || type==MISSION_RANGE_ATTACK) && bombard;
                workerResults=supported && WorldTurn::continuous() && fastScene() ? this : NULL;
                if (workerResults) { player=u.getOwner(); id=u.getID(); }
                return;
            }
            if (!active()) return;
            previous=collecting;
            collecting=NULL;
            if (!runAhead()) return;
            player=u.getOwner();
            id=u.getID();
            collecting=this;
        }
        Results(const CvUnit& u,const CvUnit* defender) : Results(u)
        {
            if (!active() || collecting!=this) return;
            for (const auto& p:presentations)
            {
                if (p.category || p.advancing || p.captured || p.gesture) continue;
                if ((p.id==id && p.player==player) || (defender && p.id==defender->getID()
                    && p.player==defender->getOwner())) { clip=&p; return; }
            }
            collecting=NULL;
        }
        static void attach(const Presentation& p)
        {
            if (collecting && collecting->player==p.player && collecting->id==p.id && !collecting->clip)
                collecting->clip=&p;
        }
        ~Results()
        {
            if (WorldTurn::onWorker())
            {
                workerResults=previous;
                deliver(pending);
                return;
            }
            if (!active()) return;
            collecting=previous;
            if (pending.empty()) return;
            // A nested order may have retired this exact clip already.
            for (auto& p:presentations)
                if (&p==clip)
                {
                    if (p.results.empty()) p.results.swap(pending);
                    else p.results.insert(p.results.end(),pending.begin(),pending.end());
                    return;
                }
            deliver(pending);
        }
    };

    bool deferResult(PlayerTypes player,bool force,int length,const CvWString& text,const char* sound,
                     InterfaceMessageTypes type,const char* icon,ColorTypes color,int x,int y,bool off,bool on)
    {
        Results* scope=active() ? collecting : (WorldTurn::onWorker() ? workerResults : NULL);
        const bool detonation=scope && scope->spyAction && type==MESSAGE_TYPE_MAJOR_EVENT
            && sound && !strcmp(sound,"AS2D_NUKE_EXPLODES");
        if (detonation) sound=NULL; // The blast has its own positional sound.
        if (!scope || player!=GC.getGame().getActivePlayer()
            || (type!=MESSAGE_TYPE_INFO && type!=MESSAGE_TYPE_DISPLAY_ONLY && type!=MESSAGE_TYPE_MINOR_EVENT && !detonation))
            return false;
        Notice n={player,force,CvTalkingHeadMessage(GC.getGame().getGameTurn(),length,text.c_str(),
            sound ? sound : "",type,icon ? icon : "",color,x,y,off,on)};
        scope->pending.push_back(n);
        return true;
    }

    static void reportFire(PlayerTypes player,PlayerTypes defender,const wchar_t* gun,const wchar_t* victim,
                           const char* button,int x,int y)
    {
        CvWString text=worldTurnText("TXT_KEY_MISC_YOU_OPP_FIRE",gun,victim);
        AddDLLMessage(player,true,GC.getEVENT_MESSAGE_TIME(),text,"AS2D_OUR_WITHDRAWL",
            MESSAGE_TYPE_INFO,button,GC.getCOLOR_GREEN(),x,y,true,true);
        text=worldTurnText("TXT_KEY_MISC_ENEMY_OPP_FIRE",gun,victim);
        AddDLLMessage(defender,true,GC.getEVENT_MESSAGE_TIME(),text,"AS2D_THEIR_WITHDRAWL",
            MESSAGE_TYPE_INFO,button,GC.getCOLOR_RED(),x,y,true,true);
    }

    // WorldTurn owns and discards these calls on cancellation. Never retain
    // game pointers across publication, including pointers to a dead defender.
    struct WorldBombard : WorldTurn::Call
    {
        PlayerTypes viewer,player;
        MapTypes map;
        UnitTypes type;
        MissionTypes strike;
        int id,source,target;
        float seconds;
        Notices notices;
        PlayerTypes defender=NO_PLAYER;
        CvWString gun,victim;
        CvString icon;
        int x,y;

        void report()
        {
            if (defender!=NO_PLAYER) reportFire(player,defender,gun.c_str(),victim.c_str(),icon.c_str(),x,y);
        }

        void execute()
        {
            if (viewer!=GC.getGame().getActivePlayer()) return;
            const CvMap& current=GC.getMap();
            CvUnit* u=GET_PLAYER(player).getUnit(id);
            CvPlot* dest=target>=0 && map==current.getType() ? current.plotByIndex(target) : NULL;
            if (runAhead() && source>=0 && u && dest && u->getUnitType()==type
                && u->plot() && u->plot()==current.plotByIndex(source) && !u->isDelayedDeath()
                && !u->isDead() && u->getGroup() && u->plot()->isActiveVisible(false)
                && !u->isInvisible(GC.getGame().getActiveTeam(),false))
            {
                Results results(*u);
                results.pending.swap(notices);
                report();
                u->addMission(CvMissionDefinition(strike,dest,u,NULL,seconds));
            }
            else { report(); deliver(notices); }
        }
    };

    static bool deferStrike(const CvMissionDefinition& mission,bool show)
    {
        if (!WorldTurn::onWorker() || !workerResults) return false;
        const CvUnit* u=mission.getUnit(BATTLE_UNIT_ATTACKER);
        if (!u || workerResults->player!=u->getOwner() || workerResults->id!=u->getID()) return false;
        const CvUnit* defender=workerResults->opportunity ? mission.getUnit(BATTLE_UNIT_DEFENDER) : NULL;
        if (!show && !defender && workerResults->pending.empty()) return true;
        const CvMap& map=GC.getMap();
        WorldBombard* call=new WorldBombard;
        call->afterWorldPublication=true;
        call->viewer=GC.getGame().getActivePlayer();
        call->player=u->getOwner();
        call->id=u->getID();
        call->type=u->getUnitType();
        call->map=map.getType();
        call->source=show ? map.plotIndexIfOwned(u->plot()) : -1;
        call->target=show ? map.plotIndexIfOwned(mission.getPlot()) : -1;
        call->strike=mission.getMissionType();
        call->seconds=mission.getMissionTime();
        if (defender)
        {
            call->defender=defender->getOwner();
            call->gun=u->getNameKey();
            call->victim=defender->getNameKey();
            call->icon=u->getButton();
            call->x=mission.getPlot()->getX();
            call->y=mission.getPlot()->getY();
        }
        call->notices.swap(workerResults->pending);
        return WorldTurn::deferCompletion(call,"FastGPU bombardment");
    }

    // Reserve stable render keys before submission. A defeated actor may be
    // destroyed and its address reused before the first frame of the fight.
    static Presentation& reserveActor(std::list<Presentation>& pending,const CvUnit& u,
                                      UnitMotion::Actor& actor,const CvPlot* opponent=NULL)
    {
        pending.push_back(Presentation());
        Presentation& p=pending.back();
        p.id=u.getID();
        p.player=u.getOwner();
        p.plot=u.plot();
        p.x=p.plot->getViewportX();
        p.y=p.plot->getViewportY();
        p.opponent=opponent;
        actor.key=&p;
        return p;
    }

    static Presentation* fight(const CvUnit& u)
    {
        for (auto& p:presentations)
            if (p.opponent && p.id==u.getID() && p.player==u.getOwner()) return &p;
        return NULL;
    }
    // A new combat or another order can overtake the old result. Invalidate
    // only this actor, not the other side's death or withdrawal sequence.
    static void supersede(const CvUnit& u,bool move)
    {
        if (!active()) return;
        for (auto it=presentations.begin();it!=presentations.end();)
        {
            Presentation& p=*it;
            if ((!p.opponent && !p.captured && !p.gesture) || p.id!=u.getID() || p.player!=u.getOwner()
                || (move && p.opponent && !p.destination && !p.advancing))
            {
                ++it;
                continue;
            }
            releaseBattleCamera(&p);
            motion(&p,NULL);
            deliver(p.results);
            mark(p.plot);
            mark(u.plot());
            it=presentations.erase(it);
        }
    }

    static bool presenting(const CvUnit& u)
    {
        for (const auto& p:presentations)
            if (p.id==u.getID() && p.player==u.getOwner() && (p.opponent || p.plot==u.plot())) return true;
        return false;
    }
    struct Strike {
        const CvPlot* source;
        const CvPlot* target;
        DWORD impact;
        bool intercepted;
        bool model;
        Notices results;
    };
    static std::list<Strike> strikes;
    static UnitMotion::Fight duel;
    static UnitMotion::FightWithEvents battleEvents;
    struct PendingCue {
        const CvUnit* unit;
        DWORD end;
        UnitMotion::Cue cue;
    };
    // All outstanding keys are within a single mission (at most 60 s).
    struct Earlier {
        bool operator()(DWORD a,DWORD b) const { return LONG(a-b)<0; }
    };
    static std::multimap<DWORD,PendingCue,Earlier> effects;
    typedef unsigned (__cdecl *Completed)();
    static Completed completed;
    static void cancel(const CvUnit* u)
    {
        if (playing.erase(u) && motion) motion(u,NULL);
    }

    static bool visible(const CvUnit& u,const CvPlot& p)
    {
        const TeamTypes team=GC.getGame().getActiveTeam();
        return team!=NO_TEAM && p.isInViewport() && p.isActiveVisible(false)
            && !u.isInvisible(team,false);
    }

    // WorldTurn cancels these together with the unpublished turn. Own all
    // arguments, including the sound tag. No pointer to a game entity can
    // survive publication: a mission may consume it before the next frame.
    template<class F>
    struct Visual : WorldTurn::Call
    {
        PlayerTypes viewer;
        MapTypes map;
        F play;
        explicit Visual(const F& fn) : viewer(GC.getGame().getActivePlayer()),map(GC.getMap().getType()),play(fn)
        {
            afterWorldPublication=true;
        }
        void execute()
        {
            if (viewer==GC.getGame().getActivePlayer() && map==GC.getMap().getType()) play();
        }
    };

    static bool deferVisuals()
    {
        return WorldTurn::onWorker() && WorldTurn::continuous() && fastScene();
    }

    template<class F>
    static bool queueVisual(const char* method,const F& fn)
    {
        return WorldTurn::deferCompletion(new Visual<F>(fn),method);
    }

    void triggerEffect(int effect,NiPoint3 position,float angle)
    {
        // Resolve on the presentation thread. A worker still uses the game
        // bridge, which preserves the event order and the active viewer.
#if defined(_WIN32) && defined(_M_IX86)
        if (active() && owner && !WorldTurn::onWorker() && effect>=0 && effect<GC.getNumEffectInfos())
        {
            typedef bool (__cdecl *Submit)(const char*,float,float,float,float);
            static Submit submit=reinterpret_cast<Submit>(GetProcAddress(GetModuleHandleA("d3d9.dll"),"C2CMapEffect1"));
            if (submit && submit(GC.getEffectInfo(effect).getType(),position.x,position.y,position.z,angle)) return;
        }
#endif
        gDLL->getEngineIFace()->TriggerEffect(effect,position,angle);
    }

    bool deferEffect(int effect,NiPoint3 position,float angle)
    {
        if (!deferVisuals()) return false;
        return queueVisual("CvDLLEngineIFaceBase::TriggerEffect",[=]() {
            MapUnits::triggerEffect(effect,position,angle);
        });
    }

    bool deferSound(const char* sound,NiPoint3 position)
    {
        if (!sound || !deferVisuals()) return false;
        const CvString tag(sound);
        return queueVisual("CvDLLInterfaceIFaceBase::playGeneralSound",[=]() {
            gDLL->getInterfaceIFace()->playGeneralSound(tag.c_str(),position);
        });
    }

    bool deferSound(int id,int type,NiPoint3 position)
    {
        if (!deferVisuals()) return false;
        return queueVisual("CvDLLInterfaceIFaceBase::playGeneralSound",[=]() {
            gDLL->getInterfaceIFace()->playGeneralSound(id,type,position);
        });
    }

    static bool deferNotification(const CvUnit& unit,MissionTypes mission)
    {
        if (!deferVisuals() || unit.getOwner()==NO_PLAYER || !unit.plot()) return false;
        const PlayerTypes player=unit.getOwner();
        const UnitTypes type=unit.getUnitType();
        const int id=unit.getID(),tile=GC.getMap().plotIndexIfOwned(unit.plot());
        if (tile<0) return false;
        return queueVisual("CvDLLEntityIFaceBase::NotifyEntity",[=]() {
            CvUnit* u=GET_PLAYER(player).getUnit(id);
            if (u && u->getUnitType()==type && u->plot()==GC.getMap().plotByIndex(tile)
                && u->getGroup() && !u->isDead() && !u->isDelayedDeath()
                && !u->isUsingDummyEntities() && visible(*u,*u->plot()))
                u->NotifyEntity(mission);
        });
    }

    static bool movable(const CvUnit& u,bool detached=false)
    {
        return motion && owner && (!WorldTurn::pending() || fluidReplay()) && !CvPlotPaging::landmarksOnly()
            && !gDLL->GetWorldBuilderMode() && (detached || CvUnit::isRealEntity(u.getEntity()))
            && (u.getDomainType()==DOMAIN_LAND || u.getDomainType()==DOMAIN_SEA)
            && !u.isCargo() && u.getGroup() && u.plot();
    }

    static void replay(CvUnit& u,const Path& path)
    {
        for (size_t i=1;i<path.size();++i) u.QueueMove(path[i]);
    }

    static bool quickMove(const CvUnit& u)
    {
        if (!active() || !motion || !owner || !u.isHuman() || !movable(u)) return false;
        const PlayerTypes player=GC.getGame().isNetworkMultiPlayer() ? u.getOwner() : GC.getGame().getActivePlayer();
        return player!=NO_PLAYER && GET_PLAYER(player).isOption(PLAYEROPTION_QUICK_MOVES);
    }

    static bool queue(CvUnit& u,const CvPlot* from,const CvPlot* to)
    {
        if (!active() || !motion || !moving.count(&u)) return false;
        // Resolve the move in the game now. The clip for the advance or
        // retreat starts from the last rendered combat pose, on its own clock.
        if (Presentation* p=fight(u))
        {
            if (!p->advancing && !p->destination && from==p->plot && to && visible(u,*to)
                && stepDistance(from->getX(),from->getY(),to->getX(),to->getY())==1)
            {
                p->destination=to;
                paths.erase(&u);
                moving.erase(&u);
                mark(to);
                return true;
            }
        }
        if (to && quickMove(u) && !GC.getGame().isGameMultiPlayer())
        {
            moving.erase(&u);
            paths.erase(&u);
            u.SetPosition(to);
            mark(from);
            mark(to);
            return true;
        }
        // A rejected route has already been returned to QueueMove.
        // Do not take over only the tail of that route at ExecuteMove.
        auto it=paths.find(&u);
        if (it!=paths.end() && it->second.rejected) return false;
        if (!from || !to || !movable(u) || u.isCombat() || !visible(u,*from) || !visible(u,*to)
            || stepDistance(from->getX(),from->getY(),to->getX(),to->getY())!=1
            || (it!=paths.end() && !it->second.empty() && it->second.back()!=from))
        {
            if (it!=paths.end() && !fluidReplay() && !ownsScene()) replay(u,it->second);
            paths[&u].clear();
            paths[&u].rejected=true;
            return false;
        }
        Path& path=paths[&u];
        if (path.empty()) path.push_back(from);
        path.push_back(to);
        return true;
    }

    static void beginMove(CvUnit& unit)
    {
        if (!active() || !motion || !owner || !unit.plot() || !unit.isInViewport()
            || !CvUnit::isRealEntity(unit.getEntity())) return;
        supersede(unit,true);
        // setXY can choose the destination representative before groupMove
        // calls ExecuteMove. Keep the handle available until the route is ready.
        const DWORD duration=GC.getMissionInfo(MISSION_MOVE_TO).getTime()*gDLL->getMillisecsPerTurn();
        if (motion && !paths.count(&unit)) paths[&unit].heading=(4-unit.getFacingDirection(false))*.785398163f;
        moving[&unit]=GetTickCount()+duration;
    }


    void configure(bool enable)
    {
        HMODULE bridge=enable ? GetModuleHandleA("d3d9.dll") : NULL;
        formation=bridge ? reinterpret_cast<UnitMotion::Place>(GetProcAddress(bridge,"C2CMapUnits1")) : NULL;
        visibility=formation ? reinterpret_cast<Visibility>(GetProcAddress(bridge,"C2CMapUnitVisibility1")) : NULL;
        motion=formation ? reinterpret_cast<UnitMotion::Submit>(GetProcAddress(bridge,"C2CMapMotion1")) : NULL;
        motionEvents=motion ? reinterpret_cast<UnitMotion::SubmitWithEvents>(GetProcAddress(bridge,"C2CMapMotion2")) : NULL;
        showPreview=formation ? reinterpret_cast<UnitMotion::ShowPreview>(GetProcAddress(bridge,"C2CUnitPreview2")) : NULL;
        showRings=formation ? reinterpret_cast<UnitMotion::ShowRings>(GetProcAddress(bridge,"C2CMapRings1")) : NULL;
        action=motion ? reinterpret_cast<UnitMotion::Action>(GetProcAddress(bridge,"C2CMapAction1")) : NULL;
        exactAction=action ? reinterpret_cast<UnitMotion::Action>(GetProcAddress(bridge,"C2CMapAction2")) : NULL;
        pillage=motion ? reinterpret_cast<UnitMotion::Bombard>(GetProcAddress(bridge,"C2CMapPillage1")) : NULL;
        bombard=motion ? reinterpret_cast<UnitMotion::Bombard>(GetProcAddress(bridge,"C2CMapBombard1")) : NULL;
        pollWork=formation ? reinterpret_cast<UnitMotion::PollWork>(GetProcAddress(bridge,"C2CMapWork1")) : NULL;
        siegeCombat=-1;
        const auto projectiles=bombard ? reinterpret_cast<UnitMotion::SetProjectiles>(
            GetProcAddress(bridge,"C2CMapProjectiles1")) : NULL;
        if (projectiles)
        {
            // KF keys name EffectInfo entries. Let the active XML set supply
            // the art and ballistics, including cultural and mod variants.
            std::vector<UnitMotion::Projectile> ammo;
            for (int id=0;id<GC.getNumEffectInfos();++id)
            {
                const CvEffectInfo& fx=GC.getEffectInfo(id);
                if (!fx.isProjectile() || !(fx.getProjectileSpeed()>0)) continue;
                ammo.push_back({fx.getType(),fx.getPath(),fx.getScale(),fx.getProjectileSpeed(),fx.getProjectileArc()});
            }
            bool loaded=!ammo.empty() && projectiles(&ammo[0],unsigned(ammo.size()));
            if (!loaded && ammo.size()>4)
            {
                // Older bridges accept only the original four siege effects.
                const char* const tags[]={"EFFECT_CATAPULT_ROCK","EFFECT_TREBUCHET_ROCK","EFFECT_CHINESEARROW","EFFECT_HWACHA_ROCKET"};
                std::vector<UnitMotion::Projectile> siege;
                for (const auto& shot:ammo)
                    for (const char* tag:tags)
                        if (!strcmp(tag,shot.tag)) siege.push_back(shot);
                loaded=!siege.empty() && projectiles(&siege[0],unsigned(siege.size()));
            }
            if (loaded) siegeCombat=GC.getInfoTypeForString("UNITCOMBAT_SIEGE",true);
        }
        special=motion ? reinterpret_cast<UnitMotion::Special>(GetProcAddress(bridge,"C2CMapSpecial1")) : NULL;
        duel=motion ? reinterpret_cast<UnitMotion::Fight>(GetProcAddress(bridge,"C2CMapBattle1")) : NULL;
        battleEvents=duel ? reinterpret_cast<UnitMotion::FightWithEvents>(GetProcAddress(bridge,"C2CMapBattle2")) : NULL;
        typedef bool (__cdecl *Flight)(float,float,float,float);
        Flight flight=formation ? reinterpret_cast<Flight>(GetProcAddress(bridge,"C2CAirSettings")) : NULL;
        aircraft=flight && flight(GC.getDefineFLOAT("AIR_IDLE_HEIGHT"),GC.getDefineFLOAT("AIR_PATROL_HEIGHT"),
                                  GC.getDefineFLOAT("AIR_PATROL_RADIUS"),GC.getDefineFLOAT("AIR_PATROL_SPEED"));
        completed=formation ? reinterpret_cast<Completed>(GetProcAddress(bridge,"C2CMapUnitReady1")) : NULL;
        graphicsThread=formation ? GetCurrentThreadId() : 0;
        const auto defaults=formation ? reinterpret_cast<UnitMotion::SetDefaults>(
            GetProcAddress(bridge,"C2CUnitDefaults1")) : NULL;
        if (defaults)
        {
            // Use the active mod's categories after XML loading. DefaultTo
            // names a category index, not a KF sequence number.
            UnitMotion::Defaults links={};
            const int unitPages=GC.getDefineINT("UNIT_ANIM_PAGE_MAX");
            links.unitPages=std::max(2,unitPages>0 ? unitPages : GC.getDefineINT("DEFAULT_ANIM_PAGE_MAX"));
            const int count=GC.getNumAnimationCategoryInfos();
            for (int i=0;i<count;++i)
            {
                CvAnimationCategoryInfo& category=GC.getAnimationCategoryInfo(AnimationCategoryTypes(i));
                const int base=category.getCategoryBaseID();
                const int target=category.getCategoryDefaultTo();
                if (base<=0 || base>=1000 || target<0 || target>=count) continue;
                const int next=GC.getAnimationCategoryInfo(AnimationCategoryTypes(target)).getCategoryBaseID();
                if (next>0 && next<1000) links.next[base]=next;
            }
            defaults(&links);
        }
    }

    bool retainsPlots()
    {
        return visibility && (owner || sleepingMap) && MapFlags::active() && !GC.isGraphicalPaging();
    }

    bool retained(const CvUnit& unit)
    {
        return active() && instances.count(&unit)!=0;
    }

    void mark(const CvPlot* p)
    {
        if (!graphicsThread || !p) return;
        const CvMap* map=owner ? owner : sleepingMap;
        if (!map) return;
        const int index=map->plotIndexIfOwned(p);
        if (index<0) return;
        if (active() && !sleepingMap) changes.insert(index);
        else
        {
            const unsigned mask=1u<<(index%32);
            LONG& word=workerPlots[index/32];
            // During sleep many notifications refer to the same stack.
            // No drain happens until the worker has published the world.
            if (!(_InterlockedOr(&word,mask)&mask)) InterlockedExchange(&workerPending,1);
        }
    }

    static int patrolAudio(int id,const CvPlot* start)
    {
        if (id<0 || !active() || !Py_IsInitialized() || (start && gDLL->getAudioDisabled())) return -1;
        PyGILState_STATE gil=PyGILState_Ensure();
        PyObject *type=NULL,*value=NULL,*trace=NULL;
        PyErr_Fetch(&type,&value,&trace);
        PyObject* module=PyImport_AddModule("CvPythonExtensions");
        PyObject* audio=module ? PyObject_CallMethod(module,"CyAudioGame",NULL) : NULL;
        int handle=-1;
        if (audio)
        {
            PyObject* result=NULL;
            if (start)
            {
                const NiPoint3 pos=start->getPoint();
                result=PyObject_CallMethod(audio,"Play3DSoundWithId","ifff",id,pos.x,pos.y,pos.z);
                if (result && PyInt_Check(result)) handle=int(PyInt_AsLong(result));
            }
            else result=PyObject_CallMethod(audio,"Destroy3DSound","i",id);
            Py_XDECREF(result);
            Py_DECREF(audio);
        }
        PyErr_Clear();
        PyErr_Restore(type,value,trace);
        PyGILState_Release(gil);
        return handle;
    }

    static void stopPatrol(const CvUnit* u)
    {
        const auto it=patrolSounds.find(u);
        if (it==patrolSounds.end()) return;
        patrolAudio(it->second,NULL);
        patrolSounds.erase(it);
    }

    static void dropFormation(const CvUnit* key)
    {
        stopPatrol(key);
        if (!instances.erase(key)) return;
        formation(key,NULL,0,0,0,0,0);
    }

    static void remove(const CvUnit& u)
    {
        dropFormation(&u);
    }

    void forget(const CvUnit& u)
    {
        if (!active()) return;
        paths.erase(&u);
        moving.erase(&u);
        cancel(&u);
        remove(u);
    }

    static void finishActions()
    {
        endings.clear();
        moving.clear();
        paths.clear();
        playing.clear();
        effects.clear();
        if ((!strikes.empty() || !presentations.empty()) && GC.getGame().isFinalInitialized() && GC.getCurrentViewport())
        {
            for (auto& shot:strikes) deliver(shot.results);
            for (auto& p:presentations) deliver(p.results);
        }
        strikes.clear();
        presentations.clear();
    }

    void reset()
    {
        if (!active()) return;
        releaseBattleCamera(battleCamera);
        formation(NULL,NULL,0,0,0,0,0);
        if (hidden && visibility) visibility(true);
        hidden=false;
        for (const auto& sound:patrolSounds) patrolAudio(sound.second,NULL);
        patrolSounds.clear();
        instances.clear();
        capacities.clear();
        finishActions();
        if (showRings) showRings(NULL);
        enemyRings.clear();
        selection.style=UnitMotion::NoRing;
        ringsDirty=true;
        changes.clear();
        owner=sleepingMap=NULL;
        sleepingView=NULL;
        workerPlots.clear();
        workerPending=0;
    }

    void wake(CvUnit& unit)
    {
        if (!active())
        {
            if (graphicsThread) mark(unit.plot());
            return;
        }
        if (!instances.count(&unit) && !playing.count(&unit)) return;
        if (WorldTurn::inputPresentation() && fluidGraphics())
        {
            mark(unit.plot());
            return;
        }
        cancel(&unit);
        remove(unit);
        // Selection still needs the entity handle. Reconcile the formation
        // on the next renderer update instead of creating a second model.
        if (unitGraphics("unitWake"))
        {
            mark(unit.plot());
            return;
        }
        if (CvUnit::isRealEntity(unit.getEntity()) && unit.plot() && unit.isInViewport()
            && unit.getGroup() && !unit.isDead() && !unit.isDelayedDeath() && !CvPlotPaging::landmarksOnly())
        {
            restoring=true;
            if (unit.IsSelected() || unit.isCombat() || moving.count(&unit)) unit.setupGraphical();
            else unit.reloadEntity(true);
            restoring=false;
        }
    }

    static bool stationary(const CvUnit& unit, const CvPlot& plot, bool stackMember = false, bool plane = false)
    {
        if (WorldTurn::pending() || CvPlotPaging::landmarksOnly()
            || !CvUnit::isRealEntity(unit.getEntity()) || unit.isDead() || unit.isDelayedDeath()
            || unit.isCargo() || unit.isCombat() || presenting(unit)
            || (unit.IsSelected() && (!stackMember || plane)) || !plot.isActiveVisible(false)
            || unit.isInvisible(GC.getGame().getActiveTeam(), false)) return false;
        const DomainTypes domain = unit.getDomainType();
        if (domain != DOMAIN_LAND && !(stackMember && domain == DOMAIN_SEA)
            && !(plane && domain == DOMAIN_AIR && !unit.isSuicide())) return false;
        const CvSelectionGroup* group = unit.getGroup();
        if (!group || group->isMidMove()) return false;
        if (stackMember && !plane && formation && group->getLengthMissionQueue()
            && (group->headMissionQueueNode()->m_data.eMissionType==MISSION_BUILD
                || (group->headMissionQueueNode()->m_data.eMissionType==MISSION_ROUTE_TO && !unit.canMove())))
        {
            const BuildTypes build=unit.getBuildType();
            return build>=0 && GC.getBuildInfo(build).getEntityEvent()>=0;
        }
        if ((!plane || group->getActivityType()!=ACTIVITY_INTERCEPT) &&
            (group->getMissionTimer() || group->getLengthMissionQueue())) return false;
        const ActivityTypes activity = group->getActivityType();
        if (domain == DOMAIN_AIR)
            return activity == ACTIVITY_AWAKE || activity == ACTIVITY_SLEEP || activity == ACTIVITY_HOLD
                || activity == ACTIVITY_HEAL || activity == ACTIVITY_SENTRY
                || (activity == ACTIVITY_INTERCEPT && unit.maxInterceptionProbability() > 0);
        // A skipped group can have a queued order. Only defer idle handles
        // after checking that queue. Keep the parked formation policy intact.
        if (stackMember)
        {
            if (activity == ACTIVITY_HOLD) return true;
#ifdef _MOD_SENTRY
            if (activity == ACTIVITY_SENTRY_WHILE_HEAL || activity == ACTIVITY_SENTRY_LAND_UNITS
                || activity == ACTIVITY_SENTRY_NAVAL_UNITS) return true;
#endif
        }
        return (domain == DOMAIN_LAND || (stackMember && domain == DOMAIN_SEA))
            && (activity == ACTIVITY_AWAKE || activity == ACTIVITY_SLEEP
            || activity == ACTIVITY_HEAL || activity == ACTIVITY_SENTRY);
    }


    // Prefer the unit's own layout. Many types only define a combat
    // formation, so the same number of ordinary figures must fit DEFAULT.
    static const CvUnitFormationInfo* layout(const CvUnit& u,int count,EntityEventTypes event)
    {
        const char* types[]={u.getFormationType(),"FORMATION_TYPE_DEFAULT"};
        for (const char* type:types)
        {
            if (!type || !*type) continue;
            for (int i=0;i<GC.getNumUnitFormationInfos();++i)
            {
                const CvUnitFormationInfo& f=GC.getUnitFormationInfo(i);
                if (f.getNumUnitEntries()!=count || strcmp(type,f.getFormationType())) continue;
                if (std::find(f.getEventTypes().begin(),f.getEventTypes().end(),event)==f.getEventTypes().end()) continue;
                return &f;
            }
        }
        return NULL;
    }

    static EntityEventTypes formationEvent(const CvUnit& u,const Resident& r)
    {
        if (u.isCombat()) return EntityEventTypes(GC.getInfoTypeForString("ENTITY_EVENT_BEGIN_COMBAT"));
        const BuildTypes build=r.plot ? r.build : NO_BUILD;
        if (build!=NO_BUILD && GC.getBuildInfo(build).getEntityEvent()>=0)
            return EntityEventTypes(GC.getBuildInfo(build).getEntityEvent());
        if (r.state.activity==ACTIVITY_SLEEP || r.state.activity==ACTIVITY_SENTRY || r.state.activity==ACTIVITY_HEAL)
        {
            const MissionTypes m=r.state.activity==ACTIVITY_HEAL ? MISSION_HEAL :
                r.state.activity==ACTIVITY_SENTRY ? MISSION_SENTRY : u.getSleepType();
            if (m>=0 && GC.getMissionInfo(m).getEntityEvent()>=0) return GC.getMissionInfo(m).getEntityEvent();
        }
        return EntityEventTypes(GC.getInfoTypeForString(r.fort ? "ENTITY_EVENT_FORTIFY" : "ENTITY_EVENT_IDLE"));
    }

    static CvAnimationPathInfo* animationPath(EntityEventTypes event)
    {
        if (event<0) return NULL;
        const CvEntityEventInfo& info=GC.getEntityEventInfo(event);
        for (int i=0;i<info.getAnimationPathCount();++i)
        {
            const AnimationPathTypes id=info.getAnimationPathType(i);
            if (id>=0 && id<GC.getNumAnimationPathInfos()) return &GC.getAnimationPathInfo(id);
        }
        return NULL;
    }

    static void readSequence(CvAnimationPathInfo* path,UnitMotion::Sequence& out)
    {
        out.count=0;
        out.mission=path && path->isMissionPath();
        if (!path || path->getNumPathDefinitions()>32) return;
        for (int i=0;i<path->getNumPathDefinitions();++i)
        {
            int code=path->getPathCategory(i);
            if (code>=0 && code<GC.getNumAnimationCategoryInfos())
                code=GC.getAnimationCategoryInfo(AnimationCategoryTypes(code)).getCategoryBaseID();
            else if (code<ANIMOP_FIRST || code>=ANIMOP_LAST) code=-1;
            UnitMotion::Instruction& op=out.entries[out.count++];
            op.code=code;
            op.value=path->getPathParameter(i);
        }
    }

    // Rebuilding the same scene must not reshuffle its figures or consume game RNG.
    static unsigned figureSeed(const CvUnit& unit,int slot)
    {
        return unsigned(unit.getID())*2654435761u+unsigned(slot)*2246822519u;
    }

    // When even DEFAULT has no match, BtS generates a regular entry per
    // figure in formation coordinates. Keep its center independent of jitter.
    static CvUnitEntry generatedEntry(unsigned seed)
    {
        unsigned xy=(seed^(seed>>16))*0x7feb352du;
        xy=(xy^(xy>>15))*0x846ca68bu;
        xy^=xy>>16;
        const float x=(float(xy&65535)/32768.f-1.f)*.8f;
        const float y=(float(xy>>16)/32768.f-1.f)*.8f;
        return CvUnitEntry(NiPoint2(x,y),.2f*GC.getPLOT_SIZE(),3.14159265f,.785398163f);
    }

    static bool describe(CvUnit& unit,const Resident& r,UnitMotion::Actor& actor)
    {
        if (r.n <= 0 || r.n > 32 || r.visual == NO_PLAYER) return false;
        const PlayerColorTypes colors = GET_PLAYER((PlayerTypes)r.visual).getPlayerColor();
        if (colors == NO_PLAYERCOLOR) return false;
        const ColorTypes primary = (ColorTypes)GC.getPlayerColorInfo(colors).getColorTypePrimary();
        if (primary == NO_COLOR) return false;
        const NiColorA& color = GC.getColorInfo(primary).getColor();
        const float pose = r.planes ? (r.state.activity==ACTIVITY_INTERCEPT ? 3.f : 2.f) : (r.fort ? 1.f : 0.f);
        const float params[] = { (4-r.state.facing)*.785398163f, pose,
                                 color.r,color.g,color.b, float(unit.getID()&255)/256.f,
                                 float(r.index),float(r.planes) };
        memset(actor.style,0,sizeof(actor.style));
        memset(&actor.flyby,0,sizeof(actor.flyby));
        actor.sequence.count=0;
        actor.selectedIndex=r.planes ? 0 : r.index;
        actor.selectedSpacing=r.index>0 && !r.planes ? GC.getDefineFLOAT("UNIT_MULTISELECT_DISTANCE") : 0;
        actor.placed=0;
        actor.key=&unit;
        actor.wrap=GC.getMap().isWrapX() | (GC.getMap().isWrapY()<<1);
        actor.ground=MapFlags::needsHeight() && unit.plot() ? unit.plot()->getPoint().z : 0;
        actor.count=actor.regular=r.n;
        memset(actor.role,0,sizeof(actor.role));
        memcpy(actor.params,params,sizeof(params));
        const float single=gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS) ?
            GC.getDefineFLOAT("SINGLE_UNIT_GFX_EXTRA_SCALE") : 1.f;
        bool ranged=true;
        int k=0;
        const int defs=unit.getGroupDefinitions();
        if (defs<=0) return false;
        for (int group=0;k<r.n;++group)
        {
            // Fill each iRequired quota in XML order. For every spare slot
            // BtS truncates a random fraction times the last definition index.
            const bool spare=group>=defs;
            const int j=spare ? int((figureSeed(unit,k)>>16)*(1.f/65536.f)*(defs-1)) : group;
            const int copies=defs==1 ? r.n : spare ? 1 : unit.getUnitGroupRequired(j);
            if (copies<=0) continue;
            const CvArtInfoUnit* art=unit.getArtInfo(j,(EraTypes)r.state.era);
            if (!art || !(art->getScale()>0)) return false;
            if (r.planes && art->getActAsLand()) actor.params[1]=5.f;
            ranged=ranged && art->getActAsRanged();
            const char* kfm=art->getKFM();
            if (!kfm || !*kfm || !_stricmp(kfm,"NONE")) kfm="";
            const char* name=art->getShaderNIF();
            if (!name || !*name || !_stricmp(name,"NONE")) name=art->getNIF();
            if (!name || !*name) return false;
            const int end=k+std::min(copies,r.n-k);
            for (;k<end;++k)
            {
                actor.nif[k]=name;
                actor.kfm[k]=kfm;
                actor.scale[k]=art->getScale()*(single>0 ? single : 1.f);
                actor.style[k].trail=art->getTrailTexture();
                actor.style[k].resolution=GC.getDefineFLOAT("UNIT_TRAIL_RESOLUTION");
                actor.style[k].falloff=art->getTrailFadeFalloff();
                actor.style[k].delay=art->getTrailFadeStarTime();
                actor.style[k].taper=art->getTrailTaper();
                actor.style[k].length=art->getTrailLength();
                actor.style[k].width=art->getTrailWidth();
                actor.style[k].shadow=art->getShadowNIF();
                actor.style[k].shadowScale=art->getShadowScale()*GC.getSHADOW_SCALE();
                actor.style[k].range=art->getBattleDistance();
                actor.style[k].deathDelay=art->getRangedDeathTime();
                actor.style[k].exchange=art->getExchangeAngle()*.017453293f;
                actor.style[k].exempt=art->getCombatExempt();
                actor.style[k].mechanical=unit.isMechUnit() ? UnitMotion::Mechanical : 0;
                if (!k && unit.isPromotionReady()) actor.style[k].mechanical|=UnitMotion::PromotionReady;
                if (siegeCombat>=0 && unit.getUnitCombatType()==siegeCombat)
                    actor.style[k].mechanical|=UnitMotion::Siege;
                const unsigned states=std::max(0,art->getDamageStates());
                if (states>1) actor.style[k].damage=std::min(states-1,states*unsigned(r.state.damage)/std::max(1,unit.getMaxHP()));
                actor.style[k].maxSpeed=unit.getAnimationMaxSpeed();
                actor.style[k].pad=unit.getAnimationPadTime();
                actor.style[k].smooth=art->getSmoothMove();
                actor.style[k].belowWater=unit.isRenderBelowWater();
                actor.style[k].hover=aircraft && !r.planes && art->getActAsAir() && !art->getActAsLand();
                actor.style[k].turnRate=art->getAngleInterpRate();
                actor.style[k].bank=art->getBankRate();
                actor.style[k].heading=(4-unit.getFacingDirection(false))*.785398163f;
            }
        }
        actor.ranged=ranged;
        if (!r.planes)
        {
            // The last two values are only used for flight spacing on aircraft.
            // Ground formations use them for the rest loop and its entry clip.
            if (r.plot) readSequence(animationPath(formationEvent(unit,r)),actor.sequence);
            const bool hasPath=r.fort && actor.sequence.count!=0;
            actor.params[6]=hasPath && ranged ? 31.f : 0.f;
            actor.params[7]=hasPath ? (ranged ? 30.f : 20.f) : 0.f;
        }
        if (!r.planes)
        {
            EntityEventTypes event=r.plot ? r.layoutEvent : formationEvent(unit,r);
            const CvUnitFormationInfo* f=layout(unit,k,event);
            actor.placed=1;
            // A general and a tower are separate XML entries. Neither
            // takes a soldier's place or counts as a battle casualty.
            if (f && k<32 && unit.getLeaderUnitType()!=NO_UNIT && f->getNumGreatUnitEntries())
            {
                const CvArtInfoUnit* leader=GC.getUnitInfo(unit.getLeaderUnitType()).getArtInfo(0,EraTypes(r.state.era),NO_UNIT_ARTSTYLE);
                if (leader && leader->getScale()>0)
                {
                    const char* shader=leader->getShaderNIF();
                    actor.nif[k]=shader && *shader && _stricmp(shader,"NONE") ? shader : leader->getNIF();
                    actor.kfm[k]=leader->getKFM();
                    actor.scale[k]=leader->getScale();
                    actor.role[k++]=1;
                }
            }
            if (f && k<32 && f->getNumSiegeUnitEntries() && unit.isAttacking() && unit.getCombatUnit()
                && unit.showSeigeTower(unit.getCombatUnit()))
            {
                const CvArtInfoUnit* tower=ARTFILEMGR.getUnitArtInfo("ART_DEF_UNIT_SIEGE_TOWER");
                if (tower && tower->getScale()>0)
                {
                    const char* shader=tower->getShaderNIF();
                    actor.nif[k]=shader && *shader && _stricmp(shader,"NONE") ? shader : tower->getNIF();
                    actor.kfm[k]=tower->getKFM();
                    actor.scale[k]=tower->getScale();
                    if (siegeCombat>=0) actor.style[k].mechanical=UnitMotion::Siege;
                    actor.role[k++]=2;
                }
            }
            actor.count=k;
            for (int i=0;i<k;++i)
            {
                const unsigned seed=figureSeed(unit,i);
                const CvUnitEntry entry=!f ? generatedEntry(seed) :
                    actor.role[i]==1 ? f->getGreatUnitEntry(0) :
                    actor.role[i]==2 ? f->getSiegeUnitEntry(0) : f->getUnitEntry(i);
                UnitMotion::Spot& spot=actor.spots[i];
                spot.x=.5f*entry.m_position.x;
                spot.y=.5f*entry.m_position.y;
                const float angle=float(seed>>16)*(6.2831853f/65536.f);
                // BtS samples a distance in tenths of a world unit.
                const float radius=.1f*entry.m_fRadius*(float(seed&65535)/65536.f)/GC.getPLOT_SIZE();
                spot.x+=cosf(angle)*radius;
                spot.y+=sinf(angle)*radius;
                const float variation=float((seed^(seed>>13))&65535)/65536.f-.5f;
                spot.turn=entry.m_fFacingDirection-3.14159265f+entry.m_fFacingVariance*variation;
            }
        }
        return true;
    }

    static bool supply(CvUnit& unit, const CvPlot& plot, const CvViewport& view, Resident& r)
    {
        UnitMotion::Actor actor;
        if (!describe(unit,r,actor)) return false;
        // Stable integer cookie. Never give a worker a game object pointer.
        const void* cookie=completed ? reinterpret_cast<const void*>(owner->plotIndexIfOwned(&plot)+1) : &plot;
        return formation(cookie,&actor,r.x,r.y,view.getGridWidth(),view.getGridHeight(),GC.getPLOT_SIZE());
    }

    void previewActivity(CvUnit& unit)
    {
        if (!fluidGraphics() || !unit.plot()) return;
        auto i=instances.find(&unit);
        if (i==instances.end() || !i->second.gpu || i->second.plot!=unit.plot()) return;
        // Change the renderer's copy only. Reconcile from the actual unit
        // after a successful order, cancellation, or failed validation.
        Resident preview=i->second;
        preview.state.activity=unit.getGroup()->getActivityType();
        preview.state.sleep=unit.getSleepType();
        preview.build=unit.getBuildType();
        preview.fort=preview.state.activity==ACTIVITY_HEAL || preview.state.activity==ACTIVITY_SENTRY
            || preview.state.activity==ACTIVITY_SLEEP;
        preview.layoutEvent=formationEvent(unit,preview);
        if (supply(unit,*unit.plot(),*owner->getCurrentViewport(),preview))
        {
            i->second.state.invalid=true;
            mark(unit.plot());
        }
    }

    static bool adopt(CvUnit* u,const CvPlot* p,const CvViewport& view,bool single,bool initial,int index,int planes)
    {
        const int n=single ? 1 : figures(*u);
        const int x=p->getViewportX(), y=p->getViewportY();
        const PlayerTypes visual=u->getVisualOwner(GC.getGame().getActiveTeam());
        // BtS HEAL, SLEEP, SENTRY and FORTIFY all enter the appropriate
        // melee or ranged fortify path, including before the first turn.
        const ActivityTypes activity=u->getGroup()->getActivityType();
        const BuildTypes build=u->getGroup()->getLengthMissionQueue() ? u->getBuildType() : NO_BUILD;
        const bool fort=u->getFortifyTurns()>0 || (activity==ACTIVITY_SLEEP && u->getSleepType()!=NO_MISSION)
            || activity==ACTIVITY_HEAL || activity==ACTIVITY_SENTRY
#ifdef _MOD_SENTRY
            || activity==ACTIVITY_SENTRY_WHILE_HEAL || activity==ACTIVITY_SENTRY_LAND_UNITS
            || activity==ACTIVITY_SENTRY_NAVAL_UNITS
#endif
            ;
        Instances::iterator it=instances.find(u);
        if (it!=instances.end())
        {
            Resident& old=it->second;
            if (old.plot==p && old.x==x && old.y==y && old.fort==fort && old.build==build && old.n==n
                && old.visual==visual && old.index==index && old.planes==planes && old.state.matches(*u))
            {
                return old.gpu;
            }
        }
        Resident r={{u->getEntity(),u->getOwner(),u->getID(),u->getLeaderUnitType(),
            GC.getGame().getActiveTeam(),u->getX(),u->getY(),u->getUnitType(),
            GET_PLAYER(u->getOwner()).getCurrentEra(),u->getFacingDirection(false),u->getDamage(),
            u->getGroupSize(),u->getGroup()->getActivityType(),u->getSleepType(),u->isPromotionReady(),false},p,x,y,n,visual,index,planes,fort,false,build};
        r.layoutEvent=formationEvent(*u,r);
        if (r.layoutEvent>=0 && !GC.getEntityEventInfo(r.layoutEvent).getUpdateFormation())
            r.layoutEvent=it!=instances.end() && it->second.plot==p ? it->second.layoutEvent :
                EntityEventTypes(GC.getInfoTypeForString("ENTITY_EVENT_IDLE"));
        const bool wasGPU=it!=instances.end() && it->second.gpu;
        if (wasGPU && (it->second.plot!=p || (!planes && (it->second.index!=0)!=(index!=0)))) remove(*u);
        r.gpu=supply(*u,*p,view,r);
        if (r.gpu && !wasGPU && !initial)
        {
            // setVisible(false) alone does not stop BtS submitting the formation.
            // Keep an entity for indicators but skip setup of its native scene.
            if (u->IsSelected() || ownsScene()) u->removeEntity();
            else
            {
                converting=u;
                u->reloadEntity(true);
                converting=NULL;
            }
            r.state.entity=u->getEntity();
        }
        else if (!r.gpu && wasGPU)
        {
            remove(*u);
            u->setupGraphical();
        }
        if (r.gpu)
        {
            stopPatrol(u);
            if (planes && activity==ACTIVITY_INTERCEPT)
            {
                const CvArtInfoUnit* art=u->getArtInfo(0,EraTypes(r.state.era));
                if (art && !art->getActAsLand())
                {
                    const int sound=patrolAudio(art->getPatrolSoundTag(),p);
                    if (sound>=0) patrolSounds[u]=sound;
                }
            }
            instances[u]=r;
        }
        return r.gpu;
    }

    static bool describeAction(CvUnit& u,int count,UnitMotion::Actor& actor,int damage=-1)
    {
        Resident r={};
        r.n=count;
        r.visual=u.getVisualOwner(GC.getGame().getActiveTeam());
        r.state.era=GET_PLAYER(u.getOwner()).getCurrentEra();
        r.state.damage=damage<0 ? u.getDamage() : damage;
        r.state.facing=4; // The bridge rotates the bind pose at each waypoint.
        return describe(u,r,actor);
    }

    // A worker in a stack need not have an idle GPU formation. Give the
    // job its own key so cancellation never removes the stack's real actor.
    bool previewWorker(CvUnit& unit,const void* key)
    {
        if (!fluidGraphics() || !unit.plot() || !unit.isInViewport() || !unit.plot()->isActiveVisible(false)
            || instances.count(&unit) || unit.isCargo() || unit.isDelayedDeath()) return false;
        const CvPlot& plot=*unit.plot();
        const CvViewport* view=owner->getCurrentViewport();
        UnitMotion::Actor actor={};
        if (!view || !describeAction(unit,gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS) ? 1 : figures(unit),actor)) return false;
        actor.key=key;
        actor.params[0]=(4-unit.getFacingDirection(false))*.785398163f;
        const BuildTypes build=unit.getBuildType();
        if (build==NO_BUILD) return false;
        readSequence(animationPath(EntityEventTypes(GC.getBuildInfo(build).getEntityEvent())),actor.sequence);
        const void* cookie=completed ? reinterpret_cast<const void*>(owner->plotIndexIfOwned(&plot)+1) : &plot;
        return formation(cookie,&actor,plot.getViewportX(),plot.getViewportY(),view->getGridWidth(),view->getGridHeight(),GC.getPLOT_SIZE());
    }

    void clearWorker(const void* key)
    {
        if (active() && formation) formation(key,NULL,0,0,0,0,0);
    }

    // The bridge owns the animation clock. Use stable keys in the preview
    // map, never a live unit as the owner of a speculative clip.
    static void hideForPreview(CvUnit& u)
    {
        // A selected actor may have a native scene. Retire it once, without
        // submitting a position, animation, or a second visible formation.
        if (!instances.count(&u) && CvUnit::isRealEntity(u.getEntity())) u.removeEntity();
        remove(u);
        mark(u.plot());
    }

    static bool submitPreview(CvUnit& u,const void* key,int from,const int* path,unsigned count,unsigned milliseconds)
    {
        const CvViewport* view=GC.getCurrentViewport();
        if (!fluidGraphics() || !view || !count) return false;
        UnitMotion::Actor actor={};
        if (!describeAction(u,gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS) ? 1 : figures(u),actor)) return false;
        actor.key=key;
        const float heading=(4-u.getFacingDirection(false))*.785398163f;
        for (unsigned i=0;i<actor.regular;++i) actor.style[i].heading=heading;
        std::vector<UnitMotion::Tile> tiles;
        for (unsigned i=0;i<=count;++i)
        {
            const CvPlot* plot=GC.getMap().plotByIndex(i ? path[i-1] : from);
            if (!plot || !plot->isInViewport()) return false;
            // Human routes already passed the private sight check. Never
            // trace an opponent's retreat through the fog of war.
            if (u.getOwner()!=GC.getGame().getActivePlayer() && !visible(u,*plot)) return false;
            UnitMotion::Tile tile={plot,plot->getViewportX(),plot->getViewportY(),MapFlags::needsHeight() ? plot->getPoint().z : 0};
            tiles.push_back(tile);
        }
        const UnitMotion::Request request={view->getGridWidth(),view->getGridHeight(),GC.getPLOT_SIZE(),
            milliseconds,unsigned(tiles.size()),&tiles[0],&actor};
        return motion(actor.key,&request);
    }

    bool previewLeg(CvUnit& u,const void* key,int from,int to,unsigned milliseconds)
    {
        return submitPreview(u,key,from,&to,1,milliseconds);
    }

    bool previewRoute(CvUnit& u,WorldTurn::UnitMotionPreview& p,unsigned milliseconds)
    {
        if (p.path.empty() || !submitPreview(u,&p,p.position,&p.path[0],p.path.size(),milliseconds)) return false;
        hideForPreview(u);
        return true;
    }

    static bool battleRounds(const CvBattleDefinition& definition,UnitMotion::Duel& plan,std::vector<UnitMotion::Round>& rounds)
    {
        if (!definition.getNumBattleRounds()) return false;
        for (int i=0;i<definition.getNumBattleRounds();++i)
        {
            const CvBattleRound& r=definition.getBattleRound(i);
            UnitMotion::Round round={};
            // The combat plan, including any first strikes, owns the phase.
            round.ranged=r.isRangedRound();
            round.wave=std::max(1,r.getWaveSize());
            for (int side=0;side<2;++side)
            {
                int alive=r.getNumAlive(BattleUnitTypes(side));
                if (alive<0) return false;
                round.alive[side]=std::min(unsigned(alive),plan.actors[side].regular);
                const unsigned previous=i ? rounds.back().alive[side] : plan.actors[side].regular;
                if (round.alive[side]>previous) return false;
            }
            rounds.push_back(round);
        }
        plan.rounds=&rounds[0];
        plan.count=unsigned(rounds.size());
        return true;
    }

    bool previewBattle(CvUnit& u,CvUnit& defender,WorldTurn::UnitMotionPreview& p,WorldTurn::StableBattle* stable)
    {
        const CvViewport* view=GC.getCurrentViewport();
        if (!fluidGraphics() || !view || !duel) return false;
        UnitMotion::Duel plan={};
        plan.width=view->getGridWidth();
        plan.height=view->getGridHeight();
        plan.step=GC.getPLOT_SIZE();
        plan.slice=gDLL->getSecsPerTurn()*1000.f;
        plan.milliseconds=1000;
        UnitMotion::Round round={};
        round.wave=1;
        plan.rounds=&round;
        plan.count=1;
        const bool single=gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS);
        for (int i=0;i<2;++i)
        {
            CvUnit& unit=i ? defender : u;
            const CvPlot* plot=GC.getMap().plotByIndex(i ? p.combatPlot : p.position);
            UnitMotion::Actor& actor=plan.actors[i];
            if (!plot || !visible(unit,*plot) || !describeAction(unit,single ? 1 : figures(unit),actor)) return false;
            actor.key=i ? static_cast<const void*>(&p.defender) : &p;
            actor.ranged=unit.isRanged();
            round.alive[i]=actor.regular;
            plan.tiles[i]={plot,plot->getViewportX(),plot->getViewportY(),MapFlags::needsHeight() ? plot->getPoint().z : 0};
        }
        std::vector<UnitMotion::Round> rounds;
        bool full=false;
        if (stable)
        {
            CvBattleDefinition battle(defender.plot(),&u,&defender);
            if (u.bufferCombat(defender,battle,*stable) && battleRounds(battle,plan,rounds))
            {
                plan.milliseconds=DWORD(battle.getMissionTime()*1000.f+.5f);
                full=true;
            }
        }
        // The GPU bridge builds projectiles and timed attacks only when
        // given event storage. Do not dispatch speculative EXE effects.
        std::vector<UnitMotion::Cue> cues(full && battleEvents ? 256 : 0);
        const unsigned advance=full && stable->advance
            ? (stable->leaves ? UnitMotion::AdvanceAfterRetreat : 1) : 0;
        UnitMotion::Events events={advance,0,unsigned(cues.size()),cues.empty() ? NULL : &cues[0]};
        if (!(cues.empty() ? duel(&plan) : battleEvents(&plan,&events))) return false;
        if (full)
        {
            stable->finish=GetTickCount()+plan.milliseconds;
            stable->rounds=plan.count;
            stable->follow=stable->leaves || stable->advance;
        }
        hideForPreview(u);
        hideForPreview(defender);
        return true;
    }

    void clearPreview(WorldTurn::UnitMotionPreview& p)
    {
        if (!motion || !active()) return;
        motion(&p,NULL);
        if (p.fighting) motion(&p.defender,NULL);
    }

    bool preview(int x,int y,int width,int height)
    {
        if (!showPreview || !active()) return false;
        CvUnit* u=width>0 && height>0 ? gDLL->getInterfaceIFace()->getHeadSelectedUnit() : NULL;
        if (!u || u->isDelayedDeath() || u->getOwner()==NO_PLAYER) return showPreview(NULL);
        const CvArtInfoUnit* art=u->getArtInfo(0,GET_PLAYER(u->getOwner()).getCurrentEra());
        if (!art) return showPreview(NULL);
        const PlayerTypes visual=u->getVisualOwner(GC.getGame().getActiveTeam());
        if (visual==NO_PLAYER) return showPreview(NULL);
        const PlayerColorTypes colors=GET_PLAYER(visual).getPlayerColor();
        if (colors==NO_PLAYERCOLOR) return showPreview(NULL);
        const ColorTypes primary=(ColorTypes)GC.getPlayerColorInfo(colors).getColorTypePrimary();
        if (primary==NO_COLOR) return showPreview(NULL);
        const NiColorA& color=GC.getColorInfo(primary).getColor();
        const char* nif=art->getShaderNIF();
        if (!nif || !*nif || !_stricmp(nif,"NONE")) nif=art->getNIF();
        const char* kfm=art->getKFM();
        if (!kfm || !_stricmp(kfm,"NONE")) kfm="";
        UnitMotion::PreviewView view=UnitMotion::LandView;
        if (!art->getActAsLand())
        {
            if (art->getActAsAir() || u->getDomainType()==DOMAIN_AIR) view=UnitMotion::AirView;
            else if (u->getDomainType()==DOMAIN_SEA) view=UnitMotion::SeaView;
        }
        // The HUD passes a zoom of 1. Map formation spacing and the
        // single-unit graphics multiplier do not apply to this widget.
        UnitMotion::Preview p={nif,kfm,art->getScale()*art->getInterfaceScale(),
                               color.r,color.g,color.b,view,x,y,width,height};
        return showPreview(&p);
    }

    static void takeOver(CvUnit& u,const Path& path,DWORD end)
    {
        // Preserve the selected handle. Replacing it would also replace the
        // engine's selection target in the middle of a move order.
        stopPatrol(&u);
        instances.erase(&u);
        if (!unitGraphics("StopAnimation")) gDLL->getEntityIFace()->StopAnimation(u.getEntity());
        u.removeEntity();
        Playback p={u.getOwner(),u.getID(),end,u.getEntity(),
                    u.plot()->getViewportX(),u.plot()->getViewportY(),path};
        accepted(u);
        playing[&u]=p;
        moving[&u]=end;
        mark(u.plot());
    }

    static void detach(CvUnit& unit)
    {
        accepted(unit);
        forget(unit);
        if (CvUnit::isRealEntity(unit.getEntity())) unit.removeEntity();
        mark(unit.plot());
    }

    static void playCue(const char* tag, const NiPoint3& position, float angle)
    {
        if (!strncmp(tag,"AS3D_",5) && !gDLL->getAudioDisabled())
        {
            const int id=gDLL->getAudioTagIndex(tag,AUDIOTAG_3DSCRIPT);
            if (id>=0) gDLL->Do3DSound(id,position);
        }
        else if (!strncmp(tag,"EFFECT_",7))
        {
            const int id=GC.getInfoTypeForString(tag,true);
            if (id>=0 && id<GC.getNumEffectInfos() && !strcmp(GC.getEffectInfo(id).getType(),tag))
                MapUnits::triggerEffect(EffectTypes(id),position,angle);
        }
    }

    static void detonate(Blast blast,const CvPlot& plot)
    {
        const NiPoint3 pos=plot.getPoint();
        if (blast==Nuclear)
        {
            playCue("EFFECT_ICBM_NUCLEAR_EXPLOSION",pos,0);
            playCue("AS3D_UN_ICBM_BOMB_EXPLODE",pos,0);
        }
        else
        {
            const EntityEventTypes event=GC.getMissionInfo(MISSION_BOMBARD).getEntityEvent();
            if (event>=0 && GC.getEntityEventInfo(event).getEffectTypeCount())
                MapUnits::triggerEffect(GC.getEntityEventInfo(event).getEffectType(),pos,0);
            playCue("AS3D_UN_CITY_EXPLOSION",pos,0);
        }
    }

    static bool submitAction(Presentation& p,const CvViewport& view,bool* noClip=NULL)
    {
        const UnitMotion::Tile tile={p.plot,p.x,p.y,p.actor.ground};
        UnitMotion::Tile tiles[]={tile,tile};
        if (p.bombardTarget && siegeCombat>=0)
        {
            const CvPlot& target=*p.bombardTarget;
            tiles[1]={&target,target.getViewportX(),target.getViewportY(),MapFlags::needsHeight() ? target.getPoint().z : 0.f};
        }
        const UnitMotion::Request q={view.getGridWidth(),view.getGridHeight(),GC.getPLOT_SIZE(),
            p.bombardTarget ? p.bombardTime : 1u,2,tiles,&p.actor};
        UnitMotion::Cue cues[128];
        UnitMotion::Events events={0,0,128,cues};
        const UnitMotion::Action submit=exactAction && runAhead() ? exactAction : action;
        const UnitMotion::ActionResult result=p.bombardTarget
            ? (p.strike==MISSION_PILLAGE ? pillage : bombard)(&q,&events,&p.start) : submit(p.category,&q,&events,&p.start,&p.duration);
        if (noClip) *noClip=result==UnitMotion::NoClip;
        if (result==UnitMotion::Loading) p.retry=GetTickCount()+100;
        if (result!=UnitMotion::Started) return result==UnitMotion::Loading;
        p.cues.assign(cues,cues+std::min(events.count,128u));
        if (p.category==2 && p.blast!=NonePending) p.impact=p.duration/2;
        if (p.category==17)
        {
            // Some rigs repeat the explosion key on consecutive frames.
            // Replace only the blast, retaining the fuse, torch and footsteps.
            bool sounded=false;
            unsigned impact=0;
            for (auto& cue:p.cues)
            {
                const bool burst=!strcmp(cue.tag,"EFFECT_SPY_SABOTAGE");
                const bool sound=!strcmp(cue.tag,"AS3D_UN_EXPLOSION");
                if (!burst && !sound) continue;
                if (!impact) impact=cue.milliseconds;
                if (p.blast==Nuclear || (sound && sounded)) cue.tag[0]=0;
                if (sound) sounded=true;
                if (burst && p.blast==Sabotage) p.blast=NonePending;
            }
            if (p.blast!=NonePending)
                p.impact=impact ? impact : p.duration*4/5;
        }
        if (p.bombardTarget)
        {
            p.duration=q.milliseconds;
            // Use the same hit timing as ranged combat. A late muzzle key
            // takes precedence over an earlier XML hit time.
            const float delay=p.actor.style[0].deathDelay;
            p.impact=std::max(1u,unsigned(delay>0 ? delay*1000.f+.5f : p.duration*.46f));
            for (const auto& cue:p.cues)
                if (!strncmp(cue.tag,"EFFECT_",7))
                {
                    p.impact=std::max(p.impact,cue.milliseconds);
                    break;
                }
            // A projectile's launch key is not the hit. Its own KF may
            // already supply an explosion, otherwise keep the XML impact.
            for (const auto& cue:p.cues)
                if (!strcmp(cue.tag,"PROJECTILE_HIT") || !strcmp(cue.tag,"PROJECTILE_EXPLODE")
                    || !strcmp(cue.tag,"MELEE_HIT"))
                {
                    p.impact=!strcmp(cue.tag,"PROJECTILE_EXPLODE") ? 0 : cue.milliseconds;
                    break;
                }
            p.impact=std::min(p.impact,p.duration);
        }
        return true;
    }

    static bool perform(CvUnit& u,MissionTypes type,const CvEspionageMissionInfo* spy=NULL,Blast blast=NonePending)
    {
        if (!active() || !action || !owner || type<0 || type==MISSION_DAMAGE || type==MISSION_IDLE
            || type==MISSION_MULTI_SELECT || type>=GC.getNumMissionInfos()
            || (WorldTurn::pending() && !fluidReplay()) || WorldTurn::inSimulation() || CvPlotPaging::landmarksOnly()
            || !u.plot() || gDLL->GetWorldBuilderMode()) return false;
        // BtS sends most special actions through NotifyEntity, not AddMission.
        // Ordinary spies have theft and sabotage KFs but no great-person clip.
        if (type==MISSION_ESPIONAGE)
        {
            if (!spy) return false;
            const bool damage=spy->isNuke() || spy->isDestroyImprovement() || spy->getDestroyBuildingCostFactor()>0
                || spy->getDestroyProductionCostFactor()>0 || spy->getDestroyProjectCostFactor()>0
                || spy->getDestroyUnitCostFactor()>0 || spy->getCityPoisonWaterCounter()>0
                || spy->getCityUnhappinessCounter()>0 || spy->getCityRevoltCounter()>0
                || spy->isRevolt() || spy->isDisablePower() || spy->getSabatogeResearchCostFactor()>0;
            type=damage ? MISSION_SABOTAGE : MISSION_STEAL_PLANS;
        }
        const EntityEventTypes event=GC.getMissionInfo(type).getEntityEvent();
        CvAnimationPathInfo* path=animationPath(event);
        if (!path || path->getNumPathDefinitions()!=1) return false;
        const int id=path->getPathCategory(0);
        if (id<0 || id>=GC.getNumAnimationCategoryInfos()) return false;
        const unsigned category=GC.getAnimationCategoryInfo(AnimationCategoryTypes(id)).getCategoryBaseID();
        if (category!=15 && category!=16 && category!=17 && !(type==MISSION_FOUND && category==40)
            && !(type==MISSION_SURRENDER && u.isSpy())) return false;
        const CvViewport* view=GC.getCurrentViewport();
        if (!view || view->getTransformType()!=VIEWPORT_TRANSFORM_TYPE_WINDOW || !visible(u,*u.plot())) return false;
        if (presenting(u)) { accepted(u); return true; }
        presentations.push_back(Presentation());
        Presentation& p=presentations.back();
        p.player=u.getOwner(); p.id=u.getID(); p.plot=u.plot();
        p.x=p.plot->getViewportX(); p.y=p.plot->getViewportY();
        p.category=category;
        p.gesture=type==MISSION_GREAT_COMMANDER || type==MISSION_GREAT_COMMODORE;
        p.blast=blast;
        p.requested=GetTickCount();
        p.start=p.duration=p.next=0;
        const int count=gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS) ? 1 : figures(u);
        if (!describeAction(u,count,p.actor)) { presentations.pop_back(); return false; }
        p.actor.key=&p;
        p.actor.params[0]=(4-u.getFacingDirection(false))*.785398163f;
        bool noClip=false;
        if (!submitAction(p,*view,&noClip))
        {
            presentations.pop_back();
            // An absent KF needs neither a detached actor nor a native timer.
            // Real renderer failures still go through NotifyEntity.
            if (noClip)
            {
                accepted(u);
                if (blast!=NonePending) detonate(blast,*u.plot());
            }
            return noClip;
        }
        Results::attach(p);
        detach(u);
        return true;
    }

    void commission(CvUnit& unit,MissionTypes mission)
    {
        // A newly appointed leader stays on the map and can move immediately.
        if (runAhead() && exactAction) perform(unit,mission);
    }

    // Submit before a nuclear spy can be removed by the simulation.
    bool sabotage(CvUnit* spy,const CvPlot& target,bool nuclear)
    {
        if (!spy || !runAhead() || !collecting || collecting->player!=spy->getOwner()
            || collecting->id!=spy->getID()) return false;
        const Blast blast=nuclear ? Nuclear : Sabotage;
        // Interception on the way out has already started surrender.
        // Keep its actor and synchronize the successful hit with that clip.
        for (auto& p:presentations)
            if (&p==collecting->clip && p.category==2 && p.plot==&target)
            {
                p.blast=blast;
                p.impact=p.duration/2;
                collecting->spyAction=true;
                return true;
            }
        if (!spy->getGroup() || spy->plot()!=&target || presenting(*spy)) return false;
        collecting->spyAction=perform(*spy,MISSION_SABOTAGE,NULL,blast);
        return collecting->spyAction;
    }

    static bool advanceAfterBattle(CvUnit& u,Presentation& p);
    static void movementSound(CvUnit& unit,const CvPlot& p,bool end);

    static void updatePresentations(DWORD now)
    {
        const CvViewport* view=GC.getCurrentViewport();
        for (auto it=presentations.begin();it!=presentations.end();)
        {
            Presentation& p=*it;
            bool show=view && view->getTransformType()==VIEWPORT_TRANSFORM_TYPE_WINDOW
                && p.plot->isInViewport() && p.plot->isActiveVisible(false)
                && p.x==p.plot->getViewportX() && p.y==p.plot->getViewportY()
                && (!p.opponent || (p.opponent->isInViewport() && p.opponent->isActiveVisible(false)))
                && (!p.bombardTarget || (p.bombardTarget->isInViewport() && p.bombardTarget->isActiveVisible(false)));
            if (show && !p.duration)
            {
                // An AI shot may be issued a whole turn before the next
                // scene update. The loading timeout starts at that update.
                if (p.bombardTarget && !p.requested)
                {
                    p.requested=now;
                    if (submitAction(p,*view)) { ++it; continue; }
                }
                else if (now-p.requested<5000 && (LONG(now-p.retry)<0 || submitAction(p,*view)))
                {
                    ++it;
                    continue;
                }
                if (p.blast!=NonePending) detonate(p.blast,*p.plot);
                show=false;
            }
            if (show)
            {
                const DWORD elapsed=now-p.start;
                if (p.blast!=NonePending && elapsed>=p.impact)
                {
                    detonate(p.blast,*p.plot);
                    p.blast=NonePending;
                }
                while (p.next<p.cues.size() && p.cues[p.next].milliseconds<=elapsed)
                {
                    const UnitMotion::Cue& cue=p.cues[p.next++];
                    if (!cue.tag[0] || elapsed-cue.milliseconds>250) continue;
                    NiPoint3 pos=p.plot->getPoint();
                    pos.x+=cue.x*GC.getPLOT_SIZE();
                    pos.y+=cue.y*GC.getPLOT_SIZE();
                    pos.z+=cue.z*GC.getPLOT_SIZE();
                    playCue(cue.tag,pos,cue.angle);
                }
                if (p.bombardTarget && p.impact && elapsed>=p.impact)
                {
                    const EntityEventTypes event=GC.getMissionInfo(p.strike).getEntityEvent();
                    if (elapsed-p.impact<=250 && event>=0 && GC.getEntityEventInfo(event).getEffectTypeCount())
                    {
                        const EffectTypes effect=GC.getEntityEventInfo(event).getEffectType();
                        if (effect>=0 && effect<GC.getNumEffectInfos())
                            MapUnits::triggerEffect(effect,p.bombardTarget->getPoint(),0);
                    }
                    p.impact=0;
                }
                if (elapsed<p.duration) { ++it; continue; }
            }
            releaseBattleCamera(&p);
            if (p.duration) motion(&p,NULL);
            deliver(p.results);
            CvUnit* u=GET_PLAYER(p.player).getUnit(p.id);
            mark(p.plot);
            const bool restore=u && u->plot() && (p.opponent || u->plot()==p.plot)
                && !u->isDelayedDeath() && !u->isDead() && u->isInViewport()
                && CvUnit::isRealEntity(u->getEntity());
            if (restore && show && p.destination && u->plot()==p.destination && advanceAfterBattle(*u,p))
            {
                ++it;
                continue;
            }
            if (restore && show && p.advancing && now-p.start-p.duration<250)
                movementSound(*u,*u->plot(),true);
            const bool captured=p.captured;
            it=presentations.erase(it);
            if (restore)
            {
                mark(u->plot());
                u->setupGraphical();
                if (captured && show && visible(*u,*u->plot()))
                    u->addMission(CvMissionDefinition(MISSION_CAPTURED,u->plot(),u));
            }
        }
    }

    static bool drop(const CvMissionDefinition& mission)
    {
        if (!special || !owner || mission.getMissionType()!=MISSION_PARADROP || mission.getUnit(BATTLE_UNIT_DEFENDER))
            return false;
        CvUnit* u=mission.getUnit(BATTLE_UNIT_ATTACKER);
        const CvPlot* p=mission.getPlot();
        const CvViewport* v=GC.getCurrentViewport();
        // setXY has already placed the unit. KF 1042 owns the descent.
        if (!u || !p || u->plot()!=p || !movable(*u) || !visible(*u,*p) || playing.count(u)
            || !v || v->getTransformType()!=VIEWPORT_TRANSFORM_TYPE_WINDOW) return false;
        UnitMotion::Actor a={};
        if (!describeAction(*u,gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS) ? 1 : figures(*u),a)) return false;
        const UnitMotion::Tile tile={p,p->getViewportX(),p->getViewportY(),a.ground};
        const UnitMotion::Tile tiles[]={tile,tile};
        const UnitMotion::Request q={v->getGridWidth(),v->getGridHeight(),GC.getPLOT_SIZE(),1,2,tiles,&a};
        UnitMotion::Cue cues[32];
        UnitMotion::Events events={0,0,32,cues};
        unsigned start=0,duration=0;
        if (!special(UnitMotion::Parachute,&q,&events,&start,&duration)) return false;
        const DWORD end=start+duration;
        paths.erase(u);
        Path path;
        path.push_back(p);
        takeOver(*u,path,end);
        for (unsigned i=0;i<events.count && i<32;++i)
        {
            PendingCue item={u,end,cues[i]};
            effects.insert(std::make_pair(start+cues[i].milliseconds,item));
        }
        return true;
    }

    // A successful launch destroys the unit before impact. Keep no unit or
    // entity pointer, and never delay the game's damage or interception logic.
    static Strike* launch(CvUnit& u,const CvPlot& target,bool intercepted)
    {
        if (!active() || !special || !owner || !u.plot() || (WorldTurn::pending() && !fluidReplay()) || WorldTurn::inSimulation()
            || gDLL->GetWorldBuilderMode() || CvPlotPaging::landmarksOnly() || !target.isInViewport()
            || !target.isActiveVisible(false)) return NULL;
        const CvViewport* v=GC.getCurrentViewport();
        if (!v || v->getTransformType()!=VIEWPORT_TRANSFORM_TYPE_WINDOW) return NULL;
        const CvPlot& src=*u.plot();
        Strike pending={&src,&target,0,intercepted,false};
        strikes.push_back(pending);
        Strike& shot=strikes.back();
        unsigned start=GetTickCount(),duration=3000;
        UnitMotion::Actor a={};
        if (visible(u,src) && describeAction(u,1,a))
        {
            a.key=&shot;
            a.count=1;
            a.placed=0;
            const UnitMotion::Tile tiles[]={{&src,src.getViewportX(),src.getViewportY(),a.ground},
                {&target,target.getViewportX(),target.getViewportY(),MapFlags::needsHeight() ? target.getPoint().z : 0}};
            const UnitMotion::Request q={v->getGridWidth(),v->getGridHeight(),GC.getPLOT_SIZE(),duration,2,tiles,&a};
            shot.model=special(intercepted ? UnitMotion::Intercepted : UnitMotion::Missile,&q,NULL,&start,&duration);
            playCue("AS3D_UN_ICBM_RUN",src.getPoint(),0);
        }
        shot.impact=start+duration;
        accepted(u);
        return &shot;
    }

    static void announceStrike(Strike* shot,const CvPlot& target,PlayerTypes owner,const char* icon,
                               const CvWString& text,const char* sound)
    {
        const int time=GC.getEVENT_MESSAGE_TIME();
        const int x=target.getX(), y=target.getY();
        const ColorTypes color=GC.getCOLOR_RED();
        for (int i=0;i<MAX_PC_PLAYERS;++i)
        {
            const PlayerTypes player=PlayerTypes(i);
            if (!GET_PLAYER(player).isAlive()) continue;
            if (shot && player==GC.getGame().getActivePlayer() && runAhead())
            {
                Notice n={player,player==owner,CvTalkingHeadMessage(GC.getGame().getGameTurn(),time,
                    text.c_str(),sound,MESSAGE_TYPE_MAJOR_EVENT,icon,color,x,y,true,true)};
                shot->results.push_back(n);
            }
            else AddDLLMessage(player,player==owner,time,text,sound,MESSAGE_TYPE_MAJOR_EVENT,icon,color,x,y,true,true);
        }
    }

    static void updateStrikes(DWORD now)
    {
        for (auto it=strikes.begin();it!=strikes.end();)
        {
            Strike& shot=*it;
            const bool visibleTarget=!CvPlotPaging::landmarksOnly() && shot.target->isInViewport() && shot.target->isActiveVisible(false);
            const bool due=LONG(now-shot.impact)>=0;
            if (shot.model && (due || !visibleTarget || !shot.source->isInViewport() || !shot.source->isActiveVisible(false)))
            {
                motion(&shot,NULL);
                shot.model=false;
            }
            if (!due) { ++it; continue; }
            if (visibleTarget)
            {
                NiPoint3 pos=shot.target->getPoint();
                if (shot.intercepted)
                {
                    pos.z+=GC.getPLOT_SIZE();
                    playCue("EFFECT_ICBM_SW_LASER",pos,0);
                    playCue("EFFECT_ICBM_FIREBALL_LARGE",pos,0);
                    playCue("AS3D_UN_ICBM_DIE",pos,0);
                }
                else
                {
                    playCue("EFFECT_ICBM_NUCLEAR_EXPLOSION",pos,0);
                    playCue("AS3D_UN_ICBM_BOMB_EXPLODE",pos,0);
                }
            }
            deliver(shot.results);
            it=strikes.erase(it);
        }
    }

    static bool fly(const CvMissionDefinition& mission)
    {
        const MissionTypes type=mission.getMissionType();
        if (!motion || !aircraft || !owner || (WorldTurn::pending() && !fluidReplay()) || (type!=MISSION_AIRBOMB && type!=MISSION_AIRSTRIKE && type!=MISSION_RECON))
            return false;
        const CvViewport* view=GC.getCurrentViewport();
        const CvPlot* target=mission.getPlot();
        if (!view || view->getTransformType()!=VIEWPORT_TRANSFORM_TYPE_WINDOW || !target
            || !(mission.getMissionTime()>0) || gDLL->GetWorldBuilderMode()) return false;
        CvUnit* units[]={mission.getUnit(BATTLE_UNIT_ATTACKER),mission.getUnit(BATTLE_UNIT_DEFENDER)};
        if (!units[0] || units[0]->getDomainType()!=DOMAIN_AIR) return false;
        UnitMotion::Actor actors[2]={};
        const DWORD duration=DWORD(mission.getMissionTime()*1000.f+.5f);
        int count=units[1] && units[1]->getDomainType()==DOMAIN_AIR ? 2 : 1;
        for (int i=0;i<count;++i)
        {
            CvUnit& u=*units[i];
            if (!u.plot() || !u.isInViewport() || !visible(u,*target) || playing.count(&u)
                || !CvUnit::isRealEntity(u.getEntity()) || u.isSuicide() || !u.getGroup()) return false;
            Resident r={};
            r.n=r.planes=gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS) ? 1 : figures(u);
            r.visual=u.getVisualOwner(GC.getGame().getActiveTeam());
            r.state.era=GET_PLAYER(u.getOwner()).getCurrentEra();
            r.state.facing=4;
            r.state.damage=u.getDamage();
            UnitMotion::Actor& a=actors[i];
            if (!describe(u,r,a) || a.params[1]==5) return false;
            a.flyby.height=GC.getDefineFLOAT("AIR_BOMB_HEIGHT");
            a.flyby.before=i ? GC.getDefineFLOAT("AIR_DEFEND_DISTANCE") : GC.getDefineFLOAT("AIR_EXECUTE_DISTANCE");
            a.flyby.after=i ? GC.getDefineFLOAT("AIR_DEFEND_FINISH") : GC.getDefineFLOAT("AIR_EXECUTE_FINISH");
            a.flyby.dx=float(dxWrap(target->getX()-u.getX()));
            a.flyby.dy=float(dyWrap(target->getY()-u.getY()));
            if (!a.flyby.dx && !a.flyby.dy) a.flyby.dx=i ? -1.f : 1.f;
            a.flyby.action=i || type==MISSION_AIRSTRIKE ? 42 : type==MISSION_AIRBOMB ? 40 : 10;
        }
        const UnitMotion::Tile t={target,target->getViewportX(),target->getViewportY(),MapFlags::needsHeight() ? target->getPoint().z : 0};
        const UnitMotion::Tile tiles[]={t,t};
        std::list<Presentation> pending;
        if (runAhead())
            for (int i=0;i<count;++i)
                if (units[i]->isDead() || (i==0 && collecting && (type==MISSION_AIRSTRIKE || type==MISSION_AIRBOMB)))
                    reserveActor(pending,*units[i],actors[i],target);
        for (int i=0;i<count;++i)
        {
            remove(*units[i]);
            UnitMotion::Request q={view->getGridWidth(),view->getGridHeight(),GC.getPLOT_SIZE(),duration,2,tiles,&actors[i]};
            if (!motion(actors[i].key,&q))
            {
                for (int j=0;j<=i;++j)
                {
                    if (j<i) motion(actors[j].key,NULL);
                    units[j]->setupGraphical();
                }
                return false;
            }
        }
        Path path;
        path.push_back(target);
        const DWORD end=GetTickCount()+duration;
        for (auto& p:pending) { p.start=end-duration; p.duration=duration; Results::attach(p); }
        presentations.splice(presentations.end(),pending);
        for (int i=0;i<count;++i)
            if (actors[i].key!=units[i]) detach(*units[i]);
            else takeOver(*units[i],path,end);
        return true;
    }

    // The original worker and its replacement share a tile, but never an
    // entity. Bind the pending surrender to the new owner until its last frame.
    static bool afterSurrender(const CvUnit& old,CvUnit& replacement)
    {
        for (auto& p:presentations)
        {
            if (p.opponent || p.category || p.captured || p.gesture || p.plot!=replacement.plot()
                || p.id!=old.getID() || p.player!=old.getOwner()) continue;
            p.id=replacement.getID();
            p.player=replacement.getOwner();
            p.captured=true;
            detach(replacement);
            return true;
        }
        return false;
    }

    static bool gesture(const CvMissionDefinition& mission,const void* previewKey=NULL)
    {
        const MissionTypes type=mission.getMissionType();
        if (type!=MISSION_BOMBARD && type!=MISSION_RANGE_ATTACK && type!=MISSION_PILLAGE
            && type!=MISSION_SURRENDER && type!=MISSION_CAPTURED) return false;
        CvUnit* u=mission.getUnit(type==MISSION_SURRENDER ? BATTLE_UNIT_DEFENDER : BATTLE_UNIT_ATTACKER);
        const CvViewport* view=GC.getCurrentViewport();
        if (!u || !u->plot() || (!previewKey && !movable(*u)) || !visible(*u,*u->plot()) || playing.count(u) || !view
            || view->getTransformType()!=VIEWPORT_TRANSFORM_TYPE_WINDOW) return false;
        const CvMissionInfo& info=GC.getMissionInfo(type);
        const float seconds=mission.getMissionTime()>0 ? mission.getMissionTime() : info.getTime()*gDLL->getSecsPerTurn();
        if (!(seconds>0)) return false;
        UnitMotion::Actor actor={};
        const int count=gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS) ? 1 : figures(*u);
        if (!describeAction(*u,count,actor)) return false;
        readSequence(animationPath(info.getEntityEvent()),actor.sequence);
        if (!actor.sequence.count) return false;
        const CvPlot* p=u->plot();
        actor.params[0]=(4-u->getFacingDirection(false))*.785398163f;
        const CvPlot* target=mission.getPlot();
        if ((type==MISSION_RANGE_ATTACK || type==MISSION_BOMBARD) && target && target!=p)
            actor.params[0]=atan2f(float(dxWrap(target->getX()-p->getX())),float(dyWrap(p->getY()-target->getY())));
        const UnitMotion::Tile tile={p,p->getViewportX(),p->getViewportY(),actor.ground};
        const UnitMotion::Tile tiles[]={tile,tile};
        const DWORD duration=DWORD(seconds*1000.f+.5f);
        const UnitMotion::Request q={view->getGridWidth(),view->getGridHeight(),GC.getPLOT_SIZE(),duration,2,tiles,&actor};
        const bool ranged=(type==MISSION_BOMBARD || type==MISSION_RANGE_ATTACK)
            && bombard && actor.sequence.entries[0].code==32;
        if (previewKey)
        {
            // Give the bridge the real strike and projectile, without
            // scheduling engine effects or announcing a result to the UI.
            if (!ranged || !target || !duration) return false;
            Presentation shot={};
            shot.plot=p;
            shot.x=tile.x;
            shot.y=tile.y;
            shot.actor=actor;
            shot.actor.key=previewKey;
            shot.strike=type;
            shot.bombardTarget=target;
            shot.bombardTime=duration;
            if (!submitAction(shot,*view) || !shot.duration) return false;
            hideForPreview(*u);
            return true;
        }
        if ((ranged || (type==MISSION_PILLAGE && pillage)) && target && runAhead())
        {
            if (presenting(*u)) supersede(*u,false);
            std::list<Presentation> pending;
            Presentation& p=reserveActor(pending,*u,actor);
            p.actor=actor;
            p.gesture=true;
            p.strike=type;
            p.bombardTarget=target;
            p.bombardTime=duration;
            p.start=p.duration=p.next=p.requested=p.retry=0;
            if (GET_PLAYER(GC.getGame().getActivePlayer()).isTurnActive())
            {
                p.requested=GetTickCount();
                bool noClip=false;
                if (!submitAction(p,*view,&noClip))
                {
                    if (noClip) accepted(*u);
                    return noClip;
                }
            }
            Results::attach(p);
            presentations.splice(presentations.end(),pending);
            detach(*u);
            return true;
        }
        if ((type==MISSION_SURRENDER || (collecting && !collecting->pending.empty())) && runAhead())
        {
            std::list<Presentation> pending;
            Presentation& p=reserveActor(pending,*u,actor);
            if (!motion(&p,&q)) return false;
            p.start=GetTickCount();
            p.duration=duration;
            p.gesture=type!=MISSION_SURRENDER;
            if (p.gesture) Results::attach(p);
            presentations.splice(presentations.end(),pending);
            detach(*u);
            if (!p.gesture) accepted(*mission.getUnit(BATTLE_UNIT_ATTACKER));
            return true;
        }
        if (!motion(u,&q)) return false;
        Path path;
        path.push_back(p);
        takeOver(*u,path,GetTickCount()+duration);
        return true;
    }

    bool previewBombard(CvUnit& unit,CvPlot& target,const void* key)
    {
        if (!fluidGraphics() || !target.isInViewport() || !target.isActiveVisible(false)
            || !unit.isEnemy(target.getTeam()) || presenting(unit)) return false;
        return gesture(CvMissionDefinition(MISSION_BOMBARD,&target,&unit),key);
    }

    void clearBombard(const void* key)
    {
        if (active() && motion) motion(key,NULL);
    }

    static bool battle(const CvBattleDefinition& definition, bool defenderLeaves, bool camera)
    {
        if (!duel || !active() || !owner || (WorldTurn::pending() && !fluidReplay()) || !definition.getNumBattleRounds()) return false;
        CvViewport* view=GC.getCurrentViewport();
        if (!view || view->getTransformType()!=VIEWPORT_TRANSFORM_TYPE_WINDOW) return false;
        // A detached GPU duel owns both actors even when one side has
        // no native model loaded. The native path still requires both.
        const bool detached=fluidReplay() && runAhead();
        CvUnit* units[]={definition.getUnit(BATTLE_UNIT_ATTACKER),definition.getUnit(BATTLE_UNIT_DEFENDER)};
        if (detached && WorldTurn::previewedBattle(*units[0],*units[1],definition.getNumBattleRounds())) return true;
        const bool single=gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS);
        UnitMotion::Duel plan={};
        plan.width=view->getGridWidth();
        plan.height=view->getGridHeight();
        plan.step=GC.getPLOT_SIZE();
        plan.milliseconds=DWORD(definition.getMissionTime()*1000.f+.5f);
        plan.slice=gDLL->getSecsPerTurn()*1000.f;
        for (int i=0;i<2;++i)
        {
            CvUnit* u=units[i];
            if (!u || !movable(*u,detached) || !visible(*u,*u->plot()) || playing.count(u)) return false;
            // Combat has already been resolved. Start with the figures alive
            // *before* damage, then apply the game's actual losses per round.
            const int n=figures(*u,definition.getDamage(BattleUnitTypes(i),BATTLE_TIME_BEGIN));
            if (n<1 || !describeAction(*u,single ? 1 : n,plan.actors[i],definition.getDamage(BattleUnitTypes(i),BATTLE_TIME_BEGIN))) return false;
            plan.actors[i].ranged=u->isRanged();
            const CvPlot& p=*u->plot();
            plan.tiles[i]={&p,p.getViewportX(),p.getViewportY(),plan.actors[i].ground};
        }
        if (stepDistance(units[0]->getX(),units[0]->getY(),units[1]->getX(),units[1]->getY())!=1)
            return false;
        std::vector<UnitMotion::Round> rounds;
        if (!battleRounds(definition,plan,rounds)) return false;
        std::vector<UnitMotion::Cue> cues(battleEvents ? 256 : 0);
        const unsigned advance=definition.isAdvanceSquare() ? (defenderLeaves ? UnitMotion::AdvanceAfterRetreat : 1) : 0;
        UnitMotion::Events events={advance,0,unsigned(cues.size()),cues.empty() ? NULL : &cues[0]};
        std::list<Presentation> pending;
        if (runAhead())
            for (int side=0;side<2;++side)
                reserveActor(pending,*units[side],plan.actors[side],units[1-side]->plot());
        if (!(battleEvents ? battleEvents(&plan,&events) : duel(&plan))) return false;
        const DWORD now=GetTickCount();
        const DWORD end=now+plan.milliseconds;
        for (unsigned i=0;i<events.count && i<cues.size();++i)
        {
            const UnitMotion::Cue& cue=cues[i];
            if (cue.side>1 || cue.milliseconds>=plan.milliseconds) continue;
            if (!pending.empty())
            {
                (cue.side ? pending.back() : pending.front()).cues.push_back(cue);
                continue;
            }
            PendingCue item={units[cue.side],end,cue};
            effects.insert(std::make_pair(now+cue.milliseconds,item));
        }
        if (!pending.empty())
        {
            for (auto& p:pending)
            {
                p.start=now;
                p.duration=plan.milliseconds;
                std::stable_sort(p.cues.begin(),p.cues.end(),[](const UnitMotion::Cue& a,const UnitMotion::Cue& b)
                    { return a.milliseconds<b.milliseconds; });
            }
            if (camera) battleCamera=&pending.front();
            presentations.splice(presentations.end(),pending);
            for (CvUnit* u:units) detach(*u);
            return true;
        }
        Path path;
        path.push_back(units[0]->plot());
        path.push_back(units[1]->plot());
        for (CvUnit* u:units) takeOver(*u,path,end);
        return true;
    }

    // Consume authored KF keys only when due. Never evaluate a skeleton
    // on the game thread, or emit a stale effect after cancellation.
    static void playEffects()
    {
        const DWORD now=GetTickCount();
        while (!effects.empty() && LONG(now-effects.begin()->first)>=0)
        {
            const DWORD due=effects.begin()->first;
            const PendingCue item=effects.begin()->second;
            effects.erase(effects.begin());
            const auto it=playing.find(item.unit);
            if (now-due>250 || it==playing.end() || it->second.end!=item.end
                || LONG(item.end-now)<=0 || CvPlotPaging::landmarksOnly()) continue;
            const Playback& state=it->second;
            const CvUnit* unit=GET_PLAYER(state.owner).getUnit(state.id);
            if (unit!=item.unit || unit->getEntity()!=state.handle || !unit->plot()
                || !visible(*unit,*state.path.front()) || !visible(*unit,*state.path.back())) continue;
            const UnitMotion::Cue& key=item.cue;
            NiPoint3 pos=unit->plot()->getPoint();
            pos.x+=key.x*GC.getPLOT_SIZE();
            pos.y+=key.y*GC.getPLOT_SIZE();
            pos.z+=key.z*GC.getPLOT_SIZE();
            playCue(key.tag,pos,key.angle);
        }
    }

    static void movementSound(CvUnit& unit,const CvPlot& p,bool end)
    {
        if (gDLL->getAudioDisabled() || !visible(unit,p)) return;
        const CvArtInfoUnit* art=unit.getArtInfo(0,GET_PLAYER(unit.getOwner()).getCurrentEra());
        if (!art) return;
        const int tag=end ? art->getRunEndSoundTag() : art->getRunLoopSoundTag();
        // The old art reader leaves a zero in absent AudioRunSounds.
        // Zero is the human footstep, not a vehicle engine.
        if (tag<=0 || tag>=GC.getNumFootstepAudioTypes()) return;
        int audio=-1;
        if (p.getFeatureType()!=NO_FEATURE)
            audio=GC.getFeatureInfo(p.getFeatureType()).get3DAudioScriptFootstepIndex(tag);
        if (audio<0 && p.getTerrainType()!=NO_TERRAIN)
            audio=GC.getTerrainInfo(p.getTerrainType()).get3DAudioScriptFootstepIndex(tag);
        if (audio>=0) gDLL->Do3DSound(audio,p.getPoint());
    }

    static bool playRoute(CvUnit& u,const Path& path,float seconds,bool combat,Presentation* follow)
    {
        if (quickMove(u) && GC.getGame().isGameMultiPlayer())
            seconds=std::min(seconds,gDLL->getSecsPerTurn());
        CvViewport* view=GC.getCurrentViewport();
        UnitMotion::Actor actor;
        const int count=gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS) ? 1 : figures(u);
        if (seconds>0 && !combat && movable(u,follow && fluidReplay() && runAhead()) && !u.isCombat() && !u.isDead() && view
            && view->getTransformType()==VIEWPORT_TRANSFORM_TYPE_WINDOW && path.back()==u.plot()
            && describeAction(u,count,actor))
        {
            if (follow) actor.key=follow;
            for (unsigned i=0;i<actor.regular;++i) actor.style[i].heading=path.heading;
            std::vector<UnitMotion::Tile> tiles;
            for (const CvPlot* plot:path)
            {
                if (!visible(u,*plot)) break;
                UnitMotion::Tile tile={plot,plot->getViewportX(),plot->getViewportY(),MapFlags::needsHeight() ? plot->getPoint().z : 0};
                tiles.push_back(tile);
            }
            const DWORD duration=DWORD(seconds*1000.f+.5f);
            const UnitMotion::Request request={view->getGridWidth(),view->getGridHeight(),GC.getPLOT_SIZE(),
                duration,unsigned(tiles.size()),tiles.empty() ? NULL : &tiles[0],&actor};
            // Only this graphics thread submits routes. Reuse the scratch
            // space and copy the due keys before calling back into BtS.
            static UnitMotion::Cue cues[128];
            UnitMotion::Events events={0,0,128,cues};
            const bool sounds=motionEvents && !gDLL->getAudioDisabled();
            unsigned start=0;
            if (tiles.size()==path.size() && (sounds ? motionEvents(actor.key,&request,&events,&start) : motion(actor.key,&request)))
            {
                const DWORD now=sounds ? start : GetTickCount();
                const DWORD end=now+duration;
                if (follow)
                {
                    follow->start=now;
                    follow->duration=duration;
                    follow->plot=path.back();
                    follow->x=follow->plot->getViewportX();
                    follow->y=follow->plot->getViewportY();
                    follow->opponent=path.front();
                    follow->destination=NULL;
                    follow->advancing=true;
                    follow->next=0;
                    follow->cues.assign(cues,cues+std::min(events.count,events.capacity));
                    movementSound(u,*path.front(),false);
                    return true;
                }
                for (unsigned i=0;i<events.count && i<events.capacity;++i)
                {
                    const UnitMotion::Cue& cue=cues[i];
                    if (cue.milliseconds>=duration) continue;
                    PendingCue item={&u,end,cue};
                    effects.insert(std::make_pair(now+cue.milliseconds,item));
                }
                takeOver(u,path,end);
                playing[&u].route=true;
                movementSound(u,*path.front(),false);
                return true;
            }
        }
        return false;
    }

    // The target of a previewed attack may be empty by publication.
    // A paged-out unit has no native ExecuteMove callback. Submit its
    // actual step on a render-owned key, just as for a combat advance.
    static void publishStep(CvUnit& u,const CvPlot* from,const CvPlot* to)
    {
        accepted(u);
        mark(from);
        mark(to);
        // Real setXY has already applied movement, sight, events and costs.
        // The actor for a matching leg was played on the GPU preview clock.
        moving.erase(&u);
        paths.erase(&u);
        if (shownLeg(u,from,to)) return;
        if (!from || !to || !runAhead() || !visible(u,*from) || !visible(u,*to)
            || stepDistance(from->getX(),from->getY(),to->getX(),to->getY())!=1) return;
        Path path;
        path.push_back(from);
        path.push_back(to);
        path.heading=(4-u.getFacingDirection(false))*.785398163f;
        presentations.push_back(Presentation());
        Presentation& p=presentations.back();
        p.id=u.getID();
        p.player=u.getOwner();
        if (playRoute(u,path,GC.getMissionInfo(MISSION_MOVE_TO).getTime()*gDLL->getSecsPerTurn(),false,&p))
            detach(u);
        else
        {
            presentations.pop_back();
            mark(to);
        }
    }

    static bool advanceAfterBattle(CvUnit& u,Presentation& p)
    {
        if (quickMove(u)) return false;
        Path path;
        path.push_back(p.plot);
        path.push_back(p.destination);
        path.heading=(4-u.getFacingDirection(false))*.785398163f;
        return playRoute(u,path,GC.getMissionInfo(MISSION_MOVE_TO).getTime()*gDLL->getSecsPerTurn(),false,&p);
    }

    bool execute(CvUnit& u,float seconds,bool combat)
    {
        if (!active()) return false;
        if (finishing && fluidMove(u))
        {
            accepted(u);
            return true;
        }
        if (Presentation* p=fight(u))
            if (p->destination==u.plot()) return true;
        auto it=paths.find(&u);
        if (it==paths.end())
        {
            if (!fluidReplay() && !unitGraphics("ExecuteMove")) return false;
            accepted(u);
            return true;
        }
        const bool rejected=it->second.rejected;
        Path path;
        path.heading=it->second.heading;
        path.swap(it->second);
        paths.erase(it);
        if (!path.empty() && playRoute(u,path,seconds,combat,NULL)) return true;
        if (fluidReplay() || unitGraphics("ExecuteMove"))
        {
            // The bridge can reject a model or route. Reconcile the final
            // pose without launching an EXE mission.
            moving.erase(&u);
            mark(u.plot());
            accepted(u);
            return true;
        }
        // A single native route keeps the timer for the whole stack, even
        // if another member has already submitted its move to the GPU.
        if ((rejected || !path.empty()) && order && seconds>0 && runAhead())
            recordOrder(u.getGroup(),true);
        replay(u,path);
        return false;
    }

    static bool patrol(CvUnit& unit)
    {
        if (!active() || !owner || !aircraft || restoring || !unit.plot()) return false;
        const CvPlot& p=*unit.plot();
        if (playing.count(&unit))
        {
            mark(&p);
            return true;
        }
        if (instances.count(&unit) && unit.getGroup()->getActivityType()!=ACTIVITY_INTERCEPT)
        {
            mark(&p);
            return true;
        }
        if (!p.isCity(true) || !stationary(unit,p,true,true)
            || LandscapeOverlays::outsideUnitModels(p) || !p.isGraphicsVisible(ECvPlotGraphics::UNIT)) return false;
        mark(&p);
        const bool single=gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS);
        return adopt(&unit,&p,*owner->getCurrentViewport(),single,false,0,single ? 1 : figures(unit));
    }

    static void finishMotion(CvUnit& unit)
    {
        if (!active() || !playing.count(&unit)) return;
        moving.erase(&unit);
        mark(unit.plot());
        // A detached aircraft has no BtS patrol mission to cancel. Switch
        // directly to its resting formation when its flyby ends.
        if (aircraft && unit.getDomainType()==DOMAIN_AIR && owner && unit.plot()
            && unit.plot()->isCity(true) && stationary(unit,*unit.plot(),true,true)
            && !LandscapeOverlays::outsideUnitModels(*unit.plot()) && unit.plot()->isGraphicsVisible(ECvPlotGraphics::UNIT))
        {
            const bool single=gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS);
            if (adopt(&unit,unit.plot(),*owner->getCurrentViewport(),single,true,0,single ? 1 : figures(unit)))
            {
                playing.erase(&unit);
                return;
            }
        }
        wake(unit);
    }

    static void refreshMotions(bool available)
    {
        const DWORD now=GetTickCount();
        for (auto it=playing.begin();it!=playing.end();)
        {
            auto current=it++;
            const Playback& state=current->second;
            CvUnit* u=GET_PLAYER(state.owner).getUnit(state.id);
            if (u!=current->first || u->getEntity()!=state.handle)
            {
                cancel(current->first);
                continue;
            }
            bool live=available && LONG(state.end-now)>0 && !CvPlotPaging::landmarksOnly()
                && !gDLL->GetWorldBuilderMode() && u->plot() && u->isInViewport()
                && state.x==u->plot()->getViewportX() && state.y==u->plot()->getViewportY();
            if (live) for (const CvPlot* p:state.path) if (!visible(*u,*p)) { live=false; break; }
            if (!live)
            {
                if (state.route && available && LONG(now-state.end)>=0 && now-state.end<250
                    && u->plot()==state.path.back() && !CvPlotPaging::landmarksOnly())
                    movementSound(*u,*u->plot(),true);
                finishMotion(*u);
            }
        }
    }

    static bool eligible(const CvUnit& u,const CvPlot& p)
    {
        return !moving.count(&u) && u.isInViewport() && !LandscapeOverlays::outsideUnitModels(p)
            && p.isGraphicsVisible(ECvPlotGraphics::UNIT) && stationary(u,p,true);
    }

    static bool setup(CvUnit& u)
    {
        if (!u.plot()) return false;
        if (!restoring && turnGraphics("unitSetup"))
        {
            mark(u.plot());
            return true;
        }
        if (!active()) return false;
        // Refreshing the planning camera can also visit neighbouring AI
        // units. Do not bootstrap their EXE scene via ExecuteMove(0).
        if ((WorldTurn::inputPresentation() && fluidGraphics() || publishingMovement()))
        {
            mark(u.plot());
            return true;
        }
        if (restoring) return false;
        if (sleepingMap)
        {
            // A new native entity must not coexist with its old GPU copy.
            mark(u.plot());
            remove(u);
            return false;
        }
        if (!owner) return false;
        if (u.getGroupSize()>0) capacities.insert(std::make_pair(&u,u.getGroupSize()));
        if (playing.count(&u) || presenting(u)) return true;
        const CvPlot& p=*u.plot();
        if (action && (u.isGoldenAge() || u.isSpy() || u.isFound() || u.getUnitInfo().isGreatGeneral()
            || u.getUnitInfo().getEspionagePoints()>0) && visible(u,p))
        {
            UnitMotion::Actor a={};
            if (describeAction(u,gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS) ? 1 : figures(u),a))
            {
                const UnitMotion::Request q={0,0,0,0,0,NULL,&a};
                action(0,&q,NULL,NULL,NULL);
            }
        }
        // Units in cities and transports may have no idle formation.
        // Request their mission assets before the first launch or drop.
        if (special && (u.getDropRange()>0 || (u.canNuke() && !u.airBaseCombatStr())) && visible(u,p))
        {
            UnitMotion::Actor a={};
            if (describeAction(u,1,a))
            {
                const UnitMotion::Request q={0,0,0,0,0,NULL,&a};
                special(UnitMotion::Warm,&q,NULL,NULL,NULL);
            }
        }
        // Preserve asset warm-up above. Formation selection must run after
        // movement and group changes settle, including for stacked units.
        if (unitGraphics("unitSetup"))
        {
            mark(&p);
            return true;
        }
        if (p.getCenterUnit(false)!=&u || !eligible(u,p))
        {
            remove(u);
            return false;
        }
        return adopt(&u,&p,*owner->getCurrentViewport(),gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS),true,0,0);
    }

    static UnitMotion::Ring ringAt(const CvPlot& p,UnitMotion::RingStyle style)
    {
        const UnitMotion::Ring r={p.getViewportX(),p.getViewportY(),p.getPoint().z,style};
        return r;
    }

    // Reuse the plot invalidations that already maintain the unit stacks.
    // The executable also uses shouldShowEnemyGlow for off-screen indicators.
    static void updateEnemyRing(int index,const CvPlot& p,TeamTypes team)
    {
        if (!noEnemyGlow && p.isInViewport() && p.isActiveVisible(false) && p.getNumUnits())
        {
            foreach_(CvUnit* u,p.units())
            {
                if (u->getTeam()!=team && !u->isCargo() && !u->isInvisible(team,false)
                    && !u->isCombat() && !playing.count(u) && u->shouldShowEnemyGlow(team))
                {
                    enemyRings[index]=ringAt(p,UnitMotion::EnemyRing);
                    ringsDirty=true;
                    return;
                }
            }
        }
        if (enemyRings.erase(index)) ringsDirty=true;
    }

    static void syncRings(const CvViewport& view)
    {
        CvDLLInterfaceIFaceBase* ui=gDLL->getInterfaceIFace();
        const bool hide=ui->isBareMapMode() || ui->isCityScreenUp() || ui->getShowInterface()==INTERFACE_HIDE_ALL;
        static bool ringsHidden=false;
        UnitMotion::Ring next={};
        const CvUnit* head=hide ? NULL : ui->getHeadSelectedUnit();
        if (head && head->plot() && head->isInViewport() && !head->isDelayedDeath()
            && !head->isCombat() && head->getGroup() && !head->getGroup()->isBusy()
            && !playing.count(head) && !presenting(*head) && visible(*head,*head->plot()))
            next=ringAt(*head->plot(),!head->canMove() ? UnitMotion::SpentMoves :
                        head->hasMoved() ? UnitMotion::PartialMoves : UnitMotion::FullMoves);
        if (!ringsDirty && ringsHidden==hide && next.style==selection.style
            && next.x==selection.x && next.y==selection.y && next.z==selection.z) return;
        selection=next;
        ringsHidden=hide;
        ringsDirty=false;
        std::vector<UnitMotion::Ring> batch;
        if (!hide)
        {
            if (next.style!=UnitMotion::NoRing) batch.push_back(next);
            for (const auto& e:enemyRings) batch.push_back(e.second);
        }
        const UnitMotion::RingView frame={view.getGridWidth(),view.getGridHeight(),
            GC.getMap().isWrapX() | (GC.getMap().isWrapY()<<1),GC.getPLOT_SIZE(),
            batch.empty() ? NULL : &batch[0],unsigned(batch.size())};
        if (!showRings(&frame)) showRings=NULL;
    }

    void update(const CvMap& map,bool enabled,bool globe)
    {
        if (!active() || WorldTurn::pending() || WorldTurn::inSimulation()) return;
        const TeamTypes team=GC.getGame().getActiveTeam();
        const bool limited=CvPlotPaging::landmarksOnly();
        if (!enabled || gDLL->GetWorldBuilderMode() || team==NO_TEAM || (limited && !retainsPlots()))
        {
            if (owner || sleepingMap) reset();
            return;
        }
        // A suspended scene cannot accept orders. Hide the whole GPU layer
        // once, keeping the formations until their changed plots are applied.
        if (limited && !hidden)
        {
            if (!visibility(false)) { reset(); return; }
            hidden=true;
            // Movement can start before the first autoplay frame. The bridge
            // has retired only its path actors, leaving stationary slots intact.
            releaseBattleCamera(battleCamera);
            for (const auto& e:playing)
            {
                const Playback& actor=e.second;
                if (!actor.path.empty()) mark(actor.path.back());
                CvUnit* unit=GET_PLAYER(actor.owner).getUnit(actor.id);
                if (unit) mark(unit->plot());
            }
            for (const auto& e:paths) if (!e.second.empty()) mark(e.second.back());
            for (const auto& p:presentations) { mark(p.plot); mark(p.destination); }
            for (const auto& shot:strikes) mark(shot.source);
            finishActions();
        }
        if (sleepingMap)
        {
            if (sleepingMap!=&map || sleepingView!=map.getCurrentViewport() || viewer!=team
                || (!hidden && sleepingTurn!=GC.getGame().getGameTurn())
                || (!globe && !limited && sleepingSingle!=gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS)))
            {
                reset();
                if (limited) return;
            }
            else if (globe || limited) return;
            else
            {
                // Positions stay in map space. AMR reconciles the retained
                // window with the actual landing area, including wrap.
                owner=sleepingMap;
                sleepingMap=NULL;
                sleepingView=NULL;
            }
        }
        if (globe || limited)
        {
            if (!owner) return;
            // Finish transient scenes as before, including any pending
            // combat messages. Only stationary formations may sleep.
            if (owner!=&map || viewer!=team || !playing.empty() || !moving.empty() || !paths.empty()
                || !effects.empty() || !strikes.empty() || !presentations.empty())
            {
                reset();
                return;
            }
            // Queue the restart before sleeping. A globe-only pause is not
            // a simulation edit and must not trigger worker reconciliation.
            for (const auto& sound:patrolSounds)
            {
                patrolAudio(sound.second,NULL);
                const auto it=instances.find(sound.first);
                if (it==instances.end()) continue;
                it->second.state.invalid=true;
                mark(it->second.plot);
            }
            patrolSounds.clear();
            sleepingMap=owner;
            sleepingView=map.getCurrentViewport();
            sleepingTurn=GC.getGame().getGameTurn();
            sleepingSingle=gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS);
            owner=NULL;
            if (limited)
            {
                // Orders issued before the first hidden frame belong to the
                // same batch as changes published while the scene sleeps.
                for (int index:changes) mark(map.plotByIndex(index));
                changes.clear();
            }
            if (showRings) showRings(NULL);
            ringsDirty=true;
            return;
        }
        const bool changed=owner!=&map || viewer!=team;
        if (changed)
        {
            reset();
            workerPlots.assign((map.numPlots()+31)/32,0);
            owner=&map;
            viewer=team;
        }
        const bool hideEnemies=showRings && gDLL->getGraphicOption(GRAPHICOPTION_NO_ENEMY_GLOW);
        if (workerPending && InterlockedExchange(&workerPending,0))
        {
            // A removed unit is no longer in the old plot's list. Resolve
            // only resident GPU handles, never dereference an old pointer.
            for (auto it=instances.begin();it!=instances.end();)
            {
                const auto old=it++;
                const Resident& r=old->second;
                const int index=map.plotIndexIfOwned(r.plot);
                if (index<0 || !(workerPlots[index/32] & (1u<<(index%32)))) continue;
                const CvUnit* unit=GET_PLAYER((PlayerTypes)r.state.owner).getUnit(r.state.id);
                if (unit==old->first && unit->plot()==r.plot)
                {
                    // Reconcile an existing actor even if it left the view or
                    // disappeared into fog while the map was hidden.
                    changes.insert(index);
                    continue;
                }
                if (unit!=old->first) capacities.erase(old->first);
                dropFormation(old->first);
            }
            for (size_t i=0;i<workerPlots.size();++i)
            {
                if (!workerPlots[i]) continue;
                unsigned bits=InterlockedExchange(&workerPlots[i],0);
                for (int bit=0;bits;++bit,bits>>=1)
                {
                    if (!(bits&1)) continue;
                    const int index=int(32*i+bit);
                    const CvPlot& plot=*map.plotByIndex(index);
                    // AMR will request off-camera models when they enter its
                    // window. Enemy indicators also cover visible distant plots.
                    if (plot.isUnit() && plot.isActiveVisible(false) && !LandscapeOverlays::outsideUnitModels(plot))
                        changes.insert(index);
                    else if (showRings && (plot.isUnit() || enemyRings.count(index)) && !changes.count(index))
                        updateEnemyRing(index,plot,team);
                }
            }
        }
        if (changed || hideEnemies!=noEnemyGlow)
        {
            noEnemyGlow=hideEnemies;
            for (const auto& e:enemyRings) changes.insert(e.first);
            for (int i=0;i<MAX_PLAYERS;++i)
                if (GET_PLAYER((PlayerTypes)i).isAlive())
                    foreach_(CvUnit* u,GET_PLAYER((PlayerTypes)i).units())
                        if (u->plot() && CvUnit::isRealEntity(u->getEntity())) mark(u->plot());
            for (Instances::iterator it=instances.begin();it!=instances.end();++it) mark(it->second.plot);
        }
        // Only revisit a playing path at a visibility change or its deadline.
        static DWORD nextCheck=0;
        const DWORD now=GetTickCount();
        if (!moving.empty() && (!changes.empty() || LONG(now-nextCheck)>=0))
        {
            if (!playing.empty()) refreshMotions(true);
            nextCheck=now+60000;
            for (Moving::iterator it=moving.begin();it!=moving.end();)
            {
                Moving::iterator old=it++;
                if (LONG(now-old->second)>=0)
                {
                    const auto path=paths.find(old->first);
                    if (path!=paths.end() && !path->second.empty()) mark(path->second.back());
                    if (path==paths.end() && old->first->plot()) mark(old->first->plot());
                    paths.erase(old->first);
                    moving.erase(old);
                }
                else if (LONG(nextCheck-old->second)>0) nextCheck=old->second;
            }
        }
        static DWORD nextWork=0;
        if (pollWork && LONG(now-nextWork)>=0)
        {
            nextWork=now+40;
            UnitMotion::WorkSound sounds[32];
            const unsigned n=std::min(32u,pollWork(sounds,32));
            for (unsigned i=0;i<n;++i)
            {
                const CvUnit* unit=static_cast<const CvUnit*>(sounds[i].actor);
                const auto entry=instances.find(unit);
                if (entry==instances.end() || !entry->second.gpu || entry->second.build==NO_BUILD) continue;
                const CvPlot* p=entry->second.plot;
                if (p && unit->plot()==p && visible(*unit,*p) && unit->getGroup()
                    && unit->getBuildType()==entry->second.build)
                    playCue(sounds[i].tag,p->getPoint(),0);
            }
        }
        if (!effects.empty()) playEffects();
        if (!strikes.empty()) updateStrikes(now);
        if (!presentations.empty()) updatePresentations(now);
        // The worker publishes immutable model blocks. Only plots which
        // requested the finished block need to retry the formation.
        static DWORD nextPoll=0;
        if (completed && LONG(now-nextPoll)>=0)
        {
            // Memory completions may arrive on the next frame. UnitRequests
            // independently throttles its external directory poll to 500 ms.
            nextPoll=now+(visibility ? 16 : 500);
            for (unsigned i=0;i<32;++i)
            {
                const unsigned key=completed();
                if (!key) break;
                if (key>unsigned(map.numPlots())) continue;
                const CvPlot* p=map.plotByIndex(key-1);
                foreach_(CvUnit* u,p->units())
                {
                    Instances::iterator it=instances.find(u);
                    if (it!=instances.end()) it->second.state.invalid=true;
                }
                mark(p);
            }
        }
        if (showRings)
        {
            for (int i:changes) updateEnemyRing(i,*map.plotByIndex(i),team);
            syncRings(*map.getCurrentViewport());
        }
        if (hidden)
        {
            visibility(true);
            hidden=false;
        }
        if (changes.empty()) return;
        std::set<int> batch;
        batch.swap(changes);
        const bool single=gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS);
        typedef std::pair<CvUnit*,int> Flight;
        std::vector<Flight> flights[2];
        const int limit=GC.getDefineINT("UNIT_MULTISELECT_MAX");
        for (std::set<int>::iterator i=batch.begin();i!=batch.end();++i)
        {
            CvPlot* p=map.plotByIndex(*i);
            if (aircraft && p->isCity(true) && p->isGraphicsVisible(ECvPlotGraphics::UNIT)
                && !LandscapeOverlays::outsideUnitModels(*p))
            {
                int totals[2]={0,0};
                flights[0].clear();
                flights[1].clear();
                foreach_(CvUnit* plane, p->units())
                {
                    if (plane->getDomainType()!=DOMAIN_AIR || !plane->isInViewport()
                        || moving.count(plane) || !stationary(*plane,*p,true,true)) continue;
                    const int mode=plane->getGroup()->getActivityType()==ACTIVITY_INTERCEPT;
                    flights[mode].push_back(Flight(plane,totals[mode]));
                    totals[mode]+=single ? 1 : figures(*plane);
                }
                for (int mode=0;mode<2;++mode)
                {
                    foreach_(const Flight& f, flights[mode])
                        adopt(f.first,p,*map.getCurrentViewport(),single,false,f.second,totals[mode]);
                }
            }
            CvUnit* head=p->getCenterUnit(false);
            int selected=1;
            foreach_(CvUnit* u,p->units())
            {
                if (playing.count(u)) continue;
                if (aircraft && u->getDomainType()==DOMAIN_AIR && instances.count(u)
                    && instances.find(u)->second.planes && p->isCity(true) && !moving.count(u)
                    && p->isGraphicsVisible(ECvPlotGraphics::UNIT) && !LandscapeOverlays::outsideUnitModels(*p)
                    && u->isInViewport() && stationary(*u,*p,true,true)) continue;
                const bool extra=u!=head && head && selected<limit && head->IsSelected() && u->IsSelected();
                if ((u==head || extra) && eligible(*u,*p))
                {
                    if (adopt(u,p,*map.getCurrentViewport(),single,false,extra ? selected : 0,0) && extra) ++selected;
                }
                else wake(*u);
            }
        }
    }
}
