"""Real source-count buffer: unused work, warm/empty reuse and native ordering."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvPlayerAI.cpp').read_text(encoding='latin1')
body=function(source,'void CvPlayerAI::AI_doDiplo(')
old=function(subprocess.check_output(['git','show','60710cdea:Sources/CvPlayerAI.cpp'],cwd=ROOT).decode('latin1'),'void CvPlayerAI::AI_doDiplo(')
lazy=body[body.index('\tbool receivableTechsReady ='):body.index('\tfor (int iPass')]
eager=function(old,'if (routineDiplomacy)')
fixture=r'''
#include <vector>
#include <unordered_map>
#include <utility>
#include <cassert>
#include <cstdio>
#define PROFILE(name)
#define LOG_BBAI_PLAYER(level,...)
enum {MAX_PC_PLAYERS=8,TRADE_TECHNOLOGIES=0};typedef int PlayerTypes;typedef int TechTypes;
namespace stdext {template<class K,class V>using hash_map=std::unordered_map<K,V>;}
struct TradeData {int tech;};void setTradeItem(TradeData*d,int,int t){d->tech=t;}
std::vector<std::pair<int,int> > calls;
struct Player {bool alive,allowed[8][90];int id,team;
 bool isAlive()const{return alive;}int getTeam()const{return team;}
 bool canTradeItem(int owner,const TradeData& item,bool)const{calls.push_back(std::make_pair(id,item.tech));return allowed[owner][item.tech];}
}players[8];
#define GET_PLAYER(p) players[p]
struct Globals {int getNumTechInfos()const{return 90;}}GC;
namespace TradeDecisionCache {bool useIndex;std::vector<int> known[4];bool indexed(){return useIndex;}const std::vector<int>&knownTechnologies(int t){return known[t];}}
namespace DiplomacyCostProfile {enum {DiploTechSources=0};struct Scope {Scope(int,int,int){}};}
struct Owner {int id;bool contact[8],talk[8];int getID()const{return id;}int getTeam()const{return players[id].team;}
 bool canContact(int p)const{return contact[p];}bool AI_isWillingToTalk(int p)const{return talk[p];}
 stdext::hash_map<int,int> before()const;stdext::hash_map<int,int> after(bool,int)const;
};
stdext::hash_map<int,int> Owner::before()const {bool routineDiplomacy=true;TradeData item;stdext::hash_map<int,int> receivableTechs;
'''+eager+r'''
 return receivableTechs;
}
stdext::hash_map<int,int> Owner::after(bool used,int repeats)const {TradeData item;stdext::hash_map<int,int> receivableTechs;
'''+lazy+r'''
 if(used)for(int i=0;i<repeats;++i)ensureReceivableTechs();
 return receivableTechs;
}
unsigned seed=721;int rnd(int n){seed=seed*1664525u+1013904223u;return(seed>>8)%n;}
int main(){long checks=0,skipped=0;
 for(int world=0;world<3000;++world){bool known[4][90];
  for(int t=0;t<4;++t){TradeDecisionCache::known[t].clear();for(int k=0;k<90;++k){known[t][k]=rnd(3)!=0;if(known[t][k])TradeDecisionCache::known[t].push_back(k);}}
  for(int p=0;p<8;++p){players[p].id=p;players[p].team=p%4;players[p].alive=rnd(5)!=0;
   for(int owner=0;owner<8;++owner)for(int k=0;k<90;++k)players[p].allowed[owner][k]=known[p%4][k]&&rnd(4)==0;}
  Owner owner;owner.id=rnd(8);for(int p=0;p<8;++p){owner.contact[p]=rnd(3)!=0;owner.talk[p]=rnd(3)!=0;}
  TradeDecisionCache::useIndex=world%2;
  calls.clear();const auto expected=owner.before();const auto expectedCalls=calls;
  calls.clear();assert(owner.after(false,30).empty()&&calls.empty());skipped+=expectedCalls.size();
  assert(owner.after(true,30)==expected&&calls==expectedCalls);++checks;
  // A later request starts from the changed live world, rather than an eager
  // snapshot taken before earlier deal reviews. No second persistent cache.
  for(int p=0;p<8;++p)for(int k=0;k<90;++k)players[p].allowed[owner.id][k]=false;
  calls.clear();assert(owner.after(true,40).empty());assert(calls==expectedCalls);++checks;
 }
 printf("PASS %ld actual technology-source buffer contracts: native counts/order, indexed/full traversal, zero unused queries, one build for 30/40 warm or empty requests, changed-world snapshot; %ld eager eligibility calls skipped by unused buffers\n",checks,skipped);
}
'''
compile_and_run(fixture,'lazy_tech_sources')
