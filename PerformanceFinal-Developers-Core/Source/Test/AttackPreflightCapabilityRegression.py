"""Actual preflight before/after: capability gate, forts and group members."""
import ast
import subprocess
from NativeRegression import ROOT,function,compile_and_run
tree=ast.parse((ROOT/'Test/DefensiveAttackPreflightRegression.py').read_text())
fixture=next(ast.literal_eval(n.value)for n in tree.body if isinstance(n,ast.Assign)
             and any(isinstance(t,ast.Name)and t.id=='fixture'for t in n.targets)
             and isinstance(n.value,ast.Constant))
fixture=fixture.replace('struct CvPlot {','extern long rectQueries;\nstruct CvPlot {')
fixture=fixture.replace('std::vector<CvPlot*> CvPlot::rect(int,int)const{','long rectQueries=0;std::vector<CvPlot*> CvPlot::rect(int,int)const{++rectQueries;')
fixture=fixture.replace('bool AI_hasLocalAttackCandidate(int,int,int,bool,AttackCandidateMemo* memo=NULL,AttackCandidatePlots* candidates=NULL);',
 'bool before(int,int,int,bool,AttackCandidateMemo* memo=NULL);bool after(int,int,int,bool,AttackCandidateMemo* memo=NULL,AttackCandidatePlots* candidates=NULL);')
