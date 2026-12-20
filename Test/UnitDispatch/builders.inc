int main(){
    CvPlayer& p=players[0];
    CvUnit army[500];
    for(int i=0;i<500;++i){army[i]={i,i==499};p.workers.push_back(army+i);}
    for(int i=0;i<100;++i){
        p.next();
        for(int build=0;build<10;++build)assert(p.canHaveBuilder(build));
    }
    std::printf("builder %d\n",builderChecks);
    p.m_canHaveBuilder[10]=-1;
    p.m_canHaveBuilder[11]=-2;
    p.next();
    assert(!p.m_canHaveBuilder.count(10) && !p.m_canHaveBuilder.count(11));
    army[499].builds=false;
    assert(!p.canHaveBuilder(0));
    army[2].builds=true;
    p.next();
    assert(p.canHaveBuilder(0));
    p.workers.pop_back();
    assert(p.canHaveBuilder(1));
    WorkerJobs::enabled=false;p.next();assert(p.m_canHaveBuilder.empty());
}
