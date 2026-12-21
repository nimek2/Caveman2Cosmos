"""Actual foreign-city counter and valuation fragment, with frozen old formula.

No game runs. Benchmark timing applies only to this synthetic workload.
"""
import re
from NativeRegression import ROOT, compile_and_run, function

source = (ROOT/'Sources/CvPlayerAI.cpp').read_text(encoding='latin1')
tech = function(source, 'int CvPlayerAI::AI_techValue(')
assert tech.count('iConnectedForeignCities') == 2
assert tech.count('countPotentialForeignTradeCitiesConnected()') == 1
declaration = re.search(r'const int iConnectedForeignCities\s*=.*?;', tech, re.S).group()
value = re.search(r'iValue \+= \(kTech.getTradeRoutes\(\).*?;', tech).group()
counter = function((ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1'),
                   'int CvPlayer::countPotentialForeignTradeCitiesConnected(')
counter = counter.replace('PROFILE_EXTRA_FUNC();', '++counterCalls;')

fixture = r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <chrono>
typedef int PlayerTypes;
const int MAX_PC_PLAYERS=38;
long counterCalls=0,groupReads=0;
struct CvPlotGroup{} groups[6];
struct CvCity {
 const CvPlotGroup*group;
 const CvPlotGroup*plotGroup(int)const{++groupReads;return group;}
 struct Predicate {const CvPlotGroup*group;bool operator()(const CvCity*c)const{return c->plotGroup(0)==group;}};
 struct Accessor {Predicate operator==(const CvPlotGroup*g)const{Predicate p={g};return p;}};
 struct fn {static Accessor plotGroup(int){return Accessor();}};
};
namespace algo {template<class C,class P>int count_if(const C&c,P p){return(int)std::count_if(c.begin(),c.end(),p);}}
struct CvTeam {bool trade[MAX_PC_PLAYERS];bool isFreeTrade(int t)const{return trade[t];}}teams[MAX_PC_PLAYERS];
struct Tech;
struct CvPlayer {
 int id,team;bool alive;CvCity*capital;std::vector<const CvCity*>towns;
 int getID()const{return id;}int getTeam()const{return team;}int getNumCities()const{return(int)towns.size();}
 bool isAliveAndTeam(int t,bool equal)const{return alive&&((team==t)==equal);}
 const CvCity*getCapitalCity()const{return capital;}
 const std::vector<const CvCity*>&cities()const{return towns;}
 int countPotentialForeignTradeCitiesConnected()const;
};CvPlayer players[MAX_PC_PLAYERS];
#define GET_PLAYER(p) players[p]
#define GET_TEAM(t) teams[t]
struct Tech {int routes;int getTradeRoutes()const{return routes;}};
'''
fixture += counter + '\n'
for name, decl in [('oldValue', 'int iConnectedForeignCities = countPotentialForeignTradeCitiesConnected();'),
                   ('newValue', declaration)]:
    fixture = fixture.replace(' int countPotentialForeignTradeCitiesConnected()const;',
        ' int '+name+'(const Tech&,bool,int)const;\n int countPotentialForeignTradeCitiesConnected()const;', 1)
    fixture += 'int CvPlayer::'+name+'(const Tech&kTech,bool bFinancialTrouble,int iValue)const{\n'+decl+'\n'+value+'\nreturn iValue;\n}\n'
fixture += r'''
unsigned state=29;unsigned rnd(unsigned n){state=state*1664525U+1013904223U;return(state>>8)%n;}
volatile int sink=0;
int main(){
 CvCity cities[309];for(int i=0;i<309;++i)cities[i].group=&groups[i%6];
 for(int p=0;p<MAX_PC_PLAYERS;++p){CvPlayer&v=players[p];v.id=v.team=p;v.alive=true;v.capital=&cities[p];
  for(int i=p;i<309;i+=MAX_PC_PLAYERS)v.towns.push_back(&cities[i]);
  for(int q=0;q<MAX_PC_PLAYERS;++q)teams[p].trade[q]=q!=p;}
 long comparisons=0,skipped=0;
 for(int i=0;i<100000;++i){CvPlayer&p=players[rnd(MAX_PC_PLAYERS)];
  Tech tech={(int)rnd(5)-2};bool financial=rnd(2)!=0;int base=(int)rnd(100000)-50000;
  p.capital=rnd(5)?&cities[rnd(309)]:NULL;
  cities[rnd(309)].group=rnd(8)?&groups[rnd(6)]:NULL;
  int other=rnd(MAX_PC_PLAYERS);players[other].alive=rnd(8)!=0;teams[p.team].trade[other]=rnd(2)!=0;
  long calls=counterCalls;int old=p.oldValue(tech,financial,base);assert(counterCalls==calls+1);
  calls=counterCalls;long reads=groupReads;int now=p.newValue(tech,financial,base);
  assert(old==now);assert(counterCalls==calls+(tech.routes!=0));
  if(tech.routes==0){assert(groupReads==reads);++skipped;}++comparisons;
 }
 printf("PASS technology: %ld identical values; %ld zero-modifier network scans skipped; positive/negative modifiers, financial trouble, missing/disconnected capital, contacts and city groups\n",comparisons,skipped);
 // Identical 10,000 valuations, 95%% with no trade-route modifier.
 players[0].capital=&cities[0];for(int p=0;p<MAX_PC_PLAYERS;++p){players[p].alive=true;teams[0].trade[p]=p!=0;}
 for(int optimized=0;optimized<2;++optimized){counterCalls=groupReads=0;auto start=std::chrono::steady_clock::now();
  for(int i=0;i<10000;++i){Tech t={i%20==0?1:0};sink+=optimized?players[0].newValue(t,false,1):players[0].oldValue(t,false,1);}
  double ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count();
  printf("BENCH technology %s: %.3f ms; %ld counter calls; %ld city-group reads\n",optimized?"conditional":"unconditional",ms,counterCalls,groupReads);
  assert(counterCalls==(optimized?500:10000));
 }
}
'''

if __name__ == '__main__':
    compile_and_run(fixture, 'tech_trade_connection')
