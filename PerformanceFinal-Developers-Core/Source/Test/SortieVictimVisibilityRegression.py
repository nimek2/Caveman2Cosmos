"""The real defender predicate must reject hidden and coexisting sortie targets."""
from NativeRegression import ROOT, function, compile_and_run
source=(ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
caller=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
assert 'hasDefender(true, NO_PLAYER, getOwner(), attacker, true)' in function(caller,'bool CvUnitAI::AI_leaveAttack(')
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#define PROFILE_EXTRA_FUNC()
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int PlayerTypes;enum {NO_PLAYER=-1,DOMAIN_AIR=1};
struct CvPlot;
struct Player {int getTeam()const{return 0;}} player;
#define GET_PLAYER(p) player
struct CvUnit {
 bool dead,hidden,hostile,coexist,movable,cargo,fights,attackable;
 bool isDead()const{return dead;}int getOwner()const{return 1;}
 bool isInvisible(int team,bool debug)const{assert(team==0&&!debug);return hidden;}
 bool isEnemy(int,const CvPlot*)const{return hostile;}
 bool isEnemy(int,const CvPlot*,const CvUnit*)const{return false;}
 bool isPotentialEnemy(int,const CvPlot*)const{return hostile;}
 bool isPotentialEnemy(int,const CvPlot*,const CvUnit*)const{return false;}
 bool canUnitCoexistWithArrivingUnit(const CvUnit&)const{return coexist;}
 bool canMove()const{return movable;}bool isCargo()const{return cargo;}
 int getDomainType()const{return 0;}int getDamage()const{return 0;}
 int airCombatLimit(const CvUnit*)const{return 100;}
 bool canAttack(const CvUnit& victim)const{return victim.attackable;}
 bool canFight()const{return fights;}
};
struct CvPlot {
 std::vector<const CvUnit*> values;
 const std::vector<const CvUnit*>& units()const{return values;}
 bool hasDefender(bool,PlayerTypes,PlayerTypes,const CvUnit*,bool,bool,bool,bool)const;
};
'''
fixture+=function(source,'bool CvPlot::hasDefender(')+'\n'
fixture+=r'''
int main(){CvPlot p;CvUnit a,v;p.values.push_back(&v);int cases=0;
 for(int mask=0;mask<256;++mask)for(int needMove=0;needMove<2;++needMove)for(int needFight=0;needFight<2;++needFight){
  v.dead=(mask&1)!=0;v.hidden=(mask&2)!=0;v.hostile=(mask&4)!=0;v.coexist=(mask&8)!=0;
  v.movable=(mask&16)!=0;v.cargo=(mask&32)!=0;v.fights=(mask&64)!=0;v.attackable=(mask&128)!=0;
  bool expected=!v.dead&&!v.hidden&&v.hostile&&!v.coexist&&v.attackable&&(!needMove||(v.movable&&!v.cargo))&&(!needFight||v.fights);
  assert(p.hasDefender(true,NO_PLAYER,0,&a,true,false,needMove!=0,needFight!=0)==expected);++cases;
 }
 // A hidden spy is not a victim; detection alone does not remove coexistence.
 v.dead=false;v.hidden=true;v.hostile=true;v.coexist=true;v.attackable=true;
 assert(!p.hasDefender(true,NO_PLAYER,0,&a,true,false,false,false));
 v.hidden=false;assert(!p.hasDefender(true,NO_PLAYER,0,&a,true,false,false,false));
 // A visible, capturable, defenseless unit must still be a valid victim.
 v.coexist=false;v.fights=false;assert(p.hasDefender(true,NO_PLAYER,0,&a,true,false,false,false));
 printf("PASS %d actual CvPlot::hasDefender cases: normal team visibility, hidden/coexisting targets rejected; visible defenseless victims retained\n",cases);
}
'''
if __name__=='__main__':compile_and_run(fixture,'sortie_victim_visibility')
