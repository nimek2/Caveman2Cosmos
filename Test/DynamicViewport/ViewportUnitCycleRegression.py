"""Actual manual cycle integration plus presentation-only round policy."""
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvGameInterface.cpp').read_text()
code=r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include "ViewportUnitCycle.h"
template<class T> struct CLLNode {T m_data;};
struct CvSelectionGroup;
struct CvUnit {int owner=0,moves=2;CvSelectionGroup* group=NULL;int getOwner(){return owner;}int getGroupID();CvSelectionGroup* getGroup(){return group;}};
struct CvSelectionGroup {int id,x,y=10;bool ready=true;CvSelectionGroup* plot(){return this;}bool isDrawableInViewport();CvUnit unit;CvSelectionGroup(){unit.group=this;}int getID(){return id;}int getX(){return x;}int getY(){return y;}bool readyToSelect(){return ready;}CvUnit* getHeadUnit(){return &unit;}};
int CvUnit::getGroupID(){return group->id;}
struct Iface {CvUnit* selected=NULL;int pans=0;CvUnit* getHeadSelectedUnit(){return selected;}void selectUnit(CvUnit*u,bool){selected=u;}void lookAtSelectionPlot(){++pans;}} iface;
struct DLL {Iface* getInterfaceIFace(){return &iface;}} dll,*gDLL=&dll;
struct CvViewport {int x=0,y=0,requests=0;bool pending=false,inhibit=false,busy=false;CvUnit* requested=NULL;bool hasPendingAction(){return pending;}bool isSelectionInhibitted(){return inhibit;}bool isRollingGraphicsBusy(){return busy;}bool isInViewport(int a,int b);
 void getMapOffset(int& left,int& bottom)const{left=x;bottom=y;}
 int getGridWidth()const{return 40;}
 int getGridHeight()const{return 26;}
 void bringIntoViewForEvent(int,int,CvUnit*u,bool force){assert(force);++requests;requested=u;pending=true;}
 void complete(int origin){x=origin;pending=false;iface.selected=requested;requested=NULL;}
};
struct Map {
 int type=0,width=144,height=96;bool wrapX=true,wrapY=false;
 int getType()const{return type;}
 int getGridWidth()const{return width;}
 int getGridHeight()const{return height;}
 bool isWrapX()const{return wrapX;}
 bool isWrapY()const{return wrapY;}
};
struct Globals {bool enabled=true;CvViewport view;Map map;struct Clock{int getGameTurn(){return 1;}}clock;Clock& getGame(){return clock;}bool viewportsEnabled(){return enabled;}CvViewport* getCurrentViewport(){return &view;}Map& getMap(){return map;}} GC;
bool CvViewport::isInViewport(int a,int b){
 int dx=a-x,dy=b-y;
 if(GC.map.wrapX&&dx<0)dx+=GC.map.width;
 if(GC.map.wrapY&&dy<0)dy+=GC.map.height;
 return dx>=0&&dx<40&&dy>=0&&dy<26;
}
bool CvSelectionGroup::isDrawableInViewport(){return GC.view.isInViewport(x,y);}
struct CvPlayer {CvSelectionGroup groups[4];CLLNode<int> nodes[4];bool idle=false,forced=false,autoUnit=false;
 CvPlayer(){for(int i=0;i<4;++i){groups[i].id=i+1;groups[i].x=i<2?10+i*5:70+(i-2)*5;nodes[i].m_data=i+1;}}
 bool hasIdleCity(){return idle;}bool isForcedCityCycle(){return forced;}bool hasAutoUnit(){return autoUnit;}
 CLLNode<int>* headGroupCycleNode(){return nodes;}CLLNode<int>* nextGroupCycleNode(CLLNode<int>*n){int i=int(n-nodes)+1;return i<4?nodes+i:NULL;}
 CvSelectionGroup* getSelectionGroup(int id){return id>0&&id<=4?groups+id-1:NULL;}
} player;
#define GET_PLAYER(id) ::player
namespace WorldTurn {bool busy=false;bool pending(){return busy;}}
struct CvMessageControl {int autos=0;static CvMessageControl& getInstance(){static CvMessageControl value;return value;}void sendAutoMoves(){++autos;}};
struct CvGame {int turn=1,owner=0;mutable int ordinary=0;int getActivePlayer()const{return owner;}int getGameTurn()const{return turn;}void cycleSelectionGroups()const{++ordinary;}void cycleViewportSelectionGroups()const;};
namespace ViewportUnitCycle {Round& state(){static Round value;return value;}}
'''
code+='\n'+function(source,'void CvGame::cycleViewportSelectionGroups() const')
code+=r'''
void reset(){ViewportUnitCycle::state().reset();GC.enabled=true;GC.view=CvViewport();WorldTurn::busy=false;iface.selected=&player.groups[0].unit;iface.pans=0;player.idle=player.forced=player.autoUnit=false;for(int i=0;i<4;++i){player.groups[i].ready=true;player.groups[i].unit.moves=2;}CvMessageControl::getInstance().autos=0;}
// Keep another group ready in the interior. The edge rule must not
// reorder the existing W cycle or consume a second group during a jump.
void checkMargin(int left,int bottom,int x,int y,bool reload){
 reset();
 GC.view.x=left;GC.view.y=bottom;
 player.groups[1].x=x;player.groups[1].y=y;
 player.groups[2].x=(left+20)%GC.map.width;player.groups[2].y=(bottom+13)%GC.map.height;
 CvGame game;
 game.cycleViewportSelectionGroups();
 assert(GC.view.requests==int(reload));
 if(reload){
  assert(GC.view.requested==&player.groups[1].unit&&iface.pans==0);
  game.cycleViewportSelectionGroups();
  assert(GC.view.requests==1&&GC.view.requested==&player.groups[1].unit);
 }else{
  assert(iface.selected==&player.groups[1].unit&&iface.pans==1);
 }
 assert(player.groups[1].ready&&player.groups[1].unit.moves==2);
}
int main(){
 reset();{CvGame game;GC.view.busy=true;game.cycleViewportSelectionGroups();
  assert(!GC.view.requests&&iface.selected==&player.groups[0].unit);
  GC.view.busy=false;game.cycleViewportSelectionGroups();assert(iface.selected==&player.groups[1].unit);
 }
 reset();{CvGame game;player.autoUnit=true;
  game.cycleViewportSelectionGroups();assert(iface.selected==&player.groups[1].unit&&!GC.view.requests);
  game.cycleViewportSelectionGroups();assert(GC.view.requested==&player.groups[2].unit&&GC.view.requests==1);
  game.cycleViewportSelectionGroups();assert(GC.view.requests==1); // Pending switch cannot consume another candidate.
  GC.view.complete(60);game.cycleViewportSelectionGroups();assert(iface.selected==&player.groups[3].unit&&GC.view.requests==1);
  game.cycleViewportSelectionGroups();assert(iface.selected==&player.groups[2].unit&&CvMessageControl::getInstance().autos==1);
  game.cycleViewportSelectionGroups();assert(GC.view.requested==&player.groups[0].unit);GC.view.complete(0);
  game.cycleViewportSelectionGroups();assert(iface.selected==&player.groups[1].unit);
  for(int i=0;i<4;++i)assert(player.groups[i].ready&&player.groups[i].unit.moves==2);
 }
 reset();{CvGame game;player.groups[1].ready=false;game.cycleViewportSelectionGroups();assert(GC.view.requested==&player.groups[2].unit);}
 reset();{CvGame game;GC.enabled=false;game.cycleViewportSelectionGroups();assert(game.ordinary==1);GC.enabled=true;WorldTurn::busy=true;game.cycleViewportSelectionGroups();assert(game.ordinary==2);}
 reset();{CvGame game;player.idle=player.forced=true;game.cycleViewportSelectionGroups();assert(!GC.view.requests&&iface.selected==&player.groups[0].unit);}
 reset();{CvGame game;GC.view.inhibit=true;game.cycleViewportSelectionGroups();assert(!GC.view.requests&&iface.selected==&player.groups[0].unit);}
 reset();{CvGame game;iface.selected=NULL;game.cycleViewportSelectionGroups();assert(iface.selected==&player.groups[0].unit);}
 reset();{CvGame game;for(int i=1;i<4;++i)player.groups[i].ready=false;game.cycleViewportSelectionGroups();assert(iface.selected==&player.groups[0].unit&&!GC.view.requests);}
 reset();{CvGame game;for(int i=0;i<4;++i)player.groups[i].ready=false;game.cycleViewportSelectionGroups();assert(game.ordinary==1);}
 {ViewportUnitCycle::Round round;std::vector<ViewportUnitCycle::Candidate> c;c.push_back(ViewportUnitCycle::Candidate(2,true));c.push_back(ViewportUnitCycle::Candidate(3,false));bool wrap;
  assert(round.choose(0,1,0,1,c,wrap)==2&&!wrap);
  assert(round.choose(0,1,0,2,c,wrap)==3&&!wrap);
  assert(round.choose(0,2,0,1,c,wrap)==2&&!wrap); // New turn resets the round.
  assert(round.choose(1,2,0,1,c,wrap)==2&&!wrap); // New player resets the round.
  assert(round.choose(1,2,1,1,c,wrap)==2&&!wrap); // Parallel map resets it.
  round.reset();assert(round.choose(1,2,1,1,c,wrap)==2&&!wrap); // Load/reset starts cleanly.
  c.insert(c.begin(),ViewportUnitCycle::Candidate(99,true));assert(round.choose(1,2,1,2,c,wrap)==99&&!wrap); // Newly ready groups stay eligible.
 }
 for(int d=0;d<=4;++d){
  checkMargin(50,24,50+d,37,d<3);
  checkMargin(50,24,89-d,37,d<3);
  checkMargin(50,24,70,24+d,d<3);
  checkMargin(50,24,70,49-d,d<3);
  checkMargin(135,24,(135+39-d)%144,37,d<3);
 }
 checkMargin(135,24,0,37,false); // World seam inside the window.
 checkMargin(50,24,52,46,true); // One axis is enough.
 checkMargin(50,24,53,46,false);
 checkMargin(50,0,70,0,false); // No space beyond a pole.
 checkMargin(50,70,70,95,false);
 checkMargin(50,0,51,0,true); // The horizontal axis can still move.
 checkMargin(50,1,70,1,true); // Even a one-row improvement is useful.
 GC.map.wrapY=true;
 checkMargin(135,90,0,19,true);
 checkMargin(135,90,0,0,false);
 GC.map=Map();GC.map.wrapX=false;
 checkMargin(0,20,0,32,false);
 checkMargin(104,20,143,32,false);
 GC.map.width=40;GC.map.height=26;
 checkMargin(0,0,0,25,false);
 puts("PASS W three-tile HUD clearance: all sides, corners, world seams, clipped poles and full map");
 puts("PASS: actual W integration: local groups first, next viewport, no repeated pending switch, complete rounds, readiness and movement unchanged, automatic fallback, player/turn/map/load reset");
}
'''
compile_and_run(code,'ViewportUnitCycle')
