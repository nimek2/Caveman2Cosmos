"""Exercise real drawing entry points with shifted, wrapped and masked plots."""
import re
from types import SimpleNamespace as Obj
from NativeRegression import ROOT, function, compile_and_run

sources = ROOT/'Sources'
ui = (sources/'CvGameInterface.cpp').read_text('latin1')
plots = (sources/'CvPlot.cpp').read_text('latin1')
drawing = function(ui, 'void CvGame::updateColoredPlots(') + function(ui, 'void CvGame::updateBlockadedPlots(')
assert 'getViewport' not in drawing
assert '->fillAreaBorderPlot(' not in drawing and '->addColoredPlot(' not in drawing
assert 'canBombardAtRanged(pPlot, plotX->getX(), plotX->getY())' in drawing
assert 'getCommandFieldPlots()' in drawing and 'getCommodoreFieldPlots()' in drawing
assert drawing.count('AREA_BORDER_LAYER_COMMAND_FIELD);') >= 3
assert drawing.count('AREA_BORDER_LAYER_RANGED);') >= 3
assert 'AREA_BORDER_LAYER_BLOCKADED' in drawing and 'AREA_BORDER_LAYER_BLOCKADING' in drawing

code = r'''
#include <cassert>
#include <cstdio>
#include "RollingViewport.h"
using NiColorA=int;
using PlotStyles=int;
using PlotLandscapeLayers=int;
using AreaBorderLayers=int;
struct CvPlot {
    int x, y;
    bool isInViewport() const;
    bool isDrawableInViewport() const;
    int getViewportX() const;
    int getViewportY() const;
};
struct View {
    RollingViewport rx{40},ry{26};
    int ox=112, oy=17;
    bool enabled=true;
    const CvPlot* masked=nullptr;
    bool viewportsEnabled(){return enabled;}
    View* getCurrentViewport(){return this;}
    bool isRollingWorldVoid(const CvPlot& p){return masked==&p;}
} GC;
bool CvPlot::isInViewport()const{return (x-GC.ox+144)%144<40 && y>=GC.oy && y<GC.oy+26;}
int CvPlot::getViewportX()const{
    if(!GC.enabled)return x;
    assert(isInViewport());return GC.rx.slot((x-GC.ox+144)%144);
}
int CvPlot::getViewportY()const{
    if(!GC.enabled)return y;
    assert(isInViewport());return GC.ry.slot(y-GC.oy);
}
struct Engine {
    int x=-1,y=-1,calls=0;
    Engine* getEngineIFace(){return this;}
    void addColoredPlot(int i,int j,int,int,int){x=i;y=j;++calls;}
    void fillAreaBorderPlot(int i,int j,int,int){x=i;y=j;++calls;}
} engine,*gDLL=&engine;
'''
code += function(plots, 'bool CvPlot::isDrawableInViewport()') + '\n'
for name in ('drawMarker', 'drawBorder'):
    code += function(ui, 'void '+name+'(') + '\n'
code += r'''
int main(){
    for(int frame=0;frame<80;++frame){
        if(frame==40){GC.ox=13;GC.oy=35;GC.rx.reset();GC.ry.reset();}
        if(frame%40){GC.ox=(GC.ox+2)%144;GC.oy+=frame%2?2:-2;GC.rx.shift(2);GC.ry.shift(frame%2?2:-2);}
        int count=0;
        for(int y=0;y<96;++y) for(int x=0;x<144;++x){
            CvPlot p{x,y};
            const bool masked=(x==GC.ox && y==GC.oy);
            GC.masked=masked?&p:nullptr;
            int before=engine.calls;
            drawMarker(p,1,2,3);drawBorder(p,1,4);
            if(!p.isInViewport()||masked){assert(engine.calls==before);continue;}
            assert(engine.calls==before+2);
            assert((GC.ox+GC.rx.distance(engine.x))%144==x);
            assert(GC.oy+GC.ry.distance(engine.y)==y);
            ++count;
        }
        assert(count==40*26-1);
        // A commander one plot outside the window still covers two columns.
        int before=engine.calls;
        for(int dx=-2;dx<=2;dx++)for(int dy=-2;dy<=2;dy++){
            CvPlot p{(GC.ox-1+dx+144)%144,GC.oy+8+dy};
            GC.masked=nullptr; drawBorder(p,1,4);
        }
        assert(engine.calls==before+10);
    }
    GC.enabled=false;
    drawMarker({140,86},1,2,3); assert(engine.x==140&&engine.y==86);
    puts("PASS renderer: 80 frames on 144x96, ring seams, jump, world wrap, masked slots, partial radius, disabled");
}
'''
compile_and_run(code,'OverlayProjection')

