"""Production network engine: coalesced erasure, live reads and team isolation."""
from TradeNetworkViewsRegression import fixture
from NativeRegression import ROOT,compile_and_run,function

plot=(ROOT/'Sources/CvPlot.cpp').read_text('latin1')
blockade=function(plot,'void CvPlot::changeBlockadedCount(')
assert 'TeamPlotChange networkChange(*this, eTeam,' in blockade
assert 'invalidateTeamPlot(*this, eTeam)' in blockade
game=(ROOT/'Sources/CvGame.cpp').read_text('latin1')
assert 'EconomicUpdateBatch movementEconomy(' in function(game,'void CvGame::updateMoves(')

cases=r'''
 TradeNetworkViews::resetAll();GC.current=0;
 for(int t=0;t<4;++t){teams[t]=CvTeam();teams[t].id=t;teams[t].tech[1]=true;players[t].team=t;}
 for(int i=0;i<32;++i){CvPlot&p=m.plots[i];p.owner=-1;p.road=1;p.rail=-1;p.terrain=0;p.city=NULL;p.impassable=false;p.river=false;p.fort=false;for(int t=0;t<4;++t){p.blocked[t]=0;p.revealed[t]=true;}}
 for(int t=0;t<4;++t)require(TradeNetworkViews::component(t,&m.plots[0])==&m.plots[0]);
 ComponentCache& first=store().maps[0].observers[0].thresholds[0];
 ComponentCache& other=store().maps[0].observers[1].thresholds[0];
 const Revision otherTopology=other.topologyRevision;
 const Revision otherEconomy=TradeNetworkViews::observerBonusRevision(0,1);
 m.plots[0].blocked[0]=1;
 TradeNetworkViews::invalidateTeamPlot(m.plots[0],0);
 require(first.pendingRoots.size()==1&&first.components.size()==1);
 const Revision dirtyTopology=first.topologyRevision;
 for(int i=0;i<10000;++i)TradeNetworkViews::invalidateTeamPlot(m.plots[0],0);
 require(first.pendingRoots.size()==1&&first.components.size()==1);
 require(first.topologyRevision==dirtyTopology);
 require(other.pendingRoots.empty()&&other.components.size()==1);
 require(other.topologyRevision==otherTopology);
 require(TradeNetworkViews::observerBonusRevision(0,1)==otherEconomy);
 // The first requested read erases stale labels even if the queried node
 // itself became ineligible. No stale connection or false-negative fallback.
 require(TradeNetworkViews::component(0,&m.plots[0])==NULL);
 require(first.pendingRoots.empty()&&first.components.empty());
 require(TradeNetworkViews::component(0,&m.plots[1])==&m.plots[1]);
 require(TradeNetworkViews::connected(1,&m.plots[0],&m.plots[31]));
 m.plots[0].blocked[0]=0;TradeNetworkViews::invalidateTeamPlot(m.plots[0],0);
 require(TradeNetworkViews::connected(0,&m.plots[0],&m.plots[31]));
 // Pending edits survive policy parking and remain isolated from another map.
 TradeNetworkViews::invalidateTeamPlot(m.plots[0],0);
 GC.current=1;TradeNetworkViews::invalidatePlot(GC.getMap().plots[0]);
 GC.current=0;require(!first.pendingRoots.empty());
 TradeNetworkViews::resetMap(0);require(store().maps.find(0)==store().maps.end());
 m.plots[0].blocked[0]=1;require(TradeNetworkViews::component(0,&m.plots[0])==NULL);
 require(store().maps[0].observers[0].thresholds.empty());
 puts("PASS 10000 queued team edits -> one pending component; fresh first read, other observers unchanged, rebuild, two-map/reset lifecycle");
'''
anchor=' printf("PASS production TradeNetworkViews:'
assert fixture.count(anchor)==1
compile_and_run(fixture.replace(anchor,cases+anchor),'deferred_network_economy')
