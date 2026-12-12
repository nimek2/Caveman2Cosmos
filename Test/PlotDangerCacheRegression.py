"""Run actual danger functions and plot accessors against a small deterministic world."""
import os
import subprocess

from NativeRegression import ROOT, function, native_sdk


player = (ROOT/'Sources/CvPlayerAI.cpp').read_text(encoding='latin1')
plot = (ROOT/'Sources/CvPlot.h').read_text(encoding='latin1')
plot_cpp = (ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
path = (ROOT/'Sources/CvPathGenerator.cpp').read_text(encoding='latin1')
reachable = (ROOT/'Sources/CvReachablePlotSet.cpp').read_text(encoding='latin1')
flood = function(reachable, 'void CvReachablePlotSet::Populate(')
assert flood.count('PlotDangerCacheScope dangerCache(m_group->getOwner());') == 1
assert flood.index('PlotDangerCacheScope dangerCache(') < flood.index('findCachedPlotSet(')
any_danger = function(player, 'bool CvPlayerAI::AI_getAnyPlotDanger(')
numeric = function(player, 'int CvPlayerAI::AI_getPlotDangerInternal(')
public_numeric = function(player, 'int CvPlayerAI::AI_getPlotDanger(')
unit_check = function(player, 'int CvPlayerAI::AI_plotDangerUnitCheck(')
reference_text = subprocess.check_output(['git','show','a584312d3:Sources/CvPlayerAI.cpp'],cwd=ROOT).decode('latin1')
reference_any = function(reference_text, 'bool CvPlayerAI::AI_getAnyPlotDanger(').replace(
    'CvPlayerAI::AI_getAnyPlotDanger(', 'CvPlayerAI::AI_getAnyPlotDangerReference(',1)
assert 'getActivePlayerSafeRangeCache' not in public_numeric
assert 'ActivePlayer' not in numeric
assert 'iRange > pPlot->getActivePlayerSafeRangeCache(bTestMoves)' in any_danger
for signature in ('generatePathInternal', 'newgeneratePath'):
    body = function(path, 'bool CvPathGenerator::'+signature+'(')
    assert 'PlotDangerCacheScope dangerCache(' in body
for signature in ('void CvPlot::reset(', 'void CvPlot::read(FDataStreamBase* pStream, unsigned int* sharedFoundValues, bool freshlyConstructed)',
                  'void CvPlot::invalidateActivePlayerPlotCache('):
    body = function(plot_cpp, signature)
    assert 'm_iActivePlayerDangerCacheContext = 0;' in body, signature
assert 'WRAPPER_WRITE(wrapper, "CvPlot", &m_iActivePlayerDangerCacheContext)' not in plot_cpp

methods = '\n'.join(function(plot, sig) for sig in (
    'inline void prepareActivePlayerDangerCache()',
    'inline int getActivePlayerSafeRangeCache(',
    'inline void setActivePlayerSafeRangeCache(',
    'inline bool getActivePlayerHasDangerCache(',
    'inline void setActivePlayerHasDangerCache('))
source = r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <algorithm>
#include <boost155/foreach.hpp>
#include "PlotDangerCacheScope.h"
#define foreach_(decl, range) BOOST_155_FOREACH(decl, range)
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define PROFILE(x)
#define DANGER_RANGE 4
#define NO_PLAYER -1
#define MPOPTION_SIMULTANEOUS_TURNS 1
#define PUF_canDefend 0
typedef int TeamTypes;
namespace PeacekeepingMissions {bool enabled(){return false;}bool theatre(int,int){return false;}}
struct CvArea {};
struct CvPlot;
struct CvUnit {
 int team, moves;
 bool defend, attack, invisible, coexist, hidden, blend, enter;
 CvUnit(int t=0):team(t),moves(1),defend(true),attack(true),
 invisible(false),coexist(false),hidden(false),blend(false),enter(true){}
 int getTeam()const{return team;}
 bool canDefend()const{return defend;}
 bool canAttack()const{return attack;}
 bool isBarbCoExist()const{return coexist;}
 bool isHiddenNationality()const{return hidden;}
 bool canCoexistAlwaysOnPlot(const CvPlot&)const{return coexist;}
 bool isEnemy(int t,const CvPlot* =0)const{return team!=t;}
 bool isInvisible(int)const{return invisible;}
 bool isBlendIntoCity()const{return blend;}
 bool canEnterOrAttackPlot(const CvPlot*)const{return enter;}
 int baseMoves()const{return moves;}
};
struct CvPlot {
 int x,y,owner,areaID,danger,route;
 bool city,visible;
 mutable int scans;
 std::vector<const CvUnit*> occupants;
 mutable unsigned int m_iActivePlayerDangerCacheContext;
 mutable int m_iActivePlayerSafeRangeCache,m_iActivePlayerSafeRangeCacheTestMoves;
 mutable bool m_bActivePlayerHasDangerCache,m_bActivePlayerHasDangerCacheTestMoves;
 mutable signed char m_iReadOnlyCarrierPresence;
 mutable bool border[2];
 CvPlot():x(0),y(0),owner(-1),areaID(0),danger(0),route(0),city(false),visible(true),scans(0),
 m_iActivePlayerDangerCacheContext(0),m_iActivePlayerSafeRangeCache(-1),
 m_iActivePlayerSafeRangeCacheTestMoves(-1),m_bActivePlayerHasDangerCache(false),
 m_bActivePlayerHasDangerCacheTestMoves(false),m_iReadOnlyCarrierPresence(-1){border[0]=border[1]=false;}
 int getX()const{return x;} int getY()const{return y;}
 const CvArea* area()const;
 int getTeam()const{return owner;}
 int getRevealedOwner(int,bool)const{return owner;}
 bool isVisible(int,bool)const{return visible;}
 bool isCity(bool=false)const{return city;}
 int getDangerCount(int)const{return danger;}
 bool getBorderDangerCache(int t)const{return border[t];}
 void setBorderDangerCache(int t,bool v)const{border[t]=v;}
 const CvUnit* plotCheck(int,int,int,void*,int)const{return occupants.empty()?0:occupants[0];}
 bool isValidRoute(const CvUnit*)const{return route!=0;}
 const std::vector<const CvUnit*>& units()const{return occupants;}
 std::vector<const CvPlot*> rect(int,int)const;
 METHODS
};
CvArea areas[2];int areaReads=0;
const CvArea* CvPlot::area()const{++areaReads;return areas+areaID;}
CvPlot world[11][11];
int stepDistance(int x,int y,int a,int b){return std::max(abs(x-a),abs(y-b));}
std::vector<const CvPlot*> CvPlot::rect(int r,int)const{
 ++scans;std::vector<const CvPlot*> result;
 for(int a=0;a<11;++a)for(int b=0;b<11;++b)
  if(stepDistance(x,y,a,b)<=r)result.push_back(&world[a][b]);
 return result;
}
struct Game {bool simultaneous;Game():simultaneous(false){}
 bool isMPOption(int)const{return simultaneous;}};
struct Globals {Game game; Game& getGame(){return game;}} GC;
bool atWar(int a,int b){return a>=0 && b>=0 && a!=b;}
struct CvString {static CvString format(const char*,...){return CvString();}
 const char* c_str()const{return "";}};
int debugCalls=0;
void OutputDebugString(const char*){++debugCalls;}
struct CvPlayerAI {
 int id;bool active,human;
 CvPlayerAI(int p=0):id(p),active(true),human(false){}
 int getTeam()const{return id;} int getID()const{return id;}
 bool isTurnActive()const{return active;} bool isHumanPlayer()const{return human;}
 int AI_plotDangerUnitCheck(const CvPlot*,const CvPlot*,const CvUnit*,int,int=0,bool=false)const;
 bool AI_getAnyPlotDanger(const CvPlot*,int,bool=false)const;
 bool AI_getAnyPlotDangerReference(const CvPlot*,int,bool=false)const;
 int AI_getPlotDangerInternal(const CvPlot*,int,bool=false)const;
 int AI_getPlotDanger(const CvPlot*,int,bool=false)const;
 int m_eID;
};
unsigned int otherToken();
bool otherMatches(int);
#ifdef TEST_DEBUG_LOG
#define _DEBUG
#endif
FUNCTIONS
void reset(){
 for(int a=0;a<11;++a)for(int b=0;b<11;++b){world[a][b]=CvPlot();world[a][b].x=a;world[a][b].y=b;}
 GC.game.simultaneous=false;
}
int main(){
 reset();CvPlayerAI ai;ai.m_eID=0;CvPlot* city=&world[5][5];city->city=true;
 // Fresh -1 cache now accepts safe results, enlarges and serves smaller ranges.
 {PlotDangerCacheScope scope(0);
  assert(otherToken()==PlotDangerCacheScope::token());assert(otherMatches(0));
  assert(!ai.AI_getAnyPlotDanger(city,2));assert(city->scans==1);
  assert(city->getActivePlayerSafeRangeCache(false)==2);
  assert(!ai.AI_getAnyPlotDanger(city,1));assert(city->scans==1);
  assert(!ai.AI_getAnyPlotDanger(city,4));assert(city->scans==2);
  assert(!ai.AI_getAnyPlotDanger(city,2));assert(city->scans==2);
  assert(!ai.AI_getAnyPlotDanger(city,2,true));assert(city->scans==3);
 }
 // No cache outside a read-only query; no result survives into another query.
 assert(!ai.AI_getAnyPlotDanger(city,2));assert(city->scans==4);
 CvUnit enemy(1);world[6][5].occupants.push_back(&enemy);
 {PlotDangerCacheScope scope(0);assert(ai.AI_getAnyPlotDanger(city,2));}
 assert(ai.AI_getAnyPlotDanger(city,2));
 // Numeric danger must preserve negative defender counts and never seed boolean safety.
 CvUnit friend1,friend2;city->occupants.push_back(&friend1);city->occupants.push_back(&friend2);
 {PlotDangerCacheScope scope(0);
  assert(ai.AI_getPlotDanger(city,2,false)==-1);
  assert(ai.AI_getAnyPlotDanger(city,2));
 }
 // Boolean safety of a city does not imply a zero numeric border/defender score.
 reset();city=&world[5][5];city->city=true;world[6][5].owner=1;
 {PlotDangerCacheScope scope(0);
  assert(!ai.AI_getAnyPlotDanger(city,2));
  assert(ai.AI_getPlotDanger(city,2,false)>0);
 }
 // Revealed/unrevealed enemies and different areas retain existing rules.
 reset();city=&world[5][5];world[6][5].occupants.push_back(&enemy);world[6][5].visible=false;
 {PlotDangerCacheScope scope(0);assert(!ai.AI_getAnyPlotDanger(city,2));}
 world[6][5].visible=true;
 {PlotDangerCacheScope scope(0);assert(ai.AI_getAnyPlotDanger(city,2));}
 world[6][5].areaID=1;
 {PlotDangerCacheScope scope(0);assert(!ai.AI_getAnyPlotDanger(city,2));}
 // Movement reachability is an independent cache mode.
 reset();city=&world[5][5];world[8][5].occupants.push_back(&enemy);
 {PlotDangerCacheScope scope(0);
  assert(!ai.AI_getAnyPlotDanger(city,4,true));
  assert(ai.AI_getAnyPlotDanger(city,4,false));
 }
 // Another player, inactive turn and simultaneous turns must never reuse answers.
 reset();city=&world[5][5];
 {PlotDangerCacheScope scope(0);
  assert(!ai.AI_getAnyPlotDanger(city,2));int n=city->scans;
  CvPlayerAI other(1);other.m_eID=1;
  assert(!other.AI_getAnyPlotDanger(city,2));assert(city->scans==n+1);
  ai.active=false;assert(!ai.AI_getAnyPlotDanger(city,2));assert(city->scans==n+2);ai.active=true;
 }
 GC.game.simultaneous=true;
 {PlotDangerCacheScope scope(0);
  int n=city->scans;assert(!ai.AI_getAnyPlotDanger(city,2));
  assert(!ai.AI_getAnyPlotDanger(city,2));assert(city->scans==n+2);
 }
 GC.game.simultaneous=false;
 // Same-owner read-only children share answers; other owners and disabled scopes stay isolated.
 {PlotDangerCacheScope parent(0);assert(!ai.AI_getAnyPlotDanger(city,2));
  unsigned int t=PlotDangerCacheScope::token();
  {PlotDangerCacheScope child(0);int n=city->scans;
   assert(PlotDangerCacheScope::token()==t);assert(otherToken()==t);
   assert(!ai.AI_getAnyPlotDanger(city,2));assert(city->scans==n);}

  {PlotDangerCacheScope child(1);assert(PlotDangerCacheScope::token()!=t);
   assert(!PlotDangerCacheScope::matches(0));}
  assert(PlotDangerCacheScope::token()==t);assert(PlotDangerCacheScope::matches(0));
  {PlotDangerCacheScope disabled(0,false);assert(!PlotDangerCacheScope::matches(0));}
  assert(PlotDangerCacheScope::token()==t);
 }
 assert(PlotDangerCacheScope::token()==0);
 // A turn transition inside nested searches must not resurrect a parent's
 // old safe answer after an enemy arrives, or its danger answer after departure.
 reset();city=&world[5][5];city->city=true;
 {PlotDangerCacheScope parent(0);
  assert(!ai.AI_getAnyPlotDanger(city,2));
  {PlotDangerCacheScope child(0);
   world[6][5].occupants.push_back(&enemy);
   PlotDangerCacheScope::invalidate();
   assert(ai.AI_getAnyPlotDanger(city,2));
  }
  assert(ai.AI_getAnyPlotDanger(city,2));
  {PlotDangerCacheScope disabled(0,false);
   world[6][5].occupants.clear();
   PlotDangerCacheScope::invalidate();
  }
  assert(!ai.AI_getAnyPlotDanger(city,2));
 }
 // An enemy on the first visited plot must stop the whole boolean scan.
 reset();city=&world[5][5];city->city=true;world[3][3].occupants.push_back(&enemy);
 {PlotDangerCacheScope disabled(0,false);
  areaReads=0;assert(ai.AI_getAnyPlotDangerReference(city,2));int before=areaReads;
  areaReads=0;assert(ai.AI_getAnyPlotDanger(city,2));assert(areaReads<before);
 }
 // Compare cached and uncached actual boolean evaluations over varied worlds.
 // This includes friendly defender cancellation, hostile borders, invisible
 // enemies, historical danger, terrain areas and differing movement ranges.
 unsigned int seed=12345;int comparisons=0,crossQueries=0;
 CvUnit units[8];
 for(int scenario=0;scenario<200;++scenario){
  reset();city=&world[5][5];city->city=(scenario%2)==0;
  for(int u=0;u<8;++u){
   seed=1664525U*seed+1013904223U;int px=2+(seed%7);
   seed=1664525U*seed+1013904223U;int py=2+(seed%7);
   units[u]=CvUnit((scenario+u)%2);units[u].moves=1+(u%3);
   units[u].invisible=(scenario+u)%7==0;
   units[u].attack=(scenario+u)%5!=0;
   world[px][py].occupants.push_back(&units[u]);
   if(u%3==0)world[px][py].owner=1;
   if(u%4==0)world[px][py].visible=false;
   if(u%5==0)world[px][py].areaID=1;
  }
  city->danger=(scenario%9==0)?21:0;
  bool expected[2][6];
  {PlotDangerCacheScope disabled(0,false);
   for(int moves=0;moves<2;++moves)for(int radius=0;radius<=5;++radius)
    expected[moves][radius]=ai.AI_getAnyPlotDangerReference(city,radius,moves!=0);
  }
  {PlotDangerCacheScope enabled(0);
   for(int pass=0;pass<4;++pass)for(int moves=0;moves<2;++moves)
    for(int radius=5;radius>=0;--radius){
     assert(expected[moves][radius]==ai.AI_getAnyPlotDanger(city,radius,moves!=0));
     ++comparisons;
    }
  }
  // Interleave different target plots in the same immutable world, including
  // nested same-owner searches and border-cache hints created by other plots.
  {PlotDangerCacheScope selection(0);
   for(int q=0;q<80;++q){
    seed=1664525U*seed+1013904223U;int px=2+(seed%7);
    seed=1664525U*seed+1013904223U;int py=2+(seed%7);
    CvPlot* target=&world[px][py];int radius=q%5;bool moves=(q&1)!=0;bool value;
    {PlotDangerCacheScope uncached(0,false);value=ai.AI_getAnyPlotDangerReference(target,radius,moves);}
    {PlotDangerCacheScope nested(0);assert(ai.AI_getAnyPlotDanger(target,radius,moves)==value);}
    ++crossQueries;
   }
  }
 }
 assert(crossQueries==16000);
 puts("PASS: 16000 interleaved target queries with shared nested scopes and cross-plot border hints");
 assert(comparisons==9600);
#ifdef _DEBUG
 assert(debugCalls>0);
#else
 assert(debugCalls==0);
#endif
 printf("PASS: %d cached/uncached actual evaluations in 200 varied worlds\n",comparisons);
 puts("PASS: actual danger code, safe-range hits, numeric isolation, visibility, area, movement modes, player/turn isolation and nested scopes");
}
'''.replace('METHODS', methods).replace('FUNCTIONS', '\n'.join((unit_check, any_danger, numeric, public_numeric, reference_any)))
out = ROOT/'Build/PlotDangerCacheRegression'
out.mkdir(parents=True, exist_ok=True)
(out/'danger.cpp').write_text(source, encoding='ascii')
(out/'other.cpp').write_text('''#include "PlotDangerCacheScope.h"
unsigned int otherToken(){return PlotDangerCacheScope::token();}
bool otherMatches(int p){return PlotDangerCacheScope::matches(p);}
''', encoding='ascii')
sdk = native_sdk()
deps = sdk.parent
env = dict(os.environ)
env['PATH'] = str(sdk/'bin')+os.pathsep+env['PATH']
subprocess.run([str(sdk/'bin/cl.exe'), '/nologo', '/O2', '/MD', '/EHsc',
    '/I'+str(sdk/'include'), '/I'+str(ROOT/'Sources'),
    '/I'+str(deps/'Boost-1.55.0/include'), '/Fedanger.exe', 'danger.cpp', 'other.cpp',
    '/link', '/LIBPATH:'+str(sdk/'lib')], cwd=out, env=env, check=True)
subprocess.run([str(out/'danger.exe')], cwd=out, env=env, check=True)
subprocess.run([str(sdk/'bin/cl.exe'), '/nologo', '/O2', '/MD', '/EHsc', '/DTEST_DEBUG_LOG',
    '/I'+str(sdk/'include'), '/I'+str(ROOT/'Sources'),
    '/I'+str(deps/'Boost-1.55.0/include'), '/Fedanger-debug.exe', 'danger.cpp', 'other.cpp',
    '/link', '/LIBPATH:'+str(sdk/'lib')], cwd=out, env=env, check=True)
subprocess.run([str(out/'danger-debug.exe')], cwd=out, env=env, check=True)
print('PASS: production accessors and call-site audit; cache is not serialized')
