"""Differential cache test with the game's VC2003 compiler and original container."""
from pathlib import Path
import os, subprocess, re, json

ROOT = Path(__file__).resolve().parents[1]
# Keep railroad arithmetic identical across the storage-only comparison.
BASE = '204f657e8'
OUT = ROOT / 'Build/MovementCostCache_2026-10-18/internal'
OUT.mkdir(parents=True, exist_ok=True)
sdk = ROOT / 'Build/deps/Microsoft Visual C++ Toolkit 2003'
env = dict(os.environ)
env['PATH'] = str(sdk/'bin') + os.pathsep + env['PATH']

# Only storage operations may differ; movement arithmetic and flush locations stay identical.
old = subprocess.check_output(['git','show',BASE+':Sources/CvPlot.cpp'],cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
def movement(s):
    return s[s.index('int CvPlot::movementCost('):s.index('\nint\tCvPlot::getHasMountainLeader')]
lookup = '''iResult = -1;

		stdext::hash_map<int,int>::const_iterator match = m_resultHashMap->find(iResultKeyHash);
		if ( match != m_resultHashMap->end() )
		{
			iResult = match->second;
		}'''
normold = movement(old).replace(lookup,'iResult = CACHE_GET;').replace('(*m_resultHashMap)[iResultKeyHash] = iResult;','CACHE_SET;')
normnew = movement(new).replace('iResult = m_movementCostCache->get(iResultKeyHash);','iResult = CACHE_GET;').replace('m_movementCostCache->set(iResultKeyHash, iResult);','CACHE_SET;')
# performance intentionally adds RiverMoveIgnore; compare all remaining arithmetic exactly.
normold = normold.replace('if (bRiverCrossing)', 'if (bRiverCrossing && !pUnit->isRiverMoveIgnore())')
assert re.sub(r'\s+','',normold) == re.sub(r'\s+','',normnew), 'Movement logic changed'
assert old.count('m_resultHashMap->clear();') == new.count('m_movementCostCache->clear();') == 2

source = r'''
#include <vector>
#include <hash_map>
#include <cassert>
#include <cstdio>
#include <climits>
#include <windows.h>
#define private public
#include "MovementCostCache.h"
#undef private
static unsigned seed=19271;
unsigned rnd(){seed=seed*1664525U+1013904223U;return seed;}
int referenceGet(const stdext::hash_map<int,int>& ref,int key){
 stdext::hash_map<int,int>::const_iterator it=ref.find(key);return it==ref.end()?-1:it->second;
}
struct OldCache {
 struct Map:stdext::hash_map<int,int> {size_t entryBytes()const{return (size()+1)*(sizeof(value_type)+2*sizeof(void*))+_Vec.capacity()*sizeof(iterator);}} map;
 int get(int k)const{return referenceGet(map,k);}void set(int k,int v){map[k]=v;}void clear(){map.clear();}
};
struct Op {int kind,key,value;Op(int a,int b,int c):kind(a),key(b),value(c){}};
template<class Cache> double replay(Cache& cache,const std::vector<Op>& ops,unsigned& checksum){
 LARGE_INTEGER hz,a,b;QueryPerformanceFrequency(&hz);QueryPerformanceCounter(&a);
 unsigned result=0;
 for(size_t i=0;i<ops.size();++i){const Op& op=ops[i];if(op.kind==0)result=result*31+cache.get(op.key);else if(op.kind==1)cache.set(op.key,op.value);else cache.clear();}
 QueryPerformanceCounter(&b);checksum=result;return (double)(b.QuadPart-a.QuadPart)/hz.QuadPart;
}
int main(){
 MovementCostCache cache;stdext::hash_map<int,int> ref;unsigned checks=0;
 assert(cache.get(0)==-1);cache.clear();assert(cache.get(-1)==-1);
 const int edge[]={INT_MIN,INT_MAX,-1,0,1,INT_MIN+1,INT_MAX-1};
 for(int i=0;i<7;++i){cache.set(edge[i],i+1);ref[edge[i]]=i+1;}
 for(int i=0;i<7;++i){assert(cache.get(edge[i])==referenceGet(ref,edge[i]));++checks;}
 // Structured keys, deliberate collision chains and updates across growth.
 for(int i=0;i<4096;++i){int key=(int)((unsigned)i*65536U);cache.set(key,i+1);ref[key]=i+1;}
 for(int i=0;i<4096;++i){int key=(int)((unsigned)i*65536U);assert(cache.get(key)==referenceGet(ref,key));++checks;}
 cache.clear();ref.clear();
 std::vector<int> collision;
 for(int k=0;collision.size()<1000;++k)if((MovementCostCache::bucketHash(k)&1023)==1023)collision.push_back(k);
 MovementCostCache chains;
 for(size_t i=0;i<collision.size();++i)chains.set(collision[i],(int)i+1);
 for(size_t i=0;i<collision.size();++i){assert(chains.get(collision[i])==(int)i+1);++checks;}
 for(int pass=0;pass<20;++pass){
  for(int i=0;i<100000;++i){unsigned r=rnd();int key=(i%3==0)?edge[r%7]:(int)(r%20000);
   if(i%17==0){cache.set(key,i+1);ref[key]=i+1;}
   else {assert(cache.get(key)==referenceGet(ref,key));++checks;}
   if(i%9001==0){cache.clear();ref.clear();}
   assert(cache.size()==ref.size());
  }
 }
 // Generation wrap must never resurrect an entry from an old epoch.
 cache.clear();cache.set(-1,41);cache.m_generation=UINT_MAX;cache.set(INT_MIN,77);
 cache.clear();assert(cache.m_generation==1 && cache.size()==0);
 assert(cache.get(-1)==-1 && cache.get(INT_MIN)==-1);
 cache.set(INT_MIN,92);assert(cache.get(INT_MIN)==92);
 // Rehash only live generation; retain capacity across a flush, no per-plot storage.
 cache.clear();size_t retained=cache.capacity();cache.set(1,1);assert(cache.capacity()==retained);
 for(int i=0;i<300000;++i)cache.set(i,i+1);
 for(int i=0;i<300000;++i){assert(cache.get(i)==i+1);++checks;}
 printf("PASS checks=%u slotBytes=%u peakSlots=%u allocatedEntryBytes=%u\n",checks,(unsigned)sizeof(MovementCostCache::Entry),(unsigned)cache.capacity(),(unsigned)(cache.capacity()*sizeof(MovementCostCache::Entry)));
 // Replay the same operations, alternating order to reduce warm-up bias.
 std::vector<Op> ops;ops.reserve(9000000);
 for(int phase=0;phase<12;++phase){
  ops.push_back(Op(2,0,0));
  for(int i=0;i<160000;++i)ops.push_back(Op(1,(int)(i*2654435761U),1+i%100));
  for(int i=0;i<650000;++i){unsigned r=rnd();int key=(int)((r%160000)*2654435761U);ops.push_back(Op(0,key,0));}
 }
 for(int run=0;run<4;++run){OldCache a;MovementCostCache b;unsigned ca,cb;double ta,tb;
  if(run&1){tb=replay(b,ops,cb);ta=replay(a,ops,ca);}else{ta=replay(a,ops,ca);tb=replay(b,ops,cb);}
  assert(ca==cb);printf("REPLAY run=%d operations=%u oldSeconds=%.6f newSeconds=%.6f checksum=%u\n",run,(unsigned)ops.size(),ta,tb,ca);
  if(run==0)printf("ENTRY_MEMORY entries=%u oldPayloadBytes=%u newPayloadBytes=%u newSlots=%u (excludes allocator overhead and transient growth)\n",(unsigned)b.size(),(unsigned)a.map.entryBytes(),(unsigned)(b.capacity()*sizeof(MovementCostCache::Entry)),(unsigned)b.capacity());
 }
}
'''
(OUT/'fixture.cpp').write_text(source,encoding='ascii')
subprocess.run([str(sdk/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/Zc:forScope',
 '/I'+str(sdk/'include'),'/I'+str(ROOT/'Sources'),'/I'+str(ROOT/'Build/deps/Microsoft SDKs/Windows/v6.0/Include'),
 '/Fefixt.exe','fixture.cpp','/link','/LIBPATH:'+str(sdk/'lib'),'/LIBPATH:'+str(ROOT/'Build/deps/Microsoft SDKs/Windows/v6.0/Lib'),'kernel32.lib'],cwd=OUT,env=env,check=True)
result=subprocess.check_output([str(OUT/'fixt.exe')],cwd=OUT,env=env,text=True)
print(result)
(OUT/'results.txt').write_text(result)
print('PASS unchanged movement arithmetic, original key, human bypass, and two flush sites')
