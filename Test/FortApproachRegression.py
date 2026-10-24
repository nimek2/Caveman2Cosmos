"""Actual old/new fort selectors: directed approach proof and live garrisons."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run

text=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
before=subprocess.check_output(['git','show','eb09d79d7:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
old=function(before,'bool CvUnitAI::AI_guardFortMinDefender(').replace('CvUnitAI::AI_guardFortMinDefender','CvUnitAI::oldFort')
new=function(text,'bool CvUnitAI::AI_guardFortMinDefender(')
adapter=function(text,'struct FortApproachGraph')+';'
assert new.index('fortDepartingCityDefenders')<new.index('mightReachFort')
assert new.index('AI_plotTargetMissionAIs')<new.index('mightReachFort')
assert 'pLoopPlot->getArea()!=getArea()' in new

fixture=r'''
#include <vector>
#include <utility>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#include "FortApproach.h"
#include "DefenderPathLimit.h"
#define PROFILE_FUNC()
#define PATH_OPP_DEFENDER_REASON(a,b)
#define PATH_OPP_DEFENDER_OUTCOME(a)
#define PATH_OPP_DEFENDER_CHECK(a,b) (b)
#define FAssert(a) assert(a)
#define NO_IMPROVEMENT -1
#define MAX_INT INT_MAX
#define MISSION_SKIP 3
#define MISSION_MOVE_TO 0
#define MISSIONAI_GUARD_BONUS 1
#define PUF_isCityAIType 1
typedef int ImprovementTypes;
typedef int DirectionTypes;
enum {W=8,N=64};
struct CvPlot {
 int id,owner,zone,improvement,defenders,reservation,otherDistance;
 bool revealed,enemy,valid;
 int getX()const{return id%W;}int getY()const{return id/W;}
 int getOwner()const{return owner;}int getArea()const{return zone;}
 int getMilitaryImprovementType()const{return improvement;}
 int getImprovementType()const{return improvement;}
 bool isRevealed(int,bool)const{return revealed;}
 bool isVisibleEnemyUnit(const void*)const{return enemy;}
 int plotCount(int,int,int,void*,int)const{return defenders;}
};
CvPlot tiles[N]; bool edges[N][N];
int neighborId(int id,int d){const int dx[]={-1,0,1,-1,1,-1,0,1},dy[]={-1,-1,-1,0,0,1,1,1};
 int x=id%W+dx[d],y=id/W+dy[d];return x<0||x>=W||y<0||y>=W?-1:y*W+x;}
const CvPlot* plotDirection(int x,int y,int d){int n=neighborId(y*W+x,d);return n<0?0:&tiles[n];}
int stepDistance(int x,int y,int a,int b){return std::max(abs(x-a),abs(y-b));}
struct Group {int chosen,missions,departing;int getHeadTeam()const{return 0;}
 void pushMission(int,int,int,int,bool,bool,int,const CvPlot* p){chosen=p->id;++missions;}
 bool pushMissionInternal(int,int,int,int,bool,bool,int,const CvPlot* p){chosen=p->id;++missions;return true;}};
typedef Group CvSelectionGroup;
int fortDepartingCityDefenders(Group* g){return g->departing;}
bool ContextFreeNewPathValidFunc(const Group*,int x,int y,int a,int b,int flags,bool term,bool end,int turns,void*,void*){
 assert(flags==0&&!term&&!end&&turns==0);return edges[y*W+x][b*W+a];}
struct Info {bool isMilitaryStructure()const{return true;}bool isUpgradeRequiresFortify()const{return true;}};
struct Map {CvPlot* plotByIndex(int i){return &tiles[i];}};
struct Globals {Info info;Map map;int getNumImprovementInfos(){return 1;}const Info& getImprovementInfo(int){return info;}Map& getMap(){return map;}} GC;
struct Player {
 std::vector<int> posts;int getImprovementCount(int){return (int)posts.size();}
 const std::vector<int>& getDefensivePostPlotIndices(){return posts;}
 int AI_plotTargetMissionAIs(const CvPlot* p,int,Group*,int,int* distance){*distance=p->otherDistance;return p->reservation;}
} player;
#define GET_PLAYER(x) player
struct CvUnitAI {
 int origin,last,queries;Group group;
 int getOwner(){return 0;}int getArea(){return tiles[origin].zone;}
 int getX(){return tiles[origin].getX();}int getY(){return tiles[origin].getY();}
 CvPlot* plot(){return &tiles[origin];}Group* getGroup(){return &group;}
 bool atPlot(const CvPlot* p){return p->id==origin;}
 bool AI_plotValid(const CvPlot* p){return p->valid;}
 const CvPlot* getPathEndTurnPlot(){return &tiles[last];}
 int distance(int dest){int q[N],dist[N];std::fill(dist,dist+N,-1);q[0]=origin;dist[origin]=0;int tail=1;
  for(int h=0;h<tail;++h){if(q[h]==dest)return dist[dest];for(int d=0;d<8;++d){int n=neighborId(q[h],d);
   if(n>=0&&dist[n]<0&&edges[q[h]][n]){dist[n]=dist[q[h]]+1;q[tail++]=n;}}}return -1;}
 bool generatePath(const CvPlot* p,int,bool,int* turns,int limit){++queries;int dist=distance(p->id);
  if(dist<0||dist>limit)return false;*turns=dist;last=p->id;return true;}
 bool AI_guardFortMinDefender(bool);bool oldFort(bool);
};
'''+adapter+'\n'+old+'\n'+new+r'''
unsigned state=17;unsigned next(){state=state*1664525+1013904223;return state;}
struct LongGraph {
 struct Plot {int id;} nodes[200];int blocked,hidden;
 LongGraph():blocked(-1),hidden(-1){for(int i=0;i<200;++i)nodes[i].id=i;}
 bool known(const Plot* p){return p->id!=hidden;}
 const Plot* neighbor(const Plot* p,int d){int n=p->id+(d==0?-1:d==1?1:500);return n>=0&&n<200?&nodes[n]:0;}
 bool edge(const Plot* a,const Plot* b,const Plot*){return a->id+1==b->id&&a->id!=blocked;}
};
int main(){
 long oldQueries=0,newQueries=0,proofs=0;
 for(int trial=0;trial<20000;++trial){
  player.posts.clear();
  for(int i=0;i<N;++i){CvPlot& p=tiles[i];p.id=i;p.owner=next()%7?0:1;p.zone=next()%3;
   p.improvement=next()%3==0?0:-1;p.defenders=next()%3==0?1:0;p.reservation=next()%5==0;
   p.otherDistance=next()%10;p.revealed=next()%8!=0;p.enemy=next()%11==0;p.valid=next()%13!=0;
   if(p.improvement>=0)player.posts.push_back(i);
   for(int j=0;j<N;++j)edges[i][j]=false;
  }
  for(int i=0;i<N;++i)for(int d=0;d<8;++d){int n=neighborId(i,d);if(n>=0)edges[i][n]=next()%5==0;}
  CvUnitAI a={int(next()%N),0,0,{-1,0,1}},b=a;
  bool x=a.oldFort(true),y=b.AI_guardFortMinDefender(true);
  assert(x==y&&a.group.chosen==b.group.chosen&&a.group.missions==b.group.missions);
  assert(b.queries<=a.queries);oldQueries+=a.queries;newQueries+=b.queries;
  FortApproachGraph graph(a.getGroup());
  for(int t=0;t<N;++t){bool possible=mightReachFort(graph,a.plot(),&tiles[t]);
   if(a.distance(t)>=0)assert(possible);if(!possible)++proofs;}
 }
 // Unknown frontier may hide a bridge. Never infer disconnection from it.
 for(int i=0;i<N;++i)tiles[i].revealed=false;
 CvUnitAI unit={0,0,0,{-1,0,0}};FortApproachGraph graph(unit.getGroup());
 assert(mightReachFort(graph,&tiles[0],&tiles[N-1]));
 // A tunnel/hovercraft permission may reconnect otherwise separate regions.
 for(int i=0;i<N;++i){tiles[i].revealed=true;for(int j=0;j<N;++j)edges[i][j]=false;}
 assert(!mightReachFort(graph,&tiles[0],&tiles[3]));
 edges[0][1]=edges[1][2]=edges[2][3]=true;
 assert(mightReachFort(graph,&tiles[0],&tiles[3]));
 LongGraph longGraph;
 assert(mightReachFort(longGraph,&longGraph.nodes[0],&longGraph.nodes[199])); // Budget fallback.
 longGraph.blocked=190;
 assert(!mightReachFort(longGraph,&longGraph.nodes[0],&longGraph.nodes[199]));
 longGraph.hidden=193;
 assert(mightReachFort(longGraph,&longGraph.nodes[0],&longGraph.nodes[199]));
 assert(newQueries<oldQueries&&proofs>0);
 printf("PASS 20000 actual old/new fort selectors; 1280000 directed approach checks, unknown frontier, live garrison/reservations, strict ties; queries %ld -> %ld, closed proofs %ld\n",oldQueries,newQueries,proofs);
}
'''
compile_and_run(fixture,'fort_approach')
