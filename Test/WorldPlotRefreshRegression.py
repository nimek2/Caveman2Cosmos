"""Exercise the production graphics queue and paging adapter with the legacy x86 compiler."""
from pathlib import Path
import os,subprocess,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from NativeRegression import ROOT,native_sdk
code=r'''
#define NOMINMAX
#include <windows.h>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include "CvPlotPaging.h"
#include "PlotRefreshQueue.h"
const int LANDSCAPE_FOW_RESOLUTION=2,MINIMAPMODE_TERRITORY=0;const float STANDARD_MINIMAP_ALPHA=0.8f;
namespace WorldTurn{bool feature=true;bool enabled(){return feature;}bool sim=false,busy=false;bool continuous(){return true;}bool inSimulation(){return sim;}bool pending(){return busy;}}
struct CvMap{};
struct CvPlot{int x,y;int color;bool inside;unsigned applied;CvPlot():x(0),y(0),color(7),inside(true),applied(0){}bool isInViewport()const{return inside;}int getViewportX()const{return x;}int getViewportY()const{return y;}int getFOWIndex()const;int plotMinimapColor()const{return color;}
 void updateFeatureSymbol(){applied|=PlotRefresh::FEATURE;}void updateRouteSymbol(bool,bool){applied|=PlotRefresh::ROUTE;}void updateRiverSymbol(bool,bool){applied|=PlotRefresh::RIVER;}void updateSymbols(){applied|=PlotRefresh::SYMBOLS;}void setLayoutDirty(bool){applied|=PlotRefresh::LAYOUT;}void updateFlagSymbol(){applied|=PlotRefresh::FLAG;}void updateMinimapColor(){applied|=PlotRefresh::MINIMAP;}};
struct CvViewport{int offset;CvPlot plots[6];CvViewport():offset(0){for(int i=0;i<6;++i){plots[i].x=i%3;plots[i].y=i/3;}}void getMapOffset(int&x,int&y)const{x=offset;y=0;}int getGridWidth()const{return 3;}int getGridHeight()const{return 2;}CvPlot* plot(int x,int y){return x>=0&&x<3&&y>=0&&y<2?&plots[y*3+x]:NULL;}};
struct Globals{CvMap map;CvViewport viewport;bool initialized;Globals():initialized(true){}bool IsGraphicsInitialized(){return initialized;}CvMap&getMap(){return map;}CvViewport*getCurrentViewport(){return &viewport;}}GC;
int CvPlot::getFOWIndex()const{return (1-y)*3*4+x*2;}
struct Engine{int fogWrites,terrainWrites;unsigned lastFog;Engine():fogWrites(0),terrainWrites(0),lastFog(0){}void RebuildPlot(int x,int y,bool,bool){++terrainWrites;CvPlotPaging::noteWorldTerrain(x,y);}void LightenVisibility(unsigned i){++fogWrites;lastFog=PlotRefresh::LIGHT;CvPlotPaging::noteWorldFog(i,lastFog);}void DarkenVisibility(unsigned i){++fogWrites;lastFog=PlotRefresh::DARK;CvPlotPaging::noteWorldFog(i,lastFog);}void BlackenVisibility(unsigned i){++fogWrites;lastFog=PlotRefresh::BLACK;CvPlotPaging::noteWorldFog(i,lastFog);}};
struct Dll{Engine engine;Engine*getEngineIFace(){return &engine;}}dll,*gDLL=&dll;
namespace LandscapeOverlays {void rebuildTerrain(const CvPlot& p,bool heights,bool textures){gDLL->getEngineIFace()->RebuildPlot(p.getViewportX(),p.getViewportY(),heights,textures);}}
#include "WorldPlotRefresh.inl"
int main(){
 _putenv("C2C_WORLD_PLOT_REFRESH=1");CvPlot& p=GC.viewport.plots[4];CvPlot& off=GC.viewport.plots[0];off.inside=false;
 CvPlotPaging::beginWorldRefresh();PlotRefresh::minimapPublished(0,p.x,p.y,7,STANDARD_MINIMAP_ALPHA);WorldTurn::sim=true;WorldTurn::busy=true;
 assert(PlotRefresh::deferMinimap(p,p.color)&&worldRefresh.entries.empty()&&unchangedMinimap==1);p.color=8;assert(PlotRefresh::deferMinimap(p,p.color)&&worldRefresh.entries.size()==1);p.color=7;assert(PlotRefresh::deferMinimap(p,p.color)&&worldRefresh.entries.empty());worldRefresh.coalesced=0;
 assert(CvPlotPaging::deferWorldRefresh(off,PlotRefresh::FEATURE)&&worldRefresh.entries.empty());
 assert(CvPlotPaging::deferWorldRefresh(p,PlotRefresh::LAYOUT));assert(CvPlotPaging::deferWorldRefresh(p,PlotRefresh::FLAG));assert(worldRefresh.entries.size()==1&&worldRefresh.coalesced==1);
 assert(CvPlotPaging::deferWorldFog(p.getFOWIndex(),PlotRefresh::LIGHT));assert(CvPlotPaging::deferWorldFog(p.getFOWIndex(),PlotRefresh::BLACK));
 assert(!CvPlotPaging::deferWorldFog(1,PlotRefresh::DARK));applyWorldRefresh();assert(!p.applied&&!dll.engine.fogWrites);
 WorldTurn::sim=false;applyWorldRefresh();assert(!p.applied);WorldTurn::busy=false;applyWorldRefresh();
 assert((p.applied&(PlotRefresh::LAYOUT|PlotRefresh::FLAG))==(PlotRefresh::LAYOUT|PlotRefresh::FLAG));assert(dll.engine.fogWrites==1&&dll.engine.lastFog==PlotRefresh::BLACK&&worldRefresh.entries.empty());
 WorldTurn::sim=true;assert(CvPlotPaging::deferWorldFog(p.getFOWIndex(),PlotRefresh::LIGHT));assert(CvPlotPaging::deferWorldFog(p.getFOWIndex(),PlotRefresh::BLACK));assert(worldRefresh.entries.empty()&&worldRefresh.unchanged==1);
 assert(CvPlotPaging::deferWorldTerrain(p.x,p.y,true,false));assert(CvPlotPaging::deferWorldTerrain(p.x,p.y,false,true));
 assert((worldRefresh.entries[&p]&(PlotRefresh::HEIGHTS|PlotRefresh::TEXTURES|PlotRefresh::BLACK))==(PlotRefresh::HEIGHTS|PlotRefresh::TEXTURES|PlotRefresh::BLACK));
 WorldTurn::sim=false;applyWorldRefresh();assert(dll.engine.terrainWrites==1&&dll.engine.fogWrites==2&&dll.engine.lastFog==PlotRefresh::BLACK);
 WorldTurn::sim=true;CvPlotPaging::deferWorldRefresh(p,PlotRefresh::FEATURE);p.inside=false;WorldTurn::sim=false;applyWorldRefresh();assert(!(p.applied&PlotRefresh::FEATURE));p.inside=true;
 WorldTurn::sim=true;CvPlotPaging::deferWorldRefresh(p,PlotRefresh::SYMBOLS);GC.viewport.offset=1;WorldTurn::sim=false;applyWorldRefresh();assert(worldRefresh.entries.empty()&&!(p.applied&PlotRefresh::SYMBOLS)&&publishedFog.empty());
 WorldTurn::sim=true;CvPlotPaging::deferWorldRefresh(p,PlotRefresh::LAYOUT);WorldTurn::sim=false;CvPlotPaging::cancelWorldRefresh(p,PlotRefresh::LAYOUT);assert(worldRefresh.entries.empty());
 CvPlotPaging::resetWorldRefresh();assert(worldRefresh.entries.empty()&&publishedFog.empty());
 _putenv("C2C_WORLD_PLOT_REFRESH=0");WorldTurn::sim=true;assert(!CvPlotPaging::deferWorldRefresh(p,PlotRefresh::LAYOUT));
 _putenv("C2C_WORLD_PLOT_REFRESH=");WorldTurn::feature=false;assert(!CvPlotPaging::deferWorldRefresh(p,PlotRefresh::LAYOUT));WorldTurn::feature=true;assert(CvPlotPaging::deferWorldRefresh(p,PlotRefresh::LAYOUT));CvPlotPaging::resetWorldRefresh();
 puts("PASS production viewport-only dirty layers, coalescing, unchanged/reverted fog, last-value fog, terrain OR and fog restore, generation/recycled-slot invalidation, outside skip, publication barrier, reset and opt-out; no simulation/RNG replay");
}
'''
sdk=native_sdk();repo=sdk.parents[1];winsdk=repo/'deps/Microsoft SDKs/Windows/v6.0'
out=ROOT/'Build/NativeAIRegression/world-plot-refresh';out.mkdir(parents=True,exist_ok=True);(out/'fixture.cpp').write_text(code,encoding='ascii')
env=dict(os.environ);env['PATH']=str(sdk/'bin')+os.pathsep+env['PATH']
cmd=[str(sdk/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/Zc:forScope','/I'+str(sdk/'include'),'/I'+str(winsdk/'Include'),'/I'+str(ROOT/'Sources'),'/Fefixture.exe','fixture.cpp','/link','/LIBPATH:'+str(sdk/'lib'),'/LIBPATH:'+str(winsdk/'Lib')]
r=subprocess.run(cmd,cwd=out,env=env,capture_output=True);(out/'build.log').write_bytes(r.stdout+r.stderr)
if r.returncode:print((r.stdout+r.stderr).decode(errors='replace'));r.check_returncode()
r=subprocess.run([str(out/'fixture.exe')],cwd=out,env=env,capture_output=True,timeout=20);(out/'result.log').write_bytes(r.stdout+r.stderr);print((r.stdout+r.stderr).decode(errors='replace'));r.check_returncode()
