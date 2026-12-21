#include <iostream>
// Used by review.py --all. One boundary and one sequence of events per round.
namespace SmartPython = rules::SmartPython;
namespace TurnRules = rules::TurnRules;
namespace WorkerJobs = orders::WorkerJobs;
namespace Garrison = orders::Garrison;
namespace Rescue = orders::Rescue;
namespace SmartPath = orders::SmartPath;
namespace SmartPlots = land::SmartPlots;
namespace UnitProgress { void reset(){} }
namespace Refuge { void clear(){} }
namespace CvReachablePlotSet { int resets=0; void ResetWorld(){++resets;} }
namespace Staging { void reset(){} void beginRound(){} }
namespace Assignments { bool enabled=false; void reset(){enabled=false;} void beginRound(bool on){enabled=on;} }
namespace Support {
    static bool enabled=false;
    void reset(){enabled=false;}
    void beginRound(bool on){enabled=on;}
}
static int mode, roundNo;
enum { MAP_EARTH=0, MPOPTION_SIMULTANEOUS_TURNS=1, PYGameModule=2 };
struct CvGame {
    int blocked=0;
    bool isFinalInitialized()const{return blocked!=1;}
    bool isGameMultiPlayer()const{return blocked==2;}
    bool isMPOption(int)const{return blocked==3;}
    bool isSimultaneousTeamTurns()const{return blocked==4;}
    int getCurrentMap()const{return blocked==5;}
    int getGameTurn(){return roundNo;}
    bool isInAdvancedStart()const{return blocked==7;}
    bool GetWorldBuilderMode()const{return blocked==6;}
} game;
static CvGame* gDLL=&game;
static int reads, singleReads, fallbackMode;
namespace Cy {
    bool call_optional(int,const char* name,int& value){
        assert(!strcmp(name,"performancePlayerMask"));
        ++reads;
        value=fallbackMode==2 ? -1 : fallbackMode==3 ? 8192 : mode&0xffc;
        return fallbackMode!=1;
    }
}
static bool getBugOptionBOOL(const char* name,bool fallback){
    assert(fallback);
    const char* keys[]={"PersistentAIPlans","AdaptiveCityManagement","AdaptiveEmpireManagement",
        "SmartUnitProcessing","SmartMapProcessing","SmartWorkerManagement","SmartPathfinding",
        "SmartGarrisonManagement","SmartTransportManagement","SmartPlotProcessing","SmartPythonProcessing"};
    ++singleReads;
    for(int i=0;i<11;i++)if("MainInterface__"+std::string(keys[i])==name)return mode&(4<<i);
    assert(false);
    return fallback;
}

// The main driver exercises these schedulers. Mirror their sampled switches
// here to test the complete production boundary with the real order boards.
namespace TurnBatch { void arm(const CvGame&){} }
namespace AIPlans { bool enabled; void beginRound(int,bool on){enabled=on;} }
namespace AdaptiveCities {
    struct Switch {void beginRound(bool on){rules::AdaptiveCities::option.enabled=on;}} option;
}
namespace EmpireAI {
    bool enabled;
    void beginRound(int,bool on){rules::EmpireAI::enabled=enabled=on;}
}
namespace UnitWork { void clear(){} }
namespace TurnRoster { void beginRound(){} void reset(){} }
namespace SmartUnits {
    bool enabled;
    void reset(){enabled=false;}
    void beginRound(bool on){enabled=on;}
}
namespace land { namespace TurnIndexes {
    void beginRound(bool u,bool s,bool m){units=u;sites=s;mapEnabled=m;}
    void reset(){dropMap();beginRound(false,false,false);}
} }
namespace TurnIndexes = land::TurnIndexes;
namespace Dispatch = orders::Dispatch;
#include "PerformanceOptions.h"
#include "PerformanceOptions.inl"

static void checkSwitches(){
    using namespace PerformanceOptions;
    for(int test=0;test<4;test++){
        fallbackMode=test;
        for(mode=0;mode<8192;mode++){
            reads=singleReads=0;
            beginWorld(game);
            beginPlayers(game);
            assert(reads==1 && singleReads==(test?11:1));
            const int sampled=4*AIPlans::enabled+8*rules::AdaptiveCities::option.enabled+
                16*EmpireAI::enabled+32*SmartUnits::enabled+64*TurnIndexes::mapEnabled+
                128*WorkerJobs::enabled+256*SmartPath::enabled+512*Garrison::enabled+
                1024*Rescue::enabled+2048*SmartPlots::enabled+4096*SmartPython::enabled;
            assert(sampled==(mode&~3));
            assert(Support::enabled==((mode&1664)==1664));
            assert(Assignments::enabled==Support::enabled);
        }
    }
    fallbackMode=0;
    mode=8191;
    for(int i=1;i<=7;i++){
        game.blocked=i;
        reads=singleReads=0;
        beginWorld(game);beginPlayers(game);
        assert(!mapActive() && !SmartPython::enabled && !singleReads);
        assert(reads==(i==5));
        assert(AIPlans::enabled==(i==5) && EmpireAI::enabled==(i==5)
            && rules::AdaptiveCities::option.enabled==(i==5));
    }
    game.blocked=0;
    beginWorld(game);beginPlayers(game);
    assert(mapActive());
    const int resets=CvReachablePlotSet::resets;
    resetMap();assert(!Support::enabled);SmartPython::reset();
    assert(CvReachablePlotSet::resets==resets+1);
    assert(!mapActive());
    std::cerr<<"PASS 8192 profiles, three fallback paths, seven exclusions and reset\n";
}

