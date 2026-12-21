"""Actual publication policy: defer foreign broadcasts, preserve explicit reads."""
import os,subprocess
from NativeRegression import ROOT,compile_and_run
from EconomicReadScopeRegression import fixture

source=fixture[:fixture.index('\nint main(){')]+r'''
void activate(int owner){
 GC.game.activePlayers=owner<0?0:1;
 for(int i=0;i<MAX_PLAYERS;++i)players[i].turnActive=i==owner;
}
void editAll(int map){for(int i=0;i<MAX_PLAYERS;++i)++expected[map][i];dirty(map);}
int main(){
 const char* setting=getenv("C2C_ECONOMY_TURN_OWNER");
 const bool enabled=!setting||atoi(setting)!=0;
 CvCity city[2][3];
 for(int m=0;m<2;++m)for(int p=0;p<3;++p){
  city[m][p].owner=p;city[m][p].map=m;players[p].residents[m].push_back(&city[m][p]);
 }
 TradeNetworkViews::refreshAllEconomicViews();
 activate(0);editAll(0);int before=nativeReads;
 TradeNetworkViews::refreshAllEconomicViews();
 assert(nativeReads-before==(enabled?1:3));
 assert(city[0][0].count==expected[0][0]);
 assert(city[0][1].count==expected[0][1]-(enabled?1:0));
 // A foreign query must settle that player immediately, in either mode.
 read(1);assert(city[0][1].count==expected[0][1]);
 activate(1);editAll(0);before=nativeReads;
 {TradeNetworkViews::EconomicUpdateBatch batch;
  TradeNetworkViews::refreshTeamEconomicViews(0);assert(nativeReads==before);
 }
 assert(nativeReads-before==(enabled?1:3));
 assert(city[0][1].count==expected[0][1]);
 callbackMode=2;++expected[0][1];dirty(0);read(1);
 assert(TradeNetworkViews::validatedEconomicRevision(1)==0);
 read(1);assert(city[0][1].count==expected[0][1]);
 CvCity added;added.owner=1;added.map=0;players[1].residents[0].push_back(&added);
 dirty(0);read(1);assert(added.count==expected[0][1]);
 players[1].residents[0].pop_back();dirty(0);read(1);
 for(int guard=0;guard<3;++guard){
  GC.game.recalculating=guard==0;GC.game.network=guard==1;GC.game.simultaneousTeamTurns=guard==2;
  editAll(0);TradeNetworkViews::refreshAllEconomicViews();
  for(int i=0;i<3;++i)assert(city[0][i].count==expected[0][i]);
 }
 GC.game.recalculating=GC.game.network=GC.game.simultaneousTeamTurns=false;
 GC.game.activePlayers=2;players[0].turnActive=players[1].turnActive=true;
 editAll(0);TradeNetworkViews::refreshAllEconomicViews();
 for(int i=0;i<3;++i)assert(city[0][i].count==expected[0][i]);
 activate(2);currentMap=1;TradeNetworkViews::refreshAllEconomicViews();
 assert(city[1][2].count==expected[1][2]);
 assert(enabled?city[1][0].count==-1:city[1][0].count==expected[1][0]);
 activate(-1);TradeNetworkViews::refreshAllEconomicViews();
 for(int i=0;i<3;++i)assert(city[1][i].count==expected[1][i]);
 currentMap=0;TradeNetworkViews::refreshAllEconomicViews();
 for(int i=0;i<3;++i)assert(city[0][i].count==expected[0][i]);
 puts("PASS actual owner publication policy and eager control: foreign reads, turn changes, maps, callbacks, membership and fallback guards");
}
'''
if __name__=='__main__':
    os.environ['C2C_ECONOMY_TURN_OWNER']='0'
    compile_and_run(source,'EconomicTurnOwnerRegression',architecture='x86')
    executable=ROOT/'Build/NativeAIRegression/EconomicTurnOwnerRegression.exe'
    for setting in [None,'1']:
        env=dict(os.environ)
        if setting is None:env.pop('C2C_ECONOMY_TURN_OWNER',None)
        else:env['C2C_ECONOMY_TURN_OWNER']=setting
        subprocess.run([str(executable)],env=env,check=True)
