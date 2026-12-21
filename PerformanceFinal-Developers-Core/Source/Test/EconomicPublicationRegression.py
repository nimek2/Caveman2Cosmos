"""Compare the actual old/new publishers, including nested/reentrant callbacks."""
from pathlib import Path
import subprocess
from NativeRegression import ROOT, function, compile_and_run

city=(ROOT/'Sources/CvCity.cpp').read_text(encoding='latin1')
economy=(ROOT/'Sources/TradeNetworkEconomy.cpp').read_text(encoding='latin1')
# Pin the pre-optimization oracle so the comparison remains real after commit.
old=subprocess.check_output(['git','show','8e5fa4a923432647086652728325181f7eca68b4:Sources/TradeNetworkEconomy.cpp'],cwd=ROOT).decode('latin1')
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
typedef int PlayerTypes;typedef int MapTypes;typedef int BonusTypes;
const int MAX_PLAYERS=1,NO_PLAYER=-1,B=17,N=7;
#define PROFILE_EXTRA_FUNC()
#define SAFE_DELETE_ARRAY(p) {delete[] p;p=NULL;}
#define foreach_(decl,range) for(size_t fi=0;fi<(range).size();++fi) for(bool once=true;once;) for(decl=(range)[fi];once;once=false)
struct CvCity;
struct CvPlot {int id;static bool isPlotGroupRecalculationDeferred(){return false;}};
struct CvGame {bool isFinalInitialized()const{return true;}};
struct CvMap {int getType()const{return 0;}};
struct Global {CvGame game;CvMap map;int getNumBonusInfos()const{return B;}CvGame&getGame(){return game;}CvMap&getMap(){return map;}} GC;
struct CvPlayerAI {static bool areStaticsInitialized(){return true;}};
struct CvPlayer {std::vector<CvCity*> list;int getNumCities()const{return (int)list.size();}bool isAliveAndTeam(int t)const{return t==0;}bool isPlotGroupCalculationInhibited()const{return false;}std::vector<CvCity*>&cities(){return list;}} player;
#define GET_PLAYER(i) ::player
bool applying=false,policy=false;int economicReadDepth=0;unsigned __int64 economicReadScope=0,revision=1;
int economicUpdateDepth[1]={0};bool economicUpdatePending[1]={false};typedef int TeamTypes;
struct AppliedRevision {const CvMap*map;unsigned __int64 revision,readScope,readRevision;AppliedRevision():map(NULL),revision(0),readScope(0),readRevision(0){}} applied[1][1];
bool isPolicyChangeInProgress(){return policy;}unsigned __int64 observerBonusRevision(int,int){return revision;}unsigned __int64 economicRevision(){return revision;}
std::vector<int> wanted[N],events;int mode=0,callbackChanges=0,crossChanges=0;bool reenter=false;
void legacyRefresh(int);void optimizedRefresh(int);
void refreshEconomicViews(int p){if(mode)optimizedRefresh(p);else legacyRefresh(p);}
void publishAllEconomicViews(){refreshEconomicViews(0);}
PlayerTypes economicTurnOwner(){return NO_PLAYER;} // Global publication oracle; owner policy has its own fixture.
struct CvCity {
 int id,raw[B],derived[B],m_deferringBonusProcessingCount,starts,changes;
 int*m_paiNumBonuses,*m_paiStartDeferredSectionNumBonuses;CvPlot tile;
 CvCity():id(0),m_deferringBonusProcessingCount(0),starts(0),changes(0),m_paiNumBonuses(raw),m_paiStartDeferredSectionNumBonuses(NULL){}
 CvPlot*plot(){return &tile;}
 bool hasTradeNetworkBonusChanges(const std::vector<int>&)const;
 void applyTradeNetworkBonuses(const std::vector<int>&);
 void startDeferredBonusProcessing();void endDeferredBonusProcessing();
 void processNumBonusChange(int b,int from,int to);
 void changeNumBonuses(int b,int delta){if(delta){raw[b]+=delta;++changes;if(!m_deferringBonusProcessingCount)processNumBonusChange(b,raw[b]-delta,raw[b]);}}
} cities[N];
void CvCity::processNumBonusChange(int b,int from,int to){
 if(from==to)return;
 int total=0;for(int c=0;c<N;++c)for(int i=0;i<B;++i){assert(cities[c].raw[i]==(i<(int)wanted[c].size()?wanted[c][i]:0));total+=cities[c].raw[i];}
 derived[b]+=to-from;events.push_back(id);events.push_back(b);events.push_back(from);events.push_back(to);events.push_back(total);
 if(crossChanges&&applying&&id+1<N){--crossChanges;int target=id+1,bonus=(b+1)%B;
  if(wanted[target].empty())wanted[target].assign(B,0);++wanted[target][bonus];++revision;
  cities[target].changeNumBonuses(bonus,1);}
 if(callbackChanges&&applying){--callbackChanges;++revision;}
 if(reenter&&applying){if(mode)optimizedRefresh(0);else legacyRefresh(0);}
}
void nativeBonuses(int,CvPlot*p,std::vector<int>&result){result=wanted[p->id];if(result.empty())result.assign(B,0);}
const std::vector<int>&nativeBonusView(int,CvPlot*p){return wanted[p->id];}
'''
for signature in ['bool CvCity::hasTradeNetworkBonusChanges(', 'void CvCity::applyTradeNetworkBonuses(', 'void CvCity::startDeferredBonusProcessing()', 'void CvCity::endDeferredBonusProcessing()']:
    fixture+=function(city,signature)+'\n'
fixture+=function(economy,'struct PublicationBuffers')+';\n'
fixture+=function(economy,'PublicationBuffers& publicationBuffers()')+'\n'
fixture+=function(old,'void refreshEconomicViews(').replace('void refreshEconomicViews(','void legacyRefresh(',1)+'\n'
fixture+=function(economy,'void refreshEconomicViews(').replace('void refreshEconomicViews(','void optimizedRefresh(',1)+'\n'
fixture+=function(old,'void refreshAllEconomicViews()')+'\n'
fixture+=function(economy,'void refreshTeamEconomicViews(')+'\n'
fixture+=function(economy,'void flushEconomicUpdates()')+'\n'
fixture+=r'''
unsigned state=0;std::vector<size_t> retainedCapacities;
int rnd(int n){state=state*1664525U+1013904223U;return(state>>8)%n;}
std::vector<int> run(int seed,int implementation){
 state=seed;mode=implementation;events.clear();applying=false;policy=false;economicReadDepth=seed%2;economicReadScope=seed+1;revision=seed+17;applied[0][0]=AppliedRevision();
 callbackChanges=seed%4;crossChanges=seed%3;reenter=seed%3!=0;player.list.clear();
 for(int c=0;c<N;++c){CvCity&city=cities[c];assert(city.m_paiStartDeferredSectionNumBonuses==NULL);city.id=city.tile.id=c;city.m_deferringBonusProcessingCount=0;city.starts=city.changes=0;player.list.push_back(&city);
  for(int b=0;b<B;++b)city.raw[b]=city.derived[b]=rnd(5);}
 for(int pass=0;pass<4;++pass){
  for(int c=0;c<N;++c){wanted[c].assign(B,0);for(int b=0;b<B;++b)wanted[c][b]=((pass+seed)%3==0?rnd(5):cities[c].raw[b]);if((pass+c+seed)%7==0)wanted[c].clear();
   if((c+seed)%2) cities[c].startDeferredBonusProcessing();}
  ++revision;++economicReadScope;
  if(mode)optimizedRefresh(0);else legacyRefresh(0);
  // Every changed count is visible before callbacks, even under an outer batch.
  for(int c=0;c<N;++c)for(int b=0;b<B;++b){if(cities[c].raw[b]!=(b<(int)wanted[c].size()?wanted[c][b]:0)){fprintf(stderr,"seed=%d mode=%d pass=%d city=%d bonus=%d raw=%d expected=%d applying=%d revision=%llu applied=%llu read=%llu scope=%llu\n",seed,mode,pass,c,b,cities[c].raw[b],b<(int)wanted[c].size()?wanted[c][b]:0,applying,revision,applied[0][0].revision,applied[0][0].readRevision,economicReadScope);assert(false);}}
  for(int c=0;c<N;++c)if((c+seed)%2)cities[c].endDeferredBonusProcessing();
  // Cached rereads and policy guards must be equivalent too.
  policy=true;if(mode)optimizedRefresh(0);else legacyRefresh(0);policy=false;
  if(mode)optimizedRefresh(0);else legacyRefresh(0);
 }
 // Actual old/new team publication must honor an existing outer update batch.
 if(wanted[0].empty())wanted[0].assign(B,0);
 ++wanted[0][0];++revision;++economicReadScope;economicUpdateDepth[0]=1;economicUpdatePending[0]=false;
 int before=cities[0].raw[0];if(mode)refreshTeamEconomicViews(0);else refreshAllEconomicViews();
 assert(economicUpdatePending[0]&&cities[0].raw[0]==before);
 economicUpdateDepth[0]=0;flushEconomicUpdates();assert(!economicUpdatePending[0]);assert(cities[0].raw[0]==wanted[0][0]);
 for(int c=0;c<N;++c){CvCity&city=cities[c];events.push_back(city.changes);events.push_back(city.m_deferringBonusProcessingCount);
  for(int b=0;b<B;++b){events.push_back(city.raw[b]);events.push_back(city.derived[b]);}}
 // Read-proof bookkeeping may now remain valid outside an AI scope. Compare
 // published gameplay state/events; proof validity has its own regression.
 events.push_back((int)applied[0][0].revision);
 if(mode){PublicationBuffers&buffers=publicationBuffers();
  assert(buffers.cities.empty()&&buffers.changed.empty());
  assert(buffers.cities.capacity()>=N&&buffers.changed.capacity()>=N&&buffers.counts.capacity()>=N);
  assert(buffers.counts.size()<=N);
  retainedCapacities.resize(buffers.counts.size(),0);
  for(size_t i=0;i<buffers.counts.size();++i){assert(buffers.counts[i].empty());
   assert(buffers.counts[i].capacity()>=retainedCapacities[i]);retainedCapacities[i]=buffers.counts[i].capacity();}}
 return events;
}
int main(){for(int seed=1;seed<=4096;++seed){std::vector<int>old=run(seed,0),now=run(seed,1);assert(old==now);}printf("PASS actual legacy/optimized economic publication: 4096 scenarios, nested batches, unchanged/empty rows, cross-city callbacks, reentry and revision changes\n");}
'''
if __name__=='__main__':compile_and_run(fixture,'economic_publication')
