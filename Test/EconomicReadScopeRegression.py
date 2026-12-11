"""Exercise the actual economic refresh implementation with mutation callbacks."""
from NativeRegression import ROOT, compile_and_run, function


def no_includes(text):
    return '\n'.join(line for line in text.splitlines()
                     if not line.lstrip().startswith(('#include', '#pragma once')))


views = (ROOT/'Sources/TradeNetworkViews.cpp').read_text()
# Every existing resource/topology mutation must still advance the stamp used
# by read scopes. Delegate-only invalidators are separately covered by the
# full TradeNetworkViewsRegression graph/lifecycle fixture.
for name in ('invalidateBonuses', 'invalidateBonusPlot', 'invalidateAffectedPlot',
             'invalidate', 'invalidateObserver', 'invalidateAll', 'resetMap'):
    body = function(views, 'void '+name+'(')
    assert '++store().nextRevision' in body, name
assert 'invalidateAffectedPlot(plot, NO_TEAM)' in function(views, 'void invalidatePlot(')
assert 'invalidateAffectedPlot(plot, team)' in function(views, 'void invalidateTeamPlot(')
assert '++store().nextRevision' in function(views, 'void beginPolicyChange(')
assert '++store().nextRevision' in function(views, 'void endPolicyChange(')
stamp = function(views, 'Revision economicRevision(')

