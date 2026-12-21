#pragma once
// Streaming ZIP32. V5 files are already compressed. Older entries may reuse
// unchanged blocks of the newest complete file. Each delta is independent.
#include <stdio.h>
#include <string.h>

namespace DiagnosticArchive {
enum { History=8, Block=4096, MaxEntries=64 };
struct Turns {
    int numbers[History];
    unsigned count;
    void push(int turn) {
        unsigned n=0;
        for(unsigned i=0;i<count;++i)
            if(numbers[i]<turn && turn-numbers[i]<History) numbers[n++]=numbers[i];
        numbers[n++]=turn;
        count=n;
    }
};
struct Zip {
    struct Entry { char name[96]; unsigned start,size,crc; };
    FILE* out;
    Entry entries[MaxEntries];
    unsigned count,offset,table[256];
    bool ok;
    explicit Zip(FILE* file):out(file),count(0),offset(0),ok(file!=NULL) {
        for(unsigned i=0;i<256;++i){
            unsigned c=i;
            for(int j=0;j<8;++j)c=(c>>1)^((c&1)?0xedb88320U:0);
            table[i]=c;
        }
    }
    void emit(const void* p,unsigned n){
        if(!ok || n>0xfffffffeU-offset || fwrite(p,1,n,out)!=n) {ok=false;return;}
        offset+=n;
    }
    void u16(unsigned x){unsigned short v=(unsigned short)x;emit(&v,2);}
    void u32(unsigned x){emit(&x,4);}
    void header(const Entry& e,bool central){
        u32(central?0x02014b50:0x04034b50);
        if(central)u16(20);
        u16(20);u16(8);u16(0);u16(0);u16(33);
        u32(e.crc);u32(e.size);u32(e.size);
        unsigned n=(unsigned)strlen(e.name);
        u16(n);u16(0);
        if(central){u16(0);u16(0);u16(0);u32(0);u32(e.start);}
        emit(e.name,n);
    }
    void begin(const char* name){
        if(count>=MaxEntries || strlen(name)>=sizeof(entries[0].name)){ok=false;return;}
        Entry& e=entries[count++];
        strcpy(e.name,name);e.start=offset;e.size=e.crc=0;
        header(e,false);e.crc=~0U;
    }
    void append(const void* bytes,unsigned n){
        if(!ok)return;
        Entry& e=entries[count-1];
        emit(bytes,n);
        const unsigned char* data=(const unsigned char*)bytes;
        for(unsigned i=0;i<n;++i)e.crc=table[(e.crc^data[i])&255]^(e.crc>>8);
        e.size+=n;
    }
    void end(){
        if(!ok)return;
        Entry& e=entries[count-1];e.crc=~e.crc;
        u32(0x08074b50);u32(e.crc);u32(e.size);u32(e.size);
    }
    void text(const char* name,const char* value){begin(name);append(value,(unsigned)strlen(value));end();}
    void copy(const char* name,FILE* input){
        begin(name);
        unsigned char buf[32768];
        while(ok){
            unsigned n=(unsigned)fread(buf,1,sizeof(buf),input);
            if(n)append(buf,n);
            if(n<sizeof(buf)){if(ferror(input))ok=false;break;}
        }
        end();
    }
    void save(int turn,FILE* input,FILE* base,int newest){
        char name[80];
        unsigned char a[Block],b[Block];
        // Sample up to 64 KiB before opting into delta encoding.
        unsigned hits=0;
        if(base){
            rewind(base);
            for(int i=0;i<16;++i){
                if(fread(a,1,Block,input)!=Block || fread(b,1,Block,base)!=Block)break;
                if(!memcmp(a,b,Block))++hits;
            }
            if(ferror(input)||ferror(base)){ok=false;return;}
            rewind(input);rewind(base);
        }
        if(hits<4){
            sprintf(name,"Turn_%d.CivBeyondSwordSave",turn);
            copy(name,input);
            return;
        }
        sprintf(name,"Turn_%d.delta",turn);
        begin(name);
        append("DS01",4);append(&newest,4);
        while(ok){
            unsigned n=(unsigned)fread(a,1,Block,input);
            if(!n)break;
            unsigned token=n;
            if(fread(b,1,n,base)==n && !memcmp(a,b,n))token|=0x80000000U;
            append(&token,4);
            if(token==n)append(a,n);
        }
        if(ferror(input)||ferror(base))ok=false;
        end();
    }
    bool finish(){
        unsigned start=offset;
        for(unsigned i=0;i<count;++i)header(entries[i],true);
        unsigned size=offset-start;
        u32(0x06054b50);u16(0);u16(0);u16(count);u16(count);u32(size);u32(start);u16(0);
        return ok && !fflush(out);
    }
};
}
