// Synthetic integration workload. Call counts only for actions using stand-ins.
using namespace std;
#ifdef ALL_OPTIONS
void beginExtra(int flags, int turn, bool batch, bool cities, bool empire, bool units, bool map);
void checkResearch(int player, bool discovery, bool war);
void checkCity(int owner, int id);
void checkOrders(int workerDemand);
void checkMessages(bool autoplay);
void checkTransitions();
#endif
static emp::CvPlayerAI* dataAI;
static emp::CvPlot liveSource;
static bool isAI(int id){return id>0 && id<MAX_PC_PLAYERS && owners[id]>0;}
static int mode, workload, roundNo, suppressedEconomies, alertTick, timing=-1;
static vector<double> samples[3][128];
static unsigned int expectedUnits[4][120];
static long timerVisits, priorityCalls;
static uint64_t baselineDigest[3][120];
static uint64_t mapResults[120];
static int nE[51], nP[51], nD[51], nF[51], moves, hits;
static bool eventRound(int id) {return workload==2 || (workload==1 && (roundNo+id)%5==0);}
void dispatch(int phase,int id){
    if(phase==1) { ++nE[id]; if(scene::SceneRedraw::state.active) ++suppressedEconomies; }
    if(phase==2) ++nP[id];
    if(phase==3) ++nD[id];
    if(phase==4) ++nF[id];
    if(!isAI(id)) return;
    auto& player=dataAI[id];
    bool war=workload==1 && roundNo>=50 && roundNo<60 && id%3==0;
    emp::teamData.war=war;
    local::team.wars=war;
    local::ownerPlayer.inactive=(mode&2)!=0;
    if(phase==1){
        player.turnActive=!(mode&2);
        liveSource.enemy=(war || (workload==3 && id==1 && roundNo==41)) ? 75 : 0;
        emp::nearby[2][2]=&liveSource;
        const int original=player.core[0].danger;
        player.crisis=(workload==1 && roundNo==65);
        if(workload==1 && (roundNo==50 || roundNo==60) && id%3==0) player.AI_noteWarStatusChange(1,war);
        for(auto c:player.all){
            c->ui.danger=war && !c->id;
            if(workload!=3) c->danger=c->ui.danger?50:0;
        }
        player.AI_doTurnPre();
        if(workload==3 && id==1){
            assert(player.core[0].danger==original);
            if(roundNo==41) assert(emp::EmpireAI::plan(player)->danger==50);
        }
        for(auto c:player.all) c->ui.AI_assignWorkingPlots();
#ifdef ALL_OPTIONS
        checkResearch(id,eventRound(id),war);
#endif
        if(eventRound(id)){
            // doResearch happens between the pre-turn assignments and city turns.
            // Mirror the setHasTech invalidation, including the team's bonus refresh.
            local::AdaptiveCities::TechUnlocks unlocks(4);
            for(auto c:player.all)c->ui.AI_noteTechChange(unlocks,false);
            player.acquire(4);
            player.AI_updateBonusValue();
        }
        for(auto c:player.all){
            auto& city=c->ui;
            city.AI_doTurn();
            city.production();
#ifdef ALL_OPTIONS
            checkCity(id,c->id);
#endif
        }
        player.AI_getVictoryStrategyHash();
    }
    if(phase==2 && (mode&2))player.AI_reviewTurnPolicy();
    if(phase==3)player.AI_doTurnPost();
}
void tick(){
    using namespace batch;
    GC.getGame().verifyDeals(); // doDeals
    TurnBatch::arm(game);
    emp::GC.turn=local::GC.turn=plans::f.turn=100+roundNo;
    emp::GC.start();local::GC.begin();plans::GC.boundary();
#ifdef ALL_OPTIONS
    beginExtra(mode,roundNo,TurnBatch::enabled(),local::AdaptiveCities::option.enabled,
        emp::EmpireAI::enabled,mapwork::TurnIndexes::units,mapwork::TurnIndexes::mapEnabled);
#endif
    lastPhase=0;
    for(int id=0;id<51;id++){
        if(!players[id].alive)continue;
        // setTurnActive(true) for the viewer precedes batch activation.
        if(id==control){scene::activeTurn=true;scene::SceneRedraw::sync();}
        // Model the owner-specific danger grid update inside setTurnActive,
        // before activate(id). A one-round pulse for the second slot.
        if(workload==3 && id==1)dataAI[1].core[0].danger=roundNo==41?50:0;
        TurnBatch::activate(id);
        if(id==control && scene::SceneRedraw::state.sampled){
            scene::SceneRedraw::sync();
            assert(scene::SceneRedraw::state.active==bool((mode&1) && scene::autoplay));
        }
        const bool prepared=TurnBatch::consume(id);
        assert(prepared==bool(mode&2));
        if(!prepared){
            game.verifyDeals();
            for(int step=1;step<=4;++step) dispatch(step,id);
        }
        if(workload==3 && id==1 && alertTick<0 && emp::EmpireAI::plan(dataAI[1])->danger>0) alertTick=roundNo;
        if(prepared && isAI(id))
            for(auto c:dataAI[id].all) c->ui.AI_doContractFloatingDefenders();
        if(id==control){scene::activeTurn=false;scene::SceneRedraw::sync();}
        ++moves;
    }
    // Worker objective in a known city. Successful path/mission are stand-ins.
    // Only count accepted plans, never a simulated cost of a fallback search.
    auto& c=dataAI[1].core[0].ui;
    plans::demand=c.m_iWorkersNeeded;
    plans::f.position=roundNo%5;
    plans::f.danger=c.danger;
    plans::f.filled=(workload==1 && roundNo%9==1);
    plans::f.noJob=(workload==1 && roundNo%11==1);
    bool reuse=plans::AIPlans::enabled && plans::use(plans::AIPlans::WORK_CITY);
    if(reuse){
        ++hits;
        assert(!plans::f.filled && !plans::f.noJob && !plans::f.danger && plans::demand);
    } else if(plans::AIPlans::enabled && !plans::f.filled && !plans::f.noJob && !plans::f.danger){
        plans::unit.AI_recordPlan(plans::AIPlans::WORK_CITY,&plans::tiles[15],2);
    }
#ifdef ALL_OPTIONS
    checkOrders(plans::demand);
    checkMessages(scene::autoplay);
#endif
    scene::CvPlotPaging::UpdatePaging();
    scene::world.updateFlagSymbols();
    TurnBatch::reconcileRoutes();
}
static void test(int flags,int events){
    mode=flags;workload=events;scene::autoplay=events==4;
    batch::TurnBatch::reset();
    emp::EmpireAI::reset();
    local::AdaptiveCities::option.reset();
    batch::control=0;
    batch::bugOption=flags&2;
    batch::scans=0;
    plans::logFile="";plans::AIPlans::reset();
    plans::unit.m_plan.clear();
    plans::f=plans::Fixture();
    plans::f.disabled=!(flags&4);plans::f.owner=1;plans::f.city=2;plans::f.mission=plans::MISSIONAI_BUILD;
    scene::SceneRedraw::state=scene::SceneRedraw::State();
    scene::activeTurn=true;scene::enabled=flags&1;scene::sorts=0;scene::world.calls=0;
    local::GC.checked=flags&8;emp::GC.checked=flags&16;
    defenders=moves=hits=suppressedEconomies=0;
    dataAI=new emp::CvPlayerAI[51];
    for(int i=0;i<51;++i){
        batch::players[i].id=i;batch::players[i].alive=owners[i]>=0;
        nE[i]=nP[i]=nD[i]=nF[i]=0;
        dataAI[i].id=i;
        if(isAI(i)){
            dataAI[i].all.resize(owners[i]);
            for(auto c:dataAI[i].all){c->ui.owner=i; c->x=c->id;}
        }
    }
    mapwork::setup(flags);
    alertTick=-1;
    timerVisits=priorityCalls=0;
    for(roundNo=0;roundNo<120;++roundNo){
        auto start=chrono::steady_clock::now();
        tick();
        const uint64_t mapResult=mapwork::roundWork(roundNo);
        if(!flags)mapResults[roundNo]=mapResult;
        else assert(mapResults[roundNo]==mapResult);
        const int profile=timing<0 ? events : timing;
        const int strides[]={251,47,11,17,17};
        const int sweeps[]={42,84,168};
        const unsigned int stamp=unitwork::roundWork((flags&32)!=0,roundNo,
            strides[profile],timing<0 ? 4 : sweeps[profile]);
        timerVisits+=unitwork::visits;
        priorityCalls+=unitwork::priorities;
        if(events<3){
            const int key=timing<0?events:3;
            if(!flags)expectedUnits[key][roundNo]=stamp;
            else assert(expectedUnits[key][roundNo]==stamp);
        }
        if(timing>=0){
            uint64_t check=0;
            if(timing==1){
                book::run(batch::TurnBatch::enabled(),0,3,0,0);
                check=book::digest;
                book::run(batch::TurnBatch::enabled(),1,0,2,1);
                check=check*31+book::digest;
            } else if(timing==2){
                book::run(batch::TurnBatch::enabled(),1,0,2,902);
                check=book::digest;
            }
            // One ordinary visible paging call on return to the human.
            scene::activeTurn=true;scene::SceneRedraw::sync();
            scene::CvPlotPaging::UpdatePaging();
            double ms=chrono::duration<double,milli>(chrono::steady_clock::now()-start).count();
            if(!flags)baselineDigest[timing][roundNo]=check;
            else assert(check==baselineDigest[timing][roundNo]);
            if(roundNo>=5)samples[timing][flags].push_back(ms);
        }
    }
    scene::autoplay=false;scene::activeTurn=true;scene::SceneRedraw::sync();
    long ranks=0,flips=0,scans=0,commerce=0,diplo=0,religion=0,civics=0,workers=0,choices=0,assigns=0,checks=0,panic=0;
    for(int i=0;i<51;++i){
        int want=owners[i]>=0?120:0;
        assert(nE[i]==want && nP[i]==want && nD[i]==want && nF[i]==want);
        if(!isAI(i))continue;
        auto& p=dataAI[i];
        assert(p.launches==120 && p.commerceSafety==120 && p.military==120);
        commerce+=p.budgets;scans+=p.scans;diplo+=p.diplomacy;religion+=p.religions;civics+=p.civicChecks;
        for(auto c:p.all){
            ranks+=c->ranks;flips+=c->flips;
            workers+=c->ui.estimates;choices+=c->ui.choices;
            assigns+=c->ui.juggles;checks+=c->ui.checks;panic+=c->ui.emergencies;
        }
    }
    assert(checks==340*120 && defenders==checks && panic==checks && moves==42*120);
    assert(scene::sorts==((mode&1)?0:120)+(timing>=0?120:0) && !scene::SceneRedraw::state.pending);
    assert(batch::scans==((mode&2)?480:5160));
    assert((mode&4)?hits>0:hits==0);
    if(workload==4){
        assert(suppressedEconomies==42*120);
        cerr<<"autoplay, limited economies "<<suppressedEconomies<<"/5040, manual End Turn also verified"<<'\n';
    } else if(workload==3){
        cerr<<"danger-grid pulse at round 41, mask "<<flags<<" first observed at "<<alertTick<<'\n';
        assert(alertTick==41);
    } else if(timing<0) cout<<events<<','<<flags<<','<<scene::sorts<<','<<batch::scans<<','<<hits<<','<<assigns<<','<<choices<<','<<workers<<','<<scans<<','<<commerce<<','<<diplo<<','<<religion<<','<<civics<<','<<ranks<<','<<flips<<','<<checks<<','<<defenders<<','<<suppressedEconomies<<','<<timerVisits<<','<<priorityCalls<<','<<mapwork::visits<<'\n';
    delete[] dataAI;
}
int main(int argc,char** argv){
    unitwork::setup();
    for(int i=0;i<13824;i++){scene::tiles[i].x=i%144;scene::tiles[i].y=i/144;}
    for(int i=0;i<20;i++)plans::tiles[i].index=i;
    cout<<"scenario,mask,paging_sorts,deal_scans,worker_plan_hits,juggles,process_reviews,worker_reviews,army_scans,budgets,diplomacy,religion,civics,rank_calls,role_changes,checks,defense,limited_economies,timer_visits,priority_calls,map_candidates\n";
#ifdef GROUPED_OPTIONS
    assert(argc==2);
    const int scenario=atoi(argv[1]);
    assert(scenario>=0 && scenario<3);
    for(int flags:profiles)test(flags,scenario);
    return 0;
#elif defined(ALL_OPTIONS)
    const int all = (1<<13)-1;
    for(int m=0;m<3;++m){
        test(0,m);
        test(127,m);
        test(all,m);
        for(int i=0;i<13;++i)test(all^(1<<i),m);
        // Option 13 alone must also be able to request SCORE and UPDATE.
        test(1<<12,m);
    }
    test(all,3);test(all,4);
    checkTransitions();
    return 0;
#else
    for(int m=0;m<3;m++)for(int f=0;f<128;f++)test(f,m);
    test(29,3);test(31,3);test(61,3);test(63,3);test(127,3);assert(suppressedEconomies==5040);test(127,4);
    if(argc<3)return 0;
    book::setup(argv[1]);
    ofstream out(argv[2]);
    out<<"case,mask,round_ms\n";
    int modes[]={0,31,63,127};
    for(timing=0;timing<3;++timing){
        for(int rep=0;rep<2;++rep)for(int j=0;j<4;++j)test(modes[rep?3-j:j],1);
        for(int flag:modes){
            auto& v=samples[timing][flag];
            for(double x:v)out<<timing<<','<<flag<<','<<x<<'\n';
            sort(v.begin(),v.end());
            cerr<<timing<<" mask "<<flag<<" median "<<(v[114]+v[115])/2.0<<" p95 "<<v[218]<<'\n';
        }
    }
#endif
}
