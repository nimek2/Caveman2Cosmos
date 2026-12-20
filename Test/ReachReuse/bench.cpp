#include "world.h"
#include <random>
#include "reachable.inc"
using Set=CvReachablePlotSet;
static CvSelectionGroup army[64];
static UnitWork::Totals totals;
static unsigned digest=0;
static long long timer(){return 0;}
static void mix(unsigned n){digest=digest*16777619u+n;}

static void setup(bool diagonal) {
    Set::ClearCache();
    TravelCache::reset();
    TurnIndexes::sectors.reset(W,H,MAX_TEAMS,true,true);
    SmartUnits::enabled=SmartPath::enabled=TurnIndexes::mapEnabled=true;
    GC.zoc=GC.open=false;
    for(int i=0;i<W*H;++i){
        auto& t=tiles[i];t=CvPlot();t.id=i;
        for(int dx=-1;dx<=1;++dx)for(int dy=-1;dy<=1;++dy){
            if((!dx && !dy) || (!diagonal && dx && dy))continue;
            t.neighbors.push_back(tiles+(t.getY()+dy+H)%H*W+(t.getX()+dx+W)%W);
        }
    }
    tiles[0].occupants=64;
    for(auto& g:army){g=CvSelectionGroup();g.origin=tiles;}
}

static void profile() {
    setup(false);
    long long us[7];
    for(auto& sample:us){
        TravelCache::reset();
        totals=UnitWork::Totals();edges=0;
        const auto start=std::chrono::steady_clock::now();
        for(int i=0;i<1024;++i){
            auto& g=army[i%64];
            UnitWork::Frame frame(&totals,&g.head,true,timer);
            Set::ClearCache();
            Set result(&g,0,10);
            assert(result.find(tiles+10)!=result.end() && result.find(tiles+11)==result.end());
            assert(!result.find(tiles+1).getOpaqueInfo(ACTIVITY_ID_EXPLORE));
            result.find(tiles+1).setOpaqueInfo(ACTIVITY_ID_EXPLORE,1);
            Set again(&g,0,10);
            assert(again.find(tiles+1).getOpaqueInfo(ACTIVITY_ID_EXPLORE)==1);
        }
        sample=std::chrono::duration_cast<std::chrono::microseconds>(
            std::chrono::steady_clock::now()-start).count();
    }
    std::sort(us,us+7);
    std::printf("edges %d\nhits %d\nmedian_us %lld\n",edges,totals.reachHits,us[3]);
#ifndef BASELINE
    assert(totals.reachHits==1023 && totals.reachSaved==1023*220);
#endif
}

// 256 stacks of four, or 1,024 different origins. Include a friendly
// departure and a newly occupied destination between two decisions.
static void mobile(bool mixed) {
    setup(true);
    long long us[7];
    for(auto& sample:us){
        TravelCache::reset();totals=UnitWork::Totals();edges=0;
        for(auto& p:tiles)p.occupants=0;
        const auto start=std::chrono::steady_clock::now();
        for(int i=0;i<1024;++i){
            auto& g=army[i%64];
            int id=((mixed?i/4:i)*73)%(W*H);
            g.origin=tiles+id;
            g.origin->occupants=mixed?4-i%4:1;
            TurnIndexes::localChange(*g.origin);
            UnitWork::Frame frame(&totals,&g.head,true,timer);
            Set::ClearCache();
            Set result(&g,0,6);
            assert(result.find(g.origin)!=result.end());
            auto& to=*g.origin->neighbors[i%4];
            ++to.occupants;TurnIndexes::localChange(to);
        }
        sample=std::chrono::duration_cast<std::chrono::microseconds>(
            std::chrono::steady_clock::now()-start).count();
    }
    std::sort(us,us+7);
    const char* name=mixed?"mixed":"cold";
    std::printf("%s_edges %d\n%s_hits %d\n%s_us %lld\n",name,edges,name,totals.reachHits,name,us[3]);
#ifndef BASELINE
    assert(totals.reachHits==(mixed?768:0));
#endif
}

