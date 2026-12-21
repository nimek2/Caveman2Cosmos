"""Actual publication/batch code: bulk edits, reads, map switches and guards."""
from EconomicReadScopeRegression import fixture
from NativeRegression import ROOT, compile_and_run, function

player = (ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
plunder = function(player, 'void CvPlayer::updatePlunder(')
assert plunder.index('EconomicUpdateBatch economicUpdates(!bUpdatePlotGroups)') < plunder.index('algo::for_each')

# Neither player turn may defer publication across complete city turns.
for signature in ('void CvPlayer::doTurn()', 'void CvPlayer::doMultiMapTurn()'):
    turn = function(player, signature)
    assert 'EconomicUpdateBatch' not in turn
city_turn = function((ROOT/'Sources/CvCity.cpp').read_text('latin1'), 'void CvCity::doTurn()')
start=city_turn.index('TradeNetworkViews::EconomicUpdateBatch economicUpdates;')
defer=city_turn.index('CvPlot::setDeferredPlotGroupRecalculationMode(true);')
resume=city_turn.index('CvPlot::setDeferredPlotGroupRecalculationMode(false);')
flush=city_turn.index('TradeNetworkViews::flushEconomicUpdates();',resume)
production=city_turn.index('processTurnProduction(bAllowNoProduction);')
assert start < defer < resume < flush < production
assert '\n\t}' in city_turn[flush:production]
game = (ROOT/'Sources/CvGame.cpp').read_text(encoding='latin1')
switch = function(game, 'void CvGame::setCurrentMap(')
assert switch.index('flushEconomicUpdates()') < switch.index('m_eCurrentMap = eNewMap')

fixture = fixture[:fixture.index('\nint main(){')] + r'''
#define FASSERT_BOUNDS(a,b,c) assert((c)>=(a)&&(c)<(b))
struct CvGame {
 int& m_eCurrentMap;
 explicit CvGame(int& map):m_eCurrentMap(map){}
 void setCurrentMap(MapTypes);
};
'''+switch+r'''
void earlyExit(){
 TradeNetworkViews::EconomicUpdateBatch batch;
 ++expected[currentMap][0];dirty(currentMap);
 TradeNetworkViews::refreshAllEconomicViews();
 return;
}
int main(){
 CvCity city[2][3];CvGame game(currentMap);
 for(int m=0;m<2;++m)for(int p=0;p<3;++p){
  city[m][p].owner=p;city[m][p].map=m;players[p].residents[m].push_back(&city[m][p]);
 }
 int before=nativeReads;
 {
  TradeNetworkViews::EconomicUpdateBatch batch;
  for(int i=0;i<3900;++i){
   expected[0][0]=i;dirty(0);TradeNetworkViews::refreshAllEconomicViews();
   assert(nativeReads==before);
  }
 }
 assert(nativeReads==before+3&&city[0][0].count==3899);
 // All observers receive the final counts, in the original publication order.
 for(int p=0;p<3;++p)assert(city[0][p].count==expected[0][p]);
 before=nativeReads;
 {
  TradeNetworkViews::EconomicUpdateBatch outer;
  ++expected[0][0];dirty(0);TradeNetworkViews::refreshAllEconomicViews();
  {
   TradeNetworkViews::EconomicUpdateBatch inner;
   ++expected[0][1];dirty(0);TradeNetworkViews::refreshAllEconomicViews();
  }
  assert(nativeReads==before);
  read(0);assert(city[0][0].count==expected[0][0]&&nativeReads==before+1);
  ++expected[0][0];dirty(0);TradeNetworkViews::refreshAllEconomicViews();
  read(0);assert(city[0][0].count==expected[0][0]&&nativeReads==before+2);
 }
 assert(nativeReads==before+4); // current observer is reused, other two refreshed
 before=nativeReads;earlyExit();assert(nativeReads==before+3);
 before=nativeReads;
 {TradeNetworkViews::EconomicUpdateBatch empty;}
 assert(nativeReads==before);
 {
  TradeNetworkViews::EconomicUpdateBatch disabled(false);
  dirty(0);TradeNetworkViews::refreshAllEconomicViews();
  assert(nativeReads==before+3);
 }
 // A pending map0 batch is flushed before the actual map identity changes.
 {
  TradeNetworkViews::EconomicUpdateBatch map0;
  expected[0][0]=4001;dirty(0);TradeNetworkViews::refreshAllEconomicViews();
  before=nativeReads;game.setCurrentMap(1);
  assert(nativeReads==before+3&&city[0][0].count==4001&&currentMap==1);
  {
   TradeNetworkViews::EconomicUpdateBatch map1;
   expected[1][0]=8001;dirty(1);TradeNetworkViews::refreshAllEconomicViews();
   assert(city[1][0].count==-1);
   read(0);assert(city[1][0].count==8001);
   expected[1][0]=8002;dirty(1);TradeNetworkViews::refreshAllEconomicViews();
   game.setCurrentMap(0);
   assert(city[1][0].count==8002&&city[0][0].count==4001);
  }
  expected[0][0]=4002;dirty(0);TradeNetworkViews::refreshAllEconomicViews();
  before=nativeReads;game.setCurrentMap(0);assert(nativeReads==before); // no switch
 }
 assert(city[0][0].count==4002&&currentMap==0);
 // Original reentrancy and deferred/inhibited/policy guards still apply.
 {
  TradeNetworkViews::EconomicUpdateBatch batch;
  callbackMode=1;dirty(0);TradeNetworkViews::refreshAllEconomicViews();
 }
 callbackMode=0;
 for(int mode=0;mode<3;++mode){
  before=nativeReads;
  {
   TradeNetworkViews::EconomicUpdateBatch batch;
   deferred=mode==0;policy=mode==1;
   for(int p=0;p<3;++p)players[p].inhibited=mode==2;
   expected[0][0]=5000+mode;dirty(0);TradeNetworkViews::refreshAllEconomicViews();
   read(0);assert(nativeReads==before);
  }
  assert(nativeReads==before);
  deferred=policy=false;for(int p=0;p<3;++p)players[p].inhibited=false;
  TradeNetworkViews::refreshAllEconomicViews();assert(city[0][0].count==5000+mode);
 }
 {
  TradeNetworkViews::EconomicReadScope readScope;
  TradeNetworkViews::EconomicUpdateBatch batch;
  read(0);++expected[0][0];dirty(0);TradeNetworkViews::refreshAllEconomicViews();
  read(0);assert(city[0][0].count==expected[0][0]);
 }
 for(int m2=0;m2<2;++m2)for(int p2=0;p2<3;++p2)assert(city[m2][p2].starts==city[m2][p2].ends);
 printf("PASS 3900 edits -> one final publication per observer; explicit reads, nested/empty/disabled scopes, early return, actual map switches, read-scope stamps and original callback/defer guards.\n");
}
'''

if __name__ == '__main__':
    # Avoid Windows installer detection for manifest-less legacy test binaries.
    compile_and_run(fixture, 'EconomicBatchRegression')
