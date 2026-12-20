#include "production.inc"
int main(int argc,char** argv) {
    options(argv[1]);
    // The owner histogram matches the Sunlight fixture in PerformanceIntegration.
    int counts[]={28,20,7,-1,2,7,-1,-1,6,10,13,5,21,9,11,11,16,13,3,5,14,4,4,6,11,-1,8,9,13,10,11,11,10,14,6,20,11,6,2,11,0,0,0,0,-1,-1,-1,-1,-1,0,14};
    int n=0;
    for(int p=0;p<MAX_PLAYERS;++p) {
        teams[p].id=players[p].id=p;
        players[p].alive=counts[p]>=0;
        for(int t=0;t<256;++t) teams[p].known[t]=(p+t)%3!=0;
        for(int j=0;j<counts[p];++j) {
            auto& c=cities[n];
            c.id=n; c.owner=p;
            players[p].list.push_back(&c);
            for(int r=0;r<29;++r) {
                c.faith[r]=n%4 && (n+r*7)%11==0;
                c.changeReligionInfluence(r,(r*5+n)%9==0 ? n%7+1 : -1);
            }
            for(int k=0;k<23;++k) c.corp[k]=(k+n)%8==0;
            ++n;
        }
    }
    assert(n==382);
    for(int r=0;r<29;++r) {
        GC.religion[r].id=r;
        if(r%3) GC.game.holy[r]=&cities[r*3];
    }
    for(int k=0;k<23;++k) {
        GC.corp[k].id=k;
        if(k!=11) GC.game.hq[k]=&cities[k*9];
        if(k%7) GC.corp[k].prereqs={k,k+1};
    }
    for(int b=0;b<512;++b) GC.building[b].id=b;
    auto start=Clock::now();
    for(roundNo=0;roundNo<2;++roundNo) {
        if(roundNo) {
            GC.corp[3].effect.id=53;
            GC.religion[4].effect.id=34;
            GC.corp[5].prereqs={15};
        }
#ifdef UPDATED
        CitySpread::reset();
#endif
        for(int a=0;a<23;++a) for(int b=0;b<23;++b) trace(GC.game.isCompetingCorporation(a,b));
        for(auto& c:cities) {
            phase=0;
            if(c.id%61==0) {
                teams[c.owner].known[4]=!teams[c.owner].known[4];
                GC.game.hq[6]=&c;
                cities[11].resource++;
                cities[12].changeReligionInfluence(10,2);
#ifdef UPDATED
                CitySpread::techChanged(c.owner);
                CitySpread::mintChanged();
#endif
            }
            if (c.id==53) {
                // A local change inside the deferred section must invalidate immediately.
                auto& other=cities[12];
                trace(other.getCorporationInfluence(2));
                other.m_deferringBonusProcessingCount=1;
                other.changeNumBonuses(2,25);
                trace(other.getCorporationInfluence(2));
                other.m_deferringBonusProcessingCount=0;
            }
            c.doCorporation();
            phase=1;
            c.doReligion();
            CvGameObjectCity{&c}.foreachManipulator([](const Effect* e){if(!e->empty()) trace(e->id);});
            for(int k=0;k<23;++k) {trace(c.corp[k]);trace(c.getCorporationInfluence(k));}
            for(bool v:c.faith) trace(v);
        }
    }
    std::cerr<<"connections="<<links<<" distances="<<distances<<" competition="<<comparisons
             <<" bonus="<<bonuses<<" tech="<<techChecks<<" buildings="<<buildings<<" rolls="<<draws
             <<" ms="<<std::chrono::duration<double,std::milli>(Clock::now()-start).count()<<'\n';
}
