"""Execute the actual x86 native-click adapter and deferred world-target queue."""
from NativeRegression import ROOT, function, compile_and_run
from pathlib import Path
import os, re

header = (ROOT/'Sources/RollingUnitIndicatorReturn.h').read_text()
signature = bytes(int(x,16) for x in re.findall(r'0x([0-9A-F]{2})', header.split('bytes[] = {',1)[1].split('};',1)[0]))
exe = os.environ.get('C2C_BTS_EXE')
if exe:
    data = Path(exe).read_bytes()
    assert len(signature)==150 and data.count(signature)==1
    print('PASS actual EXE: unique selected-unit indicator click fingerprint', flush=True)

source = (ROOT/'Sources/CvViewport.cpp').read_text()
compile_and_run(r'''
#include "RollingUnitIndicatorReturn.h"
#include <cassert>
#include <cstdio>
int main(){
 using namespace RollingUnitIndicatorReturn;
 unsigned char p[ClickSize];for(unsigned int i=0;i<ClickSize;++i)p[i]=signature()[i];
 assert(matches(p));
 for(unsigned int i=0;i<ClickSize;++i){
  if((i>=1&&i<5)||(i>=91&&i<95))continue;
  p[i]^=1;assert(!matches(p));p[i]^=1;
 }
 p[1]^=0x20;assert(!matches(p));p[91]^=0x20;assert(matches(p));
 puts("PASS native click fingerprint: every instruction byte checked; relocated global references must agree");
}
''', 'UnitReturnFingerprint')

