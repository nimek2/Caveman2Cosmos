"""Compile the production peace policy and patrol entry against controlled AI states."""
from NativeRegression import ROOT, function, compile_and_run

source = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
policy = function(source, 'static bool skipPeacefulCombatSeaPatrol(')
patrol = function(source, 'bool CvUnitAI::AI_patrol(')
prefix = patrol[:patrol.index('\n\tconst bool naval') if '\n\tconst bool naval' in patrol else patrol.index('\n\tint iBestValue')]
assert 'skipPeacefulCombatSeaPatrol(*this, m_eUnitAIType)' in prefix
# Actual caller order must still give real tasks priority, then try port/safety.
for signature, following in [('void CvUnitAI::AI_attackSeaMove()', 'void CvUnitAI::AI_reserveSeaMove()'),
                              ('void CvUnitAI::AI_reserveSeaMove()', 'void CvUnitAI::AI_escortSeaMove()')]:
    body = source[source.index(signature):source.index(following)]
    assert body.index('AI_heal()') < body.index('AI_patrol()')
    assert body.index('AI_travelToUpgradeCity()') < body.index('AI_patrol()')
    assert body.index('AI_protect(') < body.index('AI_patrol()')
    assert body.rindex('AI_patrol()') < body.rindex('AI_retreatToCity()') < body.rindex('AI_safety()')

fixture = r'''
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define AI_PERF_SCOPE(x)
enum UnitAITypes {UNITAI_ATTACK_SEA,UNITAI_RESERVE_SEA,UNITAI_ESCORT_SEA,UNITAI_ASSAULT_SEA,UNITAI_EXPLORE_SEA};
enum DomainTypes {DOMAIN_SEA,DOMAIN_LAND};
struct CvPlot {bool city;CvPlot():city(false){}const CvPlot* getPlotCity()const{return city?this:0;}int getX()const{return 4;}int getY()const{return 9;}};
struct Random {unsigned long seed;Random():seed(77){}unsigned long getSeed()const{return seed;}};
struct Game {int turn;Random map,soren;Game():turn(2015){}int getGameTurn()const{return turn;}const Random& getMapRand()const{return map;}const Random& getSorenRand()const{return soren;}};
struct Globals {Game game;const Game& getGame()const{return game;}} GC;
struct Group {bool cargo;Group():cargo(false){}bool hasCargo()const{return cargo;}};
struct Team {bool plan;int wars;mutable int calls;Team():plan(false),wars(0),calls(0){}bool hasWarPlan(bool ignore)const{assert(!ignore);++calls;return plan;}int getAtWarCount(bool ignore)const{assert(!ignore);++calls;return wars;}} team;
#define GET_TEAM(x) team
struct CvUnitAI {
 UnitAITypes m_eUnitAIType;DomainTypes domain;bool human,npc,hidden,hostile;Group group;CvPlot tile;int work;
 CvUnitAI():m_eUnitAIType(UNITAI_ATTACK_SEA),domain(DOMAIN_SEA),human(false),npc(false),hidden(false),hostile(false),work(0){}
 DomainTypes getDomainType()const{return domain;}bool isHuman()const{return human;}bool isNPC()const{return npc;}
 bool isHiddenNationality()const{return hidden;}bool isAlwaysHostile(const CvPlot*)const{return hostile;}
 const CvPlot* plot()const{return &tile;}const Group* getGroup()const{return &group;}int getTeam()const{return 0;}
 int getOwner()const{return 0;}int getID()const{return 17;}
 bool AI_patrol(bool bIgnoreDanger=false);
};
'''
fixture += policy + '\n' + prefix + '\n ++work;return true;\n}\n'
fixture += '\n#include "'+(ROOT/'Tools/PeacefulNavalRetryProbe.h').as_posix()+'"\n'
fixture += r'''
int main(){
 unsigned cases=0,skips=0;
 for(int flags=0;flags<256;++flags)for(int role=0;role<5;++role){
  CvUnitAI u;u.m_eUnitAIType=(UnitAITypes)role;
  u.human=(flags&1)!=0;u.npc=(flags&2)!=0;u.hidden=(flags&4)!=0;u.hostile=(flags&8)!=0;
  u.group.cargo=(flags&16)!=0;team.plan=(flags&32)!=0;team.wars=(flags&64)!=0;u.domain=(flags&128)?DOMAIN_LAND:DOMAIN_SEA;
  bool shouldSkip=flags==0&&(role==0||role==1);
  const bool result=u.AI_patrol();assert(result!=shouldSkip);assert(u.work==(shouldSkip?0:1));
  ++cases;if(shouldSkip)++skips;
 }
 assert(cases==1280&&skips==2);
 _putenv("C2C_AI_BENCH_OUTPUT=.");_putenv("C2C_NAVAL_PEACE_MODE=1");
 CvUnitAI unit;unit.tile.city=true;
 assert(PeacefulNavalRetry::skip(&unit,UNITAI_ATTACK_SEA,true));
 _putenv("C2C_NAVAL_PEACE_MODE=0");assert(PeacefulNavalRetry::mode()==1);
 unit.tile.city=false;assert(PeacefulNavalRetry::skip(&unit,UNITAI_RESERVE_SEA,true));
 assert(!PeacefulNavalRetry::skip(&unit,UNITAI_ATTACK_SEA,false));
 unit.tile.city=true;PeacefulNavalRetry::returned(&unit,UNITAI_ATTACK_SEA);
 PeacefulNavalRetry::State& s=PeacefulNavalRetry::state();
 assert(s.fallback==3&&s.eligible==2&&s.skipped==2&&s.port==1&&s.sea==1&&s.retreat==1&&s.atCityReturn==1);
 assert(GC.game.map.seed==77&&GC.game.soren.seed==77);
 GC.game.turn=2016;PeacefulNavalRetry::round();assert(s.fallback==0&&s.skipped==0);s.flush();
 printf("PASS %u patrol cases: peaceful combat/reserve ships skip only the random fallback; wartime, war plans, humans, NPCs, privateers, cargo and other roles preserved\n",cases);
}
'''
if __name__ == '__main__':
    compile_and_run(fixture, 'peaceful_naval_patrol')
