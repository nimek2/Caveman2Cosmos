#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <vector>
struct Map {
    int w,h;
    bool wx,wy;
    Map& getMap(){return *this;}
    int getGridWidth()const{return w;}
    int getGridHeight()const{return h;}
    bool isWrapX()const{return wx;}
    bool isWrapY()const{return wy;}
} GC;
static int checks;
int stepDistance(int x,int y,int a,int b){
    ++checks;
    int dx=abs(x-a),dy=abs(y-b);
    return std::max(GC.wx?std::min(dx,GC.w-dx):dx,GC.wy?std::min(dy,GC.h-dy):dy);
}
#include "SmartSectors.inl"
int main(){
    int cases=0;
    for(int w:{1,7,8,9,17,39,65})for(int h:{1,6,9,20})for(int wrap=0;wrap<4;++wrap){
        GC={w,h,bool(wrap&1),bool(wrap&2)};
        Dispatch::Index owned,neutral;
        for(int i=0;i<w*h;++i)(i%2?owned:neutral).add(i,i%w,i/w);
        for(int origin=0;origin<w*h;origin+=1+w*h/15)for(int range:{-1,0,1,2,4,8,16,32}){
            const int x=origin%w,y=origin/w;
            std::vector<std::pair<int,int> > expected;
            for(int i=0;i<w*h;++i){
                int d=stepDistance(x,y,i%w,i/w);
                if(range<0||d<=range)expected.push_back({d,i});
            }
            std::sort(expected.begin(),expected.end());
            Dispatch::Search search;
            search.start(owned,x,y,&neutral,range);
            for(auto entry:expected)assert(search.next()==entry.second);
            assert(search.next()==-1);
            ++cases;
        }
    }
    GC={144,96,true,false};
    Dispatch::Index jobs;
    for(int id=0;id<144*96;++id)jobs.add(id,id%144,id/144);
    Dispatch::Search first;
    first.start(jobs,0,0);first.prefer(143);
    assert(first.next()==0 && first.next()==143 && first.next()==1);
    checks=0;
    int count=0;
    for(int n=0;n<374;++n){
        Dispatch::Search search;
        int x=(n*37)%144,y=2+(n*13)%92;
        search.start(jobs,x,y);
        assert(search.next()==y*144+x);
        ++count;
        while(search.next(true)>=0)++count;
    }
    assert(count==374*25 && checks<=374*256);
    std::printf("PASS %d sector/reference comparisons, dense fixture %d distance checks vs %d flat, %d candidates in first rings\n",cases,checks,374*144*96,count);
}
