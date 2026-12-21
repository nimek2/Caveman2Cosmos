"""Actual tier engine versus independent BFS/resource oracle; no game needed.

The benchmark compares the old full-expiry path with selective tier expiry on
the same 1,024-plot synthetic network. Its timing is not a turn-time estimate.
"""
import subprocess
from NativeRegression import ROOT, compile_and_run, function
from TradeNetworkViewsRegression import fixture

plot = (ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
setter = function(plot, 'void CvPlot::setRouteLayers(')
old_plot = subprocess.check_output(['git', 'show', '57a4601019f4af6c77fa56f72cd23e02c6ff5c6f:Sources/CvPlot.cpp'], cwd=ROOT).decode('latin1')
old_setter = function(old_plot, 'void CvPlot::setRouteLayers(').replace('CvPlot::setRouteLayers(', 'CvPlot::referenceSetRouteLayers(')
assert 'const bool nativeNetworkChanged = (oldPrimary == NO_ROUTE) != (newPrimary == NO_ROUTE);' in setter
assert 'TradeNetworkViews::PlotChange networkChange(*this, nativeNetworkChanged);' in setter
assert setter.count('if (nativeNetworkChanged && isOwned())') == 2
assert 'if (nativeNetworkChanged) TradeNetworkViews::invalidatePlot(*this);' in setter
assert 'else TradeNetworkViews::invalidateRouteTiers(*this, oldRoad, oldRail);' in setter
assert setter.index('m_eRouteType = newPrimary;') < setter.index('invalidateRouteTiers(') < setter.index('setRevealedRouteType(')
assert function(plot, 'void CvPlot::updatePlotGroupBonus(').count('invalidateBonusPlot(*this);') == 1

fixture = fixture[:fixture.index('\nint main(){')]
fixture = fixture.replace('#include <vector>', '#include <vector>\n#include <chrono>', 1)
fixture = fixture.replace('void require(bool b){++checks;assert(b);}',
    '#define require(b) do { ++checks; if (!(b)) { printf("FAIL line %d: %s\\n", __LINE__, #b); fflush(stdout); abort(); } } while(0)')
# Exercise the real setter, not a reimplementation of its mutation boundaries.
fixture = fixture.replace('struct CvPlot; struct CvCity; struct CvPlayer;', r'''
const int DOMAIN_LAND=0;
struct CvUnit {int getDomainType()const{return 1;}bool isCargo()const{return false;}bool canMoveAllTerrain()const{return false;}void kill(bool){}};
struct CvPlot; struct CvCity; struct CvPlayer;
''')
fixture = fixture.replace('int getTeam()const{return team;}int getBonusImport',
    'void startDeferredPlotGroupBonusCalculation();void endDeferredPlotGroupBonusCalculation();int getTeam()const{return team;}int getBonusImport', 1)
fixture = fixture.replace('CvPlot():id(0)', 'unsigned int m_movementCharacteristicsHash;bool m_bRouteLayersInitialized;int m_eRouteType;\n CvPlot():m_movementCharacteristicsHash(0),id(0)', 1)
fixture = fixture.replace(' int getOwner()const{return owner;}', r'''
 void setRouteLayers(RouteTypes,RouteTypes,bool);
 void referenceSetRouteLayers(RouteTypes,RouteTypes,bool);
 void updatePlotGroupBonus(bool);
 int getRouteType()const{return rail>=0?rail:road;}
 int getX()const{return x;}int getY()const{return y;}
 bool isSeaTunnel()const{return false;}bool isVisible(int,bool)const{return true;}
 void setRevealedRouteType(int,int){}void updateYield(){}void updatePlotGroup(){}void updateRouteSymbol(bool,bool){}
 std::vector<CvUnit*>units()const{return std::vector<CvUnit*>();}
 int getOwner()const{return owner;}''', 1)
fixture = fixture.replace('int getValue()const{return value;}',
    'bool isSeaTunnel()const{return false;}unsigned int getZobristValue()const{return value*101;}int getValue()const{return value;}', 1)
fixture = fixture.replace('struct Globals {',
    'struct CvGame {bool isDebugMode()const{return false;}};\nstruct Globals {CvGame game;CvGame&getGame(){return game;}', 1)
fixture += r'''
int bonusDeferrals=0;void(*routeCallback)()=NULL;
void CvPlayer::startDeferredPlotGroupBonusCalculation(){++bonusDeferrals;}
void CvPlayer::endDeferredPlotGroupBonusCalculation(){--bonusDeferrals;TradeNetworkViews::refreshAllEconomicViews();}
namespace ConnectionRequests {void invalidate(){}void fortRoadChanged(CvPlot*){}}
namespace UnitTravelConnectivity {const int LAND=1;bool relevantRoute(int r){return r>=0;}struct PlotChange {PlotChange(CvPlot*,int,bool,bool){}};}
namespace RoadConnectivity {struct Change {};}
struct CvEventReporter {static CvEventReporter&getInstance(){static CvEventReporter e;return e;}void routeBuilt(int,int,int){if(routeCallback)routeCallback();}};
unsigned int roadLayerHash(int road){return road>=0?(road+1)*37:0;}
'''
fixture += function(plot, 'void CvPlot::updatePlotGroupBonus(') + '\n'
fixture += setter.replace('m_eRoadRouteType = road;', 'this->road = road;').replace('m_eRailRouteType = rail;', 'this->rail = rail;') + '\n'
fixture += old_setter.replace('m_eRoadRouteType = road;', 'this->road = road;').replace('m_eRailRouteType = rail;', 'this->rail = rail;') + '\n'
fixture += r'''
void editRoute(CvPlot& p,int road,int rail){
 p.setRouteLayers(road,rail,true);require(bonusDeferrals==0);
}
void resourceOracle(int observer,int start){
 CvMap&m=GC.getMap();int root=oracle(observer,start,0);std::vector<int>expected(3,0),actual;
 for(int i=0;root>=0&&i<m.numPlots();++i){CvPlot&p=m.plots[i];if(p.owner!=observer||oracle(observer,i,0)!=root)continue;
  if(p.city){for(int b=0;b<3;++b)if(!teams[observer].obsolete[b])expected[b]+=p.city->free[b];
   if(p.city->capital)for(int b=0;b<3;++b)expected[b]+=players[observer].imports[b]-players[observer].exports[b];}
  if(p.isBonusExtracted())++expected[p.bonus];}
 TradeNetworkViews::nativeBonuses(observer,&m.plots[start],actual);
 require(expected==actual);
}
void warmAll(){CvMap&m=GC.getMap();for(int a=0;a<4;++a)for(int p=0;p<m.numPlots();++p){
 TradeNetworkViews::nativeBonusView(a,&m.plots[p]);
 for(int t=1;t<=11;++t)TradeNetworkViews::landConnectionAtTier(a,m.plots[p],m.plots[(p+1)%m.numPlots()],t);}}
void compareAll(){CvMap&m=GC.getMap();for(int a=0;a<4;++a)for(int p=0;p<m.numPlots();++p){
 resourceOracle(a,p);for(int t=1;t<=11;++t){int q=(p+7)%m.numPlots(),x=oracle(a,p,t),y=oracle(a,q,t);
 require(TradeNetworkViews::landConnectionAtTier(a,m.plots[p],m.plots[q],t)==(x>=0&&x==y));}}}
void changeSourceCallback(){CvPlot&p=GC.getMap().plots[0];++p.city->free[2];TradeNetworkViews::invalidateBonusPlot(p);}
void gradeCases(){
 CvMap&m=GC.getMap();CvCity capital;capital.capital=true;capital.free[2]=3;
 for(int i=0;i<32;++i){m.plots[i].road=1;m.plots[i].owner=0;}
 m.plots[0].city=&capital;m.plots[1].bonus=1;m.plots[1].extracted=true;
 teams[0].tech[2]=teams[0].tech[3]=true;TradeNetworkViews::invalidateAll();warmAll();
 unsigned __int64 native=TradeNetworkViews::economicRevision(),tiers[12];
 for(int t=1;t<=11;++t)tiers[t]=TradeNetworkViews::landConnectionRevision(0,t);
 CvPlotGroup*wrapper=TradeNetworkViews::logicalGroup(0,&m.plots[0]);require(TradeNetworkViews::logicalBonus(wrapper,1)==1);
 editRoute(m.plots[1],3,-1); // road tier 3 -> 5, no change to basic supply
 require(native==TradeNetworkViews::economicRevision());
 for(int t=1;t<=11;++t)require((tiers[t]!=TradeNetworkViews::landConnectionRevision(0,t))==(t==4||t==5));
 long reads=m.reads;require(TradeNetworkViews::logicalBonus(wrapper,1)==1);require(m.reads==reads+1);
 require(TradeNetworkViews::logicalGroup(0,&m.plots[0])==wrapper);compareAll();
 // A city supplies both layers at every tier regardless of its road grade.
 warmAll();for(int t=1;t<=11;++t)tiers[t]=TradeNetworkViews::landConnectionRevision(0,t);
 editRoute(m.plots[0],0,2);require(native==TradeNetworkViews::economicRevision());
 for(int t=1;t<=11;++t)require(tiers[t]==TradeNetworkViews::landConnectionRevision(0,t));compareAll();
 // A real resource edit inside a route callback must still change supply.
 routeCallback=changeSourceCallback;editRoute(m.plots[1],1,-1);routeCallback=NULL;
 require(native!=TradeNetworkViews::economicRevision());require(TradeNetworkViews::logicalBonus(wrapper,2)==4);
 // Parked and alternate policy graphs must receive the route edit as well.
 {TradeNetworkViews::PolicyChange change;editRoute(m.plots[1],0,-1);compareAll();}compareAll();
 {TradeNetworkViews::PolicyChange change;teams[0].tech[3]=false;}warmAll();
 editRoute(m.plots[2],0,-1);
 {TradeNetworkViews::PolicyChange change;teams[0].tech[3]=true;}compareAll();
 // Loss/addition of the last physical route still expires the native graph.
 native=TradeNetworkViews::economicRevision();editRoute(m.plots[1],-1,-1);
 require(native!=TradeNetworkViews::economicRevision());compareAll();
 native=TradeNetworkViews::economicRevision();editRoute(m.plots[1],3,-1);
 require(native!=TradeNetworkViews::economicRevision());compareAll();
 m.plots[0].city=NULL;TradeNetworkViews::resetAll();
}
void randomizedCases(){
 for(int step=0;step<1200;++step){GC.current=rnd(2);CvMap&m=GC.getMap();CvPlot&p=m.plots[rnd(32)];int mode=rnd(10);
  if(mode<5){int r=rnd(4);editRoute(p,r==2?3:r==3?-1:r,rnd(2)?2:-1);}
  else if(mode==5){TradeNetworkViews::PlotChange change(p);p.owner=rnd(5)-1;}
  else if(mode==6){TradeNetworkViews::PlotChange change(p);p.blocked[rnd(4)]=rnd(2);p.terrain=rnd(2);p.river=rnd(2)!=0;p.rivers=rnd(512);}
  else if(mode==7){TradeNetworkViews::RevealedPlotChange change(rnd(4));p.revealed[change.team]=!p.revealed[change.team];change.changed(p);}
  else if(mode==8){TradeNetworkViews::PolicyChange change;int a=rnd(4),b=rnd(4);if(a!=b){teams[a].open[b]=!teams[a].open[b];teams[a].war[b]=rnd(5)==0;}teams[rnd(4)].tech[2]=rnd(2)!=0;}
  else{p.bonus=rnd(3);p.extracted=rnd(2)!=0;TradeNetworkViews::invalidateBonusPlot(p);}
  compareAll();
 }TradeNetworkViews::resetAll();
}
volatile int sink=0;
void benchmark(bool selective){
 TradeNetworkViews::resetAll();GC.current=0;CvMap&m=GC.getMap();m.plots.clear();m.width=1024;m.plots.resize(1024);
 for(int a=0;a<4;++a){teams[a]=CvTeam();teams[a].id=a;teams[a].tech[1]=teams[a].tech[2]=teams[a].tech[3]=true;}
 CvCity capital;capital.capital=true;
 for(int i=0;i<1024;++i){CvPlot&p=m.plots[i];p.id=p.x=i;p.owner=0;p.road=1;
  if(i>0)p.neighbors.push_back(&m.plots[i-1]);if(i<1023)p.neighbors.push_back(&m.plots[i+1]);}
 m.plots[0].city=&capital;m.plots[1023].bonus=1;m.plots[1023].extracted=true;
 TradeNetworkViews::nativeBonusView(0,&m.plots[0]);
 unsigned __int64 revision=TradeNetworkViews::economicRevision();int publications=0;
 long reads=m.reads;auto start=std::chrono::steady_clock::now();
 for(int i=0;i<2000;++i){CvPlot&p=m.plots[512];int road=i%2?1:3;
  if(selective)editRoute(p,road,-1);
  else p.referenceSetRouteLayers(road,-1,true);
  unsigned __int64 next=TradeNetworkViews::economicRevision();if(next!=revision){++publications;revision=next;}
  sink+=TradeNetworkViews::nativeBonusView(0,&m.plots[0])[1];
 }
 double ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count();
 printf("BENCH %s: 2000 road grade edits; %.3f ms; %ld plot reads; %d economic revision changes\n",selective?"tier-cache":"full-expiry",ms,m.reads-reads,publications);
 require(publications==(selective?0:2000));m.plots[0].city=NULL;TradeNetworkViews::resetAll();
}
int main(){init();gradeCases();randomizedCases();
 printf("PASS route-tier economy: %ld independent graph/resource comparisons, crossed thresholds, native supply retention, parked policy, two maps and real source edits\n",checks);
 benchmark(false);benchmark(true);}
'''

if __name__ == '__main__':
    compile_and_run(fixture, 'route_tier_economy')
