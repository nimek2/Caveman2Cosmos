#include "CitizenYieldKernel.h"
#include "CitizenPassCache.h"
namespace CitizenYieldWork {
using namespace CitizenYieldKernel;
struct State {bool nested;State():nested(false){}};
inline State& state(){static State s;return s;}
struct Frame {int values[SLOT_COUNT];bool known[SLOT_COUNT];Frame(){for(int i=0;i<SLOT_COUNT;++i){values[i]=0;known[i]=false;}}};
struct Pass;inline Pass*& activePass(){static Pass* p=NULL;return p;}
struct Pass {const CvCityAI* city;Pass* previous;Frame frame;CitizenPassCache::Memo<128> memo;
 explicit Pass(const CvCityAI& c):city(&c),previous(activePass()){activePass()=this;}~Pass(){activePass()=previous;}};
struct PassScope {Pass* pass;explicit PassScope(const CvCityAI& c):pass(new Pass(c)){}~PassScope(){delete pass;}
 private:PassScope(const PassScope&);PassScope& operator=(const PassScope&);};
struct LiveReader {const CvCityAI& city;Frame& frame;LiveReader(const CvCityAI& c,Frame& f):city(c),frame(f){}
 int raw(int f,int a){switch(f){
#include "CitizenYieldReadCases.inl"
 default:throw 1;}}
 int read(int f,int a){const int slot=f*ARG_COUNT+a;if(!frame.known[slot]){frame.values[slot]=raw(f,a);frame.known[slot]=true;}return frame.values[slot];}
};
bool evaluate(const CvCityAI& city,short* y,short* co,bool a,bool b,bool d,bool e,bool f,bool g,int& value){
 State& s=state();Pass* local=activePass();if(s.nested||!local||local->city!=&city)return false;
 CitizenPassCache::Key k(y,co,(a?1u:0u)|(b?2u:0u)|(d?4u:0u)|(e?8u:0u)|(f?16u:0u)|(g?32u:0u));
 if(local->memo.find(k,value)){return true;}s.nested=true;
 try{LiveReader reader(city,local->frame);value=CitizenYieldKernel::score(reader,y,co,a,b,d,e,f,g);local->memo.put(k,value);}catch(...){s.nested=false;throw;}
 s.nested=false;return true;
}
}
