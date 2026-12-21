"""Exercise both real leader selectors, including cached and display reads."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
source = (root / "Sources/CvUnit.cpp").read_text(encoding="latin1")


def function(name):
    start = source.index(name)
    return source[start:source.index("\n}", start) + 2]


fixture=r'''
#include <cstdio>
#include <vector>
#include <limits>
#include <cstdlib>
#include <cassert>
#define __declspec(x) thread_local
#include "CombatDisplayQuery.h"
__declspec(thread) bool CombatDisplayQuery::s_active=false;
#define PROFILE_FUNC()
#define FAssertMsg(x,m) assert(x)
enum{DOMAIN_LAND,DOMAIN_SEA,GAMEOPTION_UNIT_GREAT_COMMANDERS,GAMEOPTION_UNIT_GREAT_COMMODORES};
struct CvUnit;
struct CvPlot {int x,y;bool field;int getX()const{return x;}int getY()const{return y;}bool inCommandField(int)const{return field;}bool inCommandCommodoreField(int)const{return field;}};
struct Comp {int points,range;int getControlPointsLeft()const{return points;}int getCommandRange()const{return range;}};
typedef Comp UnitCompCommander;typedef Comp UnitCompCommodore;
struct Game{bool isOption(int)const{return true;}int getGameTurn()const{return 10;}};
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
 CvUnit*getCommander()const;CvUnit*getCommodore()const;CvUnit*getCommanderSlow()const;CvUnit*getCommodoreSlow()const;};
PRODUCTION
int main() {
    int errors=0, checks=0;
    for (int kind=0;kind<2;++kind) for (int mode=0;mode<10;++mode) {
        CvUnit actor={}, first={}, other={};
        actor.domain=kind?DOMAIN_SEA:DOMAIN_LAND;
        actor.tile.field=true;
        first.id=13; first.domain=actor.domain; first.xp=5;
        first.component=true; first.comp.points=1; first.comp.range=4;
        other=first; other.x=other.tile.x=1; other.id=14;
        actor.last=&first;
        globalOwner.leaders={&first,&other};
        auto select=[&](){return kind?actor.getCommodore():actor.getCommander();};
        assert(select()==&first);
        switch(mode) {
        case 1:first.dead=true;break;
        case 2:first.comp.points=0;break;
        case 3:first.component=false;break;
        case 4:actor.last=0;globalOwner.leaders.erase(globalOwner.leaders.begin());break;
        case 5:actor.tile.field=false;break;
        case 6:actor.domain=kind?DOMAIN_LAND:DOMAIN_SEA;break;
        case 7:first.x=first.tile.x=20;break;
        case 8:first.dead=true;other.dead=true;break;
        case 9:actor.last=&other;break;
        }
        if (mode>=5 && mode<=7) {++s_iCommanderEpoch; ++s_iCommodoreEpoch;}
        CvUnit* expected=(mode==5||mode==6||mode==8)?0:((mode==0)?&first:&other);
        {
            CombatDisplayQuery display;
            if (select()!=expected) ++errors;
            assert((kind?actor.m_pCommodoreCache:actor.m_pCommanderCache)==&first);
        }
        if (select()!=expected) ++errors;
        if (select()!=expected) ++errors;
        checks+=3;
    }
    printf("commander/commodore: %d checks, %d failed\n",checks,errors);
    return errors!=0;
}
'''
methods = [function("static bool preferCommandLeader(")]
for role in ("Commander", "Commodore"):
    for suffix in ("", "Slow"):
        methods.append(function("CvUnit* CvUnit::get" + role + suffix + "() const"))
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "leaders.cpp"
    path.write_text(fixture.replace("PRODUCTION", "\n".join(methods)))
    exe = path.with_suffix("")
    subprocess.run([os.getenv("CXX", "g++"), "-std=c++14", "-O2",
                    "-I"+str(root/"Sources"), str(path), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
