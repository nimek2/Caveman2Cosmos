"""Actual enemy queries retain live rules; own stacks reuse stack invalidation."""
from NativeRegression import ROOT, compile_and_run, function
import subprocess

plot = (ROOT/'Sources/CvPlot.cpp').read_text('latin1')
header = (ROOT/'Sources/CvPlot.h').read_text('latin1')
unit = (ROOT/'Sources/CvUnit.cpp').read_text('latin1')
utils = (ROOT/'Sources/CvGameCoreUtils.cpp').read_text('latin1')
previous = subprocess.check_output(['git', 'show', 'c2723b032:Sources/CvPlot.cpp'], cwd=ROOT).decode('latin1')

# Audit every direct list replacement, not just the ordinary movement hooks.
for signature in ('void CvPlot::reset(', 'void CvPlot::addUnit(',
                  'void CvPlot::removeUnit(', 'void CvPlot::unitGameStateCorrections('):
    assert 'invalidateStackSupport();' in function(plot, signature)
assert 'm_units.Read(pStream);\n\tinvalidateStackSupport();' in plot
for signature in ('void CvUnit::reset(', 'CvUnit& CvUnit::operator=('):
    assert function(unit, signature).count('ownershipPlot->invalidateStackSupport();') == 2

source = r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define FASSERT_NOT_NEGATIVE(x) assert((x)>=0)
#define foreach_(decl, range) for(decl : range)
typedef int PlayerTypes;typedef int TeamTypes;
enum {NO_PLAYER=-1,NO_TEAM=-1,BARBARIAN_PLAYER=15,BARBARIAN_TEAM=7};
struct CvPlot;
struct Player {int team;int getTeam()const{return team;}}players[16];
#define GET_PLAYER(x) players[x]
bool wars[8][8];bool atWar(int a,int b){return a!=b&&wars[a][b];}
struct CvUnit {
 int owner;bool dead,invisible,hostile,attack,defend,intruder;const CvPlot*tile;
 int getOwner()const{return owner;}int getTeam()const;
 const CvPlot*plot()const{return tile;}bool isDead()const{return dead;}
 bool alwaysInvisible()const{return invisible;}bool isInvisible(int,bool)const{return invisible;}
 bool isAlwaysHostile(const CvPlot*)const{return hostile;}
 bool canAttack()const{return attack;}bool canDefend()const{return defend;}
 bool canCoexistWithTeam(int)const;int getCombatOwner(int,const CvPlot*)const;
};
namespace TerritoryIncursions {bool targetFor(const CvUnit&u,int t){return u.intruder&&u.getTeam()!=t;}}
struct IDInfo {CvUnit*unit;};template<class T>struct CLLNode {T m_data;CLLNode*next;};
long predicateReads=0,unitLookups=0;
CvUnit*getUnit(const IDInfo&i){++unitLookups;return i.unit;}
typedef bool(*ConstPlotUnitFunc)(const CvUnit*,int,int,const CvUnit*);
bool PUF_isEnemy(const CvUnit*,int,int,const CvUnit* = 0);
bool PUF_isVisible(const CvUnit*,int,int=0,const CvUnit* =0);
struct CvPlot {
 unsigned m_stackSupportRevision;mutable signed char m_iStackUnitOwner;
 std::vector<CLLNode<IDInfo> >nodes;std::vector<CvUnit*>members;bool visible;
 CvPlot():m_stackSupportRevision(1),m_iStackUnitOwner(-2),visible(true){}
 void invalidateStackSupport();bool hasOnlyUnitsOfOwner(int)const;
 CLLNode<IDInfo>*headUnitNode()const{return nodes.empty()?0:const_cast<CLLNode<IDInfo>*>(&nodes[0]);}
 CLLNode<IDInfo>*nextUnitNode(CLLNode<IDInfo>*n)const{return n->next;}
 const std::vector<CvUnit*>&units()const{return members;}bool isVisible(int,bool)const{return visible;}
 void set(const std::vector<CvUnit*>&v){members.clear();nodes.resize(v.size());for(size_t i=0;i<v.size();++i){nodes[i].m_data.unit=v[i];nodes[i].next=i+1<v.size()?&nodes[i+1]:0;if(v[i])members.push_back(v[i]);}invalidateStackSupport();}
 CvUnit*plotCheck(ConstPlotUnitFunc f,int a,int b,const CvUnit*u,int,int,ConstPlotUnitFunc g,int c)const{
  for(CvUnit*x:members)if(!x->isDead()&&f(x,a,b,u)&&g(x,c,0,0))return x;return 0;}
 int plotCount(ConstPlotUnitFunc f,int a,int b,const CvUnit*u,int p,int t,ConstPlotUnitFunc g,int c)const{
  int n=0;for(CvUnit*x:members)if(!x->isDead()&&f(x,a,b,u)&&g(x,c,0,0))++n;return n;}
 bool isVisibleEnemyUnit(int)const;bool isVisibleEnemyUnit(const CvUnit*)const;
 int getNumVisibleEnemyUnits(int)const;int getNumVisibleEnemyUnits(const CvUnit*)const;
 int getNumVisibleEnemyCombatUnits(int)const;
};
struct Before: CvPlot {
 bool isVisibleEnemyUnit(int)const;bool isVisibleEnemyUnit(const CvUnit*)const;
 int getNumVisibleEnemyUnits(int)const;int getNumVisibleEnemyUnits(const CvUnit*)const;
 int getNumVisibleEnemyCombatUnits(int)const;
};
'''
for signature in ('TeamTypes CvUnit::getTeam(', 'PlayerTypes CvUnit::getCombatOwner(',
                  'bool CvUnit::canCoexistWithTeam('):
    source += function(unit, signature) + '\n'
source += function(utils, 'bool PUF_isEnemy(').replace(
    'const TeamTypes eOtherTeam =', '++predicateReads; const TeamTypes eOtherTeam =') + '\n'
source += function(utils, 'bool PUF_isVisible(') + '\n'
source += function(header, 'void invalidateStackSupport(').replace(
    'void invalidateStackSupport(', 'void CvPlot::invalidateStackSupport(') + '\n'
source += function(plot, 'bool CvPlot::hasOnlyUnitsOfOwner(') + '\n'
signatures = ('bool CvPlot::isVisibleEnemyUnit(PlayerTypes',
              'bool CvPlot::isVisibleEnemyUnit(const CvUnit*',
              'int CvPlot::getNumVisibleEnemyUnits(PlayerTypes',
              'int CvPlot::getNumVisibleEnemyUnits(const CvUnit*',
              'int CvPlot::getNumVisibleEnemyCombatUnits(')
for signature in signatures:
    source += function(previous, signature).replace('CvPlot::', 'Before::') + '\n'
    source += function(plot, signature) + '\n'
source += r'''
unsigned seed=177;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
long checks=0;
void compare(Before&a,CvPlot&b,CvUnit&q){
 int p=q.owner;
 assert(a.isVisibleEnemyUnit(p)==b.isVisibleEnemyUnit(p));
 assert(a.isVisibleEnemyUnit(&q)==b.isVisibleEnemyUnit(&q));
 assert(a.getNumVisibleEnemyUnits(p)==b.getNumVisibleEnemyUnits(p));
 assert(a.getNumVisibleEnemyUnits(&q)==b.getNumVisibleEnemyUnits(&q));
 assert(a.getNumVisibleEnemyCombatUnits(p)==b.getNumVisibleEnemyCombatUnits(p));checks+=5;
}
int main(){
 for(int p=0;p<16;++p)players[p].team=p%8;
 Before a;CvPlot b;CvUnit q={0,false,false,false,true,true,false,&b};
 std::vector<CvUnit>units(64,q);std::vector<CvUnit*>members;
 for(CvUnit&u:units)members.push_back(&u);a.set(members);b.set(members);
 compare(a,b,q);predicateReads=unitLookups=0;
 for(int turn=0;turn<100;++turn)for(int query=0;query<100;++query){
  b.isVisibleEnemyUnit(&q);b.getNumVisibleEnemyUnits(0);b.getNumVisibleEnemyCombatUnits(0);
 }
 assert(predicateReads==0&&unitLookups==0);
 // Changes to hostility, visibility, death and teams must remain live even
 // when no occupancy/stack notification occurs. Mixed/unresolved never proves safety.
 for(int event=0;event<20000;++event){
  if(event%5==0){members.clear();for(CvUnit&u:units){u.owner=rnd(16);u.dead=rnd(7)==0;u.invisible=rnd(3)==0;u.hostile=rnd(3)==0;u.attack=rnd(2);u.defend=rnd(2);u.intruder=rnd(9)==0;if(rnd(2))members.push_back(&u);}if(event%17==0)members.push_back(0);a.set(members);b.set(members);}
  if(event%5==1){int i=rnd(64);a.invalidateStackSupport();b.invalidateStackSupport();units[i].owner=rnd(16);a.invalidateStackSupport();b.invalidateStackSupport();}
  if(event%5==2){for(int p=0;p<16;++p)players[p].team=rnd(8);for(auto&row:wars)for(bool&v:row)v=rnd(2);}
  if(event%5==3){for(CvUnit&u:units){u.invisible=rnd(2);u.hostile=rnd(2);u.dead=rnd(2);u.intruder=rnd(2);}}
  a.visible=b.visible=rnd(2);q.owner=rnd(16);q.hostile=rnd(2);compare(a,b,q);
 }
 // Raw reload/unresolved correction cannot retain an earlier own certificate.
 units[0].owner=0;members.assign(1,&units[0]);a.set(members);b.set(members);q.owner=0;compare(a,b,q);
 members.assign(1,0);a.set(members);b.set(members);compare(a,b,q);
 members.clear();a.set(members);b.set(members);compare(a,b,q);
 b.m_stackSupportRevision=~0u;b.invalidateStackSupport();assert(b.m_stackSupportRevision==1&&b.m_iStackUnitOwner==-2);
 printf("PASS stack ownership: %ld actual enemy-query comparisons; 30000 warm queries across 100 turns without predicates or unit lookups; mutations, teams, wars, invisibility, hostility, death, reload and wrap\n",checks);
}
'''
if __name__ == '__main__':
    compile_and_run(source, 'stack_ownership')
