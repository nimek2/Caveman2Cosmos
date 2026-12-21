"""Independent deal oracle and production serial-cache lifecycle, Clang 23 x86."""
from pathlib import Path
import argparse, os, subprocess

ROOT = Path(__file__).resolve().parents[1]


def fixture():
    return r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <algorithm>
#include "DiplomacyDealIndex.h"
#include "TradeDecisionStore.h"
#define FAssert assert
#define foreach_(declaration, range) for (declaration : range)
enum {MAX_PLAYERS=6, MAX_TEAMS=4, NO_PLAYER=-1, RESOURCE, VASSAL, SURRENDER};
typedef int PlayerTypes;
struct TradeData {int m_eItemType;};
template<class T> struct CLLNode {T m_data; CLLNode* next;};
struct TradeList {int size,value;};
struct CvDeal {
 int id,first,second;bool peace,mature,blocked[2];
 TradeList trades[2];CLLNode<TradeData> nodes[2][2];
 int getID()const{return id;}int getFirstPlayer()const{return first;}int getSecondPlayer()const{return second;}
 int getLengthFirstTrades()const{return trades[0].size;}int getLengthSecondTrades()const{return trades[1].size;}
 bool isPeaceDeal()const{return peace;}int turnsToCancel()const{return mature?0:1;}
 static bool isVassal(int type){return type==VASSAL||type==SURRENDER;}
 CLLNode<TradeData>* head(int side){for(int i=0;i<trades[side].size;++i)nodes[side][i].next=i+1<trades[side].size?&nodes[side][i+1]:NULL;return trades[side].size?nodes[side]:NULL;}
 CLLNode<TradeData>* headFirstTradesNode(){return head(0);}CLLNode<TradeData>* headSecondTradesNode(){return head(1);}
 CLLNode<TradeData>* nextFirstTradesNode(CLLNode<TradeData>*n){return n->next;}CLLNode<TradeData>* nextSecondTradesNode(CLLNode<TradeData>*n){return n->next;}
 bool isUncancelableVassalDeal(int observer,void*)const{
  for(int side=0;side<2;++side)for(int i=0;i<trades[side].size;++i){int type=nodes[side][i].m_data.m_eItemType;
   if(isVassal(type)&&observer==(side?first:second))return true;
   if(type==SURRENDER&&blocked[side])return true;}
  return false;
 }
 const TradeList*getFirstTrades()const{return &trades[0];}const TradeList*getSecondTrades()const{return &trades[1];}
};
TradeDecisionStore::EvaluationMemo memo;
bool members=false,database=false,invalidateDuringValue=false;
namespace TradeDecisionCache {
 bool snapshotEpoch(unsigned& epoch){if(!memo.active()||members||database)return false;epoch=memo.epoch();return true;}
}
std::vector<int> calls;
struct Player {
 int id,team;int getTeam()const{return team;}
 int AI_dealVal(int other,const TradeList*list)const{
  calls.push_back(id*10000+other*100+list->value);
  if(invalidateDuringValue){invalidateDuringValue=false;memo.invalidate();}
  return list->value*(id+1)+other;
 }
} players[MAX_PLAYERS];
#define GET_PLAYER(p) players[p]
static int captureReads=0;
struct Game {
 std::vector<CvDeal> values;std::vector<CvDeal>&deals(){++captureReads;return values;}
 CvDeal* getDeal(int id){for(unsigned i=0;i<values.size();++i)if(values[i].id==id)return &values[i];return NULL;}
} game;
struct Globals {Game&getGame(){return game;}} GC;
// The actual production implementation; only its game objects are modeled.
#define CIV4_DEAL_H
#include "DiplomacyDealCache.inl"
unsigned seed=183;
unsigned randomValue(unsigned max){seed=seed*1664525u+1013904223u;return (seed>>8)%max;}
bool cancelable(const DiplomacyDealIndex::Deal& d,int observer){
 if(d.firstVassal&&observer==d.second)return false;
 if(d.secondVassal&&observer==d.first)return false;
 if(d.revoltBlocked)return false;
 return d.mature;
}
void numericOracle(){
 DiplomacyDealIndex::Snapshot<51,51> snapshot;unsigned checks=0;
 for(int pass=0;pass<160;++pass){
  snapshot.deals.resize(pass?randomValue(500):0);
  for(unsigned i=0;i<snapshot.deals.size();++i){DiplomacyDealIndex::Deal& d=snapshot.deals[i];
   d.id=i*3+7;d.first=randomValue(51);d.second=randomValue(51);d.firstTeam=randomValue(51);d.secondTeam=randomValue(51);
   d.firstTrades=randomValue(2)!=0;d.secondTrades=randomValue(2)!=0;d.peace=randomValue(8)==0;d.mature=randomValue(4)!=0;
   d.revoltBlocked=randomValue(10)==0;d.firstVassal=randomValue(20)==0;d.secondVassal=randomValue(20)==0;}
  snapshot.build();
  for(int p=0;p<51;++p)for(int team=0;team<51;++team){
   bool trading[2]={false,false};std::vector<DiplomacyDealIndex::Entry> entries;
   for(unsigned i=0;i<snapshot.deals.size();++i){const DiplomacyDealIndex::Deal& d=snapshot.deals[i];if(d.peace)continue;
    bool outgoing=(d.first==p&&d.secondTeam==team&&d.firstTrades)||(d.second==p&&d.firstTeam==team&&d.secondTrades);
    if(outgoing){trading[1]=true;if(cancelable(d,p))trading[0]=true;}
    if(!cancelable(d,p))continue;
    if(d.firstTeam==team&&d.secondTrades){DiplomacyDealIndex::Entry e;e.id=d.id;e.first=true;entries.push_back(e);}
    if(d.secondTeam==team&&d.firstTrades){DiplomacyDealIndex::Entry e;e.id=d.id;e.first=false;entries.push_back(e);}}
   const DiplomacyDealIndex::Row<51>& row=snapshot.rows[p];
   assert(row.trading[team][0]==trading[0]&&row.trading[team][1]==trading[1]);
   assert(row.offset[team+1]-row.offset[team]==entries.size());
   for(unsigned k=0;k<entries.size();++k){const DiplomacyDealIndex::Entry& got=row.prices[row.offset[team]+k];assert(got.id==entries[k].id&&got.first==entries[k].first);}
   ++checks;
  }
 }
 assert(checks==160u*51u*51u);
 printf("PASS %u independent deal-index observer/team comparisons\n",checks);
}
bool referenceTrading(int player,int team,bool all){
 for(unsigned i=0;i<game.values.size();++i){CvDeal& d=game.values[i];
  if((all||(d.mature&&!d.isUncancelableVassalDeal(player,NULL)))&&!d.peace){
   if(d.first==player&&players[d.second].team==team&&d.trades[0].size)return true;
   if(d.second==player&&players[d.first].team==team&&d.trades[1].size)return true;}}
 return false;
}
int referencePrice(int observer,int team){
 int value=0;
 for(unsigned i=0;i<game.values.size();++i){CvDeal& d=game.values[i];
  if(d.mature&&!d.isUncancelableVassalDeal(observer,NULL)&&!d.peace){
   if(players[d.first].team==team&&d.trades[1].size)value+=players[d.first].AI_dealVal(d.second,&d.trades[1])*(d.trades[0].size==0?2:1);
   if(players[d.second].team==team&&d.trades[0].size)value+=players[d.second].AI_dealVal(d.first,&d.trades[0])*(d.trades[1].size==0?2:1);}}
 return value;
}
void checkRuntime(){
 for(int player=0;player<MAX_PLAYERS;++player)for(int team=0;team<MAX_TEAMS;++team){
  for(int other=0;other<MAX_PLAYERS;++other){std::vector<int> expected,got;
   for(unsigned i=0;i<game.values.size();++i){const CvDeal& d=game.values[i];
    if((d.first==player&&d.second==other)||(d.second==player&&d.first==other))expected.push_back(d.id);}
   assert(DiplomacyDealCache::between(player,other,got)&&got==expected);
  }
  for(int all=0;all<2;++all){bool got=false;assert(DiplomacyDealCache::trading(player,team,all!=0,got));assert(got==referenceTrading(player,team,all!=0));}
  calls.clear();int expected=referencePrice(player,team);std::vector<int> order=calls;calls.clear();int got=-1;
  assert(DiplomacyDealCache::price(player,team,got)&&got==expected);assert(calls==order);calls.clear();
  assert(DiplomacyDealCache::price(player,team,got)&&got==expected&&calls.empty());
 }
}
int main(){
 numericOracle();for(int p=0;p<MAX_PLAYERS;++p){players[p].id=p;players[p].team=p%MAX_TEAMS;}
 bool trading;int price;
 assert(!DiplomacyDealCache::trading(0,1,false,trading));
 memo.begin();
 // Unused evaluation scopes do not capture deals or allocate observer rows.
 for(int i=0;i<100;++i){DiplomacyDealCache::Evaluation unused;}
 assert(captureReads==0);
 {
  DiplomacyDealCache::Evaluation lazy;
  // The first query sees the current metadata, not scope-entry state.
  game.values.resize(1);CvDeal& d=game.values[0];
  d.id=91;d.first=0;d.second=1;d.peace=false;d.mature=true;
  for(int side=0;side<2;++side){d.blocked[side]=false;d.trades[side].size=1;d.trades[side].value=3;d.nodes[side][0].m_data.m_eItemType=RESOURCE;}
  assert(DiplomacyDealCache::trading(0,1,false,trading)&&trading);
  assert(captureReads==1);
  for(int p=0;p<MAX_PLAYERS;++p)assert(DiplomacyDealCache::runtime->rowReady[p]==(p==0));
  for(int i=0;i<100;++i)assert(DiplomacyDealCache::trading(0,1,false,trading)&&trading);
  assert(captureReads==1);
 }
 for(int i=0;i<100;++i){DiplomacyDealCache::Evaluation unused;}
 assert(captureReads==1);
 puts("PASS 200 unused scopes without a capture; only the queried observer row is built; 100 warm queries reuse it");
 {
  DiplomacyDealCache::Evaluation evaluation;
  for(int pass=0;pass<120;++pass){
   memo.beginMutation();assert(!DiplomacyDealCache::price(0,1,price));
   game.values.resize(pass?randomValue(40):0);
   for(unsigned i=0;i<game.values.size();++i){CvDeal& d=game.values[i];d.id=i*3+1;d.first=randomValue(MAX_PLAYERS);d.second=randomValue(MAX_PLAYERS);
    d.peace=randomValue(8)==0;d.mature=randomValue(3)!=0;
    for(int side=0;side<2;++side){d.blocked[side]=randomValue(2)!=0;d.trades[side].size=randomValue(3);d.trades[side].value=randomValue(40);
     for(int n=0;n<2;++n)d.nodes[side][n].m_data.m_eItemType=randomValue(4);}}
   memo.endMutation();checkRuntime();
   // Technology/reset epochs and membership/database suspension reuse the
   // same production barrier API; no second invalidation list can go stale.
   for(unsigned i=0;i<game.values.size();++i)++game.values[i].trades[0].value;
   memo.invalidate();checkRuntime();
   members=true;assert(!DiplomacyDealCache::trading(0,1,false,trading));std::swap(players[0].team,players[1].team);members=false;memo.invalidate();checkRuntime();
   database=true;assert(!DiplomacyDealCache::price(0,1,price));if(!game.values.empty())game.values.pop_back();database=false;memo.invalidate();checkRuntime();
  }
  {DiplomacyDealCache::Evaluation nested;calls.clear();assert(DiplomacyDealCache::price(0,1,price)&&calls.empty());}
  // A stale valuation must not be stored across a mutation during a query.
  memo.beginMutation();game.values.resize(1);players[1].team=1;CvDeal& fixed=game.values[0];
  fixed.id=77;fixed.first=1;fixed.second=2;fixed.peace=false;fixed.mature=true;
  for(int side=0;side<2;++side){fixed.blocked[side]=false;fixed.trades[side].size=1;fixed.trades[side].value=5;fixed.nodes[side][0].m_data.m_eItemType=RESOURCE;}
  memo.endMutation();invalidateDuringValue=true;calls.clear();assert(DiplomacyDealCache::price(0,1,price));assert(!invalidateDuringValue);
  calls.clear();assert(DiplomacyDealCache::price(0,1,price));assert(!calls.empty());
  calls.clear();assert(DiplomacyDealCache::price(0,1,price)&&calls.empty());
  std::vector<int> ids;assert(DiplomacyDealCache::between(1,2,ids));assert(ids.size()==1&&ids[0]==77);
  // A copied ID range remains valid when a nested callback invalidates and
  // rebuilds the snapshot; the next query sees cancelled/replaced deals.
  memo.beginMutation();game.values.clear();memo.endMutation();
  std::vector<int> empty;assert(DiplomacyDealCache::between(1,2,empty)&&empty.empty());assert(ids.size()==1&&ids[0]==77);
  assert(!DiplomacyDealCache::trading(-1,1,false,trading));assert(!DiplomacyDealCache::price(0,MAX_TEAMS,price));
  // A reset during an outer callback must not decrement a replacement scope.
  DiplomacyDealCache::shutdown();
  {DiplomacyDealCache::Evaluation replacement;assert(DiplomacyDealCache::trading(0,1,false,trading));}
 }
 memo.end();assert(!DiplomacyDealCache::price(0,1,price));DiplomacyDealCache::shutdown();DiplomacyDealCache::shutdown();
 puts("PASS production serial capture, original valuation order, memo hits, 120 changed worlds, mutation/epoch/member/database fences, stale-write rejection, bounds and teardown/recreation");
}
'''


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--clang', type=Path, required=True)
    p.add_argument('--dependency-root', type=Path, required=True)
    p.add_argument('--crt-library', type=Path, required=True)
    p.add_argument('--output-directory', type=Path, required=True)
    a = p.parse_args()
    clang = a.clang.resolve()
    version = subprocess.check_output([str(clang), '--version'], text=True)
    assert 'clang version 23.' in version, version
    out = a.output_directory.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / 'fixture.cpp').write_text(fixture(), encoding='ascii')
    deps = a.dependency_root.resolve()
    base = deps.parent
    sdk = deps / 'Microsoft Visual C++ Toolkit 2003'
    winsdk = deps / 'Microsoft SDKs/Windows/v6.0'
    flags = ['/c', '--target=i686-pc-windows-msvc', '/nologo', '/O2', '/MD', '/EHsc', '/Zc:wchar_t-',
             '/clang:-fno-sized-deallocation', '/clang:-fno-threadsafe-statics', '/D__cplusplus=199711L', '/UNDEBUG']
    for directory in [out, ROOT / 'Sources', base / 'ClangClX86/legacy-include', base / 'CrossCompilerDeterminism/compat', sdk / 'include', winsdk / 'Include']:
        flags.append('/I' + str(directory))
    env = dict(os.environ)
    env['PATH'] = str(sdk / 'bin') + os.pathsep + env['PATH']
    with (out / 'build.log').open('wb') as log:
        r = subprocess.run([str(clang), *flags, str(out / 'fixture.cpp'), '/Fo' + str(out / 'fixture.obj')], cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT)
    if r.returncode:
        print((out / 'build.log').read_text(errors='replace'))
        r.check_returncode()
    rsp = ['/nologo', '/machine:x86', '/subsystem:console', '/out:"' + str(out / 'fixture.exe') + '"',
           '"' + str(out / 'fixture.obj') + '"', '/libpath:"' + str(sdk / 'lib') + '"',
           '/libpath:"' + str(winsdk / 'Lib') + '"', '"' + str(a.crt_library.resolve()) + '"',
           '"' + str(base / 'CrossCompilerDeterminism/msvc/lib/x86/vcruntime.lib') + '"', 'kernel32.lib']
    (out / 'link.rsp').write_text('\n'.join(rsp))
    r = subprocess.run([str(clang.with_name('lld-link.exe')), '@' + str(out / 'link.rsp')], cwd=out, env=env, capture_output=True)
    (out / 'link.log').write_bytes(r.stdout + r.stderr)
    if r.returncode:
        print((r.stdout + r.stderr).decode(errors='replace'))
        r.check_returncode()
    r = subprocess.run([str(out / 'fixture.exe')], cwd=out, env=env, capture_output=True)
    (out / 'result.log').write_bytes(r.stdout + r.stderr)
    print((r.stdout + r.stderr).decode(errors='replace'))
    r.check_returncode()


if __name__ == '__main__':
    main()
