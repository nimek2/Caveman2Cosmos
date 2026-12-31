"""Restart latch, input limits and configurable ring/preload geometry."""
from NativeRegression import ROOT, function, compile_and_run
import xml.etree.ElementTree as ET

config = ET.parse(ROOT/'Assets/Config/BUG Main Interface.xml').getroot()
options = {e.get('id'): e for e in config.iter() if e.get('id')}
expected = {'FastTerrainRedraw':'True','GeometryCache':'True','EnableDynamicViewport':'False','DynamicViewportWidth':'40','DynamicViewportHeight':'26','DynamicViewportAheadX':'4','DynamicViewportAheadY':'4'}
for name, default in expected.items():
    assert options[name].get('default') == default
    assert options[name].get('dirtyBit') is None
assert 'EnableViewports' not in options and 'ViewportX' not in options and 'ViewportY' not in options
text=ET.parse(ROOT/'Assets/XML/GameText/DynamicViewport_CIV4GameText.xml').getroot()
for e in text.iter():e.tag=e.tag.split('}')[-1]
for entry in text.findall('TEXT'):
    assert entry.findtext('English') and entry.findtext('Polish')
    if any('__'+key+'_' in entry.findtext('Tag') for key in ('ENABLEDYNAMICVIEWPORT', 'FPKRAMCACHE', 'GEOMETRYCACHE', 'FASTTERRAINREDRAW', 'FASTGPUUNITRENDERER')):
        assert 'restart' in entry.findtext('English').lower()
    else:
        assert 'restart' not in entry.findtext('English').lower()

code=r'''
#include <cassert>
#include <cmath>
#include <cstdio>
#include <vector>
#include <string>
#include "DynamicViewportOptions.h"
#include "RollingViewport.h"
#include "GraphicsPagingWindow.h"
int main(){
 using namespace DynamicViewportOptions;
 Startup process;assert(!process.captured&&!process.settings.enabled&&process.settings.fastTerrainRedraw);
 process.capture(Settings(true,40,26,4,4));
 process.capture(Settings(false,48,32,2,8));
 assert(process.settings.enabled&&process.settings.width==40&&process.settings.height==26);
 assert(process.settings.aheadX==4&&process.settings.aheadY==4);
 Startup restart;restart.capture(Settings(false,48,32,2,8));
 assert(!restart.settings.enabled&&restart.settings.width==48&&restart.settings.height==32);
 assert(restart.settings.aheadX==2&&restart.settings.aheadY==8);
 restart.capture(Settings(true,32,24,8,2));assert(!restart.settings.enabled&&restart.settings.width==48);
 Settings low(true,-1,-100,-5,-1),high(true,1000000,1000000,1000000,1000000);
 assert(low.width==24&&low.height==18&&low.aheadX==0&&low.aheadY==0);
 assert(high.width==128&&high.height==128&&high.aheadX==16&&high.aheadY==16);
 assert(cameraScale(40,26)==1.0f&&cameraScale(64,48)==1.0f);
 assert(std::fabs(cameraScale(32,24)-0.8f)<0.0001f);
 unsigned checks=0;
 for(int w=24;w<=128;w+=4)for(int h=18;h<=128;h+=2){
  RollingViewport x(w),y(h);std::vector<unsigned char> work(w*h,0);
  for(int shift=-7;shift<=7;++shift){
   x.shift(shift);y.shift(-shift);
   for(int i=0;i<w;++i)assert(x.distance(x.slot(i))==i);
   for(int j=0;j<h;++j){assert(y.distance(y.slot(j))==j);for(int i=0;i<w;++i){int index=y.slot(j)*w+x.slot(i);assert(index>=0&&index<int(work.size()));work[index]=1;++checks;}}
  }
  x.resize(h);for(int i=0;i<h;++i)assert(x.distance(x.slot(i))==i);
  int world=h+100;
  for(int origin=0;origin<=100;origin+=4){
   int delta=RollingViewport::shiftOnClippedAxis(origin+1,origin,world,4,6,h);assert(origin+delta>=0&&origin+delta+h<=world);
   delta=RollingViewport::shiftOnClippedAxis(origin+h-1,origin,world,4,6,h);assert(origin+delta>=0&&origin+delta+h<=world);
  }
 }
 GraphicsPagingWindow::ViewArea screen(0,0,3,2);
 GraphicsPagingWindow::ViewArea east=screen.ahead(1,0,2,8),north=screen.ahead(0,1,2,8),diagonal=screen.ahead(-1,-1,2,8);
 assert(east.right==5&&east.top==2&&east.left==-3);
 assert(north.top==10&&north.right==3&&north.bottom==-2);
 assert(diagonal.left==-5&&diagonal.bottom==-10&&diagonal.top==2);
 assert(screen.ahead(1,1,0,0).sameAs(screen));
 printf("PASS restart latch, defaults, limits, resized X/Y rings, %u slot checks and independent directional preloads\n",checks);
}
'''
compile_and_run(code,'DynamicViewportOptionsTest')

