"""Actual network/availability code versus an independent live graph oracle."""
from TradeNetworkViewsRegression import fixture
from NativeRegression import ROOT,compile_and_run,function

getter=function((ROOT/'Sources/CvPlayer.cpp').read_text('latin1'),'int CvPlayer::getNumAvailableBonuses(')
assert 'availableBonus(plot->getOwner(), plot, eBonus)' in getter
assert 'getOwnerPlotGroup' not in getter

cases=r'''
int expectedAvailable(int observer,int source,int bonus){
 const CvMap& map=GC.getMap();const int root=oracle(observer,source,0);if(root<0)return 0;
 int total=0;for(size_t i=0;i<map.plots.size();++i){const CvPlot& p=map.plots[i];
  if(p.owner!=observer||oracle(observer,(int)i,0)!=root)continue;
  if(p.city){if(!teams[players[observer].team].obsolete[bonus])total+=p.city->free[bonus];
   if(p.city->capital)total+=players[observer].imports[bonus]-players[observer].exports[bonus];}
  if(p.extracted&&p.bonus==bonus)++total;
 }return std::max(0,total);
}
void checkAvailable(int observer,int index){
 const CvPlot* plot=&GC.getMap().plots[index];
 for(int b=0;b<3;++b){const int expected=expectedAvailable(observer,index,b);
  // Read the cache FIRST: the oracle never repairs or warms production state.
  const int actual=TradeNetworkViews::availableBonus(observer,plot,b);
  if(actual!=expected){int detail[]={GC.current,observer,index,b,actual,expected};FILE* f=fopen("availability-mismatch.bin","wb");fwrite(detail,sizeof(detail),1,f);fclose(f);}
  require(actual==expected);
  CvPlotGroup* group=TradeNetworkViews::logicalGroup(observer,plot);
  require((group?std::max(0,TradeNetworkViews::logicalBonus(group,b)):0)==expected);
 }
}
void availabilityCases(){
 TradeNetworkViews::resetAll();GC.current=0;CvCity cities[2][4];
 for(int p=0;p<4;++p){players[p]=CvPlayer();players[p].team=p;teams[p]=CvTeam();teams[p].id=p;teams[p].tech[1]=true;}
 for(int map=0;map<2;++map){GC.current=map;CvMap& m=GC.getMap();
  for(int i=0;i<32;++i){CvPlot& p=m.plots[i];p.owner=i/8;p.road=1;p.rail=-1;p.terrain=0;p.city=NULL;p.bonus=i%3;p.extracted=(i%3==0);p.impassable=false;p.river=false;p.fort=false;for(int t=0;t<4;++t){p.revealed[t]=true;p.blocked[t]=0;}}
  for(int p=0;p<4;++p){cities[map][p].owner=p;cities[map][p].capital=true;cities[map][p].free[p%3]=p+1;m.plots[p*8].city=&cities[map][p];}
 }
 GC.current=0;
 for(int p=0;p<4;++p)checkAvailable(p,p*8);
 MapCache::Availability& row=store().maps[0].availability[0];const Revision initial=row.revision;
 const long warmReads=GC.getMap().reads;for(int i=0;i<10000;++i)require(TradeNetworkViews::availableBonus(0,&GC.getMap().plots[0],i%3)==expectedAvailable(0,0,i%3));
 require(GC.getMap().reads==warmReads&&row.revision==initial);
 // A source edit on B must not recopy A's row; source-only edits preserve geometry.
 ++cities[0][1].free[1];TradeNetworkViews::invalidateBonusPlot(GC.getMap().plots[8]);
 checkAvailable(0,0);require(row.revision==initial);checkAvailable(1,8);
 // A different source city (capital move) changes the key even without a turn tick.
 GC.getMap().plots[1].city=&cities[0][0];TradeNetworkViews::invalidatePlot(GC.getMap().plots[1]);checkAvailable(0,1);require(row.plot==&GC.getMap().plots[1]);
 GC.getMap().plots[1].city=NULL;TradeNetworkViews::invalidatePlot(GC.getMap().plots[1]);checkAvailable(0,0);
 // Two already-current, disconnected source cities must not share a row just
 // because their observer revision is equal (e.g. capital changes).
 CvCity second;second.owner=0;second.free[0]=42;
 {TradeNetworkViews::PlotChange edit(GC.getMap().plots[31]);GC.getMap().plots[31].owner=0;GC.getMap().plots[31].city=&second;}
 checkAvailable(0,31);const Revision sourceRevision=row.revision;
 checkAvailable(0,0);require(row.revision==sourceRevision&&row.plot==&GC.getMap().plots[0]);
 {TradeNetworkViews::PlotChange edit(GC.getMap().plots[31]);GC.getMap().plots[31].owner=3;GC.getMap().plots[31].city=NULL;}
 // Random actual source, topology, access, political and lifecycle changes.
 for(int step=0;step<1200;++step){GC.current=rnd(2);CvMap& m=GC.getMap();const int owner=rnd(4),index=owner*8;const int kind=rnd(9);
  if(kind==0){++cities[GC.current][owner].free[rnd(3)];TradeNetworkViews::invalidateBonusPlot(m.plots[index]);}
  else if(kind==1){const int b=rnd(3);players[owner].exports[b]=rnd(12);players[owner].imports[b]=rnd(8);for(int map=0;map<2;++map){const int old=GC.current;GC.current=map;TradeNetworkViews::invalidateBonusPlot(GC.getMap().plots[index]);GC.current=old;}}
  else if(kind==2){CvPlot& p=m.plots[index+1];p.bonus=rnd(3);p.extracted=!p.extracted;TradeNetworkViews::invalidateBonusPlot(p);}
  else if(kind==3){CvPlot& p=m.plots[index+2];TradeNetworkViews::PlotChange edit(p);p.road=p.road<0?1:-1;}
  else if(kind==4){CvPlot& p=m.plots[index];TradeNetworkViews::TeamPlotChange edit(p,owner,true);p.blocked[owner]=!p.blocked[owner];}
  else if(kind==5){TradeNetworkViews::PolicyChange edit;const int other=(owner+1)%4;teams[owner].open[other]=!teams[owner].open[other];checkAvailable(owner,index);++cities[GC.current][owner].free[0];TradeNetworkViews::invalidateBonusPlot(m.plots[index]);checkAvailable(owner,index);}
  else if(kind==6){teams[owner].obsolete[rnd(3)]=rnd(2)!=0;for(int map=0;map<2;++map)TradeNetworkViews::invalidateBonuses(map);}
  else if(kind==7)TradeNetworkViews::resetMap(GC.current);
  else TradeNetworkViews::invalidateObserver(owner);
  for(int p=0;p<4;++p){checkAvailable(p,p*8);checkAvailable(p,p*8+3);}
  require(TradeNetworkViews::availableBonus(NO_PLAYER,&m.plots[index],0)==0);
  require(TradeNetworkViews::availableBonus(owner,NULL,0)==0);
  require(TradeNetworkViews::availableBonus(owner,&m.plots[index],-1)==0);
 }
 TradeNetworkViews::resetAll();
 {const unsigned __int64 total=checks;FILE* f=fopen("availability-checks.bin","wb");fwrite(&total,sizeof(total),1,f);fclose(f);}
 puts("PASS availability: unchanged reads, observer isolation, source-city switch, negative/zero counts, imports/exports, two maps, parked-policy reads, source/topology/access edits and resets; cached read checked BEFORE reference");
}
'''

anchor='int main(){init();CvMap&m=GC.getMap();'
assert fixture.count(anchor)==1
source=fixture.replace(anchor,cases+'\n'+anchor)
anchor=' printf("PASS production TradeNetworkViews:'
assert source.count(anchor)==1
source=source.replace(anchor,' availabilityCases();\n'+anchor)
start=source.index(' printf("PASS production TradeNetworkViews:')
end=source.index(');',start)+2
source=source[:start]+' puts("PASS complete production network fixture and availability cases");'+source[end:]
compile_and_run(source,'resource_availability','x86')
import struct
print('Verified native assertions:',struct.unpack('<Q',(ROOT/'Build/NativeAIRegression/availability-checks.bin').read_bytes())[0])
