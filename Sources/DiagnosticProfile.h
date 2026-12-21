#pragma once
namespace Diagnostics {
enum Kind { PlayerTurn, CityTurn, UnitDecision, PathSearch, Kinds };
struct Work {
    int owner,id,group,role,x,y;
    unsigned us,iterations,failed;
};
struct Top {
    enum { Limit=20 };
    unsigned count,least;
    Work items[Limit];
    void add(const Work& w){
        if(count<Limit){
            items[count]=w;
            if(!count || w.us<items[least].us)least=count;
            ++count;
        } else if(w.us>items[least].us){
            items[least]=w;
            least=0;
            for(unsigned i=1;i<Limit;++i)if(items[i].us<items[least].us)least=i;
        }
    }
};
struct Profile {
    enum { Owners=64 };
    Top top[Kinds];
    struct Totals { unsigned long long us[Kinds]; unsigned paths,failures,iterations; };
    Totals owners[Owners];
    void add(Kind kind,const Work& w){
        top[kind].add(w);
        if((unsigned)w.owner>=Owners)return;
        Totals& t=owners[w.owner];
        t.us[kind]+=w.us;
        if(kind==PathSearch){++t.paths;t.failures+=w.failed;t.iterations+=w.iterations;}
    }
};
// One writer at a time, following simulation ownership across Fluid handoffs.
// Store IDs only. AI callbacks may destroy the unit before the timer ends.
class Scope {
    Kind kind;
    Scope* parent;
    long long start;
    bool enabled;
    void expose();
    Scope(const Scope&);
    Scope& operator=(const Scope&);
public:
    Work item;
    Scope(Kind k,int owner,int id=-1,int group=-1,int role=-1,int x=-1,int y=-1);
    ~Scope();
};
}