namespace orders {
static CvUnitAI boat,worker,guard,nearby;
static void init(){
    Dispatch::reset();WorkerJobs::reset();Rescue::reset();SmartPath::reset();Garrison::reset();
    for(int i=0;i<48;i++){
        p[i]=CvPlot();p[i].id=i;p[i].owner=-1;
        if(i)p[i].links.push_back(p+i-1);
        if(i<47)p[i].links.push_back(p+i+1);
    }
    // Coast at 0, two seas connected by a port at 2, land bridge via tunnel at 8.
    p[1].sea=p[3].sea=p[8].sea=true;
    p[6].owner=p[7].owner=p[9].owner=1;
    p[10].city=cities+1;p[10].owner=1;
    CvUnit* heads[]={&passenger,&boat,&worker,&guard,&nearby};
    GC.fleet.clear();
    for(int i=0;i<5;i++){
        groups[i]=CvSelectionGroup();groups[i].id=i;
        groups[i].members={heads[i]};GC.fleet.push_back(groups+i);
        heads[i]->id=i;heads[i]->land=i!=1;
    }
    boat.tile=3;boat.role=UNITAI_ASSAULT_SEA;
    guard.tile=4;guard.role=UNITAI_CITY_DEFENSE;
    worker.tile=4;nearby.tile=5;worker.role=nearby.role=3;
}
}

static std::vector<int> reference[120];
static bool changingProfiles=false;
static void checkPlots(){
    using namespace land;
    if(!roundNo)GC.random.seed(719);
    rolls.clear();
    // A forest changes before the map turn. The control replays the same
    // deterministic effect, including its random draw, through the old API.
    auto& tile=tiles[(roundNo*81)%N];
    tile.setFeatureType(1);
    if(SmartPython::enabled){
        WorldCycles::Woods woods={0,1,2,1,2,3,4,5,6};
        assert(!woods.visit(tile));
    }else{
        tile.setFeatureType(-1);
        if(GC.getSorenRandNum(3,"new forest")){
            if(tile.canHaveFeature(6) && !GC.getSorenRandNum(10,"Bamboo"))tile.setFeatureType(6);
            else if(tile.canHaveFeature(2))tile.setFeatureType(2);
        }
    }
    TurnIndexes::Plots work(SmartPlots::turnMask(N),N);
    for(int i=work.next(0);i<N;i=work.next(i+1))tiles[i].doTurn();
    std::vector<int> trace=rolls;
    for(const auto& q:tiles)trace.insert(trace.end(),{q.owner,q.duration,q.feature,q.bonus,q.imp});
    if(!mode && !changingProfiles)reference[roundNo]=trace;
    else assert(reference[roundNo]==trace);
}

void checkCaches(int turn, bool cities, bool empire, bool units, bool map, bool changing);

void beginExtra(int flags,int turn,bool batch,bool cities,bool empire,bool units,bool map){
    static bool checked=false;
    if(!checked){checkSwitches();checked=true;}
    mode=flags;roundNo=turn;
    if(!turn){
        orders::init();land::init();SmartPython::reset();
        land::TurnIndexes::units=land::TurnIndexes::mapEnabled=land::TurnIndexes::sites=false;
        for(int i=0;i<51;i++)rules::players[i].id=rules::teams[i].id=i;
    }
    orders::GC.turn=turn;
    rules::TurnBatch::active=batch;
    // BeginGameTurn runs with the previous round's plot index. The rest
    // of the options arm after map processing, before the next player.
    PerformanceOptions::beginWorld(game);
    checkPlots();
    PerformanceOptions::beginPlayers(game);
    assert(cities==rules::AdaptiveCities::option.enabled && empire==EmpireAI::enabled);
    assert(units==TurnIndexes::units && map==TurnIndexes::mapEnabled);
    assert(batch==bool(flags&2) && cities==bool(flags&8) && empire==bool(flags&16));
    assert(units==bool(flags&32) && map==bool(flags&64));
    assert(WorkerJobs::enabled==bool(flags&128) && SmartPath::enabled==bool(flags&256));
    assert(Support::enabled==bool((flags&1664)==1664));
    assert(Garrison::enabled==bool(flags&512) && Rescue::enabled==bool(flags&1024));
    assert(SmartPlots::enabled==bool(flags&2048) && SmartPython::enabled==bool(flags&4096));
    const int expected=(flags&128?1:0)|(flags&8?2:0)|(flags&(16|4096)?4:0)|(flags&(2|4096)?8:0);
    assert(TurnRules::flags==expected);
    checkCaches(turn,cities,empire,units,map,changingProfiles);
}

