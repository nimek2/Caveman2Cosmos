// Used by review.py --all. One boundary and one sequence of events per round.
namespace SmartPython = rules::SmartPython;
namespace TurnRules = rules::TurnRules;
namespace WorkerJobs = orders::WorkerJobs;
namespace Garrison = orders::Garrison;
namespace Rescue = orders::Rescue;
namespace SmartPath = orders::SmartPath;
namespace SmartPlots = land::SmartPlots;
static int mode, roundNo;
enum { MAP_EARTH=0, MPOPTION_SIMULTANEOUS_TURNS=1 };
static bool isFinalInitialized(){return true;}
static bool isGameMultiPlayer(){return false;}
static bool isMPOption(int){return false;}
static bool isSimultaneousTeamTurns(){return false;}
static int getCurrentMap(){return MAP_EARTH;}
static int getGameTurn(){return roundNo;}
static bool isInAdvancedStart(){return false;}
struct Interface {bool GetWorldBuilderMode(){return false;}} dll;
static Interface* gDLL=&dll;
static bool getBugOptionBOOL(const char* name,bool fallback){
    const char* keys[]={"SmartWorkerManagement","SmartPathfinding","SmartGarrisonManagement",
        "SmartTransportManagement","SmartPlotProcessing","SmartPythonProcessing"};
    for(int i=0;i<6;i++)if("MainInterface__"+std::string(keys[i])==name)return mode&(128<<i);
    assert(false);
    return fallback;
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
    if(!mode)reference[roundNo]=trace;
    else assert(reference[roundNo]==trace);
}

void beginExtra(int flags,int turn,bool batch,bool cities,bool empire,bool units,bool map){
    mode=flags;roundNo=turn;
    if(!turn){
        orders::init();land::init();SmartPython::reset();
        land::TurnIndexes::units=land::TurnIndexes::mapEnabled=land::TurnIndexes::sites=false;
        for(int i=0;i<51;i++)rules::players[i].id=rules::teams[i].id=i;
    }
    orders::GC.turn=turn;
    rules::TurnBatch::active=batch;
    rules::AdaptiveCities::option.enabled=cities;
    rules::EmpireAI::enabled=empire;
    // BeginGameTurn runs with the previous round's plot index. The rest
    // of the options arm after map processing, before the next player.
#include "SmartPython.inc"
    checkPlots();
    land::TurnIndexes::units=units;land::TurnIndexes::mapEnabled=map;land::TurnIndexes::sites=empire;
    orders::Dispatch::beginRound();
#include "WorkerJobs.inc"
#include "Rescue.inc"
#include "Garrison.inc"
#include "SmartPath.inc"
#include "SmartPlots.inc"
    TurnRules::beginRound();
    assert(batch==bool(flags&2) && cities==bool(flags&8) && empire==bool(flags&16));
    assert(units==bool(flags&32) && map==bool(flags&64));
    assert(WorkerJobs::enabled==bool(flags&128) && SmartPath::enabled==bool(flags&256));
    assert(Garrison::enabled==bool(flags&512) && Rescue::enabled==bool(flags&1024));
    assert(SmartPlots::enabled==bool(flags&2048) && SmartPython::enabled==bool(flags&4096));
    const int expected=(flags&128?1:0)|(flags&8?2:0)|(flags&(16|4096)?4:0)|(flags&(2|4096)?8:0);
    assert(TurnRules::flags==expected);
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