// Inspect the full backing maps, including the frontier and iteration order.
static int queries;
static void check(CvSelectionGroup& g,int range=10,int flags=0,int limit=-1){
    Set::ClearCache();
    UnitWork::Frame frame(&totals,&g.head,true,timer);
    Set cached(&g,flags,range,true,limit), fresh(&g,flags,range,false,limit);
    auto& a=*cached.m_proxyTo->m_reachablePlots;
    auto& b=*fresh.m_reachablePlots;
    assert(a.size()==b.size());
    auto j=b.begin();
    for(auto& i:a){
        assert(i.first==j->first && i.second.iStepDistance==j->second.iStepDistance);
        assert(i.second.iOutsideOwnedDistance==j->second.iOutsideOwnedDistance);
        assert(i.second.bCanExpand==j->second.bCanExpand);
        for(int k=0;k<NUM_ACTIVITY_IDS;++k)assert(!cached.find(i.first).getOpaqueInfo(k));
        ++j;
    }
    for(auto& t:tiles){
        auto it=a.find(&t);
        if(it==a.end())continue;
        mix(t.id);mix(it->second.iStepDistance);mix(it->second.iOutsideOwnedDistance);mix(it->second.bCanExpand);
    }
    for(int k=0;k<NUM_ACTIVITY_IDS;++k)cached.find(g.plot()).setOpaqueInfo(k,10+k);
    ++queries;
}

#ifndef BASELINE
static void snapshots(){
    setup(false);
    auto& a=army[0];
    auto& b=army[1];
    UnitWork::Frame first(&totals,&a.head,true,timer);
    Set original(&a,0,4);
    original.find(tiles+1).setOpaqueInfo(ACTIVITY_ID_PILLAGE,17);
    {
        UnitWork::Frame next(&totals,&b.head,true,timer);
        Set other(&b,0,4);
        if(!ReachReuse::verify())assert(other.m_proxyTo->m_reachablePlots==original.m_proxyTo->m_reachablePlots);
        assert(!other.find(tiles+1).getOpaqueInfo(ACTIVITY_ID_PILLAGE));
        other.find(tiles+1).setOpaqueInfo(ACTIVITY_ID_PILLAGE,8);
        other.Populate(8);
        assert(other.find(tiles+1).getOpaqueInfo(ACTIVITY_ID_PILLAGE)==8);
        assert(original.find(tiles+1).getOpaqueInfo(ACTIVITY_ID_PILLAGE)==17);
        assert(original.find(tiles+5)==original.end() && other.find(tiles+5)!=other.end());
        Set::ResetWorld();
        assert(!ReachReuse::retained && other.find(tiles+8)!=other.end());
    }
    assert(original.find(tiles+1).getOpaqueInfo(ACTIVITY_ID_PILLAGE)==17);
}
#endif