void checkResearch(int id,bool discovery,bool war){
    using namespace rules;
    auto& player=players[id];
    known=!discovery;
    const bool link=!war && (roundNo+id)%7!=0;
    if(connected!=link){connected=link;SmartPython::dirtyTrade();}
    if(discovery)SmartPython::dirtyScores();
    const int flags=TurnRules::flags;
    TurnRules::flags=0;
    player.doResearch();
    const int base=progress, turns=player.getResearchTurnsLeftTimes100(1,true);
    TurnRules::flags=flags;
    calls=0;
    player.doResearch();
    assert(progress==base && player.getResearchTurnsLeftTimes100(1,true)==turns);
    if(flags & TurnRules::SCORE)assert(calls==0);
}

void checkCity(int owner,int id){
    rules::CvCity city;
    city.owner=owner;
    city.wonder=(id+roundNo)%11==0;
    assert(SmartPython::cityNeedsEvent(city)==(!SmartPython::enabled || city.wonder || owner==5 || owner==6));
}

void checkOrders(int workerDemand){
    using namespace orders;
    const bool port=(roundNo/7)%2, tunnel=(roundNo/3)%2, hostile=roundNo%5==0;
    const bool topology=(p[2].city!=NULL)!=port || p[8].tunnel!=tunnel;
    p[2].city=port?cities:NULL;
    p[8].tunnel=tunnel;
    p[7].owner=hostile?2:1;
    teams[1].enemy[2]=hostile;
    if(topology){
        SmartPath::topologyChanged();Rescue::changed();Garrison::changed(p[2]);
    }
    if(roundNo%5<=1){
        SmartPath::diplomacyChanged();SmartPath::bordersChanged();WorkerJobs::changed(p[7]);
    }
    groups[1].mission=NULL;groups[3].target=NULL;
    if(WorkerJobs::use(worker)){
        assert(workerDemand>0);
        WorkerJobs::List jobs(worker,WorkerJobs::ROAD);
        std::set<int> actual;
        for(int id=jobs.next();id>=0;id=jobs.next())assert(actual.insert(id).second);
        std::set<int> expected={6};
        if(!hostile)expected.insert(7);
        if(!SmartPath::enabled || (tunnel && !hostile)){expected.insert(9);expected.insert(10);}
        assert(actual==expected);
        if(roundNo%2==0){
            assert(Dispatch::defer(worker,p[6],Dispatch::WORK,0,4));
            assert(Dispatch::preferred(nearby,Dispatch::WORK)==6);
        }
    }
    if(Garrison::use(guard)){
        groups[3].chosen=&guard;
        bool found=guard.AI_fillGarrison(false,false,10);
        assert(found==(!SmartPath::enabled || tunnel));
        if(found)assert(groups[3].target==p+10);
    }
    if(Rescue::use(boat)){
        assert(Rescue::post(passenger));
        const bool found=boat.AI_answerRescue(-1,5);
        assert(found==(!SmartPath::enabled || port));
        if(found)assert(Rescue::pickupPlot(groups[1],passenger)==p+1);
    }
}

// Exercise the message path while redraw suppression is active, including
// the player's own messages and an event handler registered mid-round.
void checkMessages(bool autoplay){
    using namespace rules;
    GC.autoplay=autoplay;
    sent=fallback=0;
    message(5);
    message(1);
    message(1,true);
    if(!SmartPython::enabled)assert(!sent && fallback==3);
    else if(autoplay)assert(sent==2 && fallback==1);
    else assert(sent==2 && !fallback);
    if(roundNo%11==0){
        SmartPython::invalidate();
        int previous=fallback;
        message(5);
        assert(fallback==previous+1 && SmartPython::cityNeedsEvent(CvCity()));
    }
}

// Keep the same plots and task boards while options are switched between turns.
// Use the last all-off run as the independent reference even on disabled turns.
void checkTransitions(){
    const int all=8191;
    const int profiles[]={all,all^1664,all^256,0,4096,2048,64,64|2048,1664,1664|256,
                          all^32,all^4096,all,all^24,0,all};
    changingProfiles=true;
    for(int turn=0;turn<120;++turn){
        if(turn && turn%17==0){
            PerformanceOptions::resetMap();
            SmartPython::reset();
            assert(!PerformanceOptions::mapActive() && !SmartPython::enabled);
            assert(Dispatch::preferred(orders::nearby,Dispatch::WORK)==-1);
            assert(Rescue::requests[1].empty());
            assert(!Support::enabled && !Assignments::enabled);
        }
        const int flags=profiles[turn%(sizeof(profiles)/sizeof(*profiles))];
        beginExtra(flags,turn,flags&2,flags&8,flags&16,flags&32,flags&64);
        checkResearch(1,turn%5==0,turn%7==0);
        checkCity(1,turn);
        checkOrders(2);
        checkMessages(turn%2==0);
    }
    changingProfiles=false;
    std::cerr<<"PASS 120 rounds with changing profiles and seven map cache resets\n";
}
