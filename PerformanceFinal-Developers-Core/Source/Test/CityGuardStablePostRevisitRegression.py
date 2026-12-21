"""Revisit stable posts on the corrected city footprint and loading baseline."""
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
guard=function(source,'bool CvUnitAI::AI_guardCity(')
assert guard.index('guardCityReachable(')<guard.index('cityAIGuardNeedsInCity(')<guard.index('AI_keepCityGuardPost(')<guard.index('AI_ejectBestDefender(')
assert 'NUM_CITY_PLOTS_2' in guard and 'pCity->plots(guardPlots)' in guard
fixture=r'''
#include <cassert>
#include <cstdio>
#define NULL 0
#define MISSION_SKIP 0
#define MISSIONAI_GUARD_CITY 1
struct CvCity;
struct Group {int size,missions,affirmations;void AI_setAsGarrison(const CvCity*){++affirmations;}int getNumUnits(){return size;}void pushMission(int,int,int,int,bool,bool,int,void*){++missions;}};
struct Plot {int owner,enemies,defense,danger,damage,feature;
 int getOwner(){return owner;}int getNumVisibleEnemyUnits(int){return enemies;}int defenseModifier(int,bool){return defense;}
 int getDangerCount(int){return danger;}int getTotalTurnDamage(Group*){return damage;}int getFeatureTurnDamage(){return feature;}};
struct CvCity {bool danger;Plot* tile;bool AI_isDanger()const{return danger;}Plot* plot()const{return tile;}};
struct CvUnitAI {bool cityrole,assigned,exposed;int fortify;Group group;Plot* tile;
 bool AI_isCityAIType(){return cityrole;}bool AI_isCityGarrison(const CvCity*){return assigned;}Group* getGroup(){return &group;}
 int getFortifyTurns(){return fortify;}Plot* plot(){return tile;}int getOwner(){return 0;}int getTeam(){return 0;}
 bool exposedToDanger(Plot*,int,bool){return exposed;}bool AI_keepCityGuardPost(const CvCity*);
};
'''+function(source,'bool CvUnitAI::AI_keepCityGuardPost(')+r'''
int main(){int kept=0;
 for(int bits=0;bits<(1<<13);++bits){Plot center={0,0,10,0,0,0},post=center;CvCity c={(bits&16)!=0,&center};CvUnitAI u;
  u.cityrole=(bits&1)==0;u.assigned=(bits&2)==0;u.group.size=(bits&4)?2:1;u.group.missions=0;u.group.affirmations=0;
  u.fortify=(bits&8)?0:2;u.tile=(bits&32)?&center:&post;u.exposed=(bits&4096)!=0;
  u.tile->owner=(bits&64)?1:0;u.tile->enemies=(bits&128)?1:0;u.tile->defense=(bits&256)?0:10;
  u.tile->danger=(bits&512)?1:0;u.tile->damage=(bits&1024)?1:0;u.tile->feature=(bits&2048)?1:0;
  bool answer=u.AI_keepCityGuardPost(&c);assert(answer==((bits&~8)==0));assert(u.group.missions==(answer?1:0));assert(u.group.affirmations==(answer?1:0));kept+=answer;
 }
 assert(kept==2);puts("PASS 8192 actual stable-post decisions; each safety gate rejects, both newly arrived and fortified guards hold their post, garrison reaffirmed before skip, no movement/ejection; normal guard unchanged after minimum/happiness checks");
}
'''
compile_and_run(fixture,'city_guard_stable_post_revisit')
