"""Actual commander/commodore accessors must reject expired cached pointers."""
from NativeRegression import ROOT,function,compile_and_run
s=(ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
fixture=r'''
#include <cassert>
#include <cstdio>
enum {GAMEOPTION_UNIT_GREAT_COMMANDERS,GAMEOPTION_UNIT_GREAT_COMMODORES};
struct Game {int turn;bool enabled;int getGameTurn()const{return turn;}bool isOption(int)const{return enabled;}};
struct Globals {Game game;Game&getGame(){return game;}}GC;
int s_iCommanderEpoch=5,s_iCommodoreEpoch=7;
struct CvUnit;
struct Player {CvUnit*leader;CvUnit*getUnit(int id)const{return id==13?leader:0;}}player;
#define GET_PLAYER(x) player
struct CvUnit {bool ready,dead;int x,y,slow;
 mutable CvUnit*m_pCommanderCache,*m_pCommodoreCache;
 mutable int m_iCommanderID,m_iCommodoreID,m_iCommanderCacheX,m_iCommanderCacheY,m_iCommanderCacheEpoch,m_iCommanderCacheTurn;
 mutable int m_iCommodoreCacheX,m_iCommodoreCacheY,m_iCommodoreCacheEpoch,m_iCommodoreCacheTurn;
 int getX()const{return x;}int getY()const{return y;}int getOwner()const{return 0;}bool isDelayedDeath()const{return dead;}
 bool isCommanderReady()const{return ready;}bool isCommodoreReady()const{return ready;}
 CvUnit*getCommander()const;CvUnit*getCommodore()const;CvUnit*getLastCommander()const;CvUnit*getLastCommodore()const;
 CvUnit*getCommanderSlow()const{++const_cast<CvUnit*>(this)->slow;CvUnit*u=getLastCommander();return u&&!u->dead&&u->ready?u:0;}
 CvUnit*getCommodoreSlow()const{++const_cast<CvUnit*>(this)->slow;CvUnit*u=getLastCommodore();return u&&!u->dead&&u->ready?u:0;}
};
PRODUCTION
int main(){int cases=0;for(int kind=0;kind<2;++kind)for(int mode=0;mode<10;++mode){CvUnit unit,leader;
 GC.game.enabled=true;GC.game.turn=10;unit.x=2;unit.y=3;unit.slow=0;unit.m_iCommanderID=unit.m_iCommodoreID=13;
 unit.m_pCommanderCache=unit.m_pCommodoreCache=&leader;unit.m_iCommanderCacheX=unit.m_iCommodoreCacheX=2;unit.m_iCommanderCacheY=unit.m_iCommodoreCacheY=3;
 unit.m_iCommanderCacheEpoch=5;unit.m_iCommodoreCacheEpoch=7;unit.m_iCommanderCacheTurn=unit.m_iCommodoreCacheTurn=10;leader.ready=true;leader.dead=false;player.leader=&leader;
 switch(mode){case 1:player.leader=0;unit.m_pCommanderCache=unit.m_pCommodoreCache=reinterpret_cast<CvUnit*>(1);break;
 case 2:leader.ready=false;break;case 3:leader.dead=true;break;case 4:unit.m_iCommanderID=unit.m_iCommodoreID=-1;break;
 case 5:unit.m_pCommanderCache=unit.m_pCommodoreCache=0;break;case 6:++GC.game.turn;break;case 7:unit.x=3;break;
 case 8:GC.game.enabled=false;break;case 9:unit.m_iCommanderCacheEpoch=unit.m_iCommodoreCacheEpoch=-1;break;}
 CvUnit*result=kind?unit.getCommodore():unit.getCommander();
 const bool expect=mode==0||mode==6||mode==7||mode==9;assert(result==(expect?&leader:0));
 if(mode==0||mode==5||mode==8)assert(unit.slow==0);else assert(unit.slow==1);++cases;
 }
 printf("PASS %d actual command cache accessors: live hits, negative hits, deleted IDs/inaccessible stale pointers, CP exhaustion, delayed death, cleared last IDs, turn/position/epoch misses and disabled options\n",cases);
}
'''
code='\n'.join(function(s,'CvUnit* CvUnit::'+name+'() const') for name in ('getCommander','getCommodore','getLastCommander','getLastCommodore'))
compile_and_run(fixture.replace('PRODUCTION',code),'command_cache_lifetime')
