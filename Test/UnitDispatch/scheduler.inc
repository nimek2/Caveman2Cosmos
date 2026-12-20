int main(){
    SmartUnits::beginRound(true);
    int rows[][3]={
#include "groups.inc"
    };
    std::map<int,int> totals;
    for(auto& r:rows)if(r[0]>0 && r[0]<40)totals[r[0]]+=r[2];
    for(auto r:totals){
        CvPlayerAI p;p.id=r.first;
        CvUnit head={p.id,0};
        std::vector<CvSelectionGroup> groups(r.second);
        for(int i=0;i<r.second;++i){
            groups[i].id=i; groups[i].members.push_back(&head);
            p.list.push_back(&groups[i]);p.nodes.push_back({i});
        }
        for(int i=0;i<10;++i){p.prepare();assert(!p.AI_releaseStalledContractWaits());}
    }
    std::printf("cycle %d\nwaits %d\n",cycleVisits+splitVisits,waitVisits);
#ifdef CURRENT
    using namespace SmartUnits;
    assert(!checkCycle(1) && !checkWaits(1));
    cycleChanged(1);assert(checkCycle(1) && !checkCycle(1));
    contractWait(1);assert(checkWaits(1) && !checkWaits(1));
    forget(1);assert(checkCycle(1) && checkWaits(1));
    CvPlayerAI p;p.id=1;
    CvUnit head={1,0};
    CvSelectionGroup group;
    group.id=0;group.members.push_back(&head);
    p.list.push_back(&group);p.nodes.push_back({0});
    waiting=true;head.dying=true;
    contractWait(1);assert(!p.AI_releaseStalledContractWaits());
    head.dying=false;assert(p.AI_releaseStalledContractWaits());
    waiting=false;assert(!p.AI_releaseStalledContractWaits());
    group.split=true;group.attack=true;
    cycleChanged(1);p.prepare();assert(group.split);
    group.attack=false;p.prepare();assert(!group.split);
    beginRound(false);assert(checkCycle(1) && checkCycle(1) && checkWaits(1) && checkWaits(1));
#endif
}
