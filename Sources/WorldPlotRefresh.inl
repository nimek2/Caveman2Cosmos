// Included by CvPlotPaging.cpp. This queue contains graphics invalidations only.
// Simulation/RNG/fog decay and entity lifetime operations are never replayed.
#include "PlotRefreshQueue.h"
#include "WorldTurnRpc.h"
namespace {
 PlotRefresh::Queue<CvPlot*> worldRefresh;
 std::map<CvPlot*,unsigned> publishedFog;
 struct MinimapOutput {int color;float alpha;MinimapOutput(int c=0,float a=0):color(c),alpha(a){}};
 std::map<CvPlot*,MinimapOutput> publishedMinimap;
 unsigned unchangedMinimap=0;
 const CvMap* refreshMap=NULL;const CvViewport* refreshViewport=NULL;
 int refreshX=0,refreshY=0,refreshW=0,refreshH=0;
 bool worldRefreshEnabled(){const char* p=getenv("C2C_WORLD_PLOT_REFRESH");return p?atoi(p)!=0:WorldTurn::enabled();}
 void refreshGeneration(){
  const CvViewport* v=GC.getCurrentViewport();int x=0,y=0;if(v)v->getMapOffset(x,y);
  const int w=v?v->getGridWidth():0,h=v?v->getGridHeight():0;
  if(refreshMap!=&GC.getMap()||refreshViewport!=v||refreshX!=x||refreshY!=y||refreshW!=w||refreshH!=h){
   // Recycled slots are rebuilt by the existing viewport transition. Never
   // apply an old occupant's request to the new occupant of an engine slot.
   worldRefresh.entries.clear();publishedFog.clear();publishedMinimap.clear();refreshMap=&GC.getMap();refreshViewport=v;
   refreshX=x;refreshY=y;refreshW=w;refreshH=h;
  }
 }
 CvPlot* fogPlot(unsigned index){
  CvViewport* v=GC.getCurrentViewport();const unsigned r=LANDSCAPE_FOW_RESOLUTION,w=v->getGridWidth();if(!w||!r)return NULL;
  const unsigned row=index/(w*r*r),column=(index%(w*r*r))/r;
  if(row>=(unsigned)v->getGridHeight()||column>=w)return NULL;
  CvPlot* p=v->plot(column,v->getGridHeight()-1-row);return p&&(unsigned)p->getFOWIndex()==index?p:NULL;
 }
 void applyWorldRefresh(){
  if(WorldTurn::pending()||WorldTurn::inSimulation()||!GC.IsGraphicsInitialized())return;
  refreshGeneration();if(worldRefresh.entries.empty())return;
  const DWORD start=GetTickCount();unsigned count=0;
  while(!worldRefresh.entries.empty()){
   PlotRefresh::Queue<CvPlot*>::Entries::iterator i=worldRefresh.entries.begin();
   CvPlot* p=i->first;const unsigned bits=i->second;worldRefresh.entries.erase(i);
   if(!p->isInViewport()){++worldRefresh.outside;continue;}
   using namespace PlotRefresh;
   if(bits&TERRAIN)LandscapeOverlays::rebuildTerrain(*p,(bits&HEIGHTS)!=0,(bits&TEXTURES)!=0);
   if(bits&FEATURE)p->updateFeatureSymbol();
   if(bits&ROUTE)p->updateRouteSymbol(false,true);
   if(bits&RIVER)p->updateRiverSymbol(false,true);
   if(bits&SYMBOLS)p->updateSymbols();
   if(bits&LAYOUT)p->setLayoutDirty(true);
   if(bits&FLAG)p->updateFlagSymbol();
   if(bits&MINIMAP)p->updateMinimapColor();
   // Only replay the already computed display value: updateFog() also changes
   // gameplay visibility decay, so calling it a second time would be incorrect.
   if(bits&LIGHT)gDLL->getEngineIFace()->LightenVisibility(p->getFOWIndex());
   else if(bits&DARK)gDLL->getEngineIFace()->DarkenVisibility(p->getFOWIndex());
   else if(bits&BLACK)gDLL->getEngineIFace()->BlackenVisibility(p->getFOWIndex());
   ++worldRefresh.applied;
   // Bounded main-thread paging work, not a second rendering thread.
   if(++count>=32||GetTickCount()-start>=2)break;
  }
 }
}
bool CvPlotPaging::deferWorldRefresh(CvPlot& plot,unsigned layers){
 if(!worldRefreshEnabled()||!WorldTurn::continuous()||!WorldTurn::inSimulation()||!GC.IsGraphicsInitialized())return false;
 refreshGeneration();
 if(!plot.isInViewport()){++worldRefresh.outside;return true;}
 worldRefresh.add(&plot,layers);return true;
}
bool PlotRefresh::deferMinimap(CvPlot& plot,int color){
 if(!worldRefreshEnabled()||!WorldTurn::continuous()||!WorldTurn::inSimulation()||!GC.IsGraphicsInitialized())return false;
 refreshGeneration();if(!plot.isInViewport()){++worldRefresh.outside;return true;}
 std::map<CvPlot*,MinimapOutput>::const_iterator i=publishedMinimap.find(&plot);
 if(i!=publishedMinimap.end()&&i->second.alpha==STANDARD_MINIMAP_ALPHA&&i->second.color==color){
  worldRefresh.remove(&plot,PlotRefresh::MINIMAP);++unchangedMinimap;return true;
 }
 worldRefresh.add(&plot,PlotRefresh::MINIMAP);return true;
}
void CvPlotPaging::cancelWorldRefresh(CvPlot& plot,unsigned layers){if(!WorldTurn::pending()&&!WorldTurn::inSimulation())worldRefresh.remove(&plot,layers);}
bool CvPlotPaging::deferWorldTerrain(int x,int y,bool heights,bool textures){
 // Even single turns must send terrain edits to the presentation thread.
 if(!WorldTurn::inSimulation())return false;
 if(MapUnits::exclusive()){
  const CvViewport* view=GC.getCurrentViewport();
  if(!view||!GC.IsGraphicsInitialized())return true;
  refreshGeneration();
  CvPlot* p=view->plot(x,y);
  if(p&&p->isInViewport())worldRefresh.add(p,PlotRefresh::TERRAIN|(heights?PlotRefresh::HEIGHTS:0)|(textures?PlotRefresh::TEXTURES:0));
  return true;
 }
 if(!worldRefreshEnabled()||!WorldTurn::continuous())return false;
 CvPlot* p=GC.getCurrentViewport()->plot(x,y);if(!p)return false;
 const bool deferred=deferWorldRefresh(*p,PlotRefresh::TERRAIN|(heights?PlotRefresh::HEIGHTS:0)|(textures?PlotRefresh::TEXTURES:0));
 if(deferred&&p->isInViewport()){
  // A native terrain rebuild may reset its fog. Preserve the last requested
  // value, or the last successful engine write if no new value was requested.
  unsigned& bits=worldRefresh.entries[p];std::map<CvPlot*,unsigned>::const_iterator f=publishedFog.find(p);
  if(!(bits&PlotRefresh::FOG)&&f!=publishedFog.end())bits|=f->second;
 }
 return deferred;
}
bool CvPlotPaging::deferWorldFog(unsigned index,unsigned mode){
 if(!worldRefreshEnabled()||!WorldTurn::continuous()||!WorldTurn::inSimulation())return false;
 CvPlot* p=fogPlot(index);if(!p)return false;
 refreshGeneration();if(!p->isInViewport()){++worldRefresh.outside;return true;}
 std::map<CvPlot*,unsigned>::const_iterator f=publishedFog.find(p);
 PlotRefresh::Queue<CvPlot*>::Entries::const_iterator e=worldRefresh.entries.find(p);
 if(f!=publishedFog.end()&&f->second==mode&&(e==worldRefresh.entries.end()||!(e->second&PlotRefresh::TERRAIN))){
  worldRefresh.remove(p,PlotRefresh::FOG);++worldRefresh.unchanged;return true;
 }
 worldRefresh.fog(p,mode);return true;
}
void CvPlotPaging::noteWorldFog(unsigned index,unsigned mode){if(!worldRefreshEnabled())return;refreshGeneration();CvPlot* p=fogPlot(index);if(p)publishedFog[p]=mode;}
void CvPlotPaging::noteWorldTerrain(int x,int y){if(!worldRefreshEnabled())return;refreshGeneration();CvPlot* p=GC.getCurrentViewport()->plot(x,y);if(p)publishedFog.erase(p);}
void PlotRefresh::minimapPublished(int mode,int x,int y,int color,float alpha){
 if(!worldRefreshEnabled()||mode!=(int)MINIMAPMODE_TERRITORY)return;
 refreshGeneration();CvPlot* p=GC.getCurrentViewport()->plot(x,y);if(p&&p->isInViewport())publishedMinimap[p]=MinimapOutput(color,alpha);
}
void CvPlotPaging::invalidateWorldVisuals(){publishedFog.clear();publishedMinimap.clear();}
void CvPlotPaging::beginWorldRefresh(){if(worldRefreshEnabled()){refreshGeneration();worldRefresh.counters();unchangedMinimap=0;}}
void CvPlotPaging::resetWorldRefresh(){worldRefresh.reset();publishedFog.clear();publishedMinimap.clear();unchangedMinimap=0;refreshMap=NULL;refreshViewport=NULL;}
void CvPlotPaging::logWorldRefresh(int turn){
 const char* path=getenv("C2C_WORLD_PLOT_LOG");if(!path||!*path)return;
 FILE* f=fopen(path,"a");if(!f)return;fseek(f,0,SEEK_END);
 if(!ftell(f))fprintf(f,"turn\trequested\tcoalesced\tpendingPlots\tapplied\toutside\tunchangedFog\tunchangedMinimap\n");
 fprintf(f,"%d\t%u\t%u\t%u\t%u\t%u\t%u\t%u\n",turn,worldRefresh.requested,worldRefresh.coalesced,(unsigned)worldRefresh.entries.size(),worldRefresh.applied,worldRefresh.outside,worldRefresh.unchanged,unchangedMinimap);fclose(f);
}
