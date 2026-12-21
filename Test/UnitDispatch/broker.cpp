// The real broker matches and mutates these synthetic advertisers.
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include <map>
#include <vector>
namespace bst { struct noncopyable {}; }
#include "CitySupportPolicy.h"
struct CvUnitSelectionCriteria { int m_eProperty; };
struct CvCity {
    int getOwner()const{return 0;}
    int happyLevel()const{return 0;}
    int unhappyLevel()const{return 0;}
    int AI_minDefenders()const{return 0;}
    bool AI_isDanger()const{return false;}
};
typedef int PlayerTypes, UnitAITypes, UnitTypes, UnitValueFlags;
const int MAX_INT=INT_MAX;
enum { NO_PLAYER=-1, NO_UNITAI=-1, MOVE_SAFE_TERRITORY=1, MOVE_AVOID_ENEMY_UNITS=2,
       UNITVALUE_FLAGS_DEFENSIVE=1, UNITVALUE_FLAGS_OFFENSIVE=2, UNITVALUE_FLAGS_ALL=3 };
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define FAssert(x)
#define logContractBroker(...)
#define OutputDebugString(...)
#define GET_PLAYER(i) GC
struct CvPlot {
    const CvCity* getPlotCity()const{return nullptr;}
    int getNumDefenders(int)const{return 0;}
    int id=0;
    int getX()const{return id;}
    int getY()const{return 0;}
} plots[256];
#include "broker.h"
static int visits, builds, paths, processed;
static CvContractBroker broker;
static std::vector<int> order;
static bool mutate=false;
static void add(int i);
struct CvSelectionGroup {
    CvUnit* head;
    CvUnit* getHeadUnit()const{return head;}
};
struct CvUnit {
    int id=0,role=0;
    CvSelectionGroup group;
    CvPlot* pos=nullptr;
    bool isMilitaryHappiness()const{return false;}
    bool canDefend()const{return false;}
    bool isAutomated()const{return false;}
    int getID()const{return id;}
    int getX()const{return pos->id;}
    int getY()const{return 0;}
    const CvSelectionGroup* getGroup()const{return &group;}
    CvSelectionGroup* getGroup(){return &group;}
    CvPlot* plot()const{return pos;}
    bool atPlot(CvPlot* p)const{return pos==p;}
    int AI_getUnitAIType()const{return role;}
    int AI_genericUnitValueTimes100(int)const{return 100;}
    bool meetsUnitSelectionCriteria(const CvUnitSelectionCriteria*)const{return true;}
    bool generatePath(CvPlot* p,int,bool,int*,int)const{++paths;return p->id<200;}
    void processContracts(){
        ++processed;
        order.push_back(id);
        if(!mutate)broker.internalRemoveUnit(id);
        else if(id==1){
            broker.internalRemoveUnit(0);
            broker.internalRemoveUnit(3);
            add(5);
            broker.postProcessUnitsLookingForWork();
        }
    }
} units[256];
struct Engine {
    int getHappyPerMilitaryUnit()const{return 0;}
    CvUnit* getUnit(int id){return id>=0 && id<256 ? units+id : nullptr;}
    Engine& getMap(){return *this;}
    int plotNum(int x,int){return x;}
    CvPlot* plot(int x,int){return plots+x;}
} GC;
// These dispatch workloads have no city plots. CitySupport tests the city matcher.
static int citySupportRange(const CvPlot* p,int,int,int,const CvUnitSelectionCriteria&){
    assert(!p->getPlotCity());
    return 0;
}
namespace Support {
    bool enabled;
    bool use(int){return enabled;}
    bool canSupply(const CvUnit&,const CvPlot&,int){assert(false);return false;}
}
namespace SmartPath {
    bool enabled;
    bool use(const CvUnit&){return enabled;}
    bool connected(const CvSelectionGroup&,const CvPlot& p){return p.id<200;}
}
int applyDistanceScoringFactor(int v,const CvPlot* a,const CvPlot* b,int){
    return v/(1+std::abs(a->id-b->id));
}
namespace PeacekeepingMissions { bool enabled(){return false;} }
namespace TransportOrders {bool committed(const CvUnit*){return false;}}
#include "broker.inc"

