#pragma once
#include <vector>
#include <cstring>
// Main-thread read-only search lifetime. No entries survive a query. Retain
// storage and advance epochs to avoid clearing/allocating it on every A* call.
namespace PathQueryMemo {
enum Kind {Defense,StackRatio,Validity,DangerValidity,RailAccess,Kinds};
enum {Slots=512};
struct Entry {const void* plot;size_t flags;unsigned epoch;int value;};
struct Bank {
    Entry rows[Kinds][Slots];unsigned epoch;
    Bank():epoch(0){memset(rows,0,sizeof(rows));}
    void begin(){if(++epoch==0){memset(rows,0,sizeof(rows));epoch=1;}}
};
struct Pool {
    std::vector<Bank*> banks;unsigned depth;
    Pool():depth(0){}
    ~Pool(){for(unsigned i=0;i<banks.size();++i)delete banks[i];}
};
inline Pool& pool(){static Pool p;return p;}
struct Scope;
inline Scope*& current(){static Scope* s=NULL;return s;}
struct Scope {
    const void* group;Scope* previous;Bank* bank;bool rails;int commonRail;
    Scope(const void* g,bool enabled):group(g),previous(current()),bank(NULL),rails(true),commonRail(-1){
        if(g&&enabled){Pool& p=pool();if(p.depth==p.banks.size())p.banks.push_back(new Bank());bank=p.banks[p.depth++];bank->begin();}
        current()=this;
    }
    ~Scope(){current()=previous;if(bank)--pool().depth;}
private:Scope(const Scope&);Scope& operator=(const Scope&);
};
inline bool mayHaveRails(){return !current() || current()->rails;}
inline bool mode(){return true;}
inline Entry* slot(Kind kind,const void* group,const void* plot,size_t flags){
    Scope* s=current();if(!s||!s->bank||s->group!=group)return NULL;
    const size_t id=reinterpret_cast<size_t>(plot);
    return &s->bank->rows[kind][((id>>4)^(id>>13)^flags*16777619u)&(Slots-1)];
}
inline bool lookup(Kind kind,const void* group,const void* plot,size_t flags,int& value){
    Entry* e=slot(kind,group,plot,flags);
    if(!e||e->epoch!=current()->bank->epoch||e->plot!=plot||e->flags!=flags)return false;
    value=e->value;return true;
}
inline void remember(Kind kind,const void* group,const void* plot,size_t flags,int value){
    Entry* e=slot(kind,group,plot,flags);if(!e)return;
    e->plot=plot;e->flags=flags;e->value=value;e->epoch=current()->bank->epoch;
}
// Access can differ even within a stack (hostility and hidden nationality).
// Use the full unit identity, scoped to this read-only search.
template<class Plot,class Unit> bool railAccess(const Plot* plot,const Unit* unit){
    const Scope* s=current();
    if(!s || !s->bank) return plot->mayUseRail(unit);
    const size_t key=reinterpret_cast<size_t>(unit);
    const size_t id=reinterpret_cast<size_t>(plot);
    Entry& entry=s->bank->rows[RailAccess][((id>>4)^(id>>13)^(key>>3))&(Slots-1)];
    if(entry.epoch==s->bank->epoch && entry.plot==plot && entry.flags==key)return entry.value!=0;
    const bool allowed=plot->mayUseRail(unit);
    entry.plot=plot;entry.flags=key;entry.value=allowed;entry.epoch=s->bank->epoch;
    return allowed;
}
template<class Group,class Plot> int defense(const Group* group,const Plot* plot){
    int value;if(lookup(Defense,group,plot,0,value))return value;
    value=group->defensiveModifierAtPlot(plot);remember(Defense,group,plot,0,value);return value;
}
template<class Group,class Plot,class Flags> int stack(const Group* group,const Plot* plot,Flags flags){
    int value;if(lookup(StackRatio,group,plot,(unsigned)flags,value))return value;
    value=group->AI_compareStacks(plot,flags);remember(StackRatio,group,plot,(unsigned)flags,value);return value;
}
}
