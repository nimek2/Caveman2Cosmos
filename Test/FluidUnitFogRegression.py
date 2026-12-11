"""Actual fog rendering must not publish decay, exploration or RNG in a preview."""
from NativeRegression import ROOT,function,compile_and_run
fog=function((ROOT/'Sources/CvPlot.cpp').read_text('latin1'),'void CvPlot::updateFog(')
source=r'''
#include <cassert>
#include <cstdio>
#define ENABLE_FOGWAR_DECAY
#define PROFILE_FUNC()
#define FAssert(x) assert(x)
typedef int TeamTypes;typedef int PlayerTypes;
enum{NO_TEAM=-1,NO_DECAY=-100,REMOVE_PLOT_DECAY=-5,MODDERGAMEOPTION_FOGWAR_DECAY=0};
namespace WorldTurn {bool preview=false;bool inputPresentation(){return preview;}}
int writes=0,rolls=0,light=0,dark=0,black=0;
struct Team{bool isHuman(){return true;}short getVisibilityDecay(bool){return 8;}}teamInfo;
struct Player{int getID(){return 0;}};
#define GET_TEAM(x) teamInfo
struct Game{bool decay;int getActiveTeam(){return 0;}int getActivePlayer(){return 0;}int getAIAutoPlay(int){return 0;}bool isModderGameOption(int){return decay;}int getSorenRandNum(int,const char*){++rolls;return 9;}};
struct Viewport{bool isRollingTerrainDeferred(const struct CvPlot&){return false;}};
struct Globals{Game game;Viewport viewport;Game& getGame(){return game;}bool viewportsEnabled(){return false;}Viewport* getCurrentViewport(){return &viewport;}}GC;
struct UI{bool isBareMapMode(){return false;}bool isCityScreenUp(){return false;}void* getHeadSelectedCity(){return NULL;}};
struct Engine{void LightenVisibility(int){++light;}void DarkenVisibility(int){++dark;}void BlackenVisibility(int){++black;}};
struct Dll{UI ui;Engine engine;bool GetAutorun(){return false;}UI* getInterfaceIFace(){return &ui;}Engine* getEngineIFace(){return &engine;}}dll,*gDLL=&dll;
struct CvPlot{
 bool revealed,visible;short decay;
 CvPlot():revealed(true),visible(true),decay(7){}
 bool shouldHaveGraphics(){return true;}bool isRevealed(int,bool){return revealed;}bool isActiveVisible(bool){return visible;}
 bool isWater(){return false;}bool isCoastal(){return true;}void* getWorkingCity(){return NULL;}int getFOWIndex(){return 0;}
 int getVisibilityDecayBonus(bool){return 0;}short getVisibilityDecay(int){return decay;}
 void setVisibilityDecay(int,short value){++writes;decay=value;}
 void changeVisibilityDecay(int,int value){++writes;decay+=value;}
 void setRevealed(int,bool value,bool,int,bool,bool){++writes;revealed=value;}
 void updateFog(bool);
};
FOG
int main(){
 for(int mode=0;mode<2;++mode){
  WorldTurn::preview=mode!=0;
  CvPlot plot;GC.game.decay=false;writes=rolls=light=dark=black=0;
  plot.updateFog(false);assert(light==1&&writes==(mode?0:1)&&plot.decay==(mode?7:8));
  for(int value=-6;value<=1;++value){
   plot=CvPlot();plot.visible=false;plot.decay=value;GC.game.decay=true;writes=rolls=light=dark=black=0;
   plot.updateFog(true);
   if(mode){assert(writes==0&&rolls==0&&plot.revealed&&plot.decay==value);}
   else if(value>0){assert(rolls==1&&writes==1&&plot.decay==value-1);}
   else if(value>REMOVE_PLOT_DECAY){assert(writes==1&&rolls==0&&plot.decay==value-1);}
   else{assert(writes==1&&rolls==0&&!plot.revealed);}
   assert(value>0?dark==1:black==1);
  }
 }
 puts("PASS actual updateFog: visible, remembered, decaying and forgotten plots render during preview without visibility/decay/reveal writes or RNG; ordinary fog behavior preserved");
}
'''.replace('\nFOG\n','\n'+fog+'\n')
compile_and_run(source,'FluidUnitFog',architecture='x86')