static void add(int i){
    advertisingUnit ad={};
    ad.iUnitId=i;
    ad.iContractedWorkRequest=ad.iMatchedToRequestSeqThisPlot=ad.iMatchedToRequestSeqAnyPlot=-1;
    broker.m_advertisingUnits.push_back(ad);
}
static void request(int x,int role,int strength=-1,int target=-1){
    workRequest r={};
    r.iAtX=x;r.eAIType=role;r.iUnitId=target;r.iPriority=150;
    r.iRequiredStrengthTimes100=strength;
    r.iWorkRequestId=++broker.m_iNextWorkRequestId;
    r.iMaxPath=MAX_INT;
    broker.m_workRequests.insert(broker.m_workRequests.begin(),r);
}
static int match(int i,bool local=false){
    int x=-1,y=-1; CvUnit* join=nullptr;
    return broker.makeContract(units+i,x,y,join,local) ? x : -1;
}
static unsigned run(int mode){
    Support::enabled=mode&1;SmartPath::enabled=mode&2;
    broker.reset();
    for(int i=0;i<256;++i){
        plots[i].id=i; units[i].id=i; units[i].pos=plots+i; units[i].group.head=units+i;
        units[i].role=i%4;
    }
    visits=builds=paths=0;
    for(int i=0;i<100;++i)add(i);
    for(int i=0;i<50;++i)request(200+i,i%4);
    for(int i=0;i<100;++i)assert(match(i)<0);
    if(mode==3)std::printf("pairs %d\nindex %d\npaths %d\n",visits,builds,paths);
    visits=builds=0;
    assert(match(0,true)<0);
    if(mode==3)std::printf("local %d\nlocal_index %d\n",visits,builds);
    request(1,1);
    assert(match(1,true)==1);
    request(100,0);
    add(100);
    assert(match(100,true)==100);
    request(101,1);
    assert(match(0,true)<0);
    broker.internalRemoveUnit(30);
    add(101);
    assert(match(101,true)==101);
    // New high-priority offers and partial fills must preserve ties.
    broker.reset();
    for(int i=0;i<32;++i)add(i);
    units[0].pos=plots+39;units[1].pos=plots+41;
    request(40,-1,200);
    assert(match(0)==40 && match(1)==40);
    request(41,3,-1,219);
    units[219].group.head=units+1;
    assert(match(3)<0 && broker.m_workRequests.front().bFulfilled);
    // A join target can disappear without an intervening new offer.
    request(218,3,-1,218);
    match(3);assert(!broker.m_workRequests.front().bFulfilled);
    units[218].group.head=units+1;
    match(3);assert(broker.m_workRequests.front().bFulfilled);
    unsigned digest=0;
    for(int i=0;i<96;++i){
        if(i%3==0)request((i*13)%90,i%5-1,i%2?200:-1);
        if(i%4==0)broker.internalRemoveUnit(i/4);
        add(i+32);
        const int result=match(i+32,i%2);
        digest=digest*31+result;
        for(auto& ad:broker.m_advertisingUnits)digest=digest*33+ad.iContractedWorkRequest;
    }
    return digest;
}
int main(){
    unsigned ref=run(0);
    for(int i=1;i<=3;++i)assert(run(i)==ref);
    std::printf("assignments %u\n",ref);
    // A reachable contract still needs exact validation. Equal distance
    // scores must not displace the first eligible advertiser.
    broker.reset();add(0);add(1);request(40,-1);paths=0;
    assert(match(0)==40 && match(1)<0 && paths>0);
    std::printf("tie_paths %d\n",paths);
    broker.reset();
    for(int i=0;i<10;++i)add(i);
    broker.postProcessUnitsLookingForWork();
    std::printf("processed %d\n",processed);
#ifdef CURRENT
    assert((order==std::vector<int>{0,1,2,3,4,5,6,7,8,9}));
    order.clear();mutate=true;broker.reset();
    for(int i=0;i<5;++i)add(i);
    broker.postProcessUnitsLookingForWork();
    assert((order==std::vector<int>{0,1,2,4}));
    order.clear();broker.internalRemoveUnit(1);
    broker.postProcessUnitsLookingForWork();
    assert((order==std::vector<int>{2,4,5}));
#endif
}
