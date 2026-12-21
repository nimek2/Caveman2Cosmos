
#include <vector>
#include <utility>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>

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

namespace DefenseDemandPerf {
 bool demandEnabled = false;
 enum { LEGACY_SKIPS };
 bool enabled(){return demandEnabled;}
 void count(int){}
}

typedef int ImprovementTypes;
typedef int DirectionTypes;
enum {W=8,N=64};
struct CvPlotGroup{};
static CvPlotGroup networks[3];
struct CvPlot {
 int id,owner,zone,improvement,defenders,reservation,otherDistance;
 bool revealed,enemy,valid;
 int getX()const{return id%W;}int getY()const{return id/W;}
 int getOwner()const{return owner;}int getArea()const{return zone;}
 const CvPlotGroup* getPlotGroup(int)const{return zone ? &networks[zone] : NULL;}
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
struct Info {bool isMilitaryStructure()const{return true;}bool isUpgradeRequiresFortify()const{return true;}bool isActsAsCity()const{return false;}};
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
 bool isNPC()const{return false;}
 int AI_defenderDemandForPlot(const CvPlot*)const{return 1;}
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
