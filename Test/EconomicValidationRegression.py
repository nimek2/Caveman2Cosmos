"""Actual publisher + city bonus getter, before/after validation proof reuse."""
import subprocess
from EconomicReadScopeRegression import fixture, no_includes
from NativeRegression import ROOT, function, compile_and_run

current=(ROOT/'Sources/TradeNetworkEconomy.cpp').read_text()
original=subprocess.check_output(['git','show','e876dc8b44c28213064328a8655b3f5b5e0fc03d:Sources/TradeNetworkEconomy.cpp'],cwd=ROOT).decode('latin1')
prefix=fixture[:fixture.index('\nint main(){')]
prefix=prefix.replace('typedef int TeamTypes;', 'typedef int TeamTypes;typedef int TechTypes;')
prefix=prefix.replace('const int NO_PLAYER=-1,NUM_MAPS=2,MAX_PLAYERS=3;', 'const int NO_PLAYER=-1,NUM_MAPS=2,MAX_PLAYERS=3;\n#define FASSERT_BOUNDS(a,b,c) assert((c)>=(a)&&(c)<(b))\nstruct Resource {int available,network;bool availableValid;Resource():available(0),network(0),availableValid(false){}};\nstruct BonusInfo {int getTechCityTrade()const{return 0;}};\nstruct Team {bool isHasTech(int)const{return true;}};Team team;\n#define GET_TEAM(i) team')
prefix=prefix.replace('struct Globals {','struct Globals {int getNumBonusInfos()const{return 1;}BonusInfo getBonusInfo(int)const{return BonusInfo();}')
prefix=prefix.replace(' CvPlot* plot(){location.owner=owner;return &location;}', '''
 std::vector<Resource> m_localEconomy;
 std::vector<int> m_corpBonusProduction;
 unsigned __int64 m_localEconomyAccessRevision;
 int* m_paiNumBonuses;
 int getOwner()const{return owner;}int getTeam()const{return owner;}
 void prepareLocalEconomyCache()const;
 int getNumBonuses(int)const;
 int getCorpBonusProduction(int)const{return 0;}
 int getNumBonusesFromBase(int,int base)const{return base;}
 CvPlot* plot(){location.owner=owner;return &location;}''')
