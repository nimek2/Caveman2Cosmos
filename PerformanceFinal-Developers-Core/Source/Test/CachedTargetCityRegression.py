"""Cached target hints must obey the exhaustive selector's live eligibility."""
from NativeRegression import ROOT, function, compile_and_run
text=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
method=function(text,'bool CvUnitAI::AI_isCachedTargetCityValid(')
selector=function(text,'CvCity* CvUnitAI::AI_pickTargetCity(')
cache=selector[:selector.index('CvReachablePlotSet plotSet')]
assert cache.index('AI_isCachedTargetCityValid(possibleTargetCity, bHuntBarbs)')<cache.index('ReadOnlyUnitPathFilter::path(this,itr->first')
assert '!bBoundAssault && itr != cachedTargets->end()' in cache
assert 'ContractTravel::mayArrive(this, pLoopCity->plot(), iPathLimit)' in selector
fixture=r'''
#include <cassert>
#include <cstdio>
enum{DOMAIN_LAND,DOMAIN_SEA,MAX_PC_PLAYERS=4};
struct Area{}areas[2];
struct CvPlot{int region;bool revealed,current,permitted;bool isRevealed(int,bool)const{return revealed;}};
struct CvCity{int owner,team,region;CvPlot tile;int getOwner()const{return owner;}int getTeam()const{return team;}
 const CvPlot* plot()const{return &tile;}const Area* area()const{return &areas[region];}};
struct Player{bool alive;bool isAlive()const{return alive;}}players[8];
#define GET_PLAYER(x) players[x]
bool enemy[8];bool isPotentialEnemy(int,int t){return enemy[t];}
struct CvUnitAI{int domain;int getDomainType()const{return domain;}int getTeam()const{return 0;}
 const Area* area()const{return &areas[0];}bool atPlot(const CvPlot* p)const{return p->current;}
 bool AI_potentialEnemy(int,const CvPlot* p){return p->permitted;}
 bool AI_isCachedTargetCityValid(const CvCity*,bool);};
namespace UnitTravelConnectivity {
 bool landUnitCanReach(const CvUnitAI*,const CvPlot* p,bool){return p->region==0;}
}
METHOD
int main(){CvUnitAI u;int cases=0;
 assert(!u.AI_isCachedTargetCityValid(NULL,false));
 for(int mask=0;mask<256;++mask)for(int domain=0;domain<2;++domain)for(int hunt=0;hunt<2;++hunt){
  CvCity c;c.owner=(mask&1)?5:1;c.team=c.owner;c.region=c.tile.region=(mask&2)?1:0;
  players[c.owner].alive=(mask&4)==0;enemy[c.team]=(mask&8)==0;c.tile.revealed=(mask&16)==0;
  c.tile.current=(mask&32)!=0;c.tile.permitted=(mask&64)==0;u.domain=domain;
  // Independent form of the full candidate selector's admission conditions.
  bool expected=players[c.owner].alive&&(hunt||c.owner<4)&&enemy[c.team]&&c.tile.revealed&&!c.tile.current;
  if(domain==DOMAIN_LAND)expected=expected&&c.region==0&&c.tile.permitted;
  assert(u.AI_isCachedTargetCityValid(&c,hunt!=0)==expected);++cases;
 }
 // A formerly hostile city in the shared hint list must cease being a target
 // immediately upon capture/friendly diplomacy, without relying on turn reset.
 CvCity c;c.owner=c.team=1;c.region=c.tile.region=0;c.tile.revealed=c.tile.permitted=true;c.tile.current=false;
 players[1].alive=true;enemy[1]=true;u.domain=DOMAIN_LAND;assert(u.AI_isCachedTargetCityValid(&c,false));
 enemy[1]=false;assert(!u.AI_isCachedTargetCityValid(&c,false));
 c.tile.revealed=false;enemy[1]=true;assert(!u.AI_isCachedTargetCityValid(&c,false));
 printf("PASS %d actual cached target eligibility cases: captured/friendly, dead owner, razed/null, unrevealed, NPC hunt policy, own plot, area and passage; no persistent data\n",cases);
}
'''.replace('METHOD',method)
compile_and_run(fixture,'cached_target_city')
