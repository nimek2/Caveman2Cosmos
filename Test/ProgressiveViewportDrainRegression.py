"""Execute production progressive drain and terrain completion with a timed renderer."""
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvViewport.cpp').read_text()
code=r'''
#include "ProgressiveViewportWork.h"
#include "GraphicsPagingWindow.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
double elapsed=0,cost=1;
namespace win32 {struct Stopwatch{void Start(){elapsed=0;}double ElapsedMilliseconds(){return elapsed;}};}
struct RollingWorkBudget{};bool progressiveRollingTerrain(){return true;}bool rollingWorkAvailable(){return elapsed<4;}
int batchCount=1;int progressiveCellsPerBatch(){return batchCount;}
bool hold=false;bool progressiveWorkHeld(){return hold;}
template<class...T>void traceProgressiveWork(T...){}
const unsigned char ROLLING_TERRAIN=64;typedef int TeamTypes;const int NO_TEAM=-1;
struct CvPlot {int x,y,priority=2,draws=0;bool revealed=true;
 int getX()const{return x;}int getY()const{return y;}bool isRevealed(int,bool)const{return revealed;}
 bool isActiveVisible(bool)const{return true;}int getFOWIndex()const{return y*9+x;}
 void updateVisibility(){}void showRequiredGraphics(bool){++draws;}
};
struct CvMap {CvPlot plots[81];CvMap(){for(int i=0;i<81;++i){plots[i].x=i%9;plots[i].y=i/9;}}
 int getGridWidth()const{return 9;}int getGridHeight()const{return 9;}
 bool isWrapX()const{return false;}bool isWrapY()const{return false;}
};
struct CvPlotPaging{enum{TERRAIN_BACKGROUND=0,TERRAIN_AHEAD=1,TERRAIN_SCREEN=2};
 struct TerrainView {int screenSamples=25;int priority(const CvMap&m,int x,int y)const{return m.plots[y*9+x].priority;}};
};
struct CvViewport {
 CvMap* m_pMap;int m_iXSize=9,m_iXOffset=0,m_iYOffset=0,m_rollingTerrainPending=0;
 int m_rollingTerrainLeadX=-1,m_rollingTerrainLeadY=0;bool m_rollingVertical=false,m_rollingXInProgress=false;
 unsigned char m_rollingPlotWork[81]={};
 int numPlots()const{return 81;}int plotNum(int x,int y)const{return y*9+x;}
 CvPlot* plotByIndex(int i)const{return &m_pMap->plots[i];}
 bool isInViewport(int x,int y)const{return x>=0&&y>=0&&x<9&&y<9;}
 int getViewportXFromMapX(int x)const{return x;}int getViewportYFromMapY(int y)const{return y;}
 bool usesRollingNeutralTerrain()const{return true;}
 void finishRollingTerrain(CvPlot&,int,int,int&,int&);
 void refreshRollingTerrain(const CvPlot&,const CvPlotPaging::TerrainView&,bool);
};
const CvViewport* rollingSeamViewport=NULL;std::vector<ProgressiveViewportWork::Seam> rollingSeams;
bool hasProgressiveSeams(const CvViewport&v){return rollingSeamViewport==&v&&!rollingSeams.empty();}
struct Game{int getActiveTeam(){return 0;}};
struct Globals{Game game;Game& getGame(){return game;}}GC;
enum{HighlightPlot_DIRTY_BIT};
std::vector<int> built;
CvViewport* renderingViewport=NULL;
struct Engine {
 void RebuildPlot(int x,int y,bool heights,bool textures){assert(heights&&textures);assert(!(renderingViewport->m_rollingPlotWork[y*9+x]&ROLLING_TERRAIN));built.push_back(y*9+x);elapsed+=cost;}
 void RebuildRiverPlotTile(int,int,bool,bool){}void RebuildTileArt(int,int){}
 void LightenVisibility(int){}void DarkenVisibility(int){}void MarkBridgesDirty(){}
};
typedef Engine CvDLLEngineIFaceBase;
struct UI{bool isBareMapMode(){return false;}void setDirty(int,bool){}};
struct DLL{Engine engine;UI ui;Engine* getEngineIFace(){return &engine;}UI* getInterfaceIFace(){return &ui;}}dll,*gDLL=&dll;
template<class...T>void logTerrainFootprint(T...){}
'''
code+='\n'+function(source,'void CvViewport::finishRollingTerrain(')
code+='\n'+function(source,'void CvViewport::refreshRollingTerrain(')
code+=r'''
void reset(CvViewport&v,CvMap&m){m=CvMap();v=CvViewport();v.m_pMap=&m;renderingViewport=&v;built.clear();rollingSeams.clear();rollingSeamViewport=NULL;elapsed=0;cost=1;}
void queue(CvViewport&v,int x,int y){v.m_rollingPlotWork[y*9+x]=ROLLING_TERRAIN;++v.m_rollingTerrainPending;}
int main(){
 CvMap map;CvViewport v;CvPlotPaging::TerrainView view;
 reset(v,map);CvPlot camera;camera.x=camera.y=4;
 for(int y=0;y<9;++y)queue(v,1,y);
 v.refreshRollingTerrain(camera,view,false);
 assert(built.size()==4&&v.m_rollingTerrainPending==5);
 assert(built[0]==4*9+1&&built[1]==3*9+1&&built[2]==5*9+1&&built[3]==2*9+1);
 while(v.m_rollingTerrainPending)v.refreshRollingTerrain(camera,view,false);
 assert(built.size()==9);for(int y=0;y<9;++y)assert(map.plots[y*9+1].draws==1);
 reset(v,map);v.m_rollingVertical=true;v.m_rollingTerrainLeadX=0;v.m_rollingTerrainLeadY=-1;
 for(int x=0;x<9;++x)queue(v,x,1);
 cost=3;v.refreshRollingTerrain(camera,view,false);
 assert(built.size()==2&&built[0]==9+4&&built[1]==9+3&&v.m_rollingTerrainPending==7);
 reset(v,map);queue(v,1,4);rollingSeamViewport=&v;
 ProgressiveViewportWork::enqueue(rollingSeams,4*9+2,2,4);
 v.refreshRollingTerrain(camera,view,false);assert(built.size()==1&&!rollingSeams.empty());
 v.refreshRollingTerrain(camera,view,false);assert(built.size()==2&&rollingSeams.empty());
 // A recycled slot cannot execute a seam for its previous world occupant.
 reset(v,map);rollingSeamViewport=&v;ProgressiveViewportWork::enqueue(rollingSeams,5,100,100);
 v.refreshRollingTerrain(camera,view,false);assert(built.empty()&&rollingSeams.empty());
 // Visible-only passes leave background demands pending, rather than drop them.
 reset(v,map);queue(v,1,4);map.plots[4*9+1].priority=0;
 v.refreshRollingTerrain(camera,view,true);assert(built.empty()&&v.m_rollingTerrainPending==1);
 v.refreshRollingTerrain(camera,view,false);assert(built.size()==1&&v.m_rollingTerrainPending==0);
 // A started group of three finishes together, even when its first plot uses the budget.
 reset(v,map);batchCount=3;cost=5;
 for(int y=0;y<9;++y)queue(v,1,y);
 v.refreshRollingTerrain(camera,view,false);
 assert(built.size()==3&&built[0]==4*9+1&&built[1]==3*9+1&&built[2]==5*9+1);
 assert(elapsed==15&&v.m_rollingTerrainPending==6);
 while(v.m_rollingTerrainPending)v.refreshRollingTerrain(camera,view,false);
 assert(built.size()==9);
 // A five-cell group finishes as one unit and keeps the same center-out order.
 reset(v,map);batchCount=5;cost=5;
 for(int y=0;y<9;++y)queue(v,1,y);
 v.refreshRollingTerrain(camera,view,false);
 assert(built.size()==5&&v.m_rollingTerrainPending==4&&elapsed==25);
 assert(built[0]==37&&built[1]==28&&built[2]==46&&built[3]==19&&built[4]==55);
 while(v.m_rollingTerrainPending)v.refreshRollingTerrain(camera,view,false);
 assert(built.size()==9);
 reset(v,map);queue(v,4,4);hold=true;v.refreshRollingTerrain(camera,view,false);
 assert(built.empty()&&v.m_rollingTerrainPending==1&&map.plots[40].draws==0);
 hold=false;v.refreshRollingTerrain(camera,view,false);assert(built.size()==1&&map.plots[40].draws==1);
 puts("PASS actual progressive drain: center-out X/Y, 4ms soft budget including visible work, full height rebuild, deferred models, eventual background completion, seam dependencies and recycled-slot cancellation");
}
'''
compile_and_run(code,'ProgressiveViewportDrain')
