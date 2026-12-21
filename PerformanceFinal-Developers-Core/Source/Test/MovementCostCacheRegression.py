"""Collision-safe storage vs an exact ordered-map reference, with VC71."""
from NativeRegression import compile_and_run
compile_and_run(r'''
#include <cassert>
#include <cstdio>
#include <map>
#include <vector>
#define private public
#include "MovementCostCache.h"
#undef private
struct Less{bool operator()(const MovementCostCache::Key&a,const MovementCostCache::Key&b)const{for(int i=0;i<MovementCostCache::Key::COUNT;++i)if(a.data[i]!=b.data[i])return a.data[i]<b.data[i];return false;}};
unsigned seed=98761;unsigned rnd(){seed=seed*1664525U+1013904223U;return seed>>8;}
int main(){MovementCostCache cache;std::map<MovementCostCache::Key,int,Less> ref;
 for(int i=0;i<500000;++i){MovementCostCache::Key k;k.data[0]=rnd()%80;k.data[3]=rnd()%80;int op=rnd()%100;
  if(op<60){int v=rnd()%2000;ref[k]=v;cache.set(k,v);}
  else if(op==99&&i%10000==0){ref.clear();cache.clear();}
  else{std::map<MovementCostCache::Key,int,Less>::const_iterator it=ref.find(k);assert(cache.get(k)==(it==ref.end()?-1:it->second));}
  assert(cache.size()==ref.size());
 }
 MovementCostCache::Key a,b;a.data[0]=1;b.data[0]=2;b.data[1]=((2166136261U^1U)*16777619U)^((2166136261U^2U)*16777619U);
 assert(a.hash()==b.hash()&&!(a==b));cache.set(a,40);cache.set(b,100);assert(cache.get(a)==40&&cache.get(b)==100);
 cache.m_generation=~0U;cache.clear();assert(cache.m_generation==1&&cache.get(a)==-1);
 puts("PASS 500000 full-key storage operations vs exact reference; identical hashes, growth, overwrites, clear and generation wrap.");}
''', 'MovementCostCacheRegression')
