"""Actual old/new grant paths: XML-only sharing, live traits/options/classes, flags and RNG."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

unit = (ROOT/'Sources/CvUnit.cpp').read_text(encoding='utf-8')
traits = (ROOT/'Sources/CvTraitInfo.cpp').read_text(encoding='utf-8')
globals_source = (ROOT/'Sources/CvGlobals.cpp').read_text(encoding='utf-8')
old = subprocess.check_output(['git','show','a6a6f2df59f43d22a3cccbc1e2ff91b1d72b55b3:Sources/CvUnit.cpp'],cwd=ROOT).decode('utf-8')
# XML variants may keep the same counts. Check the actual replacement/reload hooks.
assert 'cacheTraitFreePromotions' in function(globals_source,'void cvInternalGlobals::updateReplacements(')
assert 'cacheTraitFreePromotions' in function(globals_source,'void cvInternalGlobals::cacheFreeUnitCombatPromotions(')
assert 'm_traitFreePromotionCandidates.clear()' in function(globals_source,'void cvInternalGlobals::deleteInfoArrays(')
assert 'cacheFreeUnitCombatPromotions();' in function(globals_source,'void cvInternalGlobals::doPostLoadCaching(')

fixture = r'''
#include "PromotionTraversal.h"
#include <map>
#include <vector>
#include <cassert>
#include <cstdio>
#include <cstring>
#define PROFILE_EXTRA_FUNC()
typedef int PromotionTypes;typedef int TraitTypes;typedef int UnitCombatTypes;typedef int UnitTypes;typedef int GameOptionTypes;
const int NO_TRAIT=-1,NO_UNIT=-1,GAMEOPTION_LEADER_PURE_TRAITS=0,MODDERGAMEOPTION_STARSIGNS=0;
const int P=48,T=18,C=6,U=3;
unsigned randomState=47289917;unsigned rnd(unsigned n){randomState=randomState*1664525U+1013904223U;return(randomState>>8)%n;}
unsigned long oldProbes=0,newProbes=0;bool newArm=false;
struct Player {
 bool traits[T],unitFree[U][P],combatFree[C][P];
 Player(){std::memset(traits,0,sizeof(traits));std::memset(unitFree,0,sizeof(unitFree));std::memset(combatFree,0,sizeof(combatFree));}
 bool hasTrait(int t)const{assert(t>=0&&t<T);if(newArm)++newProbes;else ++oldProbes;return traits[t];}
 // Distinct enum overloads in production, distinguish through a wrapper below.
 bool unitGrant(int u,int p)const{return u>=0&&unitFree[u][p];}
 bool combatGrant(int c,int p)const{return combatFree[c][p];}
};
struct Runtime {
 Player players[2];bool options[4],starsigns;unsigned rng;
 Runtime():starsigns(false),rng(7789){std::memset(options,0,sizeof(options));}
}live;
struct Game {
 bool isOption(int o)const{return live.options[o];}
 bool getModderGameOption(int)const{return live.starsigns;}
};
struct CvTraitInfo {
 bool data[P][C],present[P],impure;bool*rows[P];bool**m_ppbFreePromotionUnitCombats;
 CvTraitInfo():impure(false),m_ppbFreePromotionUnitCombats(rows){std::memset(data,0,sizeof(data));std::memset(present,0,sizeof(present));for(int p=0;p<P;++p)rows[p]=NULL;}
 void row(int p,bool enabled){present[p]=enabled;rows[p]=enabled?data[p]:NULL;}
 bool isImpurePromotions()const{return impure;}
 const bool*getFreePromotionUnitCombatRow(int)const;
 bool isFreePromotionUnitCombats(int,int)const;
};
struct CvPromotionInfo {
 std::vector<int>on,off;int classToggle,traitToggle;bool deny;
 CvPromotionInfo():classToggle(-1),traitToggle(-1),deny(false){}
 int getNumOnGameOptions()const{return (int)on.size();}int getOnGameOption(int n)const{return on[n];}
 int getNumNotOnGameOptions()const{return (int)off.size();}int getNotOnGameOption(int n)const{return off[n];}
};
struct UnitInfo {bool free[P];UnitInfo(){std::memset(free,0,sizeof(free));}bool getFreePromotions(int p)const{return free[p];}};
struct Globals {
 Game game;CvTraitInfo traits[T];CvPromotionInfo promotions[P];UnitInfo units[U];int np,nt,nc;
 PromotionTraversal::TraitCandidates cached;
 Globals():np(P),nt(T),nc(C){}
 int getNumPromotionInfos()const{return np;}int getNumTraitInfos()const{return nt;}int getNumUnitCombatInfos()const{return nc;}
 const CvTraitInfo&getTraitInfo(int t)const{return traits[t];}
 const CvPromotionInfo&getPromotionInfo(int p)const{return promotions[p];}
 const Game&getGame()const{return game;}
 const std::vector<int>&getTraitFreePromotionCandidates(int p,int c)const{return PromotionTraversal::traitFreePromotionCandidates(cached,p,c);}
 void rebuild(){PromotionTraversal::cacheTraitFreePromotions(*this,cached,NO_TRAIT);}
}GC;
typedef Player CvPlayer;
#define GET_PLAYER(o) (live.players[o])
struct UnitCombatKeyedInfo {bool m_bHasUnitCombat;UnitCombatKeyedInfo(bool b=false):m_bHasUnitCombat(b){}};
struct CvUnit {
 int owner,type,map;UnitInfo*m_pUnitInfo;bool owned[P],fromTrait[P];int freeCount[P];
 std::map<int,UnitCombatKeyedInfo>m_unitCombatKeyedInfo;std::vector<int>trace;
 CvUnit():owner(0),type(0),map(0),m_pUnitInfo(&GC.units[0]){std::memset(owned,0,sizeof(owned));std::memset(fromTrait,0,sizeof(fromTrait));std::memset(freeCount,0,sizeof(freeCount));}
 int getOwner()const{return owner;}int getUnitType()const{return type;}
 bool isHasPromotion(int p)const{return owned[p];}bool isPromotionFromTrait(int p)const{return fromTrait[p];}
 void setHasPromotion(int p,bool value,bool free,bool dying=false,bool initial=false,bool trait=false){
  trace.push_back(p*64+value+2*free+4*dying+8*initial+16*trait);
  if(GC.promotions[p].deny&&value)return;
  owned[p]=value;freeCount[p]=value&&free;fromTrait[p]=value&&trait;
  int c=GC.promotions[p].classToggle;if(c>=0)m_unitCombatKeyedInfo[c].m_bHasUnitCombat=!m_unitCombatKeyedInfo[c].m_bHasUnitCombat;
  int t=GC.promotions[p].traitToggle;if(t>=0)live.players[owner].traits[t]=!live.players[owner].traits[t];
 }
 void checkFreetoCombatClass(){trace.push_back(900001);}
 void doStarsign(){live.rng=live.rng*1103515245U+12345U;trace.push_back(910000+(live.rng>>8)%49);}
 void legacy(int,bool,int);void updated(int,bool,int);
 void legacyAll(bool,int);void updatedAll(bool,int);
};
'''
# Production enum overloads become separate stub methods; leave control flow intact.
def grant_body(body):
    return body.replace('pPlayer.isFreePromotion(getUnitType(), ePromotion)', 'pPlayer.unitGrant(getUnitType(), ePromotion)').replace('pPlayer.isFreePromotion(it->first, ePromotion)', 'pPlayer.combatGrant(it->first, ePromotion)')
fixture += function(traits,'const bool* CvTraitInfo::getFreePromotionUnitCombatRow(')+'\n'
fixture += function(traits,'bool CvTraitInfo::isFreePromotionUnitCombats(')+'\n'
for text,name in [(old,'legacy'),(unit,'updated')]:
    body=function(text,'void CvUnit::setFreePromotion(').replace('CvUnit::setFreePromotion','CvUnit::'+name)
    fixture += grant_body(body)+'\n'
    body=function(text,'void CvUnit::doSetFreePromotions(').replace('CvUnit::doSetFreePromotions','CvUnit::'+name+'All').replace('setFreePromotion(',name+'(')
    fixture += body+'\n'
fixture += r'''
bool sameRuntime(const Runtime&a,const Runtime&b){return std::memcmp(a.options,b.options,sizeof(a.options))==0&&a.starsigns==b.starsigns&&a.rng==b.rng&&std::memcmp(a.players,b.players,sizeof(a.players))==0;}
void equal(const CvUnit&a,const CvUnit&b){assert(a.trace==b.trace);assert(std::memcmp(a.owned,b.owned,sizeof(a.owned))==0);assert(std::memcmp(a.fromTrait,b.fromTrait,sizeof(a.fromTrait))==0);assert(std::memcmp(a.freeCount,b.freeCount,sizeof(a.freeCount))==0);assert(a.m_unitCombatKeyedInfo.size()==b.m_unitCombatKeyedInfo.size());std::map<int,UnitCombatKeyedInfo>::const_iterator x=a.m_unitCombatKeyedInfo.begin(),y=b.m_unitCombatKeyedInfo.begin();for(;x!=a.m_unitCombatKeyedInfo.end();++x,++y)assert(x->first==y->first&&x->second.m_bHasUnitCombat==y->second.m_bHasUnitCombat);}
void compare(CvUnit initial,bool adding,int trait){
 Runtime start=live;CvUnit a=initial,b=initial;newArm=false;a.legacyAll(adding,trait);Runtime expected=live;
 live=start;newArm=true;b.updatedAll(adding,trait);equal(a,b);assert(sameRuntime(live,expected));newArm=false;
}
int main(){long comparisons=0,pairs=0;
 for(int run=0;run<12000;++run){
  GC.np=1+rnd(P);GC.nt=1+rnd(T);GC.nc=1+rnd(C);
  for(int t=0;t<T;++t){CvTraitInfo&info=GC.traits[t];info.m_ppbFreePromotionUnitCombats=(run+t)%7?info.rows:NULL;info.impure=rnd(3)==0;std::memset(info.data,0,sizeof(info.data));for(int p=0;p<P;++p){info.row(p,t<GC.nt&&p<GC.np&&rnd(5)==0);if(info.present[p])for(int c=0;c<GC.nc;++c)info.data[p][c]=rnd(5)==0;}}
  for(int p=0;p<P;++p){GC.promotions[p]=CvPromotionInfo();if(rnd(8)==0)GC.promotions[p].on.push_back(rnd(4));if(rnd(8)==0)GC.promotions[p].off.push_back(rnd(4));GC.promotions[p].deny=rnd(13)==0;GC.promotions[p].classToggle=rnd(8)?-1:int(rnd(GC.nc));GC.promotions[p].traitToggle=rnd(11)?-1:int(rnd(GC.nt));}
  live=Runtime();live.starsigns=run%3==0;live.rng=run+71;for(int o=0;o<4;++o)live.options[o]=rnd(2)!=0;
  for(int u=0;u<U;++u)for(int p=0;p<P;++p)GC.units[u].free[p]=rnd(50)==0;
  for(int o=0;o<2;++o){for(int t=0;t<T;++t)live.players[o].traits[t]=rnd(6)==0;for(int u=0;u<U;++u)for(int p=0;p<P;++p)live.players[o].unitFree[u][p]=rnd(70)==0;for(int c=0;c<C;++c)for(int p=0;p<P;++p)live.players[o].combatFree[c][p]=rnd(70)==0;}
  // Cache raw sources even when Pure Traits is currently on.
  live.options[0]=true;GC.rebuild();
  for(int p=0;p<GC.np;++p)for(int c=0;c<GC.nc;++c){std::vector<int>want;for(int t=GC.nt-1;t>=0;--t)if(GC.traits[t].m_ppbFreePromotionUnitCombats&&GC.traits[t].rows[p]&&GC.traits[t].data[p][c])want.push_back(t);assert(want==GC.getTraitFreePromotionCandidates(p,c));++pairs;}
  assert(GC.getTraitFreePromotionCandidates(-1,0).empty());assert(GC.getTraitFreePromotionCandidates(GC.np,0).empty());assert(GC.getTraitFreePromotionCandidates(0,-1).empty());assert(GC.getTraitFreePromotionCandidates(0,GC.nc).empty());
  for(int mode=0;mode<4;++mode){
   live.options[0]=mode&1;CvUnit u;u.owner=mode&1;u.type=run%4==0?NO_UNIT:int(rnd(U));u.map=mode%2;u.m_pUnitInfo=&GC.units[u.type==NO_UNIT?0:u.type];
   for(int c=0;c<GC.nc;++c)if(rnd(3)!=0)u.m_unitCombatKeyedInfo[c]=UnitCombatKeyedInfo(rnd(3)!=0);
   for(int p=0;p<GC.np;++p){u.owned[p]=rnd(5)==0;u.fromTrait[p]=u.owned[p]&&rnd(2);u.freeCount[p]=u.owned[p]&&rnd(2);}
   compare(u,true,NO_TRAIT);compare(u,false,NO_TRAIT);compare(u,true,rnd(GC.nt));compare(u,false,rnd(GC.nt));comparisons+=4;
  }
  // Replacement with unchanged definition counts must replace, not append.
  for(int t=0;t<GC.nt;++t){std::memset(GC.traits[t].data,0,sizeof(GC.traits[t].data));}
  GC.rebuild();for(int p=0;p<GC.np;++p)for(int c=0;c<GC.nc;++c)assert(GC.getTraitFreePromotionCandidates(p,c).empty());
 }
 // One source list is reused by many equivalent units, while grants stay live.
 GC.np=P;GC.nt=T;GC.nc=C;for(int t=0;t<T;++t)for(int p=0;p<P;++p)GC.traits[t].row(p,false);
 GC.traits[T-1].m_ppbFreePromotionUnitCombats=GC.traits[T-1].rows;GC.traits[T-1].row(3,true);GC.traits[T-1].data[3][2]=true;GC.traits[T-1].impure=true;
 GC.rebuild();const std::vector<int>*shared=&GC.getTraitFreePromotionCandidates(3,2);
 assert(shared->size()==1&&shared->front()==T-1);
 for(int n=0;n<2000;++n){assert(shared==&GC.getTraitFreePromotionCandidates(3,2));live.players[n%2].traits[T-1]=n%3==0;live.options[0]=n&1;CvUnit u;u.owner=n%2;u.map=n%2;u.m_unitCombatKeyedInfo[2]=UnitCombatKeyedInfo(true);compare(u,true,NO_TRAIT);++comparisons;}
 GC.cached.clear();assert(GC.getTraitFreePromotionCandidates(3,2).empty());GC.np=0;GC.nt=0;GC.nc=0;GC.rebuild();assert(GC.cached.empty());
 assert(newProbes<oldProbes);
 printf("PASS %ld actual old/new free-promotion passes; %ld exact sparse source lists; traits/options changed after cache build, explicit and removed traits, live combat-class mutations, grant/source flags, callbacks, starsign RNG, two owners/maps, XML replacement/reload and empty definitions. Trait probes %lu -> %lu.\n",comparisons,pairs,oldProbes,newProbes);
}
'''
compile_and_run(fixture,'trait_free_promotion_candidates')
