// Exercise the production listings, offers, role filters and reservations.
namespace assignment_tests {
using namespace Assignments;
enum { FLEET=100, SHIP, TROOP, PLANE, ROCKET, MISSIONARY, MERCHANT };
static void broker(){
    start();
    CvUnitSelectionCriteria a,b;
    assert(sameSpecialty(a,b));
    b.m_eVisibility=0;assert(!sameSpecialty(a,b));
    a.m_eVisibility=1;assert(!sameSpecialty(a,b));
    a=b;assert(sameSpecialty(a,b));
    workRequest wr={42,UNITAI_SEE_INVISIBLE,0,a};
    assert(sameRequest(wr,42,UNITAI_SEE_INVISIBLE,0,a));
    assert(!sameRequest(wr,42,UNITAI_HEALER,0,a));
    assert(!sameRequest(wr,7,UNITAI_SEE_INVISIBLE,0,a));
    assert(!sameRequest(wr,42,UNITAI_SEE_INVISIBLE,1,a));
    b.m_eVisibility=1;assert(!sameRequest(wr,42,UNITAI_SEE_INVISIBLE,0,b));b=a;
    b.m_bIsCommander=true;assert(!sameSpecialty(a,b));
    auto& c=town(3,4);
    player.broker.m_workRequests.push_back({false,UNITAI_SEE_INVISIBLE,3,4,a});
    assert(player.broker.numRequestsOutstanding(UNITAI_SEE_INVISIBLE,false,c.p,&a)==1);
    a.m_eVisibility=1;
    assert(player.broker.numRequestsOutstanding(UNITAI_SEE_INVISIBLE,false,c.p,&a)==0);
}
static void investigators(){
    start();
    auto& c=town(2,2);c.p->criminals=1;
    auto& far=unit(10,2,UNITAI_INVESTIGATOR);
    auto& near=unit(3,2,UNITAI_INVESTIGATOR);
    assert(cityRequest(c) && wakeups==1 && !near.g.dest);
    assert(!serve(far));
    assert(serve(near) && near.g.dest==c.p);
    assert(!serve(far));
    move(near,c.p);cityChanged(*c.p);
    assert(!vacancies(c,NO_INVISIBLE) && !serve(far));
    c.p->criminals=0;cityChanged(*c.p);
    assert(!serve(far));
    c.p->criminals=2;cityChanged(*c.p);
    assert(serve(far));
    ++GC.turn;beginRound(true);
    c.p->owner=1;cityChanged(*c.p);
    assert(!serve(far));
}
static void detection(){
    start();
    auto& group=unit(3,3,FLEET);group.domain=DOMAIN_SEA;
    auto& wrong=unit(3,4,UNITAI_SEE_INVISIBLE_SEA);wrong.detection=0;wrong.domain=DOMAIN_SEA;
    auto& good=unit(9,3,UNITAI_SEE_INVISIBLE_SEA);good.detection=1;good.domain=DOMAIN_SEA;
    assert(!request(group,UNITAI_SEE_INVISIBLE,1,-1));
    assert(request(group,UNITAI_SEE_INVISIBLE_SEA,1,-1));
    assert(!serve(wrong));
    move(group,GC.plot(4,4));
    assert(serve(good) && good.g.dest==group.p && good.g.target==&group);
    ++GC.turn;beginRound(true);
    move(good,group.p);
    assert(serve(good) && good.g.merged);
    GC.hide=true;
    assert(!detects(good,1));good.intensity=1;assert(detects(good,1));
    group.g.members.push_back(&good);
    assert(!missing(group,1));
    start();
    auto& c=town(2,2);
    auto& detector=unit(4,4,UNITAI_SEE_INVISIBLE);detector.detection=1;
    assert(!cityRequest(c,0));assert(cityRequest(c,1));
    assert(serve(detector) && detector.g.dest==c.p);
}
static void escorts(){
    start();
    auto& worker=unit(2,2,UNITAI_WORKER);
    auto& guard=unit(3,3,UNITAI_ESCORT);
    guard.g.strength=4;
    assert(!request(worker,UNITAI_ESCORT,NO_INVISIBLE,5));
    guard.blocked=true;assert(!request(worker,UNITAI_ESCORT,NO_INVISIBLE,2));
    guard.blocked=false;assert(request(worker,UNITAI_ESCORT,NO_INVISIBLE,2));
    worker.group++;
    assert(!serve(guard));
    start();
    auto& fleet=unit(2,2,FLEET);fleet.domain=DOMAIN_SEA;
    auto& a=unit(5,5,SHIP);a.domain=DOMAIN_SEA;
    auto& b=unit(4,4,SHIP);b.domain=DOMAIN_SEA;
    b.g.moves=1;assert(!defer(a,*fleet.p,CONVOY,FLEET,&fleet));
    b.g.moves=3;assert(defer(a,*fleet.p,CONVOY,FLEET,&fleet));
    assert(wakeups==1 && b.g.dest==NULL);
    ++GC.turn;beginRound(true);
    assert(!defer(a,*fleet.p,CONVOY,FLEET,&fleet));
}
static void transport(){
    start();GC.sm=true;
    auto& port=town(2,2);
    auto& army=unit(2,2,TROOP);army.g.volume=150;
    auto& ship=unit(5,5,SHIP);ship.domain=DOMAIN_SEA;ship.g.room=149;
    auto& other=unit(6,6,SHIP);other.domain=DOMAIN_SEA;other.g.room=150;
    assert(!portOpen(ship,port,TROOP,false));
    ship.g.room=150;
    assert(portOpen(ship,port,TROOP,false));
    assert(defer(other,*port.p,PORT,TROOP,NULL));
    book(ship,port,TROOP);
    ship.g.mission=MISSIONAI_PICKUP;ship.g.dest=port.p;
    assert(!portOpen(other,port,TROOP,false));
    unit(2,2,TROOP).g.volume=100;
    assert(portOpen(other,port,TROOP,false));
    ship.dead=true;
    assert(portOpen(other,port,TROOP,false));
    assert(Cities(other,0,PORT,TROOP).next()==&port);
    port.workers=2;
    assert(Cities(other,0,FERRY).next()==&port);
    port.workers=0;cityChanged(*port.p);
    assert(!Cities(other,0,FERRY).next());
}
static void aircraft(){
    start();GC.sm=true;
    auto& airbase=town(5,5);airbase.air=2;
    auto& carrier=unit(3,3,SHIP);carrier.g.room=100;
    auto& a=unit(2,2,PLANE);a.domain=DOMAIN_AIR;
    auto& b=unit(7,7,PLANE);b.domain=DOMAIN_AIR;
    assert(Cities(a,0,AIR).next()==&airbase);
    assert(rebase(b,*airbase.p) && incomingAir(a,*airbase.p)==1);
    b.g.dest=nullptr;assert(!incomingAir(a,*airbase.p));
    assert(Units(a,NO_UNITAI,true).next()==&carrier);
    assert(defer(b,*carrier.p,DECK,SHIP,&carrier));
    assert(embark(a,carrier,DECK));
    assert(!airRoom(b,carrier));
    a.g.target=nullptr;
    assert(airRoom(b,carrier));
    auto& missile=unit(3,3,ROCKET);missile.domain=DOMAIN_AIR;
    assert(embark(missile,carrier,MISSILE) && missile.cargo);
}
static void civilian(){
    start();
    auto& c=town(3,3);c.religion=0;c.corp=1;
    auto& a=unit(12,12,MISSIONARY);
    auto& b=unit(4,4,MISSIONARY);
    assert(!Cities(a,0,RELIGION,0).next() && !Cities(a,0,CORPORATION,1).next());
    assert(Cities(a,0,RELIGION,1).next()==&c && Cities(a,0,CORPORATION,0).next()==&c);
    assert(defer(a,*c.p,RELIGION,1) && !defer(b,*c.p,RELIGION,1));
    c.religion=1;cityChanged(*c.p);
    assert(!Cities(a,0,RELIGION,1).next());
    assert(!Cities(a,0,HURRY).next());
    c.production=1;cityChanged(*c.p);
    auto& caravan=unit(5,5,MERCHANT);
    assert(Cities(caravan,0,HURRY).next()==&c);
    player.human=true;assert(!use(a) && !defer(a,*c.p,CORPORATION,0));
    player.human=false;beginRound(false);
    assert(!use(b) && !Units(a,SHIP,true).indexed && boards[0].offers.empty());
}
static void carrierComparison(){
    start();
    auto& plane=unit(1,1,PLANE);plane.domain=DOMAIN_AIR;
    for(int i=1;i<1000;++i){
        auto& u=unit(i%64,i/64,i%100==0?SHIP:TROOP);
        if(i%100==0)u.g.room=2;
    }
    move(plane,units[100].p);
    for(int mode=0;mode<=1;++mode){
        beginRound(mode);boardingChecks=0;
        for(int i=0;i<32;++i){
            plane.cargo=false;plane.loaded=nullptr;
            assert(plane.AI_airCarrier() && plane.loaded==&units[100]);
        }
        assert(boardingChecks==32*(mode?10:1000));
        std::cout<<"Option 7 "<<mode<<", 32 AI_airCarrier calls, boarding checks "<<boardingChecks<<"\n";
    }
    auto& missile=unit(0,0,ROCKET);missile.domain=DOMAIN_AIR;
    move(missile,units[100].p);
    assert(!missile.AI_missileLoad(SHIP,-1,true));
    assert(missile.AI_missileLoad(SHIP,-1,false) && missile.loaded==&units[100]);
}
static void comparison(){
    start();
    auto& u=unit(8,8,SHIP);
    for(int i=1;i<1000;++i)unit(i%64,i/64,(i%100==0?FLEET:TROOP));
    for(int i=0;i<64;++i)town(i,20).production=i%8 ? TROOP : MERCHANT;
    for(int mode=0;mode<=1;++mode){
        beginRound(mode);
        int groups=0,cities=0,eligible=0;
        for(int n=0;n<32;++n){
            Units targets(u,FLEET,true);
            while(CvUnit* t=targets.next()){++groups;eligible+=t->role==FLEET;}
            Cities ports(u,0,PORT,MERCHANT);
            while(CvCity* p=ports.next()){++cities;eligible+=p->production==MERCHANT;}
        }
        assert(eligible==32*(9+8));
        assert(groups==32*(mode?9:1000) && cities==32*(mode?8:64));
        std::cout<<"Option 7 "<<mode<<", 32 queries, roster candidates "<<groups<<", port candidates "<<cities<<"\n";
    }
}
}
static void assignments(){
    using namespace assignment_tests;
    broker();investigators();detection();escorts();transport();aircraft();civilian();comparison();carrierComparison();
    std::cout<<"PASS assignments and contracts\n";
}