old=subprocess.check_output(['git','show','8816a4f73:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture=(ROOT/'Sources/AttackCandidateMemo.h').read_text().replace('#pragma once','')+fixture
for src,name in [(old,'before'),(new,'after')]:
 body=function(src,'bool CvUnitAI::AI_hasLocalAttackCandidate(').replace('CvUnitAI::AI_hasLocalAttackCandidate','CvUnitAI::'+name)
 # Lower Boost foreach with one range evaluation, as production does.
 body=body.replace('foreach_(CvPlot* candidate, plot()->rect(iSearchRange, iSearchRange))', 'const std::vector<CvPlot*> candidates=plot()->rect(iSearchRange,iSearchRange); for(size_t pi=0;pi<candidates.size();++pi) for(CvPlot* candidate=candidates[pi];candidate;candidate=NULL)')
 fixture+=body+'\n'
fixture+=r'''
namespace Claim {
enum{NO_PLAYER=-1,MODDERGAMEOPTION_CANNOT_CLAIM_OCEAN=0};
struct Player{bool fixed;bool hasFixedBorders()const{return fixed;}}player;
struct Team{bool war;bool isAtWar(int)const{return war;}}team;
struct Info{bool hostile,pillage;bool isAlwaysHostile()const{return hostile;}bool isPillage()const{return pillage;}};
struct Game{bool ocean;bool getModderGameOption(int)const{return ocean;}};
struct Globals{Game game;Game& getGame(){return game;}}GC;
struct CvPlot{int owner,claiming;bool workable,city,fort,water,adjacent,war;
 int getOwner()const{return owner;}int getClaimingOwner()const{return claiming;}
 bool isPotentialCityWork()const{return workable;}bool isCity()const{return city;}
 bool isCity(bool)const{return city||fort;}int getTeam()const{return owner;}
 bool isWater()const{return water;}const void* getAdjacentCity(int)const{return adjacent?this:NULL;}
 bool isOwned()const{return owner!=NO_PLAYER;}};
struct CvUnit{Info* m_pUnitInfo;bool npc,hidden;
 int getOwner()const{return 0;}int getTeam()const{return 0;}
 bool isNPC()const{return npc;}bool isHiddenNationality()const{return hidden;}
 bool potentialWarAction(const CvPlot* p)const{return p->war;}
 bool canClaimTerritory(const CvPlot*)const;};
#define GET_PLAYER(x) player
#define GET_TEAM(x) team
'''
fixture+=function((ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1'),'bool CvUnit::canClaimTerritory(')
fixture+='\n#undef GET_PLAYER\n#undef GET_TEAM\n}\n'
fixture+=r'''
static unsigned rng=571;int rnd(int n){rng=rng*1664525U+1013904223U;return(rng>>8)%n;}
int main(){long oldQueries=0,newQueries=0;CvUnit members[5];
 GC.infos[0].culture=0;GC.infos[1].culture=1;GC.infos[2].culture=5;
 for(int trial=0;trial<50000;++trial){plots.assign(1+rnd(81),CvPlot());
  for(size_t i=0;i<plots.size();++i){CvPlot& p=plots[i];p.id=i;p.owner=rnd(3)-1;p.team=rnd(3)-1;p.region=rnd(2);p.improvement=rnd(4)-1;p.odds=rnd(101);p.threshold=1+rnd(100);p.turns=rnd(5);p.enemy=rnd(8)==0;p.city=rnd(5)==0;p.war=rnd(2)!=0;p.claim=rnd(2)!=0;p.allowed=rnd(2)!=0;p.avoid=rnd(7)==0;}
  CvUnitAI u;u.domain=rnd(2);u.claimCapable=rnd(4)==0;attackers.clear();
  for(int k=0;k<1+trial%5;++k){members[k].mobile=rnd(2)!=0;members[k].attack=rnd(2)!=0;members[k].legal=rnd(2)!=0;attackers.push_back(&members[k]);}
  int range=1+rnd(15),threshold=rnd(100),stack=rnd(4);bool cities=rnd(2)!=0;
  AttackCandidateMemo m1,m2;rectQueries=0;bool a=u.before(range,threshold,stack,cities,&m1);oldQueries+=rectQueries;
  rectQueries=0;bool b=u.after(range,threshold,stack,cities,&m2);newQueries+=rectQueries;assert(a==b);
  for(size_t i=0;i<plots.size();++i){int av=0,at=0,bv=0,bt=0;bool ac=m1.get(&plots[i],av,at),bc=m2.get(&plots[i],bv,bt);assert(ac==bc);if(ac)assert(av==bv&&at==bt);}
 }
 assert(newQueries<oldQueries);
 // Only the group member may attack; never infer capability from its leader.
 plots.assign(2,CvPlot());plots[1].enemy=plots[1].allowed=true;plots[0].improvement=plots[1].improvement=-1;
 CvUnitAI u;u.domain=DOMAIN_LAND;u.claimCapable=false;attackers.clear();members[0].mobile=true;members[0].attack=false;members[0].legal=true;attackers.push_back(&members[0]);
 rectQueries=0;assert(!u.after(10,55,0,true)&&rectQueries==0);
 members[1].mobile=members[1].attack=members[1].legal=true;attackers.push_back(&members[1]);assert(u.after(10,55,0,true));
 members[1].mobile=false;assert(!u.after(10,55,0,true));
 // An otherwise passive head can still claim a fort if the real claim permits it.
 u.claimCapable=true;plots[1].improvement=1;plots[1].region=plots[0].region;plots[1].war=plots[1].claim=true;assert(u.after(10,55,0,true));
 // Real null-plot claim query is a necessary capability gate, never proof
 // that a particular fort can be claimed. Exercise all 32 capability states.
 for(int flags=0;flags<32;++flags){Claim::Info info={(flags&1)!=0,(flags&2)!=0};
  Claim::CvUnit v;v.m_pUnitInfo=&info;v.npc=(flags&4)!=0;v.hidden=(flags&8)!=0;Claim::player.fixed=(flags&16)!=0;
  for(int i=0;i<400;++i){Claim::CvPlot p;p.owner=rnd(3)-1;p.claiming=rnd(3)-1;p.workable=rnd(2)!=0;p.city=rnd(2)!=0;p.fort=rnd(2)!=0;
   p.water=rnd(2)!=0;p.adjacent=rnd(2)!=0;p.war=rnd(2)!=0;Claim::team.war=rnd(2)!=0;Claim::GC.game.ocean=rnd(2)!=0;
   if(!v.canClaimTerritory(NULL))assert(!v.canClaimTerritory(&p));}
 }
 printf("PASS 50000 actual complete preflights; identical answers and memo values, domains, thresholds, mixed/passive/exhausted groups and independent fort claims; rectangle scans %ld -> %ld; +0 B persistent state\n",oldQueries,newQueries);
}
'''
compile_and_run(fixture,'attack_preflight_capability')
