"""Actual trade threshold pages and land classifier vs an independent BFS."""
from NativeRegression import ROOT,function,compile_and_run
plot=(ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
group=(ROOT/'Sources/CvPlotGroup.cpp').read_text(encoding='latin1')
prefix=r'''
#include <map>
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
typedef int TeamTypes;typedef int RouteTypes;typedef int MapTypes;enum{NO_ROUTE=-1,NO_MAP=-1};
#define foreach_(item,seq) for(size_t ix=0;ix<(seq).size();++ix) for(bool once=true;once;once=false) for(item=(seq)[ix];once;once=false)
struct CvPlotGroup;unsigned edgeCalls=0;unsigned __int64 epoch=1;
namespace RoadConnectivity{unsigned __int64 landGeneration(){return epoch;}}
struct CvPlot{int x,y,route,area;bool water,city,terrain,trade,access;CvPlotGroup*group;std::vector<const CvPlot*> links;
 int getX()const{return x;}int getY()const{return y;}int getArea()const{return area;}
 bool isWater()const{return water;}int getRouteType()const{return route;}
 bool isRoute()const{return route>=0;}bool isCity(bool,int)const{return city;}
 const CvPlot*getPlotCity()const{return city?this:NULL;}int getTeam()const{return 0;}
 bool isNetworkTerrain(int)const{return terrain;}bool isTradeNetwork(int)const{return trade;}
 bool isTradeNetworkConnected(const CvPlot*p,int)const{++edgeCalls;return access&&p->access;}
 bool isLandTradeNetworkConnected(const CvPlot*,int)const;
 const CvPlotGroup*getPlotGroup(int)const{return group;}
 const std::vector<const CvPlot*>&adjacent()const{return links;}
};
struct CvMap{int width,height,type;int getGridWidth()const{return width;}MapTypes getType()const{return type;}std::vector<CvPlot>plots;
 int plotIndexIfOwned(const CvPlot*p)const{
  if(!p||p->x<0||p->x>=width||p->y<0||p->y>=height)return -1;
  int i=p->y*width+p->x;return &plots[i]==p?i:-1;
 }};
struct Info{int value;int getValue()const{return value;}};
struct Globals{CvMap map,other;CvMap*active;Info routes[12];CvMap&getMap(){return active?*active:map;}const Info&getRouteInfo(int i)const{return routes[i];}}GC;
struct Player{int getTeam()const{return 0;}}player;
#define GET_PLAYER(x) player
struct CvPlotGroup{
 typedef std::map<int,std::vector<const CvPlot*> >LocalComponents;
 mutable std::map<int,LocalComponents>m_localTransportComponents;mutable unsigned __int64 m_landTransportGeneration;
 mutable MapTypes m_landTransportMap;
 mutable std::map<std::pair<int,const CvPlot*>,std::pair<const CvPlot*,const CvPlot*> >m_landTransportCities;
 void clearLandTransportCache()const{m_localTransportComponents.clear();m_landTransportCities.clear();}
 CvPlotGroup():m_landTransportGeneration(0),m_landTransportMap(NO_MAP){}int getOwner()const{return 0;}
 const CvPlot*getLocalTransportLabel(const LocalComponents&,const CvPlot&)const;
 void setLocalTransportLabel(LocalComponents&,const CvPlot&,const CvPlot*)const;
 int getLandTransportEdgeTier(const CvPlot&,const CvPlot&)const;
 bool hasLandConnectionAtTier(const CvPlot&,const CvPlot&,int)const;
 int getLandConnectionTier(const CvPlot&,const CvPlot&,int=11)const;
 const CvPlot*getLandConnectionCity(const CvPlot&,int=1)const;
 void invalidateLocalTransportCache(int=1,int=11);
}network,otherNetwork;
'''
actual=function(plot,'bool CvPlot::isLandTradeNetworkConnected(')
for signature in ['const CvPlot* CvPlotGroup::getLocalTransportLabel(',
                  'void CvPlotGroup::setLocalTransportLabel(',
                  'int CvPlotGroup::getLandTransportEdgeTier(',
                  'bool CvPlotGroup::hasLandConnectionAtTier(',
                  'int CvPlotGroup::getLandConnectionTier(',
                  'const CvPlot* CvPlotGroup::getLandConnectionCity(',
                  'void CvPlotGroup::invalidateLocalTransportCache(']:
    actual+='\n'+function(group,signature)
body=r'''
unsigned seed=231;unsigned rnd(){seed=1664525u*seed+1013904223u;return seed>>8;}
void setup(int width,int height){CvMap& map=GC.getMap();map.width=width;map.height=height;map.plots.resize(width*height);++epoch;
 for(int i=0;i<12;++i)GC.routes[i].value=i+1;
 for(int y=0;y<height;++y)for(int x=0;x<width;++x){CvPlot&p=map.plots[y*width+x];p.x=x;p.y=y;p.route=0;p.area=1;
  p.water=p.city=p.terrain=false;p.trade=p.access=true;p.group=&network;p.links.clear();}
 for(int y=0;y<height;++y)for(int x=0;x<width;++x)for(int dy=-1;dy<=1;++dy)for(int dx=-1;dx<=1;++dx)
  if((dx||dy)&&x+dx>=0&&y+dy>=0&&x+dx<width&&y+dy<height)map.plots[y*width+x].links.push_back(&map.plots[(y+dy)*width+x+dx]);
}
bool oracle(const CvPlot&a,const CvPlot&b,int tier){
 if(tier<1||tier>11||a.group!=&network||b.group!=&network||a.water||b.water||a.area!=b.area)return false;
 std::vector<const CvPlot*>q(1,&a);std::map<const CvPlot*,bool>seen;seen[&a]=true;
 for(size_t i=0;i<q.size();++i){if(q[i]==&b)return true;const CvPlot&from=*q[i];
  for(size_t j=0;j<from.links.size();++j){const CvPlot&to=*from.links[j];
   if(seen[&to]||to.group!=&network||from.water||to.water||!from.trade||!to.trade||!from.access||!to.access)continue;
   bool land=(from.route>=0&&to.route>=0)||(from.city&&to.terrain)||(from.terrain&&(to.city||to.terrain));
   int aTier=from.city?11:from.route<0?0:GC.routes[from.route].value;
   int bTier=to.city?11:to.route<0?0:GC.routes[to.route].value;
   if(land&&std::max(1,std::min(aTier,bTier))>=tier){seen[&to]=true;q.push_back(&to);}
  }
 }return false;
}
int main(){unsigned checked=0;
 for(int world=0;world<160;++world){setup(8,8);
  for(int i=0;i<64;++i){CvPlot&p=GC.map.plots[i];p.route=(int)(rnd()%5)-1;p.city=rnd()%9==0;p.water=rnd()%11==0;
   p.terrain=rnd()%7==0;p.trade=rnd()%13!=0;p.access=rnd()%17!=0;p.group=rnd()%19?&network:NULL;}
  for(int i=0;i<120;++i){int a=rnd()%64,b=rnd()%64,tier=1+rnd()%11;
   assert(network.hasLandConnectionAtTier(GC.map.plots[a],GC.map.plots[b],tier)==oracle(GC.map.plots[a],GC.map.plots[b],tier));++checked;}
 }
 setup(40,2);CvPlot&a=GC.map.plots[0];CvPlot&b=GC.map.plots[39];a.city=b.city=true;
 assert(network.hasLandConnectionAtTier(a,b,1));assert(network.getLandConnectionCity(a)==&b);assert(network.getLandConnectionCity(b)==&a);unsigned warm=edgeCalls;
 for(int i=0;i<10000;++i){assert(network.hasLandConnectionAtTier(a,b,1));assert(network.getLandConnectionCity(a)==&b);}assert(edgeCalls==warm);
 // Upgrades preserve tier 1 and its terminal metadata, expiring only crossed
 // thresholds. Higher-tier answers must still observe the changed road.
 assert(!network.hasLandConnectionAtTier(a,b,4));warm=edgeCalls;
 for(int i=0;i<80;++i)GC.map.plots[i].route=3;
 network.invalidateLocalTransportCache(2,4);
 assert(network.hasLandConnectionAtTier(a,b,1));assert(network.getLandConnectionCity(a)==&b);assert(edgeCalls==warm);
 assert(network.hasLandConnectionAtTier(a,b,4));
 for(int y=0;y<2;++y)GC.map.plots[y*40+20].route=0;
 network.invalidateLocalTransportCache(2,4);warm=edgeCalls;
 assert(network.hasLandConnectionAtTier(a,b,1));assert(edgeCalls==warm);
 assert(!network.hasLandConnectionAtTier(a,b,4));
 // Pages cross x=32. A physical break, access denial, group removal and full
 // recalculation generation must discard former positive labels.
 for(int y=0;y<2;++y)GC.map.plots[y*40+20].route=-1;++epoch;assert(!network.hasLandConnectionAtTier(a,b,1));
 for(int y=0;y<2;++y)GC.map.plots[y*40+20].route=0;++epoch;assert(network.hasLandConnectionAtTier(a,b,1));
 for(int y=0;y<2;++y)GC.map.plots[y*40+20].access=false;++epoch;assert(!network.hasLandConnectionAtTier(a,b,1));
 for(int y=0;y<2;++y){GC.map.plots[y*40+20].access=true;GC.map.plots[y*40+20].group=NULL;}++epoch;assert(!network.hasLandConnectionAtTier(a,b,1));
 // A native sea/river trade group alone never proves a land attachment.
 setup(3,1);for(int i=0;i<3;++i)GC.map.plots[i].route=-1;
 assert(!network.hasLandConnectionAtTier(GC.map.plots[0],GC.map.plots[2],1));
 for(int i=0;i<3;++i){GC.map.plots[i].route=0;GC.map.plots[i].water=true;}++epoch;
 assert(!network.hasLandConnectionAtTier(GC.map.plots[0],GC.map.plots[2],1));
 // Same coordinates and area IDs on two maps have distinct tier proofs.
 setup(3,1);GC.map.type=0;GC.other.type=1;GC.active=&GC.other;setup(3,1);
 for(int i=0;i<3;++i){GC.other.plots[i].route=3;GC.other.plots[i].group=&otherNetwork;}
 GC.active=&GC.map;
 const CvPlot& firstA=GC.map.plots[0];const CvPlot& firstB=GC.map.plots[2];
 assert(network.hasLandConnectionAtTier(firstA,firstB,1));
 assert(!network.hasLandConnectionAtTier(firstA,firstB,4));
 GC.active=&GC.other;
 const CvPlot& secondA=GC.other.plots[0];const CvPlot& secondB=GC.other.plots[2];
 assert(otherNetwork.hasLandConnectionAtTier(secondA,secondB,4));
 assert(!network.hasLandConnectionAtTier(firstA,firstB,1));
 assert(!otherNetwork.hasLandConnectionAtTier(secondA,firstB,1));
 GC.active=&GC.map;warm=edgeCalls;
 assert(network.hasLandConnectionAtTier(firstA,firstB,1));
 assert(!network.hasLandConnectionAtTier(firstA,firstB,4)&&edgeCalls==warm);
 printf("PASS %u actual trade threshold/cache comparisons; 10000 warm queries, sparse pages, mixed tiers, city terminals, mutation and isolated same-coordinate map proofs\n",checked);
}
'''
compile_and_run(prefix+actual+body,'land_trade_cache')
