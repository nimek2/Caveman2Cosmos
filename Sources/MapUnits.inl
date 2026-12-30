#include "CvArtFileMgr.h"
#include "UnitMotion.h"

// Handles stay game-owned. Only the graphics thread can publish a formation.
namespace MapUnits
{
    static DWORD graphicsThread;
    struct Formation
    {
        const CvEntity* entity;
        int owner, id, turn, team, x, y, type, era, facing, damage, figures, activity;

        bool matches(const CvUnit& u) const
        {
            return entity == u.getEntity() && owner == u.getOwner() && id == u.getID()
                && turn == GC.getGame().getGameTurn() && team == GC.getGame().getActiveTeam()
                && x == u.getX() && y == u.getY() && type == u.getUnitType()
                && era == GET_PLAYER(u.getOwner()).getCurrentEra() && facing == u.getFacingDirection(false)
                && damage == u.getDamage() && figures == u.getGroupSize()
                && activity == u.getGroup()->getActivityType();
        }
    };
    struct Resident
    {
        Formation state;
        const CvPlot* plot;
        int x, y, n, visual, index, planes;
        bool fort, gpu;
        unsigned checked;
        BuildTypes build;
        EntityEventTypes layoutEvent;
        int patrol;
    };
    typedef std::map<const CvUnit*, Resident> Instances;
    static Instances instances;
    static unsigned pass;
    static const CvUnit* converting;

    static const CvMap* owner;
    static TeamTypes viewer = NO_TEAM;
    static UnitMotion::Place formation;
    static bool aircraft, restoring;
    static std::set<int> changes;
    static volatile LONG rescan;

    static bool active() { return graphicsThread && graphicsThread==GetCurrentThreadId(); }

    void configure(bool enable)
    {
        HMODULE bridge=enable ? GetModuleHandleA("d3d9.dll") : NULL;
        formation=bridge ? reinterpret_cast<UnitMotion::Place>(GetProcAddress(bridge,"C2CMapUnits1")) : NULL;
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

    void mark(const CvPlot* p)
    {
        if (!graphicsThread || !p) return;
        if (!active()) { InterlockedExchange(&rescan,1); return; }
        if (!owner) return;
        const int index=owner->plotIndexIfOwned(p);
        if (index>=0) changes.insert(index);
    }

    static void remove(const CvUnit& u)
    {
        if (!instances.erase(&u)) return;
        formation(&u,NULL,0,0,0,0,0);
    }

    void forget(const CvUnit& u)
    {
        if (active()) remove(u);
    }

    void reset()
    {
        if (!active()) return;
        formation(NULL,NULL,0,0,0,0,0);
        instances.clear();
        changes.clear();
        owner=NULL;
    }

    void wake(CvUnit& unit)
    {
        if (!active() || !instances.count(&unit)) return;
        remove(unit);
        if (CvUnit::isRealEntity(unit.getEntity()) && unit.plot() && unit.isInViewport()
            && unit.getGroup() && !unit.isDead() && !unit.isDelayedDeath() && !CvPlotPaging::landmarksOnly())
        {
            restoring=true;
            unit.setupGraphical();
            restoring=false;
        }
    }

    static bool stationary(const CvUnit& unit, const CvPlot& plot, bool stackMember = false, bool plane = false)
    {
        if (WorldTurn::pending() || CvPlotPaging::landmarksOnly()
            || !CvUnit::isRealEntity(unit.getEntity()) || unit.isDead() || unit.isDelayedDeath()
            || unit.isCargo() || unit.isCombat()
            || (unit.IsSelected() && (!stackMember || plane)) || !plot.isActiveVisible(false)
            || unit.isInvisible(GC.getGame().getActiveTeam(), false)) return false;
        const DomainTypes domain = unit.getDomainType();
        if (domain != DOMAIN_LAND && !(stackMember && domain == DOMAIN_SEA)
            && !(plane && domain == DOMAIN_AIR && !unit.isSuicide())) return false;
        const CvSelectionGroup* group = unit.getGroup();
        if (!group || group->isMidMove()) return false;
        if (stackMember && !plane && formation && group->getLengthMissionQueue()
            && group->headMissionQueueNode()->m_data.eMissionType==MISSION_BUILD)
        {
            const BuildTypes build=unit.getBuildType();
            return build>=0 && GC.getBuildInfo(build).getEntityEvent()>=0;
        }
        if (group->getMissionTimer() || group->getLengthMissionQueue()) return false;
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
                actor.style[k].mechanical=unit.isMechUnit();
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
        return formation(&plot,&actor,r.x,r.y,view.getGridWidth(),view.getGridHeight(),GC.getPLOT_SIZE());
    }

    static bool adopt(CvUnit* u,const CvPlot* p,const CvViewport& view,bool single,bool initial,int index,int planes)
    {
        const int n=single ? 1 : u->getSubUnitsAlive();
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
                old.checked=pass;
                return old.gpu;
            }
        }
        Resident r={{u->getEntity(),u->getOwner(),u->getID(),GC.getGame().getGameTurn(),
            GC.getGame().getActiveTeam(),u->getX(),u->getY(),u->getUnitType(),
            GET_PLAYER(u->getOwner()).getCurrentEra(),u->getFacingDirection(false),u->getDamage(),
            u->getGroupSize(),u->getGroup()->getActivityType()},p,x,y,n,visual,index,planes,fort,false,pass,build};
        r.layoutEvent=formationEvent(*u,r);
        if (r.layoutEvent>=0 && !GC.getEntityEventInfo(r.layoutEvent).getUpdateFormation())
            r.layoutEvent=it!=instances.end() && it->second.plot==p ? it->second.layoutEvent :
                EntityEventTypes(GC.getInfoTypeForString("ENTITY_EVENT_IDLE"));
        r.patrol=-1;
        const bool wasGPU=it!=instances.end() && it->second.gpu;
        if (wasGPU && (it->second.plot!=p || (!planes && (it->second.index!=0)!=(index!=0)))) remove(*u);
        r.gpu=supply(*u,*p,view,r);
        if (r.gpu && !wasGPU && !initial)
        {
            // setVisible(false) alone does not stop BtS submitting the formation.
            // Keep an entity for indicators but skip setup of its native scene.
            if (u->IsSelected()) u->removeEntity();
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
        if (r.gpu) instances[u]=r;
        return r.gpu;
    }

