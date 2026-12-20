// Exercise the same support and assignment boards as SmartSupport/test.py.
int main()
{
    start();
    for (int i=0; i<1000; ++i) unit(i%64,i/64,100+i%4,i%2);
    int result=0;
    for (int round=0; round<20; ++round)
    {
        ++GC.turn;
        Support::beginRound(true);
        Assignments::beginRound(true);
        if (round==10)
        {
            move(units[5],GC.plot(3,40));
            units[6].hpLost=10;
            Support::changed(0,*units[6].p);
            units[7].role=101;
            Assignments::changed(units[7]);
        }
        auto& b=Support::refresh(0);
        const int plot=Support::number(*units[6].p);
        assert(b.needs.at(plot).at({DOMAIN_LAND,0}).injured==(round>=10));
        Assignments::Units targets(units.front(),101,true);
        int count=0;
        while (auto* u=targets.next())
        {
            assert(u->role==101);
            ++count;
        }
        assert(count==250+(round>=10));
        result+=count;
    }
    std::cout<<"rosters "<<result<<" "<<armyVisits<<"\n";
    std::cout<<"support "<<result<<" "<<surveys<<"\n";
    // Moving a provider to a lower-numbered tile within the same sector
    // must not remove the new entry when its old tile is processed.
    auto& healer=unit(6,49,UNITAI_HEALER,0);
    Support::refresh(0);
    move(healer,GC.plot(5,49));
    auto& b=Support::refresh(0);
    Dispatch::Search search;
    search.start(b.providers[1],5,49,nullptr,0);
    assert(search.next()==healer.id && search.next()==-1);
    Support::beginRound(false);
    Assignments::beginRound(false);
    assert(!Support::boards[0].ready && !Assignments::boards[0].ready);
}