fixture = r'''
#include <vector>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#define FAssert(a) assert(a)
typedef int PlayerTypes;typedef int MapTypes;
typedef int TeamTypes;typedef int BonusTypes;typedef int RouteTypes;typedef int TerrainTypes;
const int NO_PLAYER=-1,NUM_MAPS=2,MAX_PLAYERS=3;
#define foreach_(decl,range) for(size_t fi=0;fi<(range).size();++fi) for(bool once=true;once;) for(decl=(range)[fi];once;once=false)
bool initialized=true,finalInit=true,policy=false,deferred=false;
int currentMap=0,revisionReads=0,nativeReads=0,guardReads=0,callbackMode=0;
unsigned __int64 revisions[2]={1,2};int expected[2][3]={{3,4,5},{7,8,9}};
typedef unsigned __int64 Revision;
struct Store { Revision nextRevision;Store():nextRevision(2){} };
Store& store(){static Store state;return state;}
void dirty(int map){revisions[map]=++store().nextRevision;}
struct CvMap {int type;MapTypes getType()const{return type;}};
struct Game {
 int activePlayers;bool recalculating,network,simultaneousTeamTurns;
 Game():activePlayers(0),recalculating(false),network(false),simultaneousTeamTurns(false){}
 bool isFinalInitialized()const{++guardReads;return finalInit;}
 bool isRecalculatingModifiers()const{return recalculating;}
 bool isNetworkMultiPlayer()const{return network;}
 bool isSimultaneousTeamTurns()const{return simultaneousTeamTurns;}
 int getNumGameTurnActive()const{return activePlayers;}
};
struct Globals {
 CvMap maps[2];CvMap* selected;Game game;
 Globals():selected(0){maps[0].type=0;maps[1].type=1;}
 CvMap& getMap(){return selected?*selected:maps[currentMap];}
 Game& getGame(){return game;}
} GC;
struct CvPlot {int owner;static bool isPlotGroupRecalculationDeferred(){return deferred;}};
struct CvCity {
 int owner,map,count,starts,ends;CvPlot location;
 CvCity():owner(0),map(0),count(-1),starts(0),ends(0){}
 bool hasTradeNetworkBonusChanges(const std::vector<int>& values)const{return count!=(values.empty()?0:values[0]);}
 CvPlot* plot(){location.owner=owner;return &location;}
 void startDeferredBonusProcessing(){++starts;}
 void applyTradeNetworkBonuses(const std::vector<int>& values);
 void endDeferredBonusProcessing(){++ends;}
};
struct CvPlayer {
 bool inhibited,alive,turnActive;std::vector<CvCity*> residents[2];
 CvPlayer():inhibited(false),alive(true),turnActive(false){}
 bool isPlotGroupCalculationInhibited()const{return inhibited;}
 bool isAlive()const{return alive;}
 bool isTurnActive()const{return turnActive;}
 bool isAliveAndTeam(int team)const{return alive&&team==0;}
 int getNumCities()const{return (int)residents[currentMap].size();}
 const std::vector<CvCity*>& cities()const{return residents[currentMap];}
 void updateTradeRoutes(){}
} players[3];
struct CvPlayerAI {static bool areStaticsInitialized(){return initialized;}};
#define GET_PLAYER(i) players[i]
'''
fixture += no_includes((ROOT/'Sources/TradeNetworkViews.h').read_text())+'\n'
fixture += 'namespace TradeNetworkViews {\n'+stamp+r'''
bool isPolicyChangeInProgress(){return policy;}
unsigned __int64 bonusRevision(MapTypes map){++revisionReads;return revisions[map];}
unsigned __int64 observerBonusRevision(MapTypes map,PlayerTypes){return bonusRevision(map);}
void nativeBonuses(PlayerTypes player,const CvPlot*,std::vector<int>& values){
 ++nativeReads;values.assign(1,expected[currentMap][player]);
}
const std::vector<int>& nativeBonusView(PlayerTypes player,const CvPlot* plot){
 static std::vector<int> values;nativeBonuses(player,plot,values);return values;
}
}
'''
fixture += no_includes((ROOT/'Sources/TradeNetworkEconomy.cpp').read_text())+r'''
void CvCity::applyTradeNetworkBonuses(const std::vector<int>& values){
 count=values[0];
 if(callbackMode==1){TradeNetworkViews::refreshEconomicViews(owner);}
 if(callbackMode==2){callbackMode=0;++expected[map][owner];dirty(map);}
}
void read(int owner){TradeNetworkViews::refreshEconomicViews(owner);}
int main(){
 assert(TradeNetworkViews::validatedEconomicRevision(NO_PLAYER)==0);
 CvCity city[2][3];
 for(int m=0;m<2;++m)for(int p=0;p<3;++p){
  city[m][p].owner=p;city[m][p].map=m;players[p].residents[m].push_back(&city[m][p]);
 }
 {
  TradeNetworkViews::EconomicReadScope outer;
  for(int i=0;i<100000;++i)read(0);
  assert(revisionReads==1&&nativeReads==1&&guardReads==1&&city[0][0].count==3);
  assert(TradeNetworkViews::validatedEconomicRevision(0)==TradeNetworkViews::economicRevision());
  assert(TradeNetworkViews::validatedEconomicRevision(1)==0);
  {TradeNetworkViews::EconomicReadScope nested;read(0);}
  assert(revisionReads==1);
  read(1);assert(revisionReads==2&&city[0][1].count==4);
  currentMap=1;read(0);assert(revisionReads==3&&city[1][0].count==7);
  assert(TradeNetworkViews::validatedEconomicRevision(0)==TradeNetworkViews::economicRevision());
  currentMap=0;read(0);assert(revisionReads==3);
  expected[0][0]=12;dirty(0);read(0);
  assert(revisionReads==4&&city[0][0].count==12);
  dirty(1);read(0);assert(revisionReads==5); // conservative cross-map check
  read(0);assert(revisionReads==5);
  CvMap replacement;replacement.type=0;GC.selected=&replacement;read(0);
  assert(revisionReads==6);GC.selected=0;read(0);assert(revisionReads==7);
 }
 {TradeNetworkViews::EconomicReadScope separate;read(0);assert(revisionReads==8);}
 read(0);read(0);assert(revisionReads==8); // reuse a successful proof outside AI scopes too
 assert(TradeNetworkViews::validatedEconomicRevision(0)==TradeNetworkViews::economicRevision());
 // Deferred/inhibited/not-final/policy/reentrant paths must not mark data valid.
 for(int mode=0;mode<5;++mode){
  TradeNetworkViews::EconomicReadScope scope;
  dirty(0);expected[0][0]=20+mode;
  assert(TradeNetworkViews::validatedEconomicRevision(0)==0);
  initialized=mode!=0;finalInit=mode!=1;deferred=mode==2;
  players[0].inhibited=mode==3;policy=mode==4;
  int before=revisionReads;read(0);assert(revisionReads==before);
  assert(TradeNetworkViews::validatedEconomicRevision(0)==0);
  initialized=finalInit=true;deferred=players[0].inhibited=policy=false;
  read(0);assert(revisionReads==before+1&&city[0][0].count==20+mode);
  assert(TradeNetworkViews::validatedEconomicRevision(0)==TradeNetworkViews::economicRevision());
 }
 {
  TradeNetworkViews::EconomicReadScope scope;
  ++expected[0][0];callbackMode=1;dirty(0);read(0);callbackMode=0;
  int before=revisionReads;read(0);assert(revisionReads==before);
  // A mutation during bonus application prevents validating that old stamp.
  ++expected[0][0];dirty(0);callbackMode=2;read(0);before=revisionReads;
  assert(city[0][0].count!=expected[0][0]);
  assert(TradeNetworkViews::validatedEconomicRevision(0)==0);
  read(0);assert(revisionReads==before+1&&city[0][0].count==expected[0][0]);
  before=revisionReads;read(0);assert(revisionReads==before);
  read(NO_PLAYER); // original no-player guard
 }
 for(int a=0;a<2;++a)for(int b=0;b<3;++b)assert(city[a][b].starts==city[a][b].ends);
 printf("PASS 100000 stable reads: one validation; nested/separate scopes, map/player isolation, edits, map replacement, guards and mutating/reentrant bonus callbacks.\n");
}
'''

if __name__ == '__main__':
    compile_and_run(fixture, 'EconomicReadScopeRegression')
