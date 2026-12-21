"""Compile the production view engine against a small independent graph oracle."""
from NativeRegression import ROOT, compile_and_run, function


def assert_source_hooks():
    """Bind the engine lifecycle cases below to the real mutation boundaries."""
    player = (ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
    team = (ROOT/'Sources/CvTeam.cpp').read_text()
    change_team = function(player, 'void CvPlayer::setTeam(')
    assignment = change_team.index('GC.getInitCore().setTeam(')
    assert change_team.index('TradeNetworkViews::PolicyChange networkChange') < assignment
    assert assignment < change_team.index('networkChange.finish();') < change_team.index('.changeTeam(')
    alive = function(team, 'void CvTeam::changeAliveCount(')
    assert '(getAliveCount() > 0) != (getAliveCount() + iChange > 0)' in alive
    assert alive.index('TradeNetworkViews::PolicyChange') < alive.index('m_iAliveCount +=')
    tech = function(team, 'void CvTeam::setHasTech(')
    guard = tech.index('TradeNetworkViews::PolicyChange networkChange(techChangesTransport(eTech));')
    processing = tech.index('processTech(eTech, iChange, bAnnounce);', guard)
    assert guard < tech.index('updatePlotGroupBonus(false)', guard) < tech.index('m_pabHasTech[eTech] =', guard)
    assert processing < tech.index('networkChange.finish();', processing) < tech.index('player.AI_updateBonusValue', processing)
    capital = function(player, 'void CvPlayer::setCapitalCity(')
    moved = capital.index('m_iCapitalCityID = pNewCapitalCity->getID();')
    old_dirty = 'TradeNetworkViews::invalidateBonusPlot(*pOldCapitalCity->plot());'
    new_dirty = 'TradeNetworkViews::invalidateBonusPlot(*pNewCapitalCity->plot());'
    assert moved < capital.index(old_dirty, moved) < capital.index(new_dirty, moved) < capital.index('changeHasBuilding(', moved)
    removed = capital.index('m_iCapitalCityID = FFreeList::INVALID_INDEX;')
    assert removed < capital.index(old_dirty, removed) < capital.index('changeAdjacentSight(', removed)
    assert capital.rindex('setInfoDirty(true);') < capital.index('TradeNetworkViews::refreshEconomicViews(getID());')
    reveal = function((ROOT/'Sources/CvMap.cpp').read_text(), 'void CvMap::setRevealedPlots(')
    assert reveal.index('TradeNetworkViews::PolicyChange') < reveal.index('for (int iI')
    plot_reveal = function((ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1'), 'void CvPlot::setRevealed(')
    assert 'if (!isOwned() || bUpdatePlotGroup) networkChange.changed(*this);' in plot_reveal
    policy = function((ROOT/'Sources/TradeNetworkViews.h').read_text(), 'void finish()')
    assert policy.index('active = false;') < policy.index('endPolicyChange();')


assert_source_hooks()


def without_includes(text):
    return '\n'.join(line for line in text.splitlines()
                     if not line.lstrip().startswith(('#include', '#pragma once')))


fixture = r'''
#include <vector>
#include <map>
#include <set>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
typedef int PlayerTypes; typedef int TeamTypes; typedef int MapTypes;
typedef int TerrainTypes; typedef int RouteTypes; typedef int BuildTypes; typedef int BonusTypes;
const int NO_TEAM=-1,NO_PLAYER=-1,NO_ROUTE=-1,NO_TERRAIN=-1,NO_TECH=-1,MAX_TEAMS=4,MAX_PLAYERS=4;
const int NUM_DIRECTION_TYPES=8;
#define FASSERT_BOUNDS(a,b,c) assert((c)>=(a)&&(c)<(b))
#define foreach_(decl,range) for(decl : (range))
struct CvPlot; struct CvCity; struct CvPlayer;
bool worldFreeTrade=false;long railReads=0;
struct CvTeam {
 bool alive,war[4],open[4],limited[4],fta[4],met[4],tech[8],terrain[2],river,bridge,obsolete[3]; int changes[4],id,master;
 CvTeam():alive(true),river(false),bridge(false),id(0),master(-1){for(int i=0;i<4;++i){war[i]=open[i]=limited[i]=fta[i]=false;met[i]=true;changes[i]=0;}for(int i=0;i<8;++i)tech[i]=false;for(int i=0;i<2;++i)terrain[i]=false;for(int i=0;i<3;++i)obsolete[i]=false;}
 bool isAlive()const{return alive;} bool isAtWar(int t)const{return t>=0&&war[t];}
 bool isOpenBorders(int t)const{return open[t];} bool isLimitedBorders(int t)const{return limited[t];}
 bool isFreeTradeAgreement(int t)const{return fta[t];} bool isHasTech(int t)const{return t<0||tech[t];}
 bool isFreeTrade(int t)const{return met[t]&&!war[t]&&(open[t]||limited[t]||fta[t]||worldFreeTrade);}bool isFriendlyTerritory(int t)const;
 bool isTerrainTrade(int t)const{return terrain[t];} bool isRiverTrade()const{return river;}
 bool isBridgeBuilding()const{return bridge;} int getRouteChange(int r)const{return changes[r];}
 bool isBonusObsolete(int b)const{return obsolete[b];}
}; CvTeam teams[4];
bool CvTeam::isFriendlyTerritory(int t)const{return t>=0&&(t==id||teams[t].master==id||(master==t&&open[t]));}
struct CvPlayer {int team,imports[3],exports[3];CvPlayer():team(0){for(int i=0;i<3;++i)imports[i]=exports[i]=0;}
 int getTeam()const{return team;}int getBonusImport(int b)const{return imports[b];}int getBonusExport(int b)const{return exports[b];}};CvPlayer players[4];
struct CvPlayerAI {static bool areStaticsInitialized(){return true;}};
#define GET_PLAYER(p) players[(p)]
#define GET_TEAM(t) teams[(t)]
bool atWar(int a,int b){return a>=0&&b>=0&&teams[a].war[b];}
struct CvCity {int owner,free[3];bool capital;CvCity():owner(0),capital(false){for(int i=0;i<3;++i)free[i]=0;}int getFreeBonus(int b)const{return free[b];}bool isCapital()const{return capital;}};
struct CvPlot {int id,x,y,owner,road,rail,terrain,bonus;bool impassable,river,extracted,fort,revealed[4];int blocked[4];unsigned rivers;CvCity* city;std::vector<const CvPlot*> neighbors;
 CvPlot():id(0),x(0),y(0),owner(-1),road(-1),rail(-1),terrain(0),bonus(-1),impassable(false),river(false),extracted(false),fort(false),rivers(0),city(NULL){for(int i=0;i<4;++i){revealed[i]=true;blocked[i]=0;}}
 int getOwner()const{return owner;}int getTeam()const{return owner<0?-1:players[owner].team;}bool isOwned()const{return owner>=0;}
 int getRoadRouteType()const{return road;}int getRailRouteType()const{++railReads;return rail;}bool isRiver()const{return river;}
 int getTerrainType()const{return terrain;}bool isWater()const{return terrain==1;}bool isImpassable(int)const{return impassable;}
 bool isRevealed(int t,bool)const{return revealed[t];}int getBlockadedCount(int t)const{return blocked[t];}
 bool isCity(bool improvements,int team)const{return city!=NULL||(improvements&&fort&&team==getTeam());}CvCity* getPlotCity()const{return city;}
 int getBonusType()const{return bonus;}bool isBonusExtracted()const{return extracted&&bonus>=0;}
 bool isRiverConnection(int d)const{return d>=0&&(rivers&(1U<<d));}
 const std::vector<const CvPlot*>& adjacent()const{return neighbors;}};
int directionXY(const CvPlot*a,const CvPlot*b){int dx=b->x-a->x,dy=b->y-a->y;return (dy+1)*3+dx+1;}
struct CvMap {int type,width;mutable long reads;std::vector<CvPlot> plots;CvMap():type(0),width(8),reads(0){}
 int getType()const{return type;}int getGridWidth()const{return width;}int numPlots()const{return (int)plots.size();}
 const CvPlot* plotByIndex(int i)const{++reads;return &plots[i];}
 int plotIndexIfOwned(const CvPlot*p)const{for(size_t i=0;i<plots.size();++i)if(&plots[i]==p)return(int)i;return-1;}};
struct CvRouteInfo {int value;bool rail;int getValue()const{return value;}bool isRailInfrastructure()const{return rail;}};
struct CvBuildInfo {int route,tech;int getRoute()const{return route;}int getTechPrereq()const{return tech;}};
struct Globals {int current;CvMap maps[2];CvRouteInfo routes[4];CvBuildInfo builds[4];std::vector<int> buildTypes;
 Globals():current(0){int values[4]={1,3,6,5};for(int i=0;i<4;++i){routes[i].value=values[i];routes[i].rail=i==2;builds[i].route=i;builds[i].tech=i?i:-1;buildTypes.push_back(i);}}
 CvMap& getMap(){return maps[current];}int getNumTerrainInfos()const{return 2;}int getNumRouteInfos()const{return 4;}int getNumBonusInfos()const{return 3;}
 const CvRouteInfo& getRouteInfo(int r)const{return routes[r];}const CvBuildInfo&getBuildInfo(int b)const{return builds[b];}
 const std::vector<int>&getRouteBuildTypes()const{return buildTypes;}} GC;
struct CvPlotGroup {int owner,id,m_numPlots,m_numCities;CvPlotGroup():owner(-1),id(0),m_numPlots(0),m_numCities(0){}
 void reset(int i,int p){id=i;owner=p;}int getOwner()const{return owner;}};
'''
fixture += without_includes((ROOT/'Sources/TradeNetworkViews.h').read_text()) + '\n'
fixture += without_includes((ROOT/'Sources/TradeNetworkViews.cpp').read_text()) + '\n'
fixture += r'''
int economicRefreshes=0;
namespace TradeNetworkViews {void refreshEconomicViews(PlayerTypes){++economicRefreshes;}void refreshTeamEconomicViews(TeamTypes){++economicRefreshes;}void refreshAllEconomicViews(){++economicRefreshes;}void refreshAllTradeRoutes(){++economicRefreshes;}}
unsigned randomState=37;int rnd(int n){randomState=randomState*1664525U+1013904223U;return(randomState>>8)%n;}
long checks=0;
void require(bool b){++checks;assert(b);}
bool partner(int a,int b){return a==b||(teams[b].alive&&!teams[a].war[b]&&((teams[a].met[b]&&(teams[a].open[b]||teams[a].limited[b]||teams[a].fta[b]||worldFreeTrade))||teams[b].master==a));}
bool provider(int a,int owner){return owner>=0&&partner(a,players[owner].team);}
bool port(int a,const CvPlot&p){return p.city!=NULL||(p.fort&&provider(a,p.owner));}
bool rivers(int a,const CvPlot&p){if(!p.river)return false;if(provider(a,p.owner))return true;for(int t=0;t<4;++t)if(partner(a,t)&&teams[t].river)return true;return false;}
bool terrain(int a,const CvPlot&p){if(p.terrain==1&&provider(a,p.owner))return true;for(int t=0;t<4;++t)if(partner(a,t)&&teams[t].terrain[p.terrain])return true;return false;}
bool node(int a,const CvPlot&p){bool route=p.road>=0||p.rail>=0;return!(p.getTeam()>=0&&teams[a].war[p.getTeam()])&&!p.blocked[a]
 &&(p.owner<0||provider(a,p.owner))&&(p.owner>=0||p.revealed[a])&&(!p.impassable||rivers(a,p)||route)&&(route||rivers(a,p)||terrain(a,p));}
bool supported(int a,int route){for(int t=0;t<4;++t)if(partner(a,t)&&(GC.builds[route].tech<0||teams[t].tech[GC.builds[route].tech]))return true;return false;}
int road(int a,int physical){if(physical<0)return-1;if(supported(a,physical))return physical;int best=-1;for(int r=0;r<4;++r)if(r!=2&&supported(a,r)&&GC.routes[r].value<=GC.routes[physical].value&&(best<0||GC.routes[r].value>GC.routes[best].value))best=r;return best;}
int route(int a,const CvPlot&p){int best=road(a,p.road);if(p.rail>=0&&supported(a,p.rail)&&(best<0||GC.routes[p.rail].value>GC.routes[best].value))best=p.rail;return best;}
bool edge(int a,const CvPlot&p,const CvPlot&q,int tier){if(!node(a,p)||!node(a,q)||((p.owner<0||q.owner<0)&&(!p.revealed[a]||!q.revealed[a])))return false;
 if(tier){if(p.terrain==1||q.terrain==1)return false;
 for(int mode=0;mode<2;++mode){int r=mode?p.rail:road(a,p.road),s=mode?q.rail:road(a,q.road);
 bool left=port(a,p)||(r>=0&&supported(a,r)&&GC.routes[r].value>=tier),right=port(a,q)||(s>=0&&supported(a,s)&&GC.routes[s].value>=tier);if(left&&right)return true;}
 return tier==1&&((port(a,p)&&terrain(a,q))||(terrain(a,p)&&(port(a,q)||terrain(a,q))));}
 if((p.road>=0||p.rail>=0)&&(q.road>=0||q.rail>=0))return true;
 return(port(a,p)&&terrain(a,q))||(terrain(a,p)&&(port(a,q)||terrain(a,q)))
 ||(terrain(a,p)&&rivers(a,q)&&q.isRiverConnection(directionXY(&q,&p)))
 ||(rivers(a,p)&&terrain(a,q)&&p.isRiverConnection(directionXY(&p,&q)))
 ||(rivers(a,p)&&rivers(a,q)&&(p.isRiverConnection(directionXY(&p,&q))||q.isRiverConnection(directionXY(&q,&p))));}
int oracle(int a,int start,int tier){const CvMap&m=GC.getMap();const CvPlot&p=m.plots[start];if(!node(a,p))return-1;
 if(tier&&(p.terrain==1||(!port(a,p)&&(route(a,p)<0||GC.routes[route(a,p)].value<tier)&&!(tier==1&&terrain(a,p)))))return-1;
 std::vector<bool> seen(m.plots.size(),false);std::vector<int> todo(1,start);seen[start]=true;int root=start;
 for(size_t i=0;i<todo.size();++i){int v=todo[i];root=std::min(root,v);for(size_t j=0;j<m.plots[v].neighbors.size();++j){const CvPlot*q=m.plots[v].neighbors[j];if(!seen[q->id]&&edge(a,m.plots[v],*q,tier)){seen[q->id]=true;todo.push_back(q->id);}}}return root;}
void compare(int a,int from,int to){CvMap&m=GC.getMap();int p=oracle(a,from,0),q=oracle(a,to,0);const CvPlot*root=TradeNetworkViews::component(a,&m.plots[from]);require((root?root->id:-1)==p);
 require(TradeNetworkViews::connected(a,&m.plots[from],&m.plots[to])==(p>=0&&p==q));for(int tier=1;tier<=7;tier+=2){p=oracle(a,from,tier);q=oracle(a,to,tier);require(TradeNetworkViews::landConnectionAtTier(a,m.plots[from],m.plots[to],tier)==(p>=0&&p==q));}}
void init(){for(int t=0;t<4;++t){players[t].team=t;teams[t].id=t;teams[t].tech[1]=true;}
 for(int m=0;m<2;++m){CvMap&map=GC.maps[m];map.type=m;map.plots.resize(32);for(int i=0;i<32;++i){CvPlot&p=map.plots[i];p.id=i;p.x=i%8;p.y=i/8;}
 for(int i=0;i<32;++i)for(int j=0;j<32;++j)if(i!=j&&abs(map.plots[i].x-map.plots[j].x)<=1&&abs(map.plots[i].y-map.plots[j].y)<=1)map.plots[i].neighbors.push_back(&map.plots[j]);}}
void policyLifecycleCases(){CvMap&m=GC.getMap();m.plots[0].owner=0;m.plots[1].owner=1;m.plots[0].road=m.plots[1].road=1;
 teams[1].tech[2]=true;TradeNetworkViews::invalidateAll();require(!TradeNetworkViews::sharedRouteSupported(0,2));
 require(!TradeNetworkViews::connected(0,&m.plots[0],&m.plots[1]));
 {TradeNetworkViews::PolicyChange change;players[0].team=1;change.finish();require(!TradeNetworkViews::isPolicyChangeInProgress());
  require(TradeNetworkViews::sharedRouteSupported(0,2));require(TradeNetworkViews::connected(0,&m.plots[0],&m.plots[1]));}
 {TradeNetworkViews::PolicyChange change;players[0].team=0;}
 worldFreeTrade=true;TradeNetworkViews::invalidateAll();require(TradeNetworkViews::sharedRouteSupported(0,2));
 require(TradeNetworkViews::connected(0,&m.plots[0],&m.plots[1]));
 {TradeNetworkViews::PolicyChange change;teams[1].alive=false;}
 require(!TradeNetworkViews::sharedRouteSupported(0,2));require(!TradeNetworkViews::connected(0,&m.plots[0],&m.plots[1]));
 {TradeNetworkViews::PolicyChange change;teams[1].alive=true;}
 require(TradeNetworkViews::sharedRouteSupported(0,2));require(TradeNetworkViews::connected(0,&m.plots[0],&m.plots[1]));
 worldFreeTrade=false;teams[1].tech[2]=false;m.plots[0].owner=m.plots[1].owner=-1;m.plots[0].road=m.plots[1].road=-1;TradeNetworkViews::invalidateAll();}
int main(){init();CvMap&m=GC.getMap();
 policyLifecycleCases();
 // Repeated city pairs reuse the existing topology, including across turns.
 // Never retain a negative proof: a previously unlabeled bridge can appear.
 {CvCity left,right;
  for(int i=0;i<3;++i){m.plots[i].owner=0;m.plots[i].road=1;}
  m.plots[0].city=&left;m.plots[2].city=&right;TradeNetworkViews::invalidateAll();
  require(TradeNetworkViews::connected(0,&m.plots[0],&m.plots[2]));long before=m.reads;
  for(int turn=0;turn<200;++turn)for(int query=0;query<50;++query)
   require(TradeNetworkViews::connected(0,&m.plots[0],&m.plots[2]));
  require(m.reads==before);
  // Keep the original live endpoint eligibility check even on a proof hit.
  m.plots[0].blocked[0]=true;require(!TradeNetworkViews::connected(0,&m.plots[0],&m.plots[2]));
  m.plots[0].blocked[0]=false;require(TradeNetworkViews::connected(0,&m.plots[0],&m.plots[2]));
  TradeNetworkViews::invalidateBonusPlot(m.plots[0]);
  require(TradeNetworkViews::connected(0,&m.plots[0],&m.plots[2]));require(m.reads==before);
  {TradeNetworkViews::PlotChange edit(m.plots[1]);m.plots[1].road=-1;}
  require(!TradeNetworkViews::connected(0,&m.plots[0],&m.plots[2]));
  {TradeNetworkViews::PlotChange edit(m.plots[1]);m.plots[1].road=1;}
  require(TradeNetworkViews::connected(0,&m.plots[0],&m.plots[2]));
  {TradeNetworkViews::PlotChange edit(m.plots[1]);m.plots[1].owner=-1;m.plots[1].revealed[0]=false;}
  require(!TradeNetworkViews::connected(0,&m.plots[0],&m.plots[2]));
  {TradeNetworkViews::PlotChange edit(m.plots[1]);m.plots[1].revealed[0]=true;}
  require(TradeNetworkViews::connected(0,&m.plots[0],&m.plots[2]));
  CvPlot foreign=m.plots[0];require(!TradeNetworkViews::connected(0,&foreign,&m.plots[2]));
  require(!TradeNetworkViews::connected(0,NULL,&m.plots[2]));
  for(int i=0;i<3;++i){m.plots[i].owner=-1;m.plots[i].road=-1;m.plots[i].city=NULL;}
  TradeNetworkViews::resetAll();}
 long coldRailReads=railReads;require(TradeNetworkViews::existingRoadRouteTypes().empty());require(railReads==coldRailReads);
 require(TradeNetworkViews::existingRoadRouteTypes().empty());require(railReads==coldRailReads);TradeNetworkViews::resetMap(0);
 // A road on one endpoint cannot borrow the other endpoint's faster rail.
 teams[0].tech[2]=teams[0].tech[3]=true;m.plots[0].owner=m.plots[1].owner=0;
 m.plots[0].road=3;m.plots[1].road=0;m.plots[1].rail=2;TradeNetworkViews::invalidateAll();
 require(TradeNetworkViews::landConnectionAtTier(0,m.plots[0],m.plots[1],1));
 require(!TradeNetworkViews::landConnectionAtTier(0,m.plots[0],m.plots[1],5));
 unsigned __int64 economicStamp=TradeNetworkViews::economicRevision();
 unsigned __int64 tierStamp=TradeNetworkViews::landConnectionRevision(0,1);
 long stampReads=m.reads;
 for(int i=0;i<10000;++i)require(TradeNetworkViews::landConnectionRevision(0,1)==tierStamp);
 require(m.reads==stampReads&&TradeNetworkViews::economicRevision()==economicStamp);
 TradeNetworkViews::invalidateBonusPlot(m.plots[0]);
 require(TradeNetworkViews::landConnectionRevision(0,1)==tierStamp);
 TradeNetworkViews::invalidatePlot(m.plots[31]); // Outside the cached component.
 require(TradeNetworkViews::landConnectionRevision(0,1)==tierStamp);
 {TradeNetworkViews::PolicyChange unchanged;}
 require(TradeNetworkViews::landConnectionRevision(0,1)==tierStamp);
 TradeNetworkViews::invalidateObserver(0);
 require(TradeNetworkViews::landConnectionRevision(0,1)!=tierStamp);
 require(TradeNetworkViews::landConnectionAtTier(0,m.plots[0],m.plots[1],1));
 tierStamp=TradeNetworkViews::landConnectionRevision(0,1);
 m.plots[0].rail=2;TradeNetworkViews::invalidatePlot(m.plots[0]);require(TradeNetworkViews::landConnectionAtTier(0,m.plots[0],m.plots[1],6));
 require(TradeNetworkViews::landConnectionRevision(0,1)!=tierStamp);
 m.plots[0].road=-1;m.plots[1].rail=-1;m.plots[1].road=3;TradeNetworkViews::invalidatePlot(m.plots[0]);TradeNetworkViews::invalidatePlot(m.plots[1]);
 require(!TradeNetworkViews::landConnectionAtTier(0,m.plots[0],m.plots[1],1));
 CvCity terminal;m.plots[0].city=&terminal;TradeNetworkViews::invalidatePlot(m.plots[0]);require(TradeNetworkViews::landConnectionAtTier(0,m.plots[0],m.plots[1],5));
 m.plots[0].city=NULL;m.plots[0].owner=m.plots[1].owner=-1;m.plots[0].road=m.plots[0].rail=m.plots[1].road=m.plots[1].rail=-1;
 teams[0].tech[2]=teams[0].tech[3]=false;TradeNetworkViews::invalidateAll();
 teams[1].master=0;require(TradeNetworkViews::directPartner(0,1));require(!TradeNetworkViews::directPartner(1,0));
 worldFreeTrade=true;require(TradeNetworkViews::directPartner(1,0));require(TradeNetworkViews::directPartner(0,3));teams[0].met[3]=false;require(!TradeNetworkViews::directPartner(0,3));
 worldFreeTrade=false;teams[1].master=-1;teams[0].met[3]=true;TradeNetworkViews::invalidateAll();
 int owners[8]={0,0,1,1,2,2,0,0};for(int i=0;i<8;++i){m.plots[8+i].owner=owners[i];m.plots[8+i].road=1;}
 teams[0].open[1]=true;teams[1].open[2]=true;teams[2].tech[2]=true;TradeNetworkViews::invalidateAll();
 require(!TradeNetworkViews::connected(0,&m.plots[8],&m.plots[15]));require(!TradeNetworkViews::sharedRouteSupported(0,2));require(TradeNetworkViews::sharedRouteSupported(1,2));
 teams[0].limited[2]=true;TradeNetworkViews::invalidateAll();require(TradeNetworkViews::connected(0,&m.plots[8],&m.plots[15]));
 CvCity a,b;a.capital=true;a.free[2]=3;m.plots[8].city=&a;m.plots[15].city=&b;players[0].imports[0]=2;players[0].exports[0]=1;
 m.plots[8].bonus=0;m.plots[8].extracted=true;m.plots[15].bonus=1;m.plots[15].extracted=true;m.plots[10].bonus=0;m.plots[10].extracted=true;
 TradeNetworkViews::invalidateAll();CvPlotGroup*wrapper=TradeNetworkViews::logicalGroup(0,&m.plots[8]);require(TradeNetworkViews::logicalBonus(wrapper,0)==2);require(TradeNetworkViews::logicalBonus(wrapper,1)==1);require(TradeNetworkViews::logicalBonus(wrapper,2)==3);require(TradeNetworkViews::logicalNumCities(wrapper)==2);
 a.free[2]+=4;TradeNetworkViews::invalidateBonusPlot(m.plots[8]);long sourceReads=m.reads;
 require(TradeNetworkViews::logicalBonus(wrapper,2)==7);require(m.reads-sourceReads==2);
 unsigned __int64 unchangedSource=TradeNetworkViews::economicRevision();
 TradeNetworkViews::invalidateBonusPlot(m.plots[8]);
 require(TradeNetworkViews::economicRevision()==unchangedSource);
 std::vector<int> copied;TradeNetworkViews::nativeBonuses(0,&m.plots[8],copied);
 require(copied==TradeNetworkViews::nativeBonusView(0,&m.plots[8]));
 // A quantity-only change preserves lazy tier geometry and other observers'
 // applied bonus revisions. Only the native owner's source payload changes.
 TradeNetworkViews::landConnectionAtTier(0,m.plots[8],m.plots[15],1);
 unsigned __int64 observer0=TradeNetworkViews::observerBonusRevision(0,0);
 unsigned __int64 observer1=TradeNetworkViews::observerBonusRevision(0,1);
 a.free[2]+=1;TradeNetworkViews::invalidateBonusPlot(m.plots[8]);
 require(TradeNetworkViews::observerBonusRevision(0,0)!=observer0);
 require(TradeNetworkViews::observerBonusRevision(0,1)==observer1);
 sourceReads=m.reads;TradeNetworkViews::landConnectionAtTier(0,m.plots[8],m.plots[15],1);
 require(m.reads==sourceReads); // no BFS or topology rebuild for a payload edit
 require(TradeNetworkViews::logicalBonus(wrapper,2)==8);
 m.plots[10].bonus=1;TradeNetworkViews::invalidateBonusPlot(m.plots[10]);sourceReads=m.reads;
 require(TradeNetworkViews::logicalBonus(wrapper,0)==2);require(TradeNetworkViews::logicalBonus(wrapper,1)==1);require(m.reads-sourceReads==2);
 players[0].imports[0]=4;TradeNetworkViews::invalidateBonusPlot(m.plots[8]);sourceReads=m.reads;
 require(TradeNetworkViews::logicalBonus(wrapper,0)==4);require(m.reads-sourceReads==2);
 // Moving within one warm component changes source locations even though its
 // total initially stays unchanged. A later import must not retain old supply.
 a.capital=false;b.capital=true;TradeNetworkViews::invalidateBonusPlot(m.plots[8]);TradeNetworkViews::invalidateBonusPlot(m.plots[15]);
 require(TradeNetworkViews::logicalBonus(wrapper,0)==4);
 players[0].imports[0]=7;TradeNetworkViews::invalidateBonusPlot(m.plots[15]);require(TradeNetworkViews::logicalBonus(wrapper,0)==7);
 players[0].exports[0]=3;TradeNetworkViews::invalidateBonusPlot(m.plots[15]);require(TradeNetworkViews::logicalBonus(wrapper,0)==5);
 b.capital=false;TradeNetworkViews::invalidateBonusPlot(m.plots[15]);require(TradeNetworkViews::logicalBonus(wrapper,0)==1);
 a.capital=true;players[0].imports[0]=4;players[0].exports[0]=1;TradeNetworkViews::invalidateBonusPlot(m.plots[8]);require(TradeNetworkViews::logicalBonus(wrapper,0)==4);
 m.plots[15].extracted=false;TradeNetworkViews::invalidateBonusPlot(m.plots[15]);require(TradeNetworkViews::logicalBonus(wrapper,1)==0);
 m.plots[15].extracted=true;TradeNetworkViews::invalidateBonusPlot(m.plots[15]);require(TradeNetworkViews::logicalBonus(wrapper,1)==1);
 m.plots[24].owner=0;m.plots[24].road=0;TradeNetworkViews::invalidatePlot(m.plots[24]);require(TradeNetworkViews::component(0,&m.plots[24])==&m.plots[24]);
 // An isolated no-city component expires geometry but not applied city supply.
 unsigned __int64 isolatedRevision=TradeNetworkViews::observerBonusRevision(0,0);
 m.plots[24].road=1;TradeNetworkViews::invalidatePlot(m.plots[24]);
 require(TradeNetworkViews::observerBonusRevision(0,0)==isolatedRevision);
 require(TradeNetworkViews::logicalBonus(wrapper,0)==4);
 CvCity isolatedCity; m.plots[24].city=&isolatedCity;
 TradeNetworkViews::invalidatePlot(m.plots[24]);
 require(TradeNetworkViews::observerBonusRevision(0,0)!=isolatedRevision);
 require(TradeNetworkViews::logicalNumCities(TradeNetworkViews::logicalGroup(0,&m.plots[24]))==1);
 isolatedRevision=TradeNetworkViews::observerBonusRevision(0,0);
 m.plots[24].city=NULL;TradeNetworkViews::invalidatePlot(m.plots[24]);
 require(TradeNetworkViews::observerBonusRevision(0,0)!=isolatedRevision);
 // A quantity edit while policy is parked must not be lost if a mid-policy
 // direct query has already cached the new quantity in the temporary view.
 {TradeNetworkViews::PolicyChange change;
  ++a.free[2];require(TradeNetworkViews::logicalBonus(wrapper,2)==9);
  TradeNetworkViews::invalidateBonusPlot(m.plots[8]);}
 require(TradeNetworkViews::logicalBonus(wrapper,2)==9);
 --a.free[2];TradeNetworkViews::invalidateBonusPlot(m.plots[8]);
 require(TradeNetworkViews::logicalBonus(wrapper,2)==8);
 // Closing/reopening a direct transit partner splits/joins A's cities.
 unsigned __int64 treatyRevision=TradeNetworkViews::observerBonusRevision(0,0);
 unsigned __int64 unrelatedTreatyRevision=TradeNetworkViews::observerBonusRevision(0,2);
 {TradeNetworkViews::PolicyChange change;teams[0].open[1]=false;}
 require(TradeNetworkViews::observerBonusRevision(0,0)!=treatyRevision);
 require(TradeNetworkViews::observerBonusRevision(0,2)==unrelatedTreatyRevision);
 require(!TradeNetworkViews::connected(0,&m.plots[8],&m.plots[15]));
 require(TradeNetworkViews::logicalBonus(wrapper,1)==0);
 long reopenReads=m.reads;
 {TradeNetworkViews::PolicyChange change;teams[0].open[1]=true;}
 require(TradeNetworkViews::connected(0,&m.plots[8],&m.plots[15]));
 require(m.reads-reopenReads==2); // cached political join, no plot BFS
 require(TradeNetworkViews::logicalBonus(wrapper,1)==1);
 require(TradeNetworkViews::landConnectionAtTier(0,m.plots[8],m.plots[15],1));
 require(!TradeNetworkViews::landConnectionAtTier(0,m.plots[8],m.plots[15],5));
 // An edit while open transit is parked must expire that cached join too.
 {TradeNetworkViews::PolicyChange change;teams[0].open[1]=false;}
 m.plots[11].road=-1;TradeNetworkViews::invalidatePlot(m.plots[11]);
 {TradeNetworkViews::PolicyChange change;teams[0].open[1]=true;}
 require(!TradeNetworkViews::connected(0,&m.plots[8],&m.plots[15]));
 m.plots[11].road=1;TradeNetworkViews::invalidatePlot(m.plots[11]);
 require(TradeNetworkViews::connected(0,&m.plots[8],&m.plots[15]));
 m.plots[24].road=0;TradeNetworkViews::invalidatePlot(m.plots[24]);
 require(TradeNetworkViews::component(0,&m.plots[24])==&m.plots[24]);
 // A local split on the A-east/B-transit/A-west corridor must invalidate A.
 unsigned __int64 corridorRevision=TradeNetworkViews::observerBonusRevision(0,0);
 {TradeNetworkViews::PlotChange change(m.plots[11]);m.plots[11].road=-1;}
 require(TradeNetworkViews::observerBonusRevision(0,0)!=corridorRevision);
 long reads=m.reads;require(TradeNetworkViews::component(0,&m.plots[24])==&m.plots[24]);require(m.reads-reads==1);require(TradeNetworkViews::isLogicalGroup(wrapper));require(!TradeNetworkViews::connected(0,&m.plots[8],&m.plots[15]));require(TradeNetworkViews::logicalBonus(wrapper,1)==0);
 const std::vector<int>& inventory=TradeNetworkViews::existingLandRouteTypes();require(std::find(inventory.begin(),inventory.end(),2)==inventory.end());int old=m.plots[24].road;m.plots[24].rail=2;TradeNetworkViews::routeLayersChanged(m.plots[24],old,-1);
 const std::vector<int>& after=TradeNetworkViews::existingLandRouteTypes();require(std::find(after.begin(),after.end(),2)!=after.end());
 coldRailReads=railReads;const std::vector<int>& roadCatalog=TradeNetworkViews::existingRoadRouteTypes();require(std::find(roadCatalog.begin(),roadCatalog.end(),0)!=roadCatalog.end());require(railReads==coldRailReads);
 m.plots[24].road=1;TradeNetworkViews::routeLayersChanged(m.plots[24],0,2);coldRailReads=railReads;
 const std::vector<int>& changedRoads=TradeNetworkViews::existingRoadRouteTypes();require(std::find(changedRoads.begin(),changedRoads.end(),0)==changedRoads.end());require(railReads==coldRailReads);
 m.plots[8].city=m.plots[15].city=NULL;TradeNetworkViews::invalidateAll();
 for(int step=0;step<2500;++step){int index=rnd(32);CvPlot&p=m.plots[index];int kind=rnd(8);
 if(kind==7){TradeNetworkViews::PolicyChange change;int a=rnd(4),b=rnd(4);if(a!=b){teams[a].open[b]=!teams[a].open[b];teams[a].war[b]=rnd(5)==0;}teams[rnd(4)].tech[2]=rnd(2)!=0;}
 else if(kind==6){int team=rnd(4);unsigned __int64 other[4];for(int a=0;a<4;++a)other[a]=TradeNetworkViews::observerBonusRevision(0,a);
  {TradeNetworkViews::RevealedPlotChange change(team);p.revealed[team]=!p.revealed[team];change.changed(p);}
  for(int a=0;a<4;++a)if(a!=team)require(other[a]==TradeNetworkViews::observerBonusRevision(0,a));}
 else{TradeNetworkViews::PlotChange change(p);if(kind==0)p.owner=rnd(5)-1;else if(kind==1){int r=rnd(4);p.road=r==2?3:r==3?-1:r;}
 else if(kind==2)p.rail=rnd(2)?2:-1;else if(kind==3)p.terrain=rnd(2);else if(kind==4){p.river=rnd(2)!=0;p.rivers=rnd(512);}else if(kind==5)p.blocked[rnd(4)]=rnd(2);else p.revealed[rnd(4)]=rnd(2)!=0;}
 for(int a=0;a<4;++a)for(int j=0;j<4;++j)compare(a,rnd(32),rnd(32));}
 unsigned __int64 revision=TradeNetworkViews::bonusRevision(0);TradeNetworkViews::resetMap(0);require(TradeNetworkViews::bonusRevision(0)>revision);require(!TradeNetworkViews::isLogicalGroup(wrapper));
 GC.current=1;CvMap&sea=GC.getMap();teams[0].war[1]=false;teams[0].open[1]=true;
 sea.plots[8].owner=0;sea.plots[8].road=1;sea.plots[9].owner=1;sea.plots[9].road=1;sea.plots[9].fort=true;
 sea.plots[10].owner=1;sea.plots[10].terrain=1;sea.plots[11].owner=0;sea.plots[11].road=1;sea.plots[11].city=&a;
 TradeNetworkViews::invalidateAll();require(TradeNetworkViews::connected(0,&sea.plots[8],&sea.plots[11]));
 {TradeNetworkViews::PlotChange change(sea.plots[9]);sea.plots[9].fort=false;}
 require(!TradeNetworkViews::connected(0,&sea.plots[8],&sea.plots[11]));compare(0,0,31);TradeNetworkViews::resetAll();
 {int before=economicRefreshes;{TradeNetworkViews::PolicyChange outer;require(TradeNetworkViews::isPolicyChangeInProgress());{TradeNetworkViews::PolicyChange inner;}require(economicRefreshes==before);}require(!TradeNetworkViews::isPolicyChangeInProgress());require(economicRefreshes==before+2);}
 {int before=economicRefreshes;{TradeNetworkViews::PolicyChange change;change.finish();require(!TradeNetworkViews::isPolicyChangeInProgress());require(economicRefreshes==before+2);change.finish();}require(economicRefreshes==before+2);}
 printf("PASS production TradeNetworkViews: %ld checks; independent BFS oracle, direct-only partners, team/liveness transitions, capital source moves, own resources, local splits, stable wrappers, tiers, two maps, inventory and monotonic reset\n",checks);}
'''

if __name__ == '__main__':
    compile_and_run(fixture, 'trade_network_views')
