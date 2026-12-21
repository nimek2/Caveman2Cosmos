"""Execute real army objective refresh and revealed-city selection."""
from NativeRegression import ROOT,function,compile_and_run
army=(ROOT/'Sources/CvArmy.cpp').read_text(encoding='latin1')
player=(ROOT/'Sources/CvPlayerAI.cpp').read_text(encoding='latin1')
unit=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
turn=function(army,'void CvArmy::doTurn(')
assert 'CheckTargetCity(); // Cheap validity check' in turn
assert 'if (m_pTargetPlot == NULL)\n        {\n            CheckTargetCity();'not in turn
assert 'if (!AI_isCachedTargetCityValid(pTargetCity, bHuntBarbs)) pTargetCity = NULL;' in function(unit,'void CvUnitAI::AI_attackCityMove(')
fixture=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#define PROFILE_EXTRA_FUNC()
#define MAX_PLAYERS 4
typedef int PlayerTypes;
#define foreach_(decl,values) for(size_t ix=0;ix<(values).size();++ix)for(bool once=true;once;)for(decl=(values)[ix];once;once=false)
struct CvArea{}areas[2];struct CvCity;
struct CvPlot{int x,y,region;bool revealed;CvCity* city;CvArea*area()const{return &areas[region];}
 int getX()const{return x;}int getY()const{return y;}CvCity*getPlotCity()const{return city;}bool isRevealed(int,bool)const{return revealed;}};
struct CvCity{int team,value;CvPlot tile;int getTeam()const{return team;}CvArea*area()const{return tile.area();}CvPlot*plot(){return &tile;}const CvPlot*plot()const{return &tile;}};
bool enemies[4][4];bool isPotentialEnemy(int a,int b){return enemies[a][b];}
struct CvPlayerAI{int id;bool alive;std::vector<CvCity*> list;mutable int selects,values;
 int getTeam()const{return id;}bool isAlive()const{return alive;}const std::vector<CvCity*>&cities()const{return list;}
 int AI_targetCityValue(CvCity*c,bool)const{++values;return c->value;}
 CvCity*AI_findTargetCity(const CvArea*pArea)const;
}players[4];
#define GET_PLAYER(x) players[x]
struct CvUnit{CvPlot*tile;int getOwner()const{return 0;}CvPlot*plot(){return tile;}};
struct CvSelectionGroup{CvUnit*head;CvUnit*getHeadUnit(){return head;}bool at(int x,int y)const{return head->tile->x==x&&head->tile->y==y;}};
struct CvArmy{CvPlot*m_pTargetPlot;CvSelectionGroup*leader;CvSelectionGroup*getLeader(){return leader;}
 void setTargetPlot(CvPlot*p){m_pTargetPlot=p;}bool CheckTargetCity();};
PICKER
METHOD
int main(){for(int i=0;i<4;++i){players[i].id=i;players[i].alive=true;players[i].selects=players[i].values=0;}
 CvCity cities[3];for(int i=0;i<3;++i){cities[i].team=i+1;cities[i].value=30-i;cities[i].tile.x=10+i;cities[i].tile.y=2;cities[i].tile.region=0;cities[i].tile.revealed=true;cities[i].tile.city=&cities[i];players[i+1].list.push_back(&cities[i]);enemies[0][i+1]=true;}
 CvPlot origin;origin.x=origin.y=0;origin.region=0;CvUnit u;u.tile=&origin;CvSelectionGroup group;group.head=&u;CvArmy a;a.leader=&group;a.m_pTargetPlot=&cities[0].tile;
 for(int t=0;t<10000;++t)assert(!a.CheckTargetCity());assert(players[0].values==0&&a.m_pTargetPlot==&cities[0].tile);
 // Captured/friendly target: one new selection; no ghost objective remains.
 enemies[0][1]=false;assert(a.CheckTargetCity());assert(a.m_pTargetPlot==&cities[1].tile);assert(players[0].values==2);
 int before=players[0].values;for(int t=0;t<10000;++t)assert(!a.CheckTargetCity());assert(players[0].values==before);
 // Razing, revelation and area changes must also release the stored objective.
 cities[1].tile.city=NULL;cities[1].tile.revealed=false;cities[2].tile.region=1;
 assert(!a.CheckTargetCity());assert(a.m_pTargetPlot==NULL);
 cities[2].tile.region=0;cities[2].tile.revealed=false;assert(players[0].AI_findTargetCity(&areas[0])==NULL);
 cities[2].tile.revealed=true;assert(a.CheckTargetCity());assert(a.m_pTargetPlot==&cities[2].tile);
 // Reached objective: select again rather than retaining it unconditionally.
 origin.x=cities[2].tile.x;origin.y=cities[2].tile.y;enemies[0][3]=false;assert(!a.CheckTargetCity());assert(a.m_pTargetPlot==NULL);
 a.leader=NULL;assert(!a.CheckTargetCity());a.leader=&group;group.head=NULL;assert(!a.CheckTargetCity());
 puts("PASS actual army lifecycle and selector: 20000 unchanged-target checks perform zero revaluations; capture/peace/razing/arrival/area, null leader, revealed-only new targets, no path queries/cache fields");
}
'''.replace('PICKER',function(player,'CvCity* CvPlayerAI::AI_findTargetCity(')).replace('METHOD',function(army,'bool CvArmy::CheckTargetCity('))
compile_and_run(fixture,'army_target_lifecycle')
