"""Actual published-position index and native adapters, including stale IDs."""
from NativeRegression import ROOT, function, compile_and_run

source = (ROOT/'Sources/CvUnitAI.cpp').read_text('latin1')
start = source.index('namespace\n{\n    typedef std::map<const CvMap*, AttackCandidatePlots::PositionIndex>')
adapters = source[start:source.index('bool CvUnitAI::AI_hasLocalAttackCandidate(', start)]
fixture = r'''
#include <vector>
#include <map>
#include <cassert>
#include <cstdio>
#include "AttackCandidateMemo.h"
#define PROFILE(x)
enum {NO_IMPROVEMENT=-1,MPOPTION_SIMULTANEOUS_TURNS=0};
typedef int PlayerTypes;
struct IDInfo {int eOwner,iID;IDInfo(int o,int id):eOwner(o),iID(id){}};
template<class T>struct CLLNode {T m_data;CLLNode* next;CLLNode(T v):m_data(v),next(NULL){}};
int listReads=0,visibilityChecks=0;
struct CvUnit;
struct CvPlot {
 int x,y;bool city,improvement,fog[3];std::vector<CLLNode<IDInfo> > nodes;
 CvPlot():x(0),y(0),city(false),improvement(false){fog[0]=fog[1]=fog[2]=false;}
 int getX()const{return x;}int getY()const{return y;}
 bool isCity(bool)const{return city;}int getImprovementType()const{return improvement?0:NO_IMPROVEMENT;}
 CLLNode<IDInfo>* headUnitNode()const{++listReads;return nodes.empty()?NULL:const_cast<CLLNode<IDInfo>*>(&nodes[0]);}
 CLLNode<IDInfo>* nextUnitNode(CLLNode<IDInfo>* n)const{return n->next;}
 bool isVisible(int team,bool)const{return !fog[team];}
 bool isVisibleEnemyUnit(const CvUnit*)const;
};
struct CvUnit {
 int owner,id;CvPlot* position;bool dead,visible[3],enemy[3];
 CvUnit():owner(0),id(0),position(NULL),dead(false){for(int i=0;i<3;++i){visible[i]=true;enemy[i]=false;}}
 int getTeam()const{return owner;}int getOwner()const{return owner;}
 bool isAlwaysHostile(const CvPlot*)const{return false;}bool isDead()const{return dead;}
 bool atPlot(const CvPlot*p)const{return position==p;}
};
std::vector<CvUnit> liveUnits(30);
CvUnit* getUnit(IDInfo id){for(size_t i=0;i<liveUnits.size();++i)if(liveUnits[i].owner==id.eOwner&&liveUnits[i].id==id.iID)return &liveUnits[i];return NULL;}
bool PUF_isEnemy(const CvUnit*u,int owner,int,const CvUnit*){return u->enemy[owner];}
bool PUF_isVisible(const CvUnit*u,int owner,int,const CvUnit*){++visibilityChecks;return u->visible[owner];}
bool CvPlot::isVisibleEnemyUnit(const CvUnit*observer)const{
 if(!isVisible(observer->getTeam(),false))return false;
 for(size_t i=0;i<nodes.size();++i){CvUnit*u=getUnit(nodes[i].m_data);
  if(u&&!u->dead&&u->position==this&&u->enemy[observer->owner]&&u->visible[observer->owner])return true;}
 return false;
}
struct CvMap {
 int width,height;bool wx,wy;std::vector<CvPlot> plots;
 CvMap(int w,int h,bool x=false,bool y=false):width(w),height(h),wx(x),wy(y),plots(w*h){
  for(int i=0;i<w*h;++i){plots[i].x=i%w;plots[i].y=i/w;}}
 int getGridWidth()const{return width;}int getGridHeight()const{return height;}
 bool isWrapX()const{return wx;}bool isWrapY()const{return wy;}
 int numPlots()const{return width*height;}int plotNum(int x,int y)const{return y*width+x;}
 CvPlot* plotByIndex(int i)const{return const_cast<CvPlot*>(&plots[i]);}
};
struct Game {bool sim,teamSim;Game():sim(false),teamSim(false){}bool isMPOption(int)const{return sim;}bool isSimultaneousTeamTurns()const{return teamSim;}};
struct Globals {Game game;CvMap* map;Game& getGame(){return game;}CvMap& getMap(){return *map;}}GC;
void place(CvPlot&p,const std::vector<int>& units){
 p.nodes.clear();for(size_t i=0;i<units.size();++i){CvUnit&u=liveUnits[units[i]];u.position=&p;p.nodes.push_back(CLLNode<IDInfo>(IDInfo(u.owner,u.id)));}
 for(size_t i=0;i<p.nodes.size();++i)p.nodes[i].next=i+1<p.nodes.size()?&p.nodes[i+1]:NULL;
}
unsigned seed=716;int rnd(int n){seed=seed*1664525u+1013904223u;return(seed>>8)%n;}
'''+adapters+r'''
int main(){int checks=0;
 // The actual sparse columns must reproduce native x-outer/y-inner order,
 // including wrapping, clipped edges, empty cities/forts and duplicate visits.
 AttackCandidatePlots::PositionIndex index;
 for(int world=0;world<500;++world){int w=1+rnd(35),h=1+rnd(24);bool wx=rnd(2),wy=rnd(2);
  index.begin(w,h,wx,wy);std::vector<int> flags(w*h);
  for(int p=0;p<w*h;++p){flags[p]=rnd(8);if(flags[p]&1)index.rows[p].units.push_back(AttackCandidatePlots::PositionIndex::UnitID(1,p));index.target(p,flags[p]&2,flags[p]&4);}
  index.ready=true;
  for(int q=0;q<40;++q){int x=rnd(w),y=rnd(h),r=rnd(9);bool forts=rnd(2);std::vector<int> expected,actual;
   for(int dx=-r;dx<=r;++dx)for(int dy=-r;dy<=r;++dy){int xx=x+dx,yy=y+dy;
    if(wx)xx=(xx%w+w)%w;if(wy)yy=(yy%h+h)%h;
    if(xx<0||xx>=w||yy<0||yy>=h)continue;int p=yy*w+xx;
    if((flags[p]&3)||(forts&&(flags[p]&4)))expected.push_back(p);}
   index.select(x,y,r,forts,actual);assert(expected==actual);++checks;
  }
 }
 CvMap earth(9,9),other(9,9);GC.map=&earth;
 for(size_t i=0;i<liveUnits.size();++i){liveUnits[i].id=1000+int(i);liveUnits[i].owner=2;}
 CvUnit observer;observer.owner=0;CvUnit ally;ally.owner=1;
 CvPlot* center=earth.plotByIndex(40);CvPlot* target=earth.plotByIndex(41);
 liveUnits[0].enemy[0]=true;place(*target,std::vector<int>(1,0));
 assert(!AttackCandidatePlots::sharedPositions(center,1,false));
 AttackCandidatePlots::ScanScope decision;
 AttackCandidatePlots* row=AttackCandidatePlots::sharedPositions(center,1,false);
 assert(row&&row->plots.size()==1&&row->plots[0]==target&&row->visibleEnemy(target,&observer));++checks;
 // Detection and hostility are live per observer, without rebuilding positions.
 int capturedReads=listReads;
 for(int i=0;i<1000;++i){target->fog[0]=i%2;liveUnits[0].visible[0]=i%3;liveUnits[0].enemy[0]=i%5;
  row=AttackCandidatePlots::sharedPositions(center,1,false);
  assert(row->visibleEnemy(target,&observer)==target->isVisibleEnemyUnit(&observer));
  assert(!row->visibleEnemy(target,&ally));++checks;}
 assert(listReads==capturedReads);
 target->fog[0]=false;liveUnits[0].visible[0]=liveUnits[0].enemy[0]=true;
 // Native occupancy revisions during moves do not republish this snapshot.
 CvPlot* arrival=earth.plotByIndex(39);liveUnits[1].enemy[0]=true;
 {AttackCandidatePlots::Change moved;place(*target,std::vector<int>());place(*arrival,std::vector<int>(1,1));liveUnits[0].position=arrival;}
 row=AttackCandidatePlots::sharedPositions(center,1,false);
 assert(listReads==capturedReads&&row->plots.size()==1&&row->plots[0]==target);
 assert(!row->visibleEnemy(target,&observer));++checks;
 AttackCandidatePlots::refreshPositions();
 row=AttackCandidatePlots::sharedPositions(center,1,false);
 assert(row->plots.size()==1&&row->plots[0]==arrival&&row->visibleEnemy(arrival,&observer));++checks;
 liveUnits[1].dead=true;assert(!row->visibleEnemy(arrival,&observer));liveUnits[1].dead=false;++checks;
 liveUnits[1].id+=500;assert(!row->visibleEnemy(arrival,&observer));++checks;
 liveUnits[1].id-=500;liveUnits[1].owner=1;assert(!row->visibleEnemy(arrival,&observer));++checks;liveUnits[1].owner=2;
 // Separate map rows and publication of all initialized maps.
 GC.map=&other;CvPlot* foreign=other.plotByIndex(41);liveUnits[2].enemy[0]=true;place(*foreign,std::vector<int>(1,2));
 row=AttackCandidatePlots::sharedPositions(other.plotByIndex(40),1,false);
 assert(row->plots.size()==1&&row->plots[0]==foreign&&row->visibleEnemy(foreign,&observer));++checks;
 AttackCandidatePlots::refreshPositions();GC.map=&earth;
 row=AttackCandidatePlots::sharedPositions(center,1,false);assert(row->plots[0]==arrival);++checks;
 AttackCandidatePlots::forgetPositions(&earth);place(*arrival,std::vector<int>());
 row=AttackCandidatePlots::sharedPositions(center,1,false);assert(row->plots.empty());++checks;
 GC.game.sim=true;assert(!AttackCandidatePlots::sharedPositions(center,1,false));GC.game.sim=false;
 GC.game.teamSim=true;assert(!AttackCandidatePlots::sharedPositions(center,1,false));GC.game.teamSim=false;
 assert(!AttackCandidatePlots::sharedPositions(center,9,false));
 AttackCandidatePlots::forgetPositions();
 printf("PASS %d published-position contracts: exact sparse query order, IDs, fog/detection/hostility, zero warm list reads, frozen movement, boundary publication, death/capture/missing IDs, maps/reset and concurrent-turn fallback\n",checks);
}
'''

player = function((ROOT/'Sources/CvPlayer.cpp').read_text('latin1'), 'void CvPlayer::setTurnActive(')
assert player.count('AttackCandidatePlots::refreshPositions();') == 1
assert player.index('AttackCandidatePlots::refreshPositions();') < player.index('GET_PLAYER((PlayerTypes)iI).setTurnActive(true);')
assert 'forgetPositions(this)' in function((ROOT/'Sources/CvMap.cpp').read_text('latin1'), 'void CvMap::uninit(')
plot = (ROOT/'Sources/CvPlot.cpp').read_text('latin1')
assert 'forgetPositions()' in function(plot, 'void CvPlot::reset(')
assert 'forgetPositions()' in function(plot, 'void CvPlot::read(FDataStreamBase* pStream, unsigned int* sharedFoundValues, bool freshlyConstructed)')
compile_and_run(fixture, 'published_unit_positions')
