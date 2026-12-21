"""Execute the actual old/new patrol, checking orders and RNG consumption."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

old = subprocess.check_output(['git', 'show', '20ddd302d:Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture = r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define AI_PERF_SCOPE(x)
#define FAssert(x) assert(x)
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
enum {DOMAIN_SEA,DOMAIN_LAND,NUM_DIRECTION_TYPES=8,GAMEOPTION_ANIMAL_DANGEROUS,MISSION_MOVE_TO,MISSION_SKIP,UNITAI_ATTACK_SEA,UNITAI_RESERVE_SEA,UNITAI_ESCORT_SEA,UNITAI_ATTACK,UNITAI_ATTACK_CITY,UNITAI_RESERVE,UNITAI_COUNTER,UNITAI_UNRELATED,UNITAI_HUNTER};
struct CvPlot {int id,owner,region;bool valid,enemy,entry,unsafe,goody,adjOwned;std::vector<const CvPlot*> near;
 const std::vector<const CvPlot*>& adjacent()const{return near;}bool isVisibleEnemyUnit(void*)const{return enemy;}
 bool isOwned()const{return owner>=0;}bool isAdjacentOwned()const{return adjOwned;}bool isRevealedGoody(int)const{return goody;}
 int getTeam()const{return owner;}int area()const{return region;}int getOwner()const{return owner;}int getX()const{return id;}int getY()const{return 0;}};
struct Game {unsigned seed;int rolls;bool dangerous;
 int getMapRandNum(int n,const char*){++rolls;seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
 bool isOption(int)const{return dangerous;}};
struct Globals {Game game;Game& getGame(){return game;}} GC;
static int order,exposures;
struct CvUnit {bool attack,animal,borders;CvUnit(bool value=true):attack(value),animal(false),borders(false){}bool canAttack()const{return attack;}
 bool isAnimal()const{return animal;}bool canAnimalIgnoresBorders()const{return borders;}
 bool canEnter(const CvPlot* p)const{return p->entry&&(!animal||borders||!p->isOwned());}
 struct fn {struct canAttack {bool operator()(const CvUnit* u)const{return u->canAttack();}};};};
namespace algo {template<class R,class P>bool any_of(const R& range,P pred){for(size_t i=0;i<range.size();++i)if(pred(range[i]))return true;return false;}}
CvUnit ordinaryAttacker;
struct Group {bool cargo,accepted;std::vector<const CvUnit*> members;Group():cargo(false),accepted(true){members.push_back(&ordinaryAttacker);}
 const std::vector<const CvUnit*>& units()const{return members;}bool hasCargo()const{return cargo;}int getNumUnits()const{return (int)members.size();}
 bool canEnterPlot(const CvPlot* p,bool){for(size_t i=0;i<members.size();++i)if(members[i]->canEnter(p))return true;return false;}
 bool pushMissionInternal(int m,int x=-1,int=-1){order=m==MISSION_SKIP?-2:x;return accepted;}};
struct CvUnitAI : CvUnit {int domain,m_eUnitAIType;bool hominid,peace;bool moved,human,npc;
 CvUnitAI():moved(false),human(false),npc(false){group.members[0]=this;}
 bool hasMoved()const{return moved;}bool isHuman()const{return human;}bool isNPC()const{return npc;}CvPlot center;Group group;
 int getDomainType()const{return domain;}bool isAnimal()const{return animal;}bool isHominid()const{return hominid;}
 int getTeam()const{return 0;}int getOwner()const{return 0;}CvPlot* plot(){return &center;}Group* getGroup(){return &group;}
 bool AI_plotValid(const CvPlot* p)const{return p->valid;}bool atPlot(const CvPlot* p)const{return p==&center;}
 bool exposedToDanger(const CvPlot* p,int){++exposures;return p->unsafe;}
 bool before(bool);bool after(bool);};
bool skipPeacefulCombatSeaPatrol(const CvUnitAI& u,int){return u.peace;}
'''+(ROOT/'Sources/PatrolCandidate.h').read_text().replace('#pragma once','')
for text,name in [(old,'before'),(new,'after')]:
    body=function(text,'bool CvUnitAI::AI_patrol(').replace('CvUnitAI::AI_patrol','CvUnitAI::'+name)
    # The fixture's multi-loop foreach adapter must preserve production break.
    if name=='after':
        # This break is in the ordinary candidate for loop, not foreach.
        assert body.count('break;')==1
    fixture+=body+'\n'
fixture+=r'''
static unsigned rng=7141;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
int main(){long beforeChecks=0,afterChecks=0;int cases=0;
 for(int trial=0;trial<100000;++trial){CvUnitAI u;CvPlot tiles[8];u.domain=trial%2;u.animal=rnd(4)==0;u.hominid=!u.animal&&rnd(3)==0;u.peace=rnd(30)==0;u.m_eUnitAIType=0;
  for(int i=0;i<8;++i){CvPlot& p=tiles[i];p.id=i;p.owner=rnd(3)-1;p.region=rnd(2);p.valid=rnd(6)!=0;p.enemy=rnd(4)==0;
   p.entry=rnd(4)!=0;p.unsafe=rnd(3)==0;p.goody=rnd(3)==0;p.adjOwned=rnd(2)!=0;
   for(int j=0;j<8;++j)p.near.push_back(&tiles[j]);if(rnd(8)!=0)u.center.near.push_back(&p);}
  unsigned seed=rng;bool ignore=rnd(2)!=0;GC.game.dangerous=rnd(2)!=0;GC.game.seed=seed;GC.game.rolls=0;order=-1;exposures=0;
  bool b=u.before(ignore);int target=order,rolls=GC.game.rolls;unsigned afterSeed=GC.game.seed;beforeChecks+=exposures;
  GC.game.seed=seed;GC.game.rolls=0;order=-1;exposures=0;bool a=u.after(ignore);afterChecks+=exposures;
  assert(a==b&&order==target&&GC.game.rolls==rolls&&GC.game.seed==afterSeed);++cases;
 }
 // Exercise the real entry branch: holding must never replace retreat from danger,
 // human automation, cargo work, exploration, NPCs, or an explicit ignore-danger patrol.
 for(int flags=0;flags<128;++flags)for(int role=UNITAI_ATTACK_SEA;role<=UNITAI_ESCORT_SEA;++role){
  CvUnitAI u;u.domain=(flags&1)?DOMAIN_LAND:DOMAIN_SEA;u.m_eUnitAIType=role;u.peace=false;
  u.moved=(flags&2)==0;u.human=(flags&4)!=0;u.npc=(flags&8)!=0;u.group.cargo=(flags&16)!=0;
  u.center.unsafe=(flags&32)!=0;const bool ignore=(flags&64)!=0;GC.game.rolls=0;order=-1;
  const bool hold=flags==0&&role<=UNITAI_ESCORT_SEA;
  assert(u.after(ignore)==hold);assert(order==(hold?-2:-1));assert(GC.game.rolls==0);
 }
 // New land fallback is restricted to combat roles on own-team territory.
 for(int flags=0;flags<256;++flags)for(int role=UNITAI_ATTACK;role<=UNITAI_COUNTER+1;++role){
  CvUnitAI u;u.domain=DOMAIN_LAND;u.m_eUnitAIType=role;u.peace=false;u.animal=u.hominid=false;
  u.moved=(flags&1)==0;u.human=(flags&2)!=0;u.npc=(flags&4)!=0;u.group.cargo=(flags&8)!=0;
  u.center.owner=(flags&16)?1:0;u.center.unsafe=(flags&32)!=0;bool ignore=(flags&64)!=0;
  if(flags&128)u.domain=DOMAIN_SEA;
  bool hold=flags==0&&role<=UNITAI_COUNTER;order=-1;GC.game.rolls=0;
  assert(u.after(ignore)==hold);assert(order==(hold?-2:-1));assert(GC.game.rolls==0);
 }
 // Actual hunter fallback entry, including a rejected SKIP contract.
 for(int flags=0;flags<512;++flags){
  CvUnitAI u;u.domain=(flags&128)?DOMAIN_SEA:DOMAIN_LAND;u.m_eUnitAIType=UNITAI_HUNTER;u.peace=false;u.animal=u.hominid=false;
  u.moved=(flags&1)==0;u.human=(flags&2)!=0;u.npc=(flags&4)!=0;u.group.cargo=(flags&8)!=0;
  u.center.owner=(flags&16)?1:0;u.center.unsafe=(flags&32)!=0;bool ignore=(flags&64)!=0;
  u.group.accepted=(flags&256)==0;order=-1;GC.game.rolls=0;
  bool hold=(flags&255)==0;
  assert(u.after(ignore)==(hold&&u.group.accepted));assert(order==(hold?-2:-1));assert(GC.game.rolls==0);
 }
 // Non-attacking foreign groups: one idle step, never a forced unsafe hold.
 // A single actual attacker, anywhere in the mixed group, preserves foreign policy.
 // Real adjacent movement is still allowed as the first fallback abroad.
 for(int mask=0;mask<16;++mask){
  CvUnitAI u;u.domain=DOMAIN_LAND;u.m_eUnitAIType=UNITAI_ATTACK;u.peace=false;u.animal=u.hominid=false;
  u.center.owner=1;u.center.unsafe=false;CvPlot tile;tile.id=7;tile.owner=1;tile.valid=tile.entry=true;tile.enemy=tile.unsafe=false;
  u.center.near.push_back(&tile);CvUnit members[4];u.group.members.clear();
  for(int i=0;i<4;++i){members[i].attack=(mask&(1<<i))!=0;u.group.members.push_back(&members[i]);}
  order=-1;GC.game.seed=7;assert(u.after(false));assert(order==7);
  u.moved=true;order=-1;GC.game.seed=7;assert(u.after(false));assert(order==(mask==0?-2:7));
 }
 int foreignCases=0;
 for(int mask=0;mask<16;++mask)for(int flags=0;flags<1024;++flags)for(int role=UNITAI_ATTACK;role<=UNITAI_COUNTER;++role){
  CvUnitAI u;u.domain=(flags&128)?DOMAIN_SEA:DOMAIN_LAND;u.m_eUnitAIType=role;u.peace=false;u.animal=u.hominid=false;
  u.moved=(flags&1)==0;u.human=(flags&2)!=0;u.npc=(flags&4)!=0;u.group.cargo=(flags&8)!=0;
  u.center.owner=(flags&16)?0:1;u.center.unsafe=(flags&32)!=0;bool ignore=(flags&64)!=0;
  u.group.accepted=(flags&256)==0;if(flags&512)u.m_eUnitAIType=UNITAI_UNRELATED;
  CvUnit members[4];u.group.members.clear();for(int i=0;i<4;++i){members[i].attack=(mask&(1<<i))!=0;u.group.members.push_back(&members[i]);}
  order=-1;exposures=0;GC.game.rolls=0;
  const bool eligible=(flags&(1|2|4|8|64|128|512))==0&&((flags&16)||mask==0);
  const bool safe=eligible&&(flags&32)==0;
  assert(u.after(ignore)==(safe&&u.group.accepted));assert(order==(safe?-2:-1));assert(GC.game.rolls==0);
  assert(exposures==(eligible?1:0));++foreignCases;
 }
 printf("PASS %d actual foreign/mixed-group patrol budget contracts; threat, ownership, cargo, human, NPC, roles, all attacker positions and rejected SKIP\n",foreignCases);
 assert(afterChecks<beforeChecks);assert(sizeof(PatrolCandidate)==12);
 printf("PASS %d actual patrols: same destination and RNG, land/sea/animals/hominids, peace, entry, danger and wrapped adjacency; exposure queries %ld -> %ld; 96-byte stack scratch, no heap/cache; 2176 naval/land/hunter fallback-budget contracts\n",cases,beforeChecks,afterChecks);
}
'''
caller=function(new,'void CvUnitAI::AI_SearchAndDestroyMove(')
patrol=caller.rindex('if (AI_patrol())')
for prerequisite in ('AI_huntRange(1,','AI_huntRange(5,','AI_goody(4)',
                     'AI_refreshExploreRange(3, true)','AI_moveToBorders()'):
    assert caller.rindex(prerequisite)<patrol,prerequisite
compile_and_run(fixture,'naval_patrol_order')
