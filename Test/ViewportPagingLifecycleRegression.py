"""Actual plot teardown must not reload entities destroyed by beforeSwitch."""
from pathlib import Path
import sys
from NativeRegression import function, compile_and_run, ROOT

source=(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'Sources/CvPlot.cpp').read_text()
fixture=r'''
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
namespace ECvPlotGraphics {typedef int type;enum {NONE=0,SYMBOLS=1,FEATURE=2,RIVER=4,ROUTE=8,UNIT=16,CITY=32,ALL=63};}
enum {NO_FEATURE=-1,TILE_ART_TYPE_TREES=1};
struct CvUnit {void* entity;int reloads=0;void reloadEntity(bool){++reloads;assert(entity&&"teardown tried to reload an entity already destroyed by beforeSwitch");}void setInfoBarDirty(bool){}};
struct CvCity {void setLayoutDirty(bool){}};
struct IDInfo{};template<class T>struct CLLNode{T m_data;};CvUnit* getUnit(IDInfo){return NULL;}
struct Art {int getTileArtType(){return 0;}};struct Info{Art art;Art* getArtInfo(){return &art;}};
struct Globals {bool paging,graphics=true;bool IsGraphicsInitialized(){return graphics;}bool isGraphicalPaging(){return paging;}Info info;Info& getFeatureInfo(int){return info;}} GC;
struct CvPlotPaging {static bool landmarksOnly(){return false;}};
struct Iface {int destroyed=0;void destroy(void*&p){++destroyed;p=NULL;}void RebuildTileArt(int,int){}bool GetWorldBuilderMode(){return false;}} iface;
struct DLL {Iface* getFeatureIFace(){return &iface;}Iface* getPlotBuilderIFace(){return &iface;}Iface* getRiverIFace(){return &iface;}Iface* getRouteIFace(){return &iface;}Iface* getFlagEntityIFace(){return &iface;}Iface* getEngineIFace(){return &iface;}bool GetWorldBuilderMode(){return false;}} dll,*gDLL=&dll;
struct CvPlot {
 int m_visibleGraphics=ECvPlotGraphics::ALL,m_eFeatureType=NO_FEATURE;
 bool m_bInhibitCenterUnitCalculation=false;
 void* m_pFeatureSymbol=NULL;void* m_pPlotBuilder=NULL;void* m_pRiverSymbol=NULL;void* m_pRouteSymbol=NULL;void* m_pFlagSymbol=NULL;void* m_pFlagSymbolOffset=NULL;
 CvUnit* m_pCenterUnit=NULL;CvUnit* preferred=NULL;
 bool isInViewport(){return true;}bool isActiveVisible(bool){return true;}
 CvUnit* getPreferredCenterUnit(){return preferred;}CLLNode<IDInfo>* headUnitNode(){return NULL;}
 void updateMinimapColor(){}void setFlagDirty(bool){}void deleteAllSymbols(){}void pageGraphicsOut(){}void setLayoutDirty(bool){}
 int getViewportX(){return 0;}int getViewportY(){return 0;}int getFeatureType(){return m_eFeatureType;}
 CvCity* getPlotCity(){return NULL;}
 void updateCenterUnit();void hideGraphics(ECvPlotGraphics::type,bool);
};
bool isCameraPagedPlot(CvPlot&){return false;}
'''
# The unused tree-art branch still needs its viewport declaration.
fixture=fixture.replace('bool isGraphicalPaging(){return paging;}','bool isGraphicalPaging(){return paging;} struct View{bool isPreloadingSector(){return false;}}view;View* getCurrentViewport(){return &view;}')
fixture+='\n'+function(source,'void CvPlot::updateCenterUnit()')
fixture+='\n'+function(source,'void CvPlot::hideGraphics(')
fixture+=r'''
int main(){
 for(int paging=0;paging<2;++paging){
  GC.paging=paging!=0;CvUnit unit;unit.entity=NULL;
  CvPlot plot;plot.preferred=&unit;plot.m_pCenterUnit=NULL;
  plot.hideGraphics(ECvPlotGraphics::ALL,false);
  assert(!plot.m_pCenterUnit&&unit.reloads==0&&plot.m_visibleGraphics==0);
  plot.m_visibleGraphics=ECvPlotGraphics::ALL;plot.m_pCenterUnit=&unit;
  plot.hideGraphics(ECvPlotGraphics::FEATURE,false);
  assert(plot.m_pCenterUnit==&unit&&unit.reloads==0);
 }
 puts("PASS: actual plot teardown never reloads a destroyed unit; paging ON/OFF; unrelated layers preserve center");
}
'''
compile_and_run(fixture,'ViewportPagingLifecycle')
