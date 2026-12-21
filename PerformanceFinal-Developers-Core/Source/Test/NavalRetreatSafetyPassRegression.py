"""Actual first-pass port policy: a ship is not a land city garrison."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run
old=subprocess.check_output(['git','show','bc4873d88:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
def decision(source):
    body=function(source,'bool CvUnitAI::AI_retreatToCity(')
    start=body.index('bool bCheck =')
    return 'const bool aiUnit = true;\n'+body[start:body.index('\n\t\t\t\tif (bCheck)',start)]
fixture=r'''
#include <cassert>
#include <cstdio>
enum {DOMAIN_LAND,DOMAIN_SEA};
struct Plot {int danger,defenders;int getNumDefenders(int)const{return defenders;}};
struct City {Plot tile;const Plot* plot()const{return &tile;}};
struct Group {bool defend;bool canDefend()const{return defend;}};
struct Player {int calls;int AI_getPlotDanger(const Plot* p){++calls;return p->danger;}} player;
#define GET_PLAYER(x) player
struct Unit {int domain;Group group;int getOwner()const{return 0;}int getDomainType()const{return domain;}Group* getGroup(){return &group;}
 bool before(const City* cityX,int iPass,int iCurrentDanger){OLD return bCheck;}
 bool after(const City* cityX,int iPass,int iCurrentDanger){NEW return bCheck;}
};
int main(){int cases=0,corrected=0;
 for(int domain=0;domain<2;++domain)for(int defend=0;defend<2;++defend)
 for(int pass=0;pass<4;++pass)for(int here=0;here<=10;++here)
 for(int there=0;there<=10;++there)for(int garrison=0;garrison<=12;++garrison){
  Unit u;u.domain=domain;u.group.defend=defend!=0;City c;c.tile.danger=there;c.tile.defenders=garrison;
  bool previous=u.before(&c,pass,here);player.calls=0;bool got=u.after(&c,pass,here);
  bool safe=there==0||(there<here&&there<2*garrison);
  bool expected=pass>0||(domain==DOMAIN_LAND&&defend)||safe;
  assert(got==expected);assert(player.calls==(pass==0&&(domain==DOMAIN_SEA||!defend)?1:0));
  if(domain==DOMAIN_LAND||pass>0||!defend)assert(got==previous);
  else if(got!=previous){assert(previous&&!got);++corrected;}
  ++cases;
 }
 assert(corrected>0);
 printf("PASS %d actual retreat safety decisions; %d threatened-port bypasses corrected; land, unescorted units and emergency fallback passes unchanged\n",cases,corrected);
}
'''.replace('OLD',decision(old)).replace('NEW',decision(new))
if __name__=='__main__':compile_and_run(fixture,'naval_retreat_safety_pass')