code = r'''
#include "RollingUnitIndicatorReturn.h"
#include <cassert>
#include <cstdio>
#include <cstring>
// Keep x86 fixture failures independent of the host CRT's varargs reporter.
#undef assert
#define assert(condition) do { if (!(condition)) return __LINE__; } while (0)
typedef unsigned char BYTE;typedef unsigned long DWORD;
enum{MAX_PATH=260,VIEWPORT_MODE_INITIALIZED,VIEWPORT_TRANSFORM_TYPE_WINDOW};
DWORD GetEnvironmentVariableA(const char*,char*,unsigned long){return 0;}
typedef int TeamTypes;
typedef int PlayerTypes;
enum{NO_TEAM=-1,MAX_PLAYERS=1};
struct CvPlot{bool visible=true;bool isActiveVisible(bool)const{return visible;}} plot,otherPlot;
struct CvUnit{
 int x=220,y=80;bool dead=false;CvPlot* location=&::plot;
 bool isDead()const{return dead;}CvPlot* plot()const{return location;}
 int getX()const{return x;}int getY()const{return y;}int getID()const{return 123;}
 bool hidden=false,glow=false,enemy=false;
 bool isInvisible(int,bool)const{return hidden;}
 bool shouldShowEnemyGlow(int)const{return glow;}
 bool isEnemy(int)const{return enemy;}
}unit,other;
struct CvPlayer{
 CvUnit* roster[1]={&other};
 bool isAlive()const{return true;}int getTeam()const{return 1;}
 auto units()const -> const decltype(roster)& {return roster;}
}player;
const CvPlayer& GET_PLAYER(PlayerTypes){return player;}
struct Map{CvPlot* destination=&::plot;CvPlot* plot(int x,int y){return (x==220||x==46)&&y==80?destination:0;}} map;
struct Game{int getActiveTeam(){return 0;}bool final=true;bool isFinalInitialized(){return final;}};
struct CvViewport{
 int m_mode=VIEWPORT_MODE_INITIALIZED,m_transformType=VIEWPORT_TRANSFORM_TYPE_WINDOW;
 int m_pendingMinimapX=-1,m_pendingMinimapY=-1,m_iXOffset=100,m_iYOffset=20;
 Map* m_pMap=&map;
 bool m_pendingUnitCycle=false,rolling=true;
 bool usesRollingX()const{return rolling;}
 CvUnit* browsing=0;CvUnit* getBrowsingHead()const{return browsing;}
 bool queueUnitIndicator(const CvUnit*);
}view;
struct Globals{
 bool graphics=true,enabled=true;Game game;
 bool IsGraphicsInitialized(){return graphics;}bool viewportsEnabled(){return enabled;}
 Game& getGame(){return game;}CvViewport* getCurrentViewport(){return &view;}
}GC;
struct UI{CvUnit* selected=&unit;bool city=false;
 CvUnit* getHeadSelectedUnit(){return selected;}bool isCityScreenUp(){return city;}
}ui;
struct Engine{bool globe=false;bool isGlobeviewUp(){return globe;}}engine;
struct DLL{bool wb=false;bool GetWorldBuilderMode(){return wb;}
 UI* getInterfaceIFace(){return &ui;}Engine* getEngineIFace(){return &engine;}
}dll,*gDLL=&dll;
typedef bool (__thiscall *IndicatorClick)(void*);
int nativeCalls=0;
bool __fastcall fallback(void*,void*){++nativeCalls;return false;}
IndicatorClick originalIndicatorClick;
'''
code += function(source,'static bool isVisibleIndicatorThreat(')+'\n'
code += function(source,'bool CvViewport::queueUnitIndicator(')+'\n'
code += function(source,'bool __fastcall returnFromRollingIndicator(')+'\n'
code += r'''
struct Indicator{BYTE cachedLocalPointAndWidgets[RollingUnitIndicatorReturn::UnitOffset];const CvUnit* indicated;};
int main(){
 // The real EXE loads the callback from another module. Keep that address
 // opaque here too: devirtualizing a cast between calling-convention types
 // lets the C++ optimizer treat the ABI interoperability test as unreachable.
 void* volatile fallbackAddress=reinterpret_cast<void*>(&fallback);
 originalIndicatorClick=reinterpret_cast<IndicatorClick>(fallbackAddress);
 Indicator icon={};icon.indicated=&unit;
 IndicatorClick volatile click=reinterpret_cast<IndicatorClick>(&returnFromRollingIndicator);
 // Call through the actual native thiscall ABI; deliberately stale local
 // point/widget bytes must never determine the world destination.
 memset(icon.cachedLocalPointAndWidgets,0x55,sizeof(icon.cachedLocalPointAndWidgets));
 assert(click(&icon)&&nativeCalls==0);
 assert(view.m_pendingMinimapX==220&&view.m_pendingMinimapY==80);
 assert(ui.selected==&unit&&unit.x==220&&unit.y==80);
 view.m_iXOffset=200;view.m_iYOffset=70;view.m_pendingMinimapX=11;
 assert(click(&icon)&&view.m_pendingMinimapX==220&&view.m_pendingMinimapY==80);
 icon.indicated=&other;assert(!click(&icon)&&nativeCalls==1);
 icon.indicated=0;assert(!click(&icon)&&nativeCalls==2);
 icon.indicated=&unit;ui.selected=0;assert(!click(&icon)&&nativeCalls==3);ui.selected=&unit;
 unit.dead=true;assert(!click(&icon)&&nativeCalls==4);unit.dead=false;
 unit.location=0;assert(!click(&icon)&&nativeCalls==5);unit.location=&plot;
 map.destination=&otherPlot;assert(!click(&icon)&&nativeCalls==6);map.destination=&plot;
 GC.enabled=false;assert(!click(&icon)&&nativeCalls==7);GC.enabled=true;
 GC.graphics=false;assert(!click(&icon)&&nativeCalls==8);GC.graphics=true;
 GC.game.final=false;assert(!click(&icon)&&nativeCalls==9);GC.game.final=true;
 ui.city=true;assert(!click(&icon)&&nativeCalls==10);ui.city=false;
 engine.globe=true;assert(!click(&icon)&&nativeCalls==11);engine.globe=false;
 dll.wb=true;assert(!click(&icon)&&nativeCalls==12);dll.wb=false;
 assert(click(&icon)&&nativeCalls==12);
 ui.selected=0;view.browsing=&unit;view.m_pendingUnitCycle=true;
 assert(click(&icon)&&!view.m_pendingUnitCycle&&view.m_pendingMinimapX==220);
 icon.indicated=&other;other.x=46;other.glow=true;view.m_pendingMinimapX=-1;
 assert(click(&icon)&&view.m_pendingMinimapX==46&&!ui.selected&&view.browsing==&unit);
 view.browsing=0;ui.selected=&unit;other.glow=false;other.enemy=true;
 assert(click(&icon)&&ui.selected==&unit&&nativeCalls==12);
 view.m_pendingMinimapX=17;view.m_pendingUnitCycle=true;
 other.hidden=true;assert(!click(&icon));other.hidden=false;
 plot.visible=false;assert(!click(&icon));plot.visible=true;
 view.rolling=false;assert(!click(&icon));view.rolling=true;
 icon.indicated=reinterpret_cast<const CvUnit*>(1);assert(!click(&icon));
 assert(nativeCalls==16&&view.m_pendingMinimapX==17&&view.m_pendingUnitCycle);
 puts("PASS stored selection, visible threats, fog, invisible and stale indicators, pending W arbitration");
 puts("PASS actual x86 indicator return: thiscall adapter, global unit coordinates across viewport origins, deferred last-click target, unchanged selection/orders, native fallback for other indicators and invalid contexts, exact fingerprint with ASLR");
}
'''
compile_and_run(code,'ViewportUnitReturn',architecture='x86')