# The real getter updates mutable derived state from its const API.
prefix=prefix.replace('std::vector<Resource> m_localEconomy;', 'mutable std::vector<Resource> m_localEconomy;')
prefix=prefix.replace('unsigned __int64 m_localEconomyAccessRevision;', 'mutable unsigned __int64 m_localEconomyAccessRevision;')
prefix=prefix.replace(' count=values[0];', ' count=values[0];if(!m_localEconomy.empty())m_localEconomy[0].availableValid=false;')
prefix=prefix.replace('unsigned __int64 revisions[2]={1,2};', 'unsigned __int64 revisions[2]={1,2},observerRevisions[2][3]={{1,1,1},{2,2,2}};')
prefix=prefix.replace('void dirty(int map){revisions[map]=++store().nextRevision;}', 'void dirty(int map){revisions[map]=++store().nextRevision;for(int p=0;p<3;++p)observerRevisions[map][p]=revisions[map];}\nvoid dirtyOwner(int map,int p){revisions[map]=++store().nextRevision;observerRevisions[map][p]=revisions[map];}')
prefix=prefix.replace('unsigned __int64 observerBonusRevision(MapTypes map,PlayerTypes){return bonusRevision(map);}', 'unsigned __int64 observerBonusRevision(MapTypes map,PlayerTypes p){++revisionReads;return observerRevisions[map][p];}')
getter=function((ROOT/'Sources/CvCity.cpp').read_text('latin1'),'int CvCity::getNumBonuses(')
getter=getter.replace('LocalResourceEconomy& resource','Resource& resource')
body=r'''
void CvCity::prepareLocalEconomyCache()const{
 unsigned __int64 rev=TradeNetworkViews::bonusAccessRevision(owner);
 if(rev!=m_localEconomyAccessRevision){m_localEconomy[0].availableValid=false;m_localEconomyAccessRevision=rev;}
}
int main(){
 CvCity city[2][3];
 for(int m=0;m<2;++m)for(int p=0;p<3;++p){
  CvCity& c=city[m][p];c.owner=p;c.map=m;c.m_paiNumBonuses=&c.count;c.m_localEconomy.resize(1);c.m_localEconomyAccessRevision=0;
  players[p].residents[m].push_back(&c);
 }
 const int N=100000;
 int r=revisionReads,n=nativeReads,g=guardReads;
 for(int i=0;i<N;++i)assert(city[0][0].getNumBonuses(0)==3);
 assert(nativeReads-n==1);
 assert(revisionReads-r==(UPDATED?1:N));
 assert(guardReads-g==(UPDATED?1:N));
 printf("%s: %d stable bonus reads, validations=%d, guard reads=%d, publications=%d\n",UPDATED?"CURRENT":"BASELINE",N,revisionReads-r,guardReads-g,nativeReads-n);
 dirtyOwner(0,1);r=revisionReads;g=guardReads;n=nativeReads;
 for(int i=0;i<N;++i)TradeNetworkViews::refreshEconomicViews(0);
 assert(revisionReads-r==(UPDATED?1:N)&&guardReads-g==(UPDATED?1:N)&&nativeReads==n);
 printf("%s: %d explicit refresh requests, validations=%d, publications=0\n",UPDATED?"CURRENT":"BASELINE",N,revisionReads-r);
 // An unrelated observer changes the global stamp but not this city's view.
 dirtyOwner(0,1);r=revisionReads;n=nativeReads;
 for(int i=0;i<N;++i)assert(city[0][0].getNumBonuses(0)==3);
 assert(revisionReads-r==(UPDATED?1:N)&&nativeReads==n);
 // The owner's payload changes: publication must happen before the next result.
 expected[0][0]=13;dirtyOwner(0,0);assert(city[0][0].getNumBonuses(0)==13);
 assert(city[0][1].getNumBonuses(0)==4);
 currentMap=1;assert(city[1][0].getNumBonuses(0)==7);
 currentMap=0;assert(city[0][0].getNumBonuses(0)==13);
 // Local/raw data and access changes are independent of the network stamp.
 city[0][0].count=17;city[0][0].m_localEconomy[0].availableValid=false;
 assert(city[0][0].getNumBonuses(0)==17);
 city[0][0].count=19;TradeNetworkViews::invalidateBonusAccess(0);
 assert(city[0][0].getNumBonuses(0)==19);
 // Blocked refresh paths must never certify a new global stamp.
 for(int mode=0;mode<5;++mode){
  dirtyOwner(0,0);expected[0][0]=30+mode;
  initialized=mode!=0;finalInit=mode!=1;deferred=mode==2;players[0].inhibited=mode==3;policy=mode==4;
  TradeNetworkViews::refreshEconomicViews(0);
  assert(TradeNetworkViews::validatedEconomicRevision(0)==0);
  initialized=finalInit=true;deferred=players[0].inhibited=policy=false;
  assert(city[0][0].getNumBonuses(0)==30+mode);
 }
 // An application callback changes the payload again: do not certify stale data.
 ++expected[0][0];dirtyOwner(0,0);callbackMode=2;city[0][0].getNumBonuses(0);
 assert(TradeNetworkViews::validatedEconomicRevision(0)==0);
 assert(city[0][0].getNumBonuses(0)==expected[0][0]);
 ++expected[0][0];dirtyOwner(0,0);callbackMode=1;assert(city[0][0].getNumBonuses(0)==expected[0][0]);callbackMode=0;
 // Nested scopes and a replacement map object must still validate correctly.
 {TradeNetworkViews::EconomicReadScope outer;TradeNetworkViews::EconomicReadScope inner;
  dirtyOwner(0,0);assert(city[0][0].getNumBonuses(0)==expected[0][0]);}
 CvMap replacement;replacement.type=0;GC.selected=&replacement;n=nativeReads;
 assert(city[0][0].getNumBonuses(0)==expected[0][0]);assert(nativeReads==n+1);
 GC.selected=0;n=nativeReads;assert(city[0][0].getNumBonuses(0)==expected[0][0]);assert(nativeReads==n+1);
 for(int m=0;m<2;++m)for(int p=0;p<3;++p)assert(city[m][p].starts==city[m][p].ends);
 puts("PASS identical resource results: owner/foreign edits, maps, local/access changes, guards, mutation callbacks, nested scopes and map replacement");
}
'''
for updated,engine in [(False,original),(True,current)]:
    source=prefix.replace(no_includes(current),no_includes(engine))
    assert source!=prefix or updated
    compile_and_run('#define UPDATED '+str(int(updated))+'\n'+source+'\n'+getter+'\n'+body,'EconomicValidation'+('Current' if updated else 'Baseline'))
