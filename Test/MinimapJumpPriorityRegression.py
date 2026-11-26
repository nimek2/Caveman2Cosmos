"""Run the actual full-jump drainer with native engine stubs."""
from NativeRegression import ROOT, function, compile_and_run
t = (ROOT/'Sources/CvViewport.cpp').read_text()
code = r'''
#include <cassert>
#include <cstdio>
#include <vector>
const unsigned char ROLLING_TERRAIN=64;
namespace ECvPlotGraphics {enum {ALL=63};}
double elapsed=0,cost=0;
std::vector<int> rebuilt;
struct CvPlot {int x,y,priority; int getX()const{return x;} int getY()const{return y;}
 void updateVisibility(){} void setRequireGraphicsVisible(int mask,bool visible,bool apply){assert(mask==63&&visible&&!apply);}
 void showRequiredGraphics(bool nativeArtReady){assert(nativeArtReady);elapsed+=cost;}
};
struct CvMap {};
struct CvPlotPaging {enum {TERRAIN_BACKGROUND,TERRAIN_AHEAD,TERRAIN_SCREEN}; static bool limited,deferred;
 struct TerrainView {int screenSamples=25;int priority(const CvMap&,int x,int y)const;};
 static bool landmarksOnly(){return limited;} static bool deferPageIns(){return deferred;}
 static TerrainView measureTerrainView(const CvMap&,const struct CvViewport&,const CvPlot&,int,int,int){return TerrainView();}
};bool CvPlotPaging::limited=false;bool CvPlotPaging::deferred=false;
struct CvViewport {
 CvMap map,*m_pMap=&map; int m_iXSize=4,m_rollingTerrainPending=16;bool m_rollingXInProgress=false,pending=false;
 unsigned char m_rollingPlotWork[16];CvPlot plots[16];
 CvViewport(){for(int i=0;i<16;++i){plots[i]={i%4,i/4,0};m_rollingPlotWork[i]=ROLLING_TERRAIN;}}
 int numPlots(){return 16;}CvPlot* plotByIndex(int i){return &plots[i];}
 void finishRollingTerrain(CvPlot&p,int x,int y,int&,int&){assert(m_rollingXInProgress);assert(p.x==x&&p.y==y);m_rollingPlotWork[y*4+x]&=~ROLLING_TERRAIN;--m_rollingTerrainPending;rebuilt.push_back(y*4+x);}
 bool hasPendingAction(){return pending;}bool isInViewport(int x,int y){return x>=0&&x<4&&y>=0&&y<4;}
 void clearMinimapJumpGraphics();void updateMinimapJumpGraphics();void rebuildMinimapJumpGraphics(const CvPlotPaging::TerrainView&,bool);
};
const CvViewport* minimapJumpViewport=NULL;unsigned viewportFrame=0,minimapJumpScreenFrame=0;
struct Engine {void MarkBridgesDirty(){}} engine;
enum {HighlightPlot_DIRTY_BIT};
struct Interface {CvPlot* camera=NULL;CvPlot* getLookAtPlot(){return camera;}void setDirty(int,bool){}} iface;
struct DLL {Engine* getEngineIFace(){return &engine;}Interface* getInterfaceIFace(){return &iface;}} dll,*gDLL=&dll;
CvViewport* testViewport=NULL;
int CvPlotPaging::TerrainView::priority(const CvMap&,int x,int y)const{return testViewport->plots[y*4+x].priority;}
namespace win32 {struct Stopwatch {void Start(){elapsed=0;}double ElapsedMilliseconds(){return elapsed;}};}
void traceMinimapJump(const char*,int,int,int){}int rollingTerrainAheadTiles(){return 2;}
'''
for signature in ('void CvViewport::clearMinimapJumpGraphics(',
                  'void CvViewport::rebuildMinimapJumpGraphics(',
                  'void CvViewport::updateMinimapJumpGraphics('):
    code += '\n'+function(t, signature)
code += r'''
int main(){
 {
  CvViewport v;testViewport=&v;minimapJumpViewport=&v;iface.camera=&v.plots[5];rebuilt.clear();
  v.plots[15].priority=2;v.plots[12].priority=2;v.plots[10].priority=1;
  v.rebuildMinimapJumpGraphics(CvPlotPaging::TerrainView(),true);
  assert(rebuilt.size()==2&&v.m_rollingTerrainPending==14&&minimapJumpViewport==&v);
  minimapJumpScreenFrame=viewportFrame=10;v.updateMinimapJumpGraphics();assert(rebuilt.size()==2);
  viewportFrame=11;v.updateMinimapJumpGraphics();assert(rebuilt.size()==2);
  viewportFrame=12;v.pending=true;v.updateMinimapJumpGraphics();assert(rebuilt.size()==2);v.pending=false;
  CvPlotPaging::limited=true;v.updateMinimapJumpGraphics();assert(rebuilt.size()==2);CvPlotPaging::limited=false;
  CvPlotPaging::deferred=true;v.updateMinimapJumpGraphics();assert(rebuilt.size()==2);CvPlotPaging::deferred=false;
  v.updateMinimapJumpGraphics();assert(rebuilt.size()==6&&rebuilt[2]==10);
  // A newly exposed screen plot must precede background regardless of budget.
  v.plots[14].priority=2;cost=2;v.updateMinimapJumpGraphics();assert(rebuilt[6]==14&&rebuilt.size()==8);
  cost=0;for(int i=0;i<10&&minimapJumpViewport;++i)v.updateMinimapJumpGraphics();
  assert(!minimapJumpViewport&&v.m_rollingTerrainPending==0&&rebuilt.size()==16);
  bool seen[16]={};for(int i:rebuilt){assert(!seen[i]);seen[i]=true;}
  CvViewport other;minimapJumpViewport=&other;v.clearMinimapJumpGraphics();assert(minimapJumpViewport==&other);
  other.clearMinimapJumpGraphics();assert(!minimapJumpViewport);
 }
 puts("PASS actual minimap jump drainer: visible first, render gap, background budgets, moving camera, pause, cancellation, exactly-once completion");
}
'''
compile_and_run(code, 'MinimapJumpPriority')