    static bool eligible(const CvUnit& u,const CvPlot& p)
    {
        return u.isInViewport() && !LandscapeOverlays::outsideUnitModels(p)
            && p.isGraphicsVisible(ECvPlotGraphics::UNIT) && stationary(u,p,true);
    }

    static bool setup(CvUnit& u)
    {
        if (!active() || !owner || restoring || !u.plot()) return false;
        const CvPlot& p=*u.plot();
        if (p.getCenterUnit(false)!=&u || !eligible(u,p))
        {
            remove(u);
            return false;
        }
        return adopt(&u,&p,*owner->getCurrentViewport(),gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS),true,0,0);
    }

    void update(const CvMap& map,bool show)
    {
        if (!active() || WorldTurn::pending() || WorldTurn::inSimulation()) return;
        const TeamTypes team=GC.getGame().getActiveTeam();
        if (!show || gDLL->GetWorldBuilderMode() || team==NO_TEAM)
        {
            if (owner) reset();
            return;
        }
        const bool changed=owner!=&map || viewer!=team;
        if (changed)
        {
            reset();
            owner=&map;
            viewer=team;
        }
        if (changed || InterlockedExchange(&rescan,0))
        {
            for (int i=0;i<MAX_PLAYERS;++i)
                if (GET_PLAYER((PlayerTypes)i).isAlive())
                    foreach_(CvUnit* u,GET_PLAYER((PlayerTypes)i).units())
                        if (u->plot() && CvUnit::isRealEntity(u->getEntity())) mark(u->plot());
            for (Instances::iterator it=instances.begin();it!=instances.end();++it) mark(it->second.plot);
        }
        if (changes.empty()) return;
        std::set<int> batch;
        batch.swap(changes);
        const bool single=gDLL->getGraphicOption(GRAPHICOPTION_SINGLE_UNIT_GRAPHICS);
        const int limit=GC.getDefineINT("UNIT_MULTISELECT_MAX");
        for (std::set<int>::iterator i=batch.begin();i!=batch.end();++i)
        {
            CvPlot* p=map.plotByIndex(*i);
            CvUnit* head=p->getCenterUnit(false);
            int selected=1;
            foreach_(CvUnit* u,p->units())
            {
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
