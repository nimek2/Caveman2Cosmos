"""Exercise the actual CvGame::update batching tail with the legacy x86 compiler."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from NativeRegression import compile_and_run

root=Path(__file__).resolve().parents[1]
text=(root/'Sources/CvGame.cpp').read_text()
start=text.index('\tif (!isGameMultiPlayer() && GC.minimizeAITurnSlices()')
end=text.index('\t//OutputDebugString',start)
tail=text[start:end]
assert text.count('const int iBatchStartTurn = getGameTurn();')==1
prefix=r'''
#include <cassert>
#include <cstdio>
enum { PLAYEROPTION_QUICK_MOVES=0 };
struct Player {
 bool active,automatic,quick,alive,busy;
 bool isTurnActive()const{return active;}
 bool isAutoMoves()const{return automatic;}
 bool isOption(int)const{return quick;}
 bool isAlive()const{return alive;}
 bool hasBusyUnit()const{return busy;}
}playerAct;
struct Globals {bool minimize;bool minimizeAITurnSlices()const{return minimize;}}GC;
struct UI {bool popup;bool isDiploOrPopupWaiting()const{return popup;}}interfaceState,*ui=&interfaceState;
bool multiplayer;int autoplay,iterations,timers,stopAt,busyAt,turnAt,gameTurn;
bool isGameMultiPlayer(){return multiplayer;}
int getActivePlayer(){return 0;}
int getAIAutoPlay(int){return autoplay;}
int getGameTurn(){return gameTurn;}
void updateTimers(){++timers;}
void actualUpdateTail(){const int iBatchStartTurn=getGameTurn();int iCount=0;
again:
 ++iterations;
 if(stopAt==iterations)autoplay=0;
 if(busyAt==iterations)playerAct.busy=true;
 if(turnAt==iterations)++gameTurn;
'''
suffix=r'''
}
void reset(){playerAct.active=true;playerAct.automatic=false;playerAct.quick=false;
 playerAct.alive=true;playerAct.busy=false;GC.minimize=true;ui->popup=false;
 multiplayer=false;autoplay=0;iterations=timers=0;stopAt=busyAt=turnAt=-1;gameTurn=828;}
int main(){
 // All old states remain unchanged when autoplay is off, including existing
 // rival batching and human quick auto-moves. This is not a new busy guard
 // imposed on the legacy rival/human cases.
 for(int flags=0;flags<256;++flags){reset();
  multiplayer=(flags&1)!=0;GC.minimize=(flags&2)!=0;playerAct.active=(flags&4)!=0;
  playerAct.automatic=(flags&8)!=0;playerAct.quick=(flags&16)!=0;
  playerAct.alive=(flags&32)!=0;playerAct.busy=(flags&64)!=0;ui->popup=(flags&128)!=0;
  bool old=!multiplayer&&GC.minimize&&(!playerAct.active||(playerAct.automatic&&playerAct.quick))&&playerAct.alive;
  actualUpdateTail();assert(iterations==(old?17:1));assert(timers==(old?17:0));
 }
 reset();autoplay=20;actualUpdateTail();assert(iterations==17&&timers==17);
 // Autoplay receives the same logical timer slices as rival AI, even if
 // engine-side queues are busy or hold popups for the disabled human.
 reset();autoplay=20;playerAct.busy=true;actualUpdateTail();assert(iterations==17&&timers==17);
 reset();autoplay=20;ui->popup=true;actualUpdateTail();assert(iterations==17&&timers==17);
 reset();autoplay=20;multiplayer=true;actualUpdateTail();assert(iterations==1);
 reset();autoplay=20;GC.minimize=false;actualUpdateTail();assert(iterations==1);
 reset();autoplay=20;playerAct.alive=false;actualUpdateTail();assert(iterations==1);
 reset();autoplay=20;stopAt=3;actualUpdateTail();assert(iterations==3&&timers==2);
 reset();autoplay=20;turnAt=4;actualUpdateTail();assert(iterations==4&&timers==3);
 puts("PASS actual batch tail: 256 legacy states unchanged; autoplay batches at most 17 slices with rival-AI timers; yields at turn boundary/control return, disabled option, multiplayer and death");
}
'''
compile_and_run(prefix+tail+suffix,'autoplay_turn_batch')
