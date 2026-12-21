"""Execute actual exploration enemy-bait score gate, including invisible units."""
from NativeRegression import ROOT,function,compile_and_run
body=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),'bool CvUnitAI::AI_refreshExploreRange(')
gate=function(body,'if (pAdjacentPlot->isVisible(getTeam(), false)')
fixture=r'''
#include <vector>
#include <cstdio>
#include <cassert>
#define NO_PLAYER -1
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
static int unitScans;
struct CvUnit {int team;bool invisible,animal,ignore;int getTeam()const{return team;}
 bool isInvisible(int,bool)const{return invisible;}bool isAnimal()const{return animal;}bool canAnimalIgnoresBorders()const{return ignore;}};
struct CvPlot {int owner,x;bool visible,valid;std::vector<const CvUnit*> members;
 bool isVisible(int,bool)const{return visible;}int getOwner()const{return owner;}int getX()const{return x;}int getY()const{return 0;}
 const std::vector<const CvUnit*>& units()const{++unitScans;return members;}};
int stepDistance(int x,int,int a,int){return x>a?x-a:a-x;}
struct Unit {int getTeam()const{return 0;}int getOwner()const{return 0;}int getX()const{return 0;}int getY()const{return 0;}
 bool AI_plotValid(const CvPlot* p)const{return p->valid;}int AI_searchRange()const{return 3;}bool isEnemy(int team)const{return team==1;}
 void score(const CvPlot*,const CvPlot*,int&,bool&);};
void Unit::score(const CvPlot* plotX,const CvPlot* pAdjacentPlot,int& iAdjacentEnemies,bool& bValidAdjacentEnemyValue){
'''+gate+r'''
}
int main(){int cases=0;
 for(int visible=0;visible<2;++visible)for(int valid=0;valid<2;++valid)for(int near=0;near<2;++near)
 for(int adjacentOwner=-1;adjacentOwner<=1;++adjacentOwner)for(int targetOwner=-1;targetOwner<=1;++targetOwner)
 for(int bits=0;bits<256;++bits){
  Unit unit;CvPlot target,adj;target.owner=targetOwner;target.x=near?2:4;adj.owner=adjacentOwner;adj.visible=visible!=0;adj.valid=valid!=0;
  CvUnit troops[2];int expected=0;
  for(int i=0;i<2;++i){int flags=(bits>>(i*4))&15;CvUnit& u=troops[i];u.team=(flags&1)?1:0;u.invisible=(flags&2)!=0;u.animal=(flags&4)!=0;u.ignore=(flags&8)!=0;
   adj.members.push_back(&u);if(visible&&valid&&near&&u.team==1&&!u.invisible&&(targetOwner==-1||!u.animal||u.ignore))++expected;}
  int count=0;bool bonus=false;unitScans=0;unit.score(&target,&adj,count,bonus);
  assert(count==expected);assert(bonus==(expected>0&&(adjacentOwner==-1||adjacentOwner==0)));
  if(!visible||!valid||!near)assert(unitScans==0);++cases;
 }
 printf("PASS %d actual exploration threat gates: hidden plots never scanned, invisible enemies do not bait movement, detected enemies/animal border permissions/ownership and scores preserved\n",cases);
}
'''
compile_and_run(fixture,'explore_threat_visibility')
