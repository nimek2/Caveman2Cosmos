static std::deque<CvUnitAI> units;
static std::deque<CvCity> towns;
static void start(){
    Assignments::reset(); GC.sm=GC.hide=false;
    Support::reset();player=CvPlayerAI();units.clear();towns.clear();
    for(int i=0;i<4096;++i){
        CvPlot& p=*GC.plotByIndex(i);
        p=CvPlot();p.x=i%64;p.y=i/64;
    }
    AIPlans::enabled=SmartPath::enabled=true;
    Support::beginRound(true);Assignments::beginRound(true);
    paths=visits=reads=surveys=wakeups=0;
}
static CvUnitAI& unit(int x,int y,int role=-1,int skill=0){
    units.emplace_back();
    CvUnitAI& u=units.back();u.id=u.group=player.roster.size();u.role=role;
    u.g.members.push_back(&u);u.p=GC.plot(x,y);Assignments::changed(u);u.p->people.push_back(&u);player.roster.push_back(&u);
    if(role==UNITAI_HEALER_SEA || role==UNITAI_PROPERTY_CONTROL_SEA)u.domain=DOMAIN_SEA;
    if(Support::medic(role)){u.heals=skill;u.slots=2;}
    else if(Support::controller(role))u.object.effects.push_back({skill,-2});
    else u.combat=skill;
    Support::changed(0,*u.p);
    return u;
}
static void move(CvUnit& u,CvPlot* p){
    auto& list=u.p->people;
    list.erase(std::find(list.begin(),list.end(),&u));
    Assignments::changed(u);Support::removed(u,*u.p);u.p=p;p->people.push_back(&u);Support::changed(0,*p);
}
static CvCity& town(int x,int y){
    towns.emplace_back();CvCity& c=towns.back();
    c.p=GC.plot(x,y);c.id=player.towns.size();c.p->city=&c;player.towns.push_back(&c);
    Support::cityChanged(*c.p);
    return c;
}
static void baseline(){
    start();
    for(int i=0;i<32;++i){
        CvUnitAI& u=unit(28+i%8,28+i/8,UNITAI_HEALER);
        assert(!u.AI_fulfillImmediateHealerNeed(u.p));
        assert(!u.AI_fulfillHealerNeed(u.p));
    }
    assert(visits==32*(81+2601));
    for(auto& u:units)assert(!Support::assign(u));
    assert(surveys==32 && !paths);
    std::cout<<"Idle healers, 32. Legacy rectangle visits "<<visits<<", shared plot surveys "<<surveys<<"\n";
    start();
    for(int i=0;i<64;++i)town(i%8,i/8);
    for(int i=0;i<32;++i){
        CvUnitAI& u=unit(30,30,UNITAI_PROPERTY_CONTROL,i%2);
        for(auto& c:towns)assert(scorePropertyControlNeed({PropertyAmount(i%2,2)},&u,&c,i%2)==0);
    }
    int old=reads;reads=0;
    for(auto& u:units)assert(!Support::assign(u));
    assert(old==2048 && reads==128 && !paths);
    std::cout<<"Controllers, 32 for 64 cities. Property need reads "<<old<<" -> "<<reads<<"\n";
}
static void active(){
    start();
    for(int i=0;i<64;++i){
        auto& c=town(4+7*(i%8),4+7*(i/8));
        if(i<32)c.need[i%2]=20;
    }
    for(int i=0;i<32;++i){
        auto& u=unit(towns[i].p->x+1,towns[i].p->y,UNITAI_PROPERTY_CONTROL,i%2);
        for(auto& c:towns)scorePropertyControlNeed({PropertyAmount(i%2,2)},&u,&c,i%2);
    }
    const int old=reads;reads=0;
    std::set<const CvPlot*> destinations;
    for(auto& u:units){
        assert(Support::assign(u) && u.g.dest==towns[u.id].p);
        destinations.insert(u.g.dest);
    }
    assert(old==2048 && reads==128 && destinations.size()==32 && paths==32);
    std::cout<<"Active controllers. Property need reads "<<old<<" -> "<<reads<<", "
             <<destinations.size()<<" distinct jobs, "<<paths<<" path probes after\n";
}
static void properties(){
    start();
    auto& c=town(10,10);c.need[0]=40;c.need[1]=15;
    auto& far=unit(25,10,UNITAI_PROPERTY_CONTROL);
    auto& near=unit(9,10,UNITAI_PROPERTY_CONTROL);
    auto& extra=unit(28,10,UNITAI_PROPERTY_CONTROL);
    auto& other=unit(10,13,UNITAI_PROPERTY_CONTROL,1);
    assert(Support::assign(far) && wakeups==1 && far.g.dest==c.p);
    assert(!Support::assign(extra));
    assert(Support::assign(other) && other.g.dest==c.p);
    assert(Support::assign(near) && near.g.dest==c.p);
    near.dead=true;Support::changed(0,*near.p);
    assert(Support::assign(extra));
    start();
    auto& home=town(3,4);town(10,10).need[0]=20;
    auto& resident=unit(3,4,UNITAI_PROPERTY_CONTROL);
    assert(Support::assign(resident) && resident.g.dest==home.p);
    start();
    auto& target=town(10,10);target.need[0]=20;
    auto& slow=unit(20,10,UNITAI_PROPERTY_CONTROL);
    auto& blocked=unit(11,10,UNITAI_PROPERTY_CONTROL);blocked.blocked=true;
    assert(Support::assign(slow) && slow.g.dest==target.p && !wakeups);
    ++GC.turn;Support::beginRound(true);slow.g=CvSelectionGroup();
    auto& closer=town(19,10);closer.need[0]=20;
    assert(Support::assign(slow) && slow.g.dest==target.p);
    target.p->owner=1;Support::cityChanged(*target.p);slow.g=CvSelectionGroup();
    assert(Support::assign(slow) && slow.g.dest==closer.p);
    AIPlans::enabled=false;++GC.turn;Support::beginRound(true);
    assert(Support::boards[0].orders.empty());
    Support::reset();assert(!Support::use(slow));
}
static void healing(){
    start();
    auto& patient=unit(7,8);patient.hpLost=30;
    unit(6,8,UNITAI_HEALER,1);
    auto& provider=unit(4,8,UNITAI_HEALER);
    assert(Support::requestTreatment(patient) && wakeups==1 && !patient.g.dest);
    assert(!Support::requestTreatment(patient) && wakeups==1);
    assert(Support::assign(provider) && provider.g.dest==patient.p);
    start();
    auto& soldier=unit(7,8);soldier.hpLost=20;
    auto& boat=unit(8,8,UNITAI_HEALER_SEA);
    auto& wrong=unit(6,8,UNITAI_HEALER,1);
    auto& medic=unit(4,8,UNITAI_HEALER);
    auto& backup=unit(12,8,UNITAI_HEALER);
    assert(!Support::assign(boat) && !Support::assign(wrong));
    assert(!Support::assign(backup) && wakeups==1);
    assert(Support::assign(medic) && medic.g.dest==soldier.p);
    assert(!Support::assign(backup));
    move(soldier,GC.plot(13,8));medic.g=CvSelectionGroup();
    assert(Support::assign(backup) && backup.g.dest==soldier.p);
    soldier.hpLost=0;Support::changed(0,*soldier.p);
    assert(!Support::assign(medic));
    soldier.hpLost=10;soldier.domain=DOMAIN_SEA;Support::changed(0,*soldier.p);
    assert(Support::assign(boat) && boat.g.dest==soldier.p);
    start();
    auto& h=unit(12,12,UNITAI_HEALER);
    for(int i=0;i<3;++i)unit(20,20);
    h.g.fail=true;assert(!Support::assign(h) && Support::boards[0].orders.empty());
    h.g.fail=false;assert(Support::assign(h) && h.g.dest==GC.plot(20,20));
    move(h,GC.plot(20,20));h.g=CvSelectionGroup();
    assert(Support::assign(h) && h.g.dest==h.p);
    h.cargo=true;assert(!Support::use(h));
    player.human=true;assert(!Support::use(0));
}
static void production(){
    start();
    auto& c=town(1,1);c.need[0]=c.need[1]=20;
    auto& port=town(4,1);
    port.queue.push_back({ORDER_TRAIN,UNITAI_PROPERTY_CONTROL,0,{65}});
    assert(Support::propertyCovered(0,*c.p,0) && !Support::propertyCovered(0,*c.p,1));
    port.queue.clear();Support::productionChanged(0);
    assert(!Support::propertyCovered(0,*c.p,0));
    player.broker.m_workRequests.push_back({false,UNITAI_PROPERTY_CONTROL,1,1,{-1,1}});
    assert(!Support::propertyCovered(0,*c.p,0) && Support::propertyCovered(0,*c.p,1));
    player.broker.m_workRequests.push_back({false,UNITAI_HEALER,1,1,{1,-1}});
    assert(!Support::healerCovered(0,*c.p,0,DOMAIN_LAND));
    assert(Support::healerCovered(0,*c.p,1,DOMAIN_LAND));
    assert(!Support::healerCovered(0,*c.p,1,DOMAIN_SEA));
    auto& u=unit(5,1,UNITAI_PROPERTY_CONTROL);
    assert(Support::propertyCovered(0,*c.p,0) && !u.g.dest && wakeups==1);
    assert(Support::assign(u) && u.g.dest==c.p);
}
static void conflicts(){
    start();
    auto& home=town(4,4);home.need[0]=home.need[1]=20;
    auto& both=unit(10,4,UNITAI_PROPERTY_CONTROL);
    both.object.effects.push_back({1,-2});
    both.g.mission=MISSIONAI_CONTRACT;both.g.dest=home.p;
    assert(Support::propertyCovered(0,*home.p,0) && Support::propertyCovered(0,*home.p,1));
    both.g=CvSelectionGroup();both.waiting=true;
    assert(!Support::propertyCovered(0,*home.p,0) && !Support::assign(both));
    both.waiting=false;
    assert(Support::assign(both));
    assert(Support::propertyCovered(0,*home.p,1));
    both.object.effects.pop_back();Support::invalidate(both);
    assert(!Support::propertyCovered(0,*home.p,1));
    start();
    auto& army=town(5,5);
    for(int i=0;i<6;++i)unit(5,5,-1,i%2);
    auto& doctor=unit(6,5,UNITAI_HEALER);
    assert(Support::shortage(0,*army.p,0,DOMAIN_LAND,false)==1);
    assert(!Support::shortage(0,*army.p,0,DOMAIN_LAND,true));
    assert(Support::shortage(0,*army.p,1,DOMAIN_LAND,false)==1);
    assert(!Support::shortage(0,*army.p,1,DOMAIN_SEA,true));
    assert(Support::assign(doctor));
    move(doctor,army.p);
    assert(!Support::shortage(0,*army.p,0,DOMAIN_LAND,false));
    unit(5,5);unit(5,5);unit(5,5);
    assert(Support::shortage(0,*army.p,0,DOMAIN_LAND,false)==1);
    start();
    auto& wounded=unit(8,8);wounded.hpLost=10;wounded.p->hostile=true;
    auto& h=unit(3,3,UNITAI_HEALER);
    assert(!Support::assign(h) && !paths);
    wounded.p->hostile=false;wounded.cargo=true;Support::changed(0,*wounded.p);
    assert(!Support::assign(h) && !paths);
    wounded.cargo=false;Support::changed(0,*wounded.p);
    SmartPath::enabled=false;assert(Support::assign(h) && paths==1);
    start();
    auto& free=unit(1,1,UNITAI_HEALER);
    town(10,10);auto& shelter=town(3,3);
    assert(Support::shelter(free) && free.step==shelter.p && paths==1);
    start();
    auto& post=town(7,7);post.need[0]=20;
    auto& far=unit(12,7,UNITAI_PROPERTY_CONTROL);unit(8,7,UNITAI_PROPERTY_CONTROL);
    assert(!Support::assign(far));
    ++GC.turn;Support::beginRound(true);
    assert(Support::assign(far));
    Support::beginRound(false);
    assert(!Support::enabled && Support::boards[0].orders.empty());
}
#include "assignments.inc"
int main(){
    int errors=0;
    for(int mode=0;mode<3;++mode)for(int turns=1;turns<=12;++turns){
        start();
        auto& c=town(10,10);c.need[0]=mode==2?200:40;c.urgent=mode==1;
        auto& u=unit(12,10,UNITAI_PROPERTY_CONTROL);u.travel=turns;
        errors+=Support::assign(u)!=(turns<=(mode?9:3));
    }
    std::cout<<"PF14 property limit errors "<<errors<<"/36\n";
    assert(!errors);
    int capErrors=0;
    for(int count=9;count<=11;++count)for(int gap : {1,50,200}){
        start();
        auto& c=town(10,10);c.need[0]=gap;
        for(int i=0;i<count;++i)unit(10,10,UNITAI_PROPERTY_CONTROL,1);
        auto& u=unit(12,10,UNITAI_PROPERTY_CONTROL);
        capErrors+=Support::assign(u)!=(count<10 || gap>=50);
    }
    std::cout<<"PF16 soft limit mismatches "<<capErrors<<"/9\n";
    assert(!capErrors);
    int forecast=0;
    for(int turns=0;turns<=9;++turns){
        start();
        auto& c=town(10,10);c.need[0]=200;
        auto& provider=unit(18,10,UNITAI_PROPERTY_CONTROL);provider.travel=turns;
        assert(Support::assign(provider));
        auto& b=Support::refresh(0);
        forecast+=Support::incoming(b,0,*c.p,{NO_DOMAIN,0},-1)!=2*(10-turns);
    }
    for(int mode=0;mode<6;++mode){
        start();
        auto& donor=town(8,10);auto& target=town(10,10);target.need[0]=20;
        auto& u=unit(8,10,UNITAI_PROPERTY_CONTROL);
        unit(8,10,UNITAI_PROPERTY_CONTROL).idle=false;
        donor.trend.value[0]=mode==0?-19:-20;
        u.military=mode==1;
        if(mode==2){target.trend.value[1]=-29;u.object.effects.push_back({1,3});}
        if(mode==3){
            GC.promotion.effects.effects={{0,-2}};
            u.promotions[0]={true};
        }
        if(mode>=4){
            trainingEffects.effects={{0,-3}};
            target.production=UNITAI_PROPERTY_CONTROL;
            target.trainTurns=mode==4?3:4;
        }
        Support::assign(u);
        forecast+=(u.g.dest==target.p)!=(mode==5);
        trainingEffects.effects.clear();
    }
    std::cout<<"PF17 forecast mismatches "<<forecast<<"/16\n";
    assert(!forecast);

    start();
    auto& target=town(10,10);
    auto& enRoute=unit(18,10,UNITAI_PROPERTY_CONTROL);
    enRoute.g.mission=MISSIONAI_CONTRACT;
    enRoute.g.dest=target.p;
    enRoute.travel=8;
    auto& board=Support::refresh(0);
    for(int i=0;i<5;++i)
        assert(Support::incoming(board,0,*target.p,{NO_DOMAIN,0},-1)==4);
    assert(paths==1);
    move(enRoute,target.p);
    assert(!Support::incoming(Support::refresh(0),0,*target.p,{NO_DOMAIN,0},-1));

    start();
    auto& home=town(8,10);
    auto& remote=town(10,10);
    remote.need[0]=100;
    home.trend.value[0]=-39;
    auto& first=unit(8,10,UNITAI_PROPERTY_CONTROL);
    auto& second=unit(8,10,UNITAI_PROPERTY_CONTROL);
    unit(8,10,UNITAI_PROPERTY_CONTROL).idle=false;
    first.object.effects.push_back({1,3}); // adequate surplus at destination
    first.g.size=2;
    assert(!Support::canSupply(first,*remote.p,0));
    first.g.size=1;
    assert(Support::canSupply(first,*remote.p,0));
    assert(Support::assign(first) && first.g.dest==remote.p);
    assert(!Support::canSupply(second,*remote.p,0)); // only 19 left
    trainingEffects.effects={{0,-3}};
    remote.production=UNITAI_PROPERTY_CONTROL;
    remote.trainTurns=2;
    remote.queue.push_back({ORDER_TRAIN,UNITAI_PROPERTY_CONTROL,0,{Support::number(*home.p)}});
    assert(!Support::trainingHelp(remote,{NO_DOMAIN,0}));
    remote.queue.clear();
    assert(Support::trainingHelp(remote,{NO_DOMAIN,0})==24);
    trainingEffects.effects.clear();
    assignments();
    baseline();active();properties();healing();production();conflicts();
    std::cout<<"PASS support scheduling, invalidation and production\n";
}
