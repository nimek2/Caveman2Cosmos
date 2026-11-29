"""Execute the production whole-strip reset before any incremental loading."""
from NativeRegression import ROOT, function, compile_and_run
from pathlib import Path
import sys

source = (Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'Sources/CvViewport.cpp').read_text()
reset = function(source, 'const auto clearProgressiveStrip =')
code = r'''
#include "RollingViewport.h"
#include <cassert>
#include <cstdio>
#include <vector>
const unsigned char ROLLING_TERRAIN=64;
const int W=RollingViewport::Width,H=RollingViewport::Size,N=W*H;
bool progressive=true;
bool progressiveRollingTerrain(){return progressive;}
bool rollingTerrainFootprint(){return true;}
int GetEnvironmentVariableA(const char*,char*,unsigned){return 0;}
struct CvViewport {bool usesRollingNeutralTerrain()const;};
namespace win32 {struct Stopwatch{void Start(){}double ElapsedMilliseconds(){return 0;}};}
int resetMode=2;int progressiveBlackResetMode(){return resetMode;}
template<class...T>void traceProgressiveWork(T...){}
'''
code += function(source, 'bool CvViewport::usesRollingNeutralTerrain() const')
for name, option in [('DefaultPolicy', ''), ('FormerFogOnlyPolicy', '0'), ('FullArtPolicy', '2')]:
 code += '\nnamespace '+name+' {\n'
 code += 'int GetEnvironmentVariableA(const char*,char* p,unsigned){p[0]='+repr(option or '\0')+';return '+str(bool(option)).lower()+';}\n'
 code += function(source, 'int progressiveBlackResetMode()')+'\n}\n'
code += r'''
namespace CvPlotPaging {enum {TERRAIN_SCREEN=0,TERRAIN_BACKGROUND=2};}
unsigned char m_rollingPlotWork[N];bool m_rollingUnrevealedTerrain[N],expected[N],black[N],models[N],visible[N],full[N];
struct Map {} world;Map* m_pMap=&world;
struct TerrainView {bool valid=true;int priority(const Map&,int x,int y)const{return visible[y*W+x]?CvPlotPaging::TERRAIN_SCREEN:CvPlotPaging::TERRAIN_BACKGROUND;}};
int m_rollingTerrainPending,newlyBlack,newlyDeferred;
struct CvPlot {
 int index;bool deep=false;
 int getX()const{return index%W;}int getY()const{return index/W;}
 bool isRevealed(int,bool)const{return !deep;}
 bool isAdjacentRevealed(int,bool)const{return false;}
 int getFOWIndex()const{return index;}
} plots[N];
CvPlot* plot(int x,int y){return &plots[y*W+x];}
void hideRollingModels(CvPlot&p){models[p.index]=false;}
int plotNum(int x,int y){return y*W+x;}
struct Engine {
 int resets=0,arts=0,rivers=0;std::vector<int> oldSurface;
 void BlackenVisibility(int i){assert(expected[i]);black[i]=true;}
 void RebuildPlot(int x,int y,bool heights,bool textures){
  // ALL incoming occupants must be deferred and black before the FIRST reset.
  for(int i=0;i<N;++i)if(expected[i])assert(black[i]&&((m_rollingPlotWork[i]&ROLLING_TERRAIN)||m_rollingUnrevealedTerrain[i]));
  assert(textures);int i=plotNum(x,y);assert(expected[i]&&heights==full[i]);
  assert(CvViewport().usesRollingNeutralTerrain());oldSurface[i]=0;++resets;
 }
 void RebuildTileArt(int x,int y){assert(black[plotNum(x,y)]);++arts;}
 void RebuildRiverPlotTile(int x,int y,bool heights,bool textures){assert(black[plotNum(x,y)]&&full[plotNum(x,y)]&&heights&&textures);++rivers;}
};
void run(bool vertical,int width,int firstSlot,bool skipUnrevealed,bool projectionValid){
 const int axisSize=vertical?H:W,crossSize=vertical?W:H,team=0;
 const bool cleanTrees=false;bool outgoingTreeSlots[N]={};
 TerrainView view;view.valid=projectionValid;const TerrainView* terrainView=&view;
 m_rollingTerrainPending=newlyBlack=newlyDeferred=0;
 for(int i=0;i<N;++i){m_rollingPlotWork[i]=0;m_rollingUnrevealedTerrain[i]=expected[i]=black[i]=false;models[i]=true;plots[i].index=i;plots[i].deep=(i%5==0);visible[i]=(i%W>=15&&i%W<=32&&i/W>=9&&i/W<=17);full[i]=!projectionValid||resetMode==2||visible[i];}
 for(int c=0;c<width;++c)for(int cross=0;cross<crossSize;++cross){
  int slot=RollingViewport::wrap(firstSlot+c,axisSize);
  expected[plotNum(vertical?cross:slot,vertical?slot:cross)]=true;
 }
 Engine e;e.oldSurface.assign(N,99);Engine* engine=&e;
'''
code += reset + ';\nclearProgressiveStrip();\n'
code += r'''
 int fullCount=0;for(int i=0;i<N;++i)if(expected[i]&&full[i])++fullCount;
 assert(e.resets==width*crossSize&&e.arts==fullCount&&e.rivers==fullCount);
 assert(newlyBlack+newlyDeferred==width*crossSize&&m_rollingTerrainPending==newlyDeferred);
 for(int i=0;i<N;++i){
  if(expected[i]){assert(black[i]&&!models[i]&&e.oldSurface[i]==0);assert(m_rollingUnrevealedTerrain[i]==(skipUnrevealed&&plots[i].deep));}
  else assert(!black[i]&&models[i]&&e.oldSurface[i]==99&&m_rollingPlotWork[i]==0&&!m_rollingUnrevealedTerrain[i]);
 }
}
int main(){
 assert(DefaultPolicy::progressiveBlackResetMode()==1);
 assert(FormerFogOnlyPolicy::progressiveBlackResetMode()==1);
 assert(FullArtPolicy::progressiveBlackResetMode()==2);
 assert(CvViewport().usesRollingNeutralTerrain());
 progressive=false;assert(!CvViewport().usesRollingNeutralTerrain());progressive=true;
 for(resetMode=1;resetMode<=2;++resetMode)for(int axis=0;axis<2;++axis)for(int width=1;width<=4;++width)for(int skip=0;skip<2;++skip)for(int valid=0;valid<2;++valid){
  run(axis,width,0,skip,valid);run(axis,width,(axis?H:W)-2,skip,valid);run(axis,width,axis?12:24,skip,valid);
 }
 puts("PASS production whole-strip reset: blank textures mandatory including former mode 0, both axes, wrapped slots, batches 1-4, every incoming surface black and model-free before loading, no retained-slot writes, unrevealed cells blank");
}
'''
compile_and_run(code, 'ProgressiveViewportBlackStrip')
