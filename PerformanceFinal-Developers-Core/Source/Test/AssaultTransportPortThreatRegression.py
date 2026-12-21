"""Execute the real naval-port threat branch, including unload/retreat effects."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

before=subprocess.check_output(['git','show','d270b8c38:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
after=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture=r'''
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define FAssert(x) assert(x)
enum {UNITAI_ASSAULT_SEA=28,UNITAI_ATTACK_SEA=24,BARBARIAN_PLAYER=40,MISSION_SKIP=3};
struct CvPlot{bool city;bool isCity(bool)const{return city;}};
struct CvSelectionGroup{int cargo,unloads,skips;bool full;
 bool hasCargo()const{return cargo>0;}bool AI_isFull()const{return full;}int getCargo()const{return cargo;}
 void unloadAll(){++unloads;cargo=0;}void pushMission(int m){assert(m==MISSION_SKIP);++skips;}};
struct Player{int offense;int AI_getEnemyPlotStrength(const CvPlot*,int r,bool a,bool b)const{assert(r==2&&!a&&!b);return offense;}}player;
struct Team{int defense;int AI_getOurPlotStrength(const CvPlot*,int r,bool a,bool b,bool c)const{assert(r==0&&a&&!b&&c);return defense;}}team;
#define GET_PLAYER(x) player
#define GET_TEAM(x) team
struct CvUnitAI{CvPlot tile;CvSelectionGroup group;int damage,owner,role,attacks,retreats,safety;
 bool AI_selectStatus(bool){return false;}int AI_getUnitAIType()const{return role;}void AI_setUnitAIType(int r){role=r;}
 int getOwner()const{return owner;}int getTeam()const{return 0;}CvPlot* plot(){return &tile;}
 CvSelectionGroup* getGroup(){return &group;}int getDamage()const{return damage;}
 bool AI_anyAttack(int,int){++attacks;return false;}bool AI_retreatToCity(bool=false){++retreats;return true;}
 bool AI_safety(){++safety;return true;}void AI_barbAttackSeaMove(){}void old();void updated();};
'''
for source,name in [(before,'old'),(after,'updated')]:
    f=function(source,'void CvUnitAI::AI_assaultSeaMove(')
    stop=f.index('\n\tif (bEmpty)\n')
    fixture+=f[:stop].replace('CvUnitAI::AI_assaultSeaMove','CvUnitAI::'+name)+'\n}\n'
fixture+=r'''
CvUnitAI make(int cargo,int damage,bool port){CvUnitAI u;u.tile.city=port;u.group.cargo=cargo;u.group.full=false;u.group.unloads=0;u.group.skips=0;
 u.damage=damage;u.owner=0;u.role=UNITAI_ASSAULT_SEA;u.attacks=u.retreats=u.safety=0;return u;}
int main(){int tested=0;
 for(int defense=0;defense<=64;++defense)for(int offense=0;offense<=64;++offense)
 for(int cargo=0;cargo<3;++cargo)for(int damage=0;damage<2;++damage)for(int port=0;port<2;++port)for(int full=0;full<2;++full){
  team.defense=defense;player.offense=offense;CvUnitAI a=make(cargo,damage,port!=0);a.group.full=full!=0;CvUnitAI b=a;a.old();b.updated();
  int effective=damage?defense*2:defense;
  const bool severe=port&&offense>0&&(offense>effective/4||effective==0);
  const bool mild=port&&offense>0&&offense>effective/8&&cargo>0&&!severe&&!full;
  assert(b.retreats==(severe?1:0));assert(b.group.unloads==((severe||mild)&&cargo>0?1:0));
  assert(b.group.skips==(mild?1:0));assert(b.group.cargo==((severe||mild)?0:cargo));
  if(offense>0||defense>0||!port){assert(a.retreats==b.retreats&&a.group.unloads==b.group.unloads&&a.group.skips==b.group.skips);}
  else {assert(a.retreats==1&&b.retreats==0&&b.group.cargo==cargo);}
  ++tested;
 }
 printf("PASS %d actual old/new port branches: zero enemies cannot force retreat/unload; all positive threats retain original decisions; wounded, forts/ports, partial/full-empty cargo\n",tested);
}
'''
compile_and_run(fixture,'assault_port_threat')
