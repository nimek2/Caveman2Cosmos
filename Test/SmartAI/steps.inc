// Compile alongside the real CvMap and CvUnit methods in finders.cpp.
static void checkSteps(){
    using namespace SmartPath;
    enabled=true;
    init(9,1,0,42);
    for(auto& p:tiles){p.zone=1;p.water=p.blocked=false;p.city=true;}
    CvPlot *a=&tiles.front(), *b=&tiles.back(), *gate=&tiles[4];
    assert(map.calculatePathDistance(a,b)==8);
    expanded=0;
    assert(map.calculatePathDistance(b,a)==8 && !expanded);
    assert(map.calculatePathDistance(a,b,gate)==-1 && expanded);
    gate->blocked=true;
    map.resetPathDistance();
    assert(map.calculatePathDistance(a,b)==-1);
    expanded=0;
    assert(map.calculatePathDistance(b,a)==-1 && !expanded);
    gate->blocked=false;
    a->blocked=true;
    map.resetPathDistance();
    assert(map.calculatePathDistance(a,b)==8 && map.calculatePathDistance(b,a)==-1);
    assert(cityRows.empty());
    a->blocked=false;b->city=false;
    assert(map.calculatePathDistance(a,b)==8 && cityRows.empty());
    // A long one-dimensional path must never alias a 16-bit sentinel.
    init(65536,1,0,3);
    for(auto& p:tiles){p.zone=1;p.water=p.blocked=false;p.city=true;}
    for(int i=65533;i<=65535;i++)
        assert(map.calculatePathDistance(&tiles[0],&tiles[i])==i && map.calculatePathDistance(&tiles[i],&tiles[0])==i);
    for(int i=1;i<=maxCityPlots;i++)
        assert(map.calculatePathDistance(&tiles[i-1],&tiles[i])==1);
    assert(cityRows.size()==maxCityPlots);
    puts("PASS reverse city hits, exclusions, reset, unreachable, asymmetric endpoints, 16-bit overflow and cache cap");

    // Open sea, narrow passages, overlapping counters and old cleanup fringe.
    int fringe=0;
    for(int wrap=0;wrap<4;wrap++)for(int seed=0;seed<20;seed++){
        init(17,13,wrap,seed);
        for(auto& p:tiles){p.water=!p.water;p.zone=1+p.water;p.city=false;}
        CvPlot& origin=tiles[(seed*293)%tiles.size()];
        origin.water=true;origin.zone=2;origin.blocked=false;
        CvUnit ship{&origin};
        for(auto q:origin.rect(3,3)){
            int d=Finder(Steps,&origin).distance(*q);
            if(d==5)++fringe;
        }
        auto act=[&](int mode){
            enabled=mode!=0;
            steps.reset();events.clear();deferred=seed%3==0;
            for(auto& p:tiles){p.counts[0]=1;p.counts[1]=0;}
            for(int change:{1,1,-1,-1}){
                if(mode==1)ship.previousPlunder(change,seed%2);
                else ship.updatePlunder(change,seed%2);
                for(auto& p:tiles)for(int n:p.counts)events.push_back(n);
            }
            return events;
        };
        auto expected=act(1);
        assert(expected==act(2) && expected==act(0));
    }
    assert(fringe>0);
    puts("PASS 80 blockade maps, counters, event order, deferred groups, wraps and range + 2 cleanup");
}

static void stepTiming(){
    using namespace SmartPath;
    using Clock=std::chrono::steady_clock;
    enabled=true;
    for(bool sea:{false,true}){
        init(144,96,1,23);
        for(auto& p:tiles){p.zone=1;p.water=sea;p.city=false;if(sea)p.blocked=false;}
        std::vector<CvPlot*> cities;
        for(int i=0;i<382;i++){
            CvPlot& p=tiles[(i*2971)%tiles.size()];
            p.city=!sea;p.blocked=false;cities.push_back(&p);
        }
        std::vector<double> ms[3];
        int visits[3]={};
        for(int r=0;r<44;r++){
            unsigned reference=0;
            clearStepDistances();
            for(int order=0;order<(sea?2:3);order++){
                int mode=order==2?2:(order+r)%2;
                expanded=0;events.clear();
                unsigned code=0;
                auto start=Clock::now();
                if(sea){
                    for(int i=0;i<32;i++){
                        CvUnit ship{cities[i]};
                        for(int change:{1,-1}){
                            if(mode)ship.updatePlunder(change,true);
                            else ship.previousPlunder(change,true);
                        }
                    }
                    for(int event:events)code=code*31+event;
                }else{
                    for(int i=0;i<382;i++){
                        CvPlot* a=cities[i],*b=cities[(i+1)%382];
                        if(mode==2)std::swap(a,b);
                        code=code*31+(mode?map.calculatePathDistance(a,b):Finder(Steps,a).distance(*b));
                    }
                }
                double elapsed=std::chrono::duration<double,std::milli>(Clock::now()-start).count();
                if(order)assert(code==reference);else reference=code;
                if(r>=4){ms[mode].push_back(elapsed);visits[mode]=expanded;}
            }
            if(!sea)assert(visits[2]==0 && cityRows.size()==382);
        }
        for(int mode=0;mode<(sea?2:3);mode++){
            auto& v=ms[mode];std::sort(v.begin(),v.end());
            std::printf("%s %s %.4f ms, %d expansions (median of 40 batches)\n",
                sea?"64 blockade updates":"382 city pairs",mode==0?"A*":sea?"BFS":mode==1?"cold":"warm",
                (v[19]+v[20])/2,visits[mode]);
        }
    }
}
