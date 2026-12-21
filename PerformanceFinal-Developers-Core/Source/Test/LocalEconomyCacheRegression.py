"""Actual PF city functions versus the pre-cache formulas, including callbacks."""
from NativeRegression import ROOT, function, compile_and_run

city = (ROOT/'Sources/CvCity.cpp').read_text(encoding='latin1')
header = (ROOT/'Sources/CvCity.h').read_text(encoding='latin1')
player = (ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
team = (ROOT/'Sources/CvTeam.cpp').read_text(encoding='latin1')

# Mutation sites must invalidate before downstream consumers, not next turn.
mint = function(player, 'void CvPlayer::changeBonusMintedPercent(')
assert mint.index('invalidateBonusAccess') < mint.index('// Process bonus back')
tech = function(team, 'void CvTeam::setHasTech(')
assert tech.index('m_pabHasTech[eTech] = bNewValue') < tech.index('invalidateBonusAccess') < tech.index('processTech(eTech, iChange, bAnnounce);', tech.index('invalidateBonusAccess'))
corp = function(city, 'void CvCity::updateCorporationBonus(')
assert 'invalidateLocalEconomyBonuses();' in corp
assert 'invalidateLocalEconomyBonus((BonusTypes)iI);' in corp
assert 'EconomicReadScope economicRead' in function(player, 'void CvPlayer::recalculateAllResourceConsumption(')
assert 'invalidateBonusAccess' in function(player, 'void CvPlayer::updateTeamType(')

fixture = r'''
#include <vector>
#include <utility>
#include <cassert>
#include <cstdio>
#include <algorithm>
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define FASSERT_BOUNDS(a,b,c) assert((c)>=(a)&&(c)<(b))
#define foreach_(decl,range) for(size_t fi=0;fi<(range).size();++fi) for(bool once=true;once;) for(decl=(range)[fi];once;once=false)
typedef int BonusTypes;typedef int TechTypes;typedef int PlayerTypes;
const int B=6,NO_PLAYER=-1,CITY_HOME_PLOT=0;
struct CvCity;
struct CvPlotGroup{} group;
struct CvPlot {static bool isPlotGroupRecalculationDeferred(){return false;}int owner,bonus;bool extracted,worked;CvPlot():owner(0),bonus(0),extracted(true),worked(true){}
 int getOwner()const{return owner;}int getBonusType()const{return bonus;}bool isBonusExtracted()const{return extracted;}
 const CvPlotGroup*getPlotGroup(int)const{return &group;}};
struct BonusInfo {int tech;int getTechCityTrade()const{return tech;}};
struct Globals {BonusInfo bonus[B];Globals(){for(int b=0;b<B;++b)bonus[b].tech=b%3;}
 int getNumBonusInfos()const{return B;}const BonusInfo&getBonusInfo(int b)const{return bonus[b];}} GC;
struct CvTeam {bool tech[3],obsolete[B];mutable int reads;CvTeam():reads(0){for(int i=0;i<3;++i)tech[i]=true;for(int b=0;b<B;++b)obsolete[b]=false;}
 bool isHasTech(int t)const{++reads;return tech[t];}bool isBonusObsolete(int b)const{return obsolete[b];}} teams[3];
struct CvPlayer {int minted[B];CvPlayer(){for(int b=0;b<B;++b)minted[b]=0;}int getBonusMintedPercent(int b)const{return minted[b];}} players[3];
#define GET_TEAM(i) teams[i]
#define GET_PLAYER(i) players[i]
namespace TradeNetworkViews {
 unsigned __int64 stamp=1,access[3]={0,0,0};int depth=0,applying=0,refreshCalls=0;bool blocked=false;
 struct EconomicReadScope{EconomicReadScope(){++depth;}~EconomicReadScope(){--depth;}};
 unsigned __int64 economicRevision(){return stamp;}
 unsigned __int64 bonusAccessRevision(int p){return access[p];}
 unsigned __int64 validatedEconomicRevision(int);
 void refreshEconomicViews(int);
}
'''
start=header.index('struct LocalResourceEconomy\n')
fixture+=header[start:header.index('\n};',start)+3]+'\n'
fixture+=r'''
struct CvCity {
 int owner,teamId,raw[B],free[B],wanted[B],m_deferringBonusProcessingCount,watch;bool legacy,pending;
 mutable int corpReads;
 mutable std::vector<LocalResourceEconomy>m_localEconomy;
 mutable unsigned __int64 m_localEconomyAccessRevision,m_localEconomyProducedRevision;
 mutable bool m_localEconomyProducedValid;mutable unsigned int m_localEconomyGeneration;
 mutable unsigned __int64 m_localEconomyMintedRevision,m_localEconomyMintedAccessRevision;
 mutable unsigned int m_localEconomyMintedGeneration;mutable int m_localEconomyMintedCommerce;
 std::vector<std::pair<int,int> >m_corpBonusProduction;std::vector<int>observed;
 int*m_paiNumBonuses;std::vector<CvPlot*>land;CvPlot plots_[3];
 CvCity(bool old=false):owner(0),teamId(0),m_deferringBonusProcessingCount(0),watch(-1),legacy(old),pending(false),corpReads(0),
 m_localEconomyAccessRevision(0),m_localEconomyProducedRevision(0),m_localEconomyProducedValid(false),m_localEconomyGeneration(0),
 m_localEconomyMintedRevision(0),m_localEconomyMintedAccessRevision(0),m_localEconomyMintedGeneration(0),m_localEconomyMintedCommerce(0),m_paiNumBonuses(raw){
 for(int b=0;b<B;++b)raw[b]=free[b]=wanted[b]=0;
 for(int i=0;i<3;++i){plots_[i].bonus=i;land.push_back(&plots_[i]);}}
 int getOwner()const{return owner;}int getTeam()const{return teamId;}
 int getFreeBonus(int b)const{return free[b];}
 int getCorpBonusProduction(int b)const{++corpReads;for(size_t i=0;i<m_corpBonusProduction.size();++i)if(m_corpBonusProduction[i].first==b)return m_corpBonusProduction[i].second;return 0;}
 const CvPlotGroup*plotGroup(int)const{return &group;}
 int getNumCityPlots()const{return (int)land.size();}bool isWorkingPlot(int i)const{return land[i]->worked;}
 const CvPlot*getCityIndexPlot(int i)const{return land[i];}
 void invalidateLocalEconomyProduction()const;void invalidateLocalEconomyBonus(int)const;void invalidateLocalEconomyBonuses()const;void prepareLocalEconomyCache()const;
 int getNumBonuses(int)const;int getNumBonusesFromBase(int,int)const;void changeNumBonuses(int,int);
 const std::vector<LocalResourceEconomy>&getLocalEconomy()const;
 int legacyNum(int)const;const std::vector<LocalResourceEconomy>&legacyLocal()const;
 int getMintedCommerceTimes100()const;
 void processNumBonusChange(int b,int,int);
};
CvCity*active=NULL;
namespace TradeNetworkViews {
 unsigned __int64 validatedEconomicRevision(int){return active&&!active->pending&&!blocked&&!applying?stamp:0;}
 void refreshEconomicViews(int){
  ++refreshCalls;
  if(!active||!active->pending||applying||blocked)return;
  ++applying;active->pending=false;
  for(int b=0;b<B;++b)active->changeNumBonuses(b,active->wanted[b]-active->raw[b]);
  --applying;
 }
}
// Frozen original PF 4a89f23c5 formula: no cache, same order and integer rules.
int CvCity::legacyNum(int eIndex)const {
 TradeNetworkViews::refreshEconomicViews(getOwner());
 int base=m_paiNumBonuses[eIndex];
 if(base==0&&m_corpBonusProduction.empty())return 0;
 if(!GET_TEAM(getTeam()).isHasTech(GC.getBonusInfo(eIndex).getTechCityTrade()))return 0;
 return getNumBonusesFromBase(eIndex,base)+getCorpBonusProduction(eIndex);
}
void CvCity::processNumBonusChange(int b,int,int){if(watch==b)observed.push_back(legacy?legacyNum(b):getNumBonuses(b));}
'''
for signature in (
 'void CvCity::invalidateLocalEconomyProduction(',
 'void CvCity::invalidateLocalEconomyBonus(',
 'void CvCity::invalidateLocalEconomyBonuses(',
 'void CvCity::prepareLocalEconomyCache(',
 'int CvCity::getNumBonusesFromBase(',
 'int CvCity::getNumBonuses(',
 'void CvCity::changeNumBonuses(',
 'const std::vector<LocalResourceEconomy>& CvCity::getLocalEconomy(',
 'int CvCity::getMintedCommerceTimes100(',
):fixture+=function(city,signature)+'\n'
fixture+=r'''
const std::vector<LocalResourceEconomy>&CvCity::legacyLocal()const{
 TradeNetworkViews::refreshEconomicViews(owner);m_localEconomy.resize(B);
 for(int b=0;b<B;++b){LocalResourceEconomy&e=m_localEconomy[b];e.produced=getCorpBonusProduction(b)+(teams[getTeam()].obsolete[b]?0:free[b]);e.network=raw[b];e.available=legacyNum(b);e.stored=0;}
 for(int i=0;i<3;++i){const CvPlot*p=land[i];if(i!=0&&!p->worked)continue;if(p->owner!=owner)continue;if(p->extracted)++m_localEconomy[p->bonus].produced;}
 return m_localEconomy;
}
unsigned randomState=913;unsigned rnd(unsigned n){randomState=randomState*1664525U+1013904223U;return (randomState>>8)%n;}
long checks=0;
void compare(CvCity&old,CvCity&now){
 for(int b=0;b<B;++b){active=&old;int expected=old.legacyNum(b);active=&now;assert(now.getNumBonuses(b)==expected);++checks;}
 active=&old;const std::vector<LocalResourceEconomy>&a=old.legacyLocal();
 active=&now;const std::vector<LocalResourceEconomy>&b=now.getLocalEconomy();
 for(int i=0;i<B;++i){assert(a[i].produced==b[i].produced&&a[i].network==b[i].network&&a[i].available==b[i].available&&b[i].stored==0);++checks;}
 assert(old.observed==now.observed);
 int expected=0;active=&old;for(int i=0;i<B;++i)expected+=old.legacyNum(i)*players[old.owner].minted[i];
 active=&now;assert(now.getMintedCommerceTimes100()==expected);++checks;
}
int main(){
 CvCity old(true),now;compare(old,now);
 // Negative totals are legal legacy values: -1 cannot be an invalid sentinel.
 active=&old;old.changeNumBonuses(1,-3);active=&now;now.changeNumBonuses(1,-3);compare(old,now);
 old.watch=now.watch=2;
 for(int step=0;step<20000;++step){
  int b=rnd(B),mode=rnd(10),value=(int)rnd(13)-4;
  if(mode==0){active=&old;old.changeNumBonuses(b,value);active=&now;now.changeNumBonuses(b,value);}
  if(mode==1){old.m_corpBonusProduction.clear();now.m_corpBonusProduction.clear();old.invalidateLocalEconomyBonuses();now.invalidateLocalEconomyBonuses();
   if(value){old.m_corpBonusProduction.push_back(std::make_pair(b,value));now.m_corpBonusProduction.push_back(std::make_pair(b,value));old.invalidateLocalEconomyBonus(b);now.invalidateLocalEconomyBonus(b);}}
  if(mode==2){players[0].minted[b]=value;++TradeNetworkViews::access[0];}
  if(mode==3){int t=rnd(3);teams[0].tech[t]=!teams[0].tech[t];++TradeNetworkViews::access[0];}
  if(mode==4){old.free[b]=now.free[b]=value;old.invalidateLocalEconomyProduction();now.invalidateLocalEconomyProduction();++TradeNetworkViews::stamp;}
  if(mode==5){int i=rnd(3);old.plots_[i].worked=now.plots_[i].worked=rnd(2)!=0;old.plots_[i].extracted=now.plots_[i].extracted=rnd(2)!=0;old.invalidateLocalEconomyProduction();now.invalidateLocalEconomyProduction();}
  if(mode==6){old.wanted[b]=now.wanted[b]=value;old.pending=now.pending=true;++TradeNetworkViews::stamp;}
  if(mode==7){teams[0].obsolete[b]=!teams[0].obsolete[b];++TradeNetworkViews::stamp;}
  if(mode==8){TradeNetworkViews::blocked=true;compare(old,now);TradeNetworkViews::blocked=false;}
  if(mode==9){old.teamId=now.teamId=rnd(3);++TradeNetworkViews::access[0];++TradeNetworkViews::stamp;}
  compare(old,now);
 }
 // Warm repeated reads must use localEconomy, without rescanning corporations.
 active=&now;for(int b=0;b<B;++b)now.getNumBonuses(b);int before=now.corpReads;int refreshBefore=TradeNetworkViews::refreshCalls;
 for(int i=0;i<100000;++i)now.getNumBonuses(i%B);
 assert(now.corpReads==before);
 assert(TradeNetworkViews::refreshCalls==refreshBefore);
 const std::vector<LocalResourceEconomy>&warm=now.getLocalEconomy();(void)warm;before=now.corpReads;
 for(int i=0;i<10000;++i)now.getLocalEconomy();assert(now.corpReads==before);
 now.getMintedCommerceTimes100();int reads=TradeNetworkViews::refreshCalls;
 for(int i=0;i<100000;++i)now.getMintedCommerceTimes100();assert(TradeNetworkViews::refreshCalls==reads);
 // A deferred publication must not validate a cached minted total.
 TradeNetworkViews::blocked=true;reads=TradeNetworkViews::refreshCalls;
 for(int i=0;i<10;++i)now.getMintedCommerceTimes100();assert(TradeNetworkViews::refreshCalls==reads+10*B);
 TradeNetworkViews::blocked=false;
 printf("PASS %ld old/new comparisons: immediate network/corporation/tech/mint updates, negative totals, working plots, deferred/reentrant callbacks; 100000 cached bonus, 10000 cached full-table and 100000 cached minted reads.\n",checks);
}
'''

if __name__ == '__main__':
    compile_and_run(fixture, 'LocalEconomyCacheRegression')