# Exercise the actual DLL capture entry point: early startup, BUG initialization,
# saved changes in the same process, and a fresh process configuration.
startup=r'''
#include <cassert>
#include <cstdio>
#include <string>
#include "DynamicViewportOptions.h"
namespace DynamicViewportOptions {
 Startup& startup(){static Startup options;return options;}
 const Settings& get(){return startup().settings;}
}
struct Globals {
 bool bug=false,enabled=true;int width=40,height=26,caches=0,writes=0;
 bool bugInitCalled(){return bug;}bool getENABLE_VIEWPORTS(){return enabled;}
 int getVIEWPORT_SIZE_X(){return width;}int getVIEWPORT_SIZE_Y(){return height;}
 void setDefineINT(const char* name,int value,bool){
  ++writes;std::string key(name);if(key=="ENABLE_VIEWPORTS")enabled=value!=0;
  else if(key=="VIEWPORT_SIZE_X")width=value;else if(key=="VIEWPORT_SIZE_Y")height=value;else assert(false);
 }
 void cacheGlobals(){++caches;}
}GC;
bool wantedEnabled=true;int wantedWidth=48,wantedHeight=32,wantedX=2,wantedY=8,reads=0;
bool getBugOptionBOOL(const char* name,bool fallback){
 ++reads;
 if(std::string(name)=="MainInterface__FastTerrainRedraw"){assert(fallback);return !wantedEnabled;}
 assert(std::string(name)=="MainInterface__EnableDynamicViewport");return wantedEnabled;
}
int getBugOptionINT(const char* name,int){++reads;std::string key(name);
 if(key=="MainInterface__DynamicViewportWidth")return wantedWidth;
 if(key=="MainInterface__DynamicViewportHeight")return wantedHeight;
 if(key=="MainInterface__DynamicViewportAheadX")return wantedX;
 assert(key=="MainInterface__DynamicViewportAheadY");return wantedY;
}
struct CvViewport {static void configureStartupOptions();};
'''
startup+='\n'+function((ROOT/'Sources/CvViewport.cpp').read_text(),'void CvViewport::configureStartupOptions()')
startup+=r'''
int main(){
 CvViewport::configureStartupOptions();assert(!reads&&!GC.writes&&!DynamicViewportOptions::startup().captured);
 GC.bug=true;CvViewport::configureStartupOptions();
 assert(reads==6&&!DynamicViewportOptions::get().fastTerrainRedraw&&GC.width==48&&GC.height==32&&GC.enabled&&GC.writes==3&&GC.caches==1);
 assert(DynamicViewportOptions::get().aheadX==2&&DynamicViewportOptions::get().aheadY==8);
 wantedEnabled=false;wantedWidth=32;wantedHeight=24;wantedX=8;wantedY=2;
 CvViewport::configureStartupOptions();assert(reads==6&&!DynamicViewportOptions::get().fastTerrainRedraw&&GC.width==48&&GC.height==32&&GC.enabled&&GC.caches==1);
 DynamicViewportOptions::startup()=DynamicViewportOptions::Startup();CvViewport::configureStartupOptions();
 assert(reads==12&&DynamicViewportOptions::get().fastTerrainRedraw&&!GC.enabled&&GC.width==32&&GC.height==24&&GC.caches==2);
 assert(DynamicViewportOptions::get().aheadX==8&&DynamicViewportOptions::get().aheadY==2);
 puts("PASS production BUG startup capture, early-load guard, restart-only changes and per-axis preload");
}
'''
compile_and_run(startup,'DynamicViewportStartupTest')