int main(){
#ifndef BASELINE
    snapshots();
#endif
    profile();
    mobile(false);mobile(true);
    setup(true);
    totals=UnitWork::Totals();
    auto& a=army[0];auto& b=army[1];
    check(a);check(b);
    // An unrelated edit may not evict a local result. Across the wrapped
    // seam a change 10 tiles away must be detected even with partial sectors.
    TravelCache::changed(tiles[W*17+22]);check(a);
#ifndef BASELINE
    assert(totals.reachHits==2);
#endif
    tiles[W-10].blocked=true;TravelCache::changed(tiles[W-10]);check(b);
#ifndef BASELINE
    assert(totals.reachBuilds==2);
#endif
    tiles[W-10].blocked=false;TravelCache::changed(tiles[W-10]);check(b);
    auto& p=tiles[W*H-1];
    p.enemy=true;p.occupants=1;TurnIndexes::localChange(p);check(a);
    p.enemy=false;check(b);
    p.occupants=0;TurnIndexes::localChange(p);check(a);
    p.revealed=false;TurnIndexes::localChange(p,1);check(b);
    p.revealed=true;TurnIndexes::localChange(p,1);check(a);
    p.team=2;TravelCache::changed(p);check(a);
    GC.open=true;TravelCache::diplomacy();check(b);
    GC.open=false;check(a); // foreign entry rules always tested live
    p.team=NO_TEAM;p.peak=true;TravelCache::changed(p);check(b);
    p.leader=true;check(a);p.leader=false;check(b);
    b.head.climb=true;check(b);check(a); // deliberate movement hash collision
    b.head.climb=false;b.head.role=7;check(b);b.head.role=a.head.role;
    TravelCache::teamChanged(1);check(b);
    // A ship with the same mock type and hash needs its own domain.
    b.head.domain=DOMAIN_SEA;check(b);check(b);
    b.head.domain=DOMAIN_LAND;check(a);
    // Border limits and flags must remain independent across cache hits.
    for(int limit=-1;limit<=4;++limit){
        check(a,12,MOVE_OUR_TERRITORY,limit);
        check(b,12,MOVE_OUR_TERRITORY,limit);
    }
    for(int mask=0;mask<8;++mask){
        SmartUnits::enabled=mask&1;TurnIndexes::mapEnabled=mask&2;SmartPath::enabled=mask&4;
        int hits=totals.reachHits;
        check(a);check(b);
        if(mask!=7)assert(totals.reachHits==hits);
    }
    int hits=totals.reachHits;
    b.head.cargo=true;check(b);b.head.cargo=false;
    b.members=2;check(b);b.members=1;
    b.head.automated=true;check(b);b.head.automated=false;
    GC.zoc=true;check(b);GC.zoc=false;
    check(a,13);check(a,MAX_INT);check(a,10,MOVE_WITH_CAUTION);
    assert(totals.reachHits==hits);

    // A checkerboard has many rejected approaches. A trace larger than
    // the storage cap must never serve a prefix as a complete result.
    setup(true);
    a.origin=b.origin=tiles+W*16+16;
    a.origin->occupants=2;
    for(auto& t:tiles)t.blocked=(t.getX()+t.getY())%2;
    hits=totals.reachHits;
    check(a,12);check(b,12);
    assert(totals.reachHits==hits);
    // A map reset can recycle every plot index with a different layout.
    setup(true);check(a,10);check(b,10);
    setup(true);tiles[1].blocked=true;check(b,10);
    std::mt19937 random(359);
    for(int i=0;i<512;++i){
        CvPlot& q=tiles[random()%(W*H)];
        switch(random()%7){
            case 0:q.blocked=!q.blocked;TravelCache::changed(q);break;
            case 1:q.revealed=!q.revealed;TurnIndexes::localChange(q,1);break;
            case 2:q.occupants=!q.occupants;q.enemy=q.occupants;TurnIndexes::localChange(q);break;
            case 3:q.team=q.team<0?2:NO_TEAM;TravelCache::changed(q);break;
            case 4:GC.open=!GC.open;TravelCache::diplomacy();break;
            case 5:q.peak=!q.peak;TravelCache::changed(q);break;
            default:TravelCache::teamChanged(1);break;
        }
        a.origin=b.origin=tiles+random()%(W*H);
        a.origin->occupants=2;TurnIndexes::localChange(*a.origin);
        int radius=random()%12+1, flags=(random()&1)?MOVE_OUR_TERRITORY:0, limit=int(random()%6)-1;
        check(a,radius,flags,limit);check(b,radius,flags,limit);
    }
    Set::ClearCache();
    std::printf("queries %d\ndigest %u\nverified %d\nmismatch %d\n",queries,digest,totals.reachVerified,totals.reachMismatch);
    assert(!totals.reachMismatch);
#ifndef BASELINE
    assert(totals.reachHits>=512);
    if(getenv("C2C_REACH_VERIFY"))assert(totals.reachVerified==totals.reachHits);
    size_t bytes=sizeof(ReachReuse::entries)+sizeof(ReachReuse::recent);
    for(auto& e:ReachReuse::entries)bytes+=e.steps.capacity()*sizeof(ReachReuse::Step);
    size_t nodes=0;
    for(auto& e:ReachReuse::entries)if(e.plots)nodes+=e.plots->size();
    assert(nodes==ReachReuse::retained && nodes<=ReachReuse::MAX_PLOTS);
    std::printf("retained_plots %zu\n",nodes);
    assert(bytes<=1024*1024);
    std::printf("bytes %zu\n",bytes);
#endif
}
