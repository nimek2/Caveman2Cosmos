"""Run full production leader selection, including fallback after a cache miss."""
from NativeRegression import ROOT,function,compile_and_run
s=(ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
fixture=r'''
#include <cstdio>
#include <vector>
#include <limits>
#include <cstdlib>
#include <cassert>
#include "CombatDisplayQuery.h"
__declspec(thread) bool CombatDisplayQuery::s_active=false;
#define PROFILE_FUNC()
#define FAssertMsg(x,m) assert(x)
enum{DOMAIN_LAND,DOMAIN_SEA};
struct CvUnit;
struct CvPlot {int x,y;bool field;int getX()const{return x;}int getY()const{return y;}bool inCommandField(int)const{return field;}bool inCommandCommodoreField(int)const{return field;}};
struct Comp {int points,range;int getControlPointsLeft()const{return points;}int getCommandRange()const{return range;}};
typedef Comp UnitCompCommander;typedef Comp UnitCompCommodore;
struct Game{int getGameTurn()const{return 10;}};
struct Globals{Game game;const Game&getGame()const{return game;}}GC;
int s_iCommanderEpoch=1,s_iCommodoreEpoch=1;
struct CvPlayer{std::vector<CvUnit*>leaders;const std::vector<CvUnit*>&getCommanders()const{return leaders;}const std::vector<CvUnit*>&getCommodores()const{return leaders;}}globalOwner;
#define GET_PLAYER(x) globalOwner
int plotDistance(int x,int y,int a,int b){return abs(x-a)+abs(y-b);}
struct CvUnit{int x,y,id,domain,xp;bool dead,component;Comp comp;CvPlot tile;CvUnit*last;
 mutable CvUnit*m_pCommanderCache,*m_pCommodoreCache;
 mutable int m_iCommanderCacheX,m_iCommanderCacheY,m_iCommanderCacheEpoch,m_iCommanderCacheTurn,m_iCommanderID;
 mutable int m_iCommodoreCacheX,m_iCommodoreCacheY,m_iCommodoreCacheEpoch,m_iCommodoreCacheTurn,m_iCommodoreID;
 int getX()const{return x;}int getY()const{return y;}int getID()const{return id;}int getOwner()const{return 0;}int getDomainType()const{return domain;}int getExperience()const{return xp;}
 const CvPlot*plot()const{return &tile;}bool isDelayedDeath()const{return dead;}
 bool isCommanderReady()const{return component&&comp.points>0;}bool isCommodoreReady()const{return isCommanderReady();}
 Comp*getCommanderComp(){return component?&comp:0;}Comp*getCommodoreComp(){return component?&comp:0;}
 CvUnit*getLastCommander()const{return last;}CvUnit*getLastCommodore()const{return last;}
 CvUnit*getCommanderSlow()const;CvUnit*getCommodoreSlow()const;};
PRODUCTION
int main(){int count=0;for(int kind=0;kind<2;++kind)for(int mode=0;mode<8;++mode){CvUnit actor,first,other;
 actor.x=actor.y=0;actor.domain=kind?DOMAIN_SEA:DOMAIN_LAND;actor.tile.field=true;
 first.x=first.y=0;first.id=13;first.domain=actor.domain;first.xp=5;first.dead=false;first.component=true;first.comp.points=1;first.comp.range=4;
 first.tile.x=first.tile.y=0;other=first;other.x=other.tile.x=1;other.id=14;actor.last=&first;globalOwner.leaders.clear();globalOwner.leaders.push_back(&first);globalOwner.leaders.push_back(&other);
 switch(mode){case 1:first.dead=true;break;case 2:first.comp.points=0;break;case 3:first.component=false;break;
 case 4:actor.last=0;break;case 5:actor.tile.field=false;break;case 6:actor.domain=kind?DOMAIN_LAND:DOMAIN_SEA;break;case 7:first.x=first.tile.x=20;break;}
 CvUnit*got=kind?actor.getCommodoreSlow():actor.getCommanderSlow();CvUnit*expected=(mode==5||mode==6)?0:((mode==1||mode==2||mode==3||mode==7)?&other:&first);
 if(got!=expected){printf("FAIL kind=%d mode=%d selected=%d expected=%d\n",kind,mode,got?got->id:-1,expected?expected->id:-1);return 1;}++count;
 }
 printf("PASS %d full production commander/commodore selectors: delayed-death, exhausted or removed leaders, range, domain, field and valid alternatives\n",count);
}
'''.replace('PRODUCTION',function(s,'static bool preferCommandLeader(')+'\n'+'\n'.join(function(s,'CvUnit* CvUnit::'+name+'() const')for name in ('getCommanderSlow','getCommodoreSlow')))
compile_and_run(fixture,'command_selection_lifetime')