assets = ROOT/'Assets/Python'
overlay = (assets/'Contrib/CvStrategyOverlay.py').read_text()
builder = (assets/'Screens/Worldbuilder/WorldBuilder.py').read_text()
calls = []
world = Obj(ox=100, oy=15, rx=0, ry=0, revision=0, masked=None)
world.getGridWidth=lambda:144
world.getGridHeight=lambda:96
world.getViewportWidth=lambda:40
world.getViewportHeight=lambda:26
world.viewportsEnabled=lambda:True
world.getType=lambda:0
world.isWrapX=lambda:True
world.isWrapY=lambda:False
world.getViewportOverlayRevision=lambda:world.revision
world.getMapXFromViewportX=lambda x:(world.ox+(x-world.rx)%40)%144
world.getMapYFromViewportY=lambda y:world.oy+(y-world.ry)%26

class Plot:
    def __init__(self,x,y):
        self.x,self.y=x,y
    def isInViewport(self):
        return ((self.x-world.ox)%144<40 and 0<=self.y-world.oy<26
                and (self.x,self.y)!=world.masked)
    def cloneToViewport(self):
        assert self.isInViewport()
        return Obj(getX=lambda:((self.x-world.ox)%144+world.rx)%40,
                   getY=lambda:(self.y-world.oy+world.ry)%26)

world.plot=Plot
engine=Obj(fillAreaBorderPlotAlt=lambda x,y,*args:calls.append((x,y)),
           addColoredPlotAlt=lambda x,y,*args:calls.append((x,y)))
scope=dict(CyMap=lambda:world, CyEngine=lambda:engine,X=0,Y=1,
           GC=Obj(getGame=lambda:Obj(getActivePlayer=lambda:0),
                  getColorInfo=lambda _:Obj(getType=lambda:'red')),
           PlotLandscapeLayers=Obj(PLOT_LANDSCAPE_LAYER_REVEALED_PLOTS=0))
exec(overlay[overlay.index('def viewportPoint('):overlay.index('g_DotMap = None')],scope)
exec(builder[builder.index('def drawBorder('):builder.index('GC = CyGlobalContext()')],scope)
methods=['viewportStamp','updateViewport','drawCross','drawDot']
exec('class Layer:\n'+''.join(re.search(r'(?ms)^\tdef '+n+r'\(.*?(?=^\tdef )',overlay)[0] for n in methods),scope)
layer=scope['Layer']()
layer.BFC_OFFSETS_STD=[(dx,0) for dx in range(-2,3)]
layer.DRAW_DOTS=True
layer.DOT_LAYER=layer.DOT_STYLE=1
city=Obj(point=(99,21),layer=1,color=2,bAlt=False)
layer.drawCross(city,1)
layer.drawDot(city,1)
assert calls==[(0,6),(1,6)]
world.ox,world.rx=135,38
world.oy,world.ry=20,25
city.point=(143,21)
calls.clear()
layer.drawCross(city,1)
layer.drawDot(city,1)
assert calls==[(4,0),(5,0),(6,0),(7,0),(8,0),(6,0)]
layer._viewportStamp=layer.viewportStamp()
layer.redrawCities=lambda:calls.append('refresh')
calls.clear()
layer.updateViewport()
assert not calls
world.revision+=1
world.masked=city.point
layer.updateViewport()
layer.drawDot(city,1)
scope['drawBorder'](Plot(143,21),1,2,3)
scope['drawRiverMarker'](Plot(0,21),1,2,3)
assert calls==['refresh',(7,0)]
assert scope['viewportPoint']((143,-1)) is None
print('PASS tactical dotmap, clipped cross, mask revision, river, brush and stationary camera')

# The sign callback runs after the engine clears old render slots. Execute
# the save dictionary and drawing code with Python 2 syntax adapted for CI.
signs=(assets/'Contrib/EventSigns.py').read_text()
code=signs[signs.index('def refreshViewportSigns'):signs.index('def updateCurrentSigns')]
code+=signs[signs.index('class MapSigns:'):signs.index('class EventSignsEventHandler:')]
code=re.sub(r'(?m)^(\s*)print .*$',r'\1pass',code)
code=code.replace('.itervalues()', '.values()').replace('"mbcs"', '"ascii"')
code=code.replace("'mbcs'", "'ascii'").replace('isinstance(text, str)', 'isinstance(text, bytes)')
engine.addLandmark=lambda p,s:calls.append((p.getX(),p.getY(),s))
engine.removeLandmark=lambda p:calls.append((p.getX(),p.getY(),None))
Plot.getX=lambda p:p.x
Plot.getY=lambda p:p.y
scope.update(engine=engine, MAP=world, SD_MOD_ID=0, SD_VAR_ID=0, g_bShowSigns=False,
             SdToolKit=Obj(sdSetGlobal=lambda *args:None))
exec(code,scope)
scope['gSavedSigns']=scope['MapSigns']()
label=Plot(143,21)
calls.clear()
scope['addMapSign'](label,-1,b'fort')
assert not calls and (143,21) in scope['gSavedSigns'].plotDict
world.masked=None
scope['refreshViewportSigns']()
world.rx=0
scope['refreshViewportSigns']()
scope['removeMapSign'](label,-1)
assert calls==[(6,0,b'fort'),(8,0,b'fort'),(8,0,None)]
assert not scope['gSavedSigns'].plotDict
print('PASS world-space sign storage, masking, reprojection and removal')
