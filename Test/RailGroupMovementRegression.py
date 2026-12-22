"""Compare the shared rail debit with independent per-unit moves for one turn."""
from NativeRegression import compile_and_run, function, ROOT
from TradeMovementCostRegression import fixture

prefix = fixture.split("long cases=0,railSkips=0;")[0]
prefix = prefix.replace("struct CvUnit {", """struct CvUnit {
 int used;int movesLeft()const{return maxMoves()-used;}
 bool isAlwaysHostile(const CvPlot*)const{return extraEnemies!=0;}""")
prefix = prefix.replace("struct CvPlot {", "struct CvPlot {bool isWater()const{return false;}")
prefix += r'''
#define PROFILE_EXTRA_FUNC()
#define MAX_INT INT_MAX
#define foreach_(decl, items) for (decl : (items))
namespace PeacekeepingMissions {bool active=false;bool enabled(){return active;}}
struct CvSelectionGroup {
 std::vector<const CvUnit*> stack;
 const std::vector<const CvUnit*>& units()const{return stack;}
 int getNumUnits()const{return (int)stack.size();}
 int getDomainType()const{return DOMAIN_LAND;}
 int getHeadOwner()const{return 0;}
 int getHeadTeam()const{return 0;}
 const CvUnit* getHeadUnit()const{return stack[0];}
 int movesRemainingAfterMovingTo(int,const CvPlot*,const CvPlot*)const;
};
struct CvPathNode {
 CvPathNode* m_parent;const CvPlot* m_plot;int m_iMovementRemaining;
 std::vector<int> m_memberMoves;
};
#include "PathRailMovement.h"
'''
prefix += function((ROOT/'Sources/CvSelectionGroup.cpp').read_text(encoding='latin1'),
                   'int CvSelectionGroup::movesRemainingAfterMovingTo(')
cases = r'''
int main(){
 CvSelectionGroup group;CvUnit units[8];CvPlot a,b;
 for(int j=0;j<8;++j)group.stack.push_back(units+j);
 unsigned checked=0;
 for(int run=0;run<512;++run){
  defaults(a,b,units[0]);a.road=b.road=3;a.rail=b.rail=4;
  a.host=b.host=1;
  PeacekeepingMissions::active=(run&32)!=0;
  int left[8];
  for(int j=0;j<8;++j){
   CvUnit& u=units[j];u=units[0];u.moves=1+j;u.used=(run&1)?j*6:0;
   if((run&2)&&j==7)u.hidden=true;
   if((run&4)&&j==6)u.extraEnemies=2;
   if((run&8)&&j==5)u.flat=true;
   if((run&16)&&j==4)u.human=true;
   left[j]=u.movesLeft();
  }
  PathQueryMemo::Scope query(&group,true);
  CvPathNode parent={};parent.m_plot=&a;parent.m_iMovementRemaining=100;
  std::vector<int> next;
  CvPlot route[22];route[0]=a;
  int preview=100;
  for(int step=1;step<=20;++step){
   route[step]=b;
   if((run&64)&&step>3)route[step].rail=-1;
   if((run&128)&&step>=2)route[step].rail=5;
   if((run&256)&&step==3){route[step-1].river=true;route[step].dir=1;}
   const CvPlot& from=route[step-1];const CvPlot& to=route[step];
   int remain=INT_MAX,lo=INT_MAX,hi=-1;
   assert(PathRailMovement::advance(&group,&from,&to,&parent,next,remain,lo,hi));
   int expected=INT_MAX;
   for(int j=0;j<8;++j){
    left[j]=std::max(0,left[j]-to.movementCost(units+j,&from));
    expected=std::min(expected,left[j]);
   }
   assert(expected==remain);
   if(!run){preview=group.movesRemainingAfterMovingTo(preview,&from,&to);assert(preview==100-5*step);}
   ++checked;
   if(!remain){assert(next.empty());break;}
   for(int j=0;j<8;++j)assert(next[j]==left[j]);
   parent.m_memberMoves.swap(next);parent.m_plot=&to;parent.m_iMovementRemaining=remain;
  }
 }
 defaults(a,b,units[0]);a.road=b.road=3;a.rail=b.rail=4;
 for(int j=0;j<8;++j){units[j]=units[0];units[j].moves=j+1;units[j].used=0;}
 CvPlot approach=a;approach.rail=-1;
 CvPathNode root={},onLine={};root.m_plot=&approach;root.m_iMovementRemaining=100;
 onLine.m_plot=&a;onLine.m_parent=&root;onLine.m_iMovementRemaining=78;
 std::vector<int> next;int remain=INT_MAX,lo=INT_MAX,hi=-1;
 assert(PathRailMovement::advance(&group,&a,&b,&onLine,next,remain,lo,hi));
 for(int j=0;j<8;++j)assert(next[j]==95*(j+1)-22);
 onLine.m_iMovementRemaining=0;remain=INT_MAX;
 assert(PathRailMovement::advance(&group,&a,&b,&onLine,next,remain,lo,hi));
 for(int j=0;j<8;++j)assert(next[j]==95*(j+1));
 assert(checked>=512 && checked<=10240);puts("PASS 512 mixed group scenarios, partial moves, river, permissions, boarding, transfer, new turn");
}
'''
compile_and_run(prefix + '\n' + cases, 'rail_group_movement', 'x86')
