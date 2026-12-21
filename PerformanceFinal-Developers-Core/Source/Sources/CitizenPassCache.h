#pragma once
// A bounded memo for ONE read-only city selection pass. No turn lifetime,
// global epochs, object pointers or world reads in this storage.
#include <cstring>
#include <new>
namespace CitizenPassCache {
struct Key {
    short yields[3],commerce[4];unsigned flags;
    Key(short* y,short* c,unsigned f):flags(f|(c?64u:0u)) {
        for(int i=0;i<3;++i)yields[i]=y[i];
        for(int i=0;i<4;++i)commerce[i]=c?c[i]:0;
    }
    bool operator==(const Key& b)const {
        return flags==b.flags&&!memcmp(yields,b.yields,sizeof(yields))
            &&!memcmp(commerce,b.commerce,sizeof(commerce));
    }
    unsigned hash()const {
        unsigned h=flags;
        for(int i=0;i<3;++i)h=h*16777619u+(unsigned short)yields[i];
        for(int i=0;i<4;++i)h=h*16777619u+(unsigned short)commerce[i];
        return h;
    }
};
template<int Slots> struct Memo {
    struct Entry {Key key;int value;Entry(const Key& k,int v):key(k),value(v){}};
    // Only live entries are constructed; avoid default keys and heap allocation.
    union Storage {double align;char bytes[sizeof(Entry)];};
    Storage rows[Slots];bool valid[Slots];
    Memo(){memset(valid,0,sizeof(valid));}
    bool find(const Key& k,int& v)const {
        unsigned i=k.hash()%Slots;
        if(!valid[i])return false;
        const Entry& e=*reinterpret_cast<const Entry*>(rows[i].bytes);
        if(!(e.key==k))return false;v=e.value;return true;
    }
    void put(const Key& k,int v){unsigned i=k.hash()%Slots;new(rows[i].bytes)Entry(k,v);valid[i]=true;}
};
}
