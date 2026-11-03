from NativeRegression import ROOT,function,compile_and_run
import subprocess,re
new=(ROOT/'Sources/CvSelectionGroupAI.cpp').read_text(encoding='latin1')
old=subprocess.check_output(['git','show','6f85f2c6b:Sources/CvSelectionGroupAI.cpp'],cwd=ROOT).decode('latin1')
source=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <map>
#include <set>
#include <algorithm>
#include "AttackSelectionStrengthCache.h"
#define PROFILE_FUNC()
#define PROFILE(x)
#define PATH_OPP_ELEMENT(x)
#define FAssert(x) assert(x)
#define FAssertMsg(x,y) assert(x)
#define AI_PERF_SCOPE(x)
#define AI_PERF_COUNT(x,y)
namespace StackPromotions {struct EvaluationScope{EvaluationScope(bool){}};}
namespace MoveCheck{typedef int flags;enum{None=0,Attack=1,DeclareWar=2,CheckForBest=4,Assassinate=8,Suprise=16};}
enum{DOMAIN_AIR=1,DOMAIN_LAND=0};typedef int UnitCombatTypes;
struct UnitCombatKeyedInfo{int m_iExtraUnitCombatModifier;};
unsigned long modifierReads=0;
enum{COMBAT_COUNT=64};
struct CvUnitInfo{int modifiers[COMBAT_COUNT];int getUnitCombatModifier(int i)const{++modifierReads;return modifiers[i];}};
struct Globals{int getNumUnitCombatInfos()const{return COMBAT_COUNT;}}GC;
struct CvPlot;struct CvUnit;unsigned long strengthCalls=0;
struct CvUnit{
 int id,hp,realHP,strength,first,odds,domain,collateral,targets;bool dead,air,attack,blitz,made,attacked,movable,entry,commandFlag,commodoreFlag;
 CvUnit*commander;CvUnit*commodore;std::map<int,UnitCombatKeyedInfo>mods;CvUnitInfo info;const CvUnitInfo&getUnitInfo()const{return info;}
 int getID()const{return id;}bool isDead()const{return dead;}int getHP()const{return hp;}
 int currEffectiveStr(const CvPlot*,const CvUnit*)const{++strengthCalls;return strength*hp/100;}
 int getCombatFirstStrikes()const{return first;}bool isCommander()const{return commandFlag;}bool isCommodore()const{return commodoreFlag;}
 const CvUnit*getCommander()const{return commander;}const CvUnit*getCommodore()const{return commodore;}
 const std::map<int,UnitCombatKeyedInfo>&getUnitCombatKeyedInfo()const{return mods;}
 int getDomainType()const{return domain;}bool canAirAttack()const{return air;}bool canAttack()const{return attack;}
 bool isBlitz()const{return blitz;}bool isMadeAttack()const{return made;}bool AI_getHasAttacked()const{return attacked;}
 bool canMove()const{return movable;}bool canEnterPlot(const CvPlot*,int,CvUnit**defender)const;
 int AI_attackOddsAtPlot(const CvPlot*,CvUnit*){hp=realHP;return odds;}
 int AI_attackOdds(const CvPlot*,bool,CvUnit**defender=0,bool=false);
 int collateralDamage()const{return collateral;}int collateralDamageMaxUnits()const{return targets;}
};
CvUnit enemy;
typedef CvUnit CvUnitAI;
struct CvPlot{int defenders;int getNumVisiblePotentialEnemyDefenders(CvUnit*)const{return defenders;}};
bool CvUnit::canEnterPlot(const CvPlot*,int,CvUnit**d)const{*d=(id%3)?&enemy:0;return entry;}
int CvUnit::AI_attackOdds(const CvPlot*,bool,CvUnit**d,bool){hp=realHP;if(d){*d=&enemy;hp=std::max(0,hp-13);attacked=true;}return odds;}
struct CvSelectionGroupAI{
 bool human;std::vector<CvUnit*>members;const std::vector<CvUnit*>&units()const{return members;}int getNumUnits()const{return members.size();}bool isHuman()const{return human;}
 CvUnit*legacy(const CvPlot*,bool,int&,bool,CvUnit**,bool,bool,bool,const std::set<int>&)const;
 CvUnit*optimized(const CvPlot*,bool,int&,bool,CvUnit**,bool,bool,bool,const std::set<int>&)const;
};
'''
source+=function(old,'static bool isClearlySuperior(').replace('isClearlySuperior','legacySuperior')+'\n'
source+=function(new,'static int attackComparisonModifiers(')+'\n'
source+=function(new,'static bool isClearlySuperior(')+'\n'
source+=function(old,'CvUnit* CvSelectionGroupAI::AI_getBestGroupAttacker(').replace('AI_getBestGroupAttacker','legacy').replace('isClearlySuperior','legacySuperior')+'\n'
source+=function(new,'CvUnit* CvSelectionGroupAI::AI_getBestGroupAttacker(').replace('AI_getBestGroupAttacker','optimized')+'\n'
source+=r'''
unsigned seed=951473;unsigned rnd(unsigned n){seed=1664525*seed+1013904223;return(seed>>8)%n;}
int main(){unsigned long legacyReads=0,optimizedReads=0,legacyCalls=0,optimizedCalls=0;int comparisons=0;
 for(int trial=0;trial<30000;++trial){
  const int count=1+rnd(200);std::vector<CvUnit>a(count),b;CvSelectionGroupAI ga,gb;ga.human=gb.human=rnd(2)!=0;
  for(int i=0;i<count;++i){CvUnit&u=a[i];u.id=i;u.hp=1+rnd(100);u.realHP=1+rnd(100);u.strength=1+rnd(1000);u.first=rnd(8);u.odds=1+rnd(100);u.domain=rnd(2);u.collateral=rnd(100);u.targets=rnd(15);u.dead=rnd(7)==0;u.air=rnd(3)!=0;u.attack=rnd(3)!=0;u.blitz=rnd(2)!=0;u.made=rnd(3)==0;u.attacked=rnd(4)==0;u.movable=rnd(3)!=0;u.entry=rnd(3)!=0;u.commander=u.commodore=0;for(int j=0;j<3;++j)u.mods[j].m_iExtraUnitCombatModifier=(int)rnd(101)-50;}
  for(int i=0;i<count;++i)for(int j=0;j<COMBAT_COUNT;++j)a[i].info.modifiers[j]=(int)rnd(101)-50;
  for(int i=0;i<count;++i){a[i].commandFlag=rnd(7)==0;a[i].commodoreFlag=rnd(7)==0;a[i].commander=rnd(3)==0?&a[rnd(count)]:0;a[i].commodore=rnd(3)==0?&a[rnd(count)]:0;}
  b=a;for(int i=0;i<count;++i){if(a[i].commander)b[i].commander=&b[a[i].commander->id];if(a[i].commodore)b[i].commodore=&b[a[i].commodore->id];ga.members.push_back(&a[i]);gb.members.push_back(&b[i]);}
  CvPlot plot;plot.defenders=rnd(25);std::set<int>ignore;for(int i=0;i<count/7;++i)ignore.insert(rnd(count));
  const bool potential=rnd(2)!=0,force=rnd(2)!=0,assassin=rnd(2)!=0,surprise=rnd(2)!=0,ignoreMade=rnd(2)!=0;int oa=-1,ob=-1;CvUnit*da=0,*db=0;
  strengthCalls=modifierReads=0;CvUnit*ua=ga.legacy(&plot,potential,oa,force,&da,assassin,surprise,ignoreMade,ignore);legacyCalls+=strengthCalls;legacyReads+=modifierReads;
  strengthCalls=modifierReads=0;CvUnit*ub=gb.optimized(&plot,potential,ob,force,&db,assassin,surprise,ignoreMade,ignore);optimizedCalls+=strengthCalls;optimizedReads+=modifierReads;
  assert((ua?ua->id:-1)==(ub?ub->id:-1)&&oa==ob&&da==db);
  for(int i=0;i<count;++i)assert(a[i].hp==b[i].hp&&a[i].attacked==b[i].attacked);++comparisons;
 }
 // Membership, promotions and HP changes between scans cannot reuse old values.
 CvPlot p;CvUnit u;u.hp=100;u.strength=900;AttackSelectionStrengthCache<CvUnit,CvPlot> c(&p,true);
 assert(c.get(&u)==900&&c.get(&u)==900&&c.hits()==1);u.hp=40;assert(c.get(&u)==360&&c.misses()==2);
 u.strength=1200;AttackSelectionStrengthCache<CvUnit,CvPlot> fresh(&p,true);assert(fresh.get(&u)==480);
 u.commandFlag=u.commodoreFlag=false;u.commander=u.commodore=0;u.mods.clear();for(int j=0;j<COMBAT_COUNT;++j)u.info.modifiers[j]=0;u.info.modifiers[0]=5;
 assert(c.modifiers(&u,attackComparisonModifiers)==5&&c.modifiers(&u,attackComparisonModifiers)==5&&c.modifierHits()==1);
 u.hp=15;assert(c.modifiers(&u,attackComparisonModifiers)==5&&c.modifierHits()==2);
 u.info.modifiers[0]=19;AttackSelectionStrengthCache<CvUnit,CvPlot> changed(&p,true);assert(changed.modifiers(&u,attackComparisonModifiers)==19);
 assert(optimizedCalls<legacyCalls&&optimizedReads<legacyReads);
 printf("modifier definition reads%lu->%lu; same result with commander/commodore, signed modifiers, HP changes and new scan after promotion.\n",legacyReads,optimizedReads);
 printf("PASS%d actual best-attacker comparisons: same winner/odds/predictedHP and tie order; strength calls%lu->%lu; fresh scans and HP invalidation.\n",comparisons,legacyCalls,optimizedCalls);
}
'''
serial=[0]
def foreach(m):
 serial[0]+=1;t,n,r=m.groups();i='fi%d'%serial[0]
 return 'for(size_t %s=0;%s<(%s).size();++%s){%s %s=(%s)[%s];'%(i,i,r,i,t,n,r,i)
source=re.sub(r'foreach_\((.+?)\s+(\w+), (.+?)\)\s*\{',foreach,source)
assert 'foreach_('not in source
compile_and_run(source,'hotspot_attack_selection')
