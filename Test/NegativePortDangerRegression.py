"""Execute actual retreat entry and first-pass expressions, including all port gates."""
from NativeRegression import ROOT, function, compile_and_run
s=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),'bool CvUnitAI::AI_retreatToCity(')
a=s.index('const bool navalAI =');b=s.index('\n\t{',a)
entry=s[a:b]+' return true; return false;'
a=s.index('bool bCheck =');b=s.index('\n\t\t\t\tif (bCheck)',a)
first=s[a:b]
fixture=r'''
#include <cassert>
#include <cstdio>
enum {DOMAIN_LAND,DOMAIN_SEA};
struct Unit;
struct Plot {int danger,defenders;bool enemy;int getNumDefenders(int)const{return defenders;}bool isVisibleEnemyUnit(Unit*)const{return enemy;}};
struct City {Plot tile;int owner,airlift;bool primary;Plot* plot(){return &tile;}int getOwner(){return owner;}int getMaxAirlift(){return airlift;}City* area(){return this;}};
struct Group {bool defend;bool canDefend(){return defend;}};
struct Player {bool AI_isPrimaryArea(City* c){return c->primary;}int AI_getPlotDanger(Plot* p){return p->danger;}} player;
#define GET_PLAYER(x) player
struct Unit {bool human;int domain;Group g;bool isHuman(){return human;}int getDomainType(){return domain;}int getOwner(){return 0;}Group* getGroup(){return &g;}
 bool hold(City* pCity,int iCurrentDanger,bool bPrimary,bool bAirlift){ENTRY}
 bool accept(City* cityX,int iPass,int iCurrentDanger){const bool navalAI=!isHuman()&&getDomainType()==DOMAIN_SEA;FIRST return bCheck;}
};
int main(){int cases=0;for(int flags=0;flags<256;++flags)for(int danger=-100;danger<=100;++danger){
 Unit u;u.human=(flags&1)!=0;u.domain=(flags&2)?DOMAIN_SEA:DOMAIN_LAND;u.g.defend=(flags&4)!=0;
 City c;c.owner=(flags&8)?1:0;c.primary=(flags&16)!=0;c.airlift=(flags&32)?1:0;c.tile.enemy=(flags&64)!=0;
 bool primary=(flags&128)!=0;for(int air=0;air<2;++air){
  bool safe=danger==0||(!u.human&&u.domain==DOMAIN_SEA&&danger<0);
  bool gates=c.owner==0&&(!primary||c.primary)&&(!air||c.airlift>0)&&!c.tile.enemy;
  assert(u.hold(&c,danger,primary,air!=0)==(safe&&gates));assert(!u.hold(0,danger,primary,air!=0));++cases;
 }
 for(int pass=0;pass<4;++pass)for(int here=-20;here<=20;++here){c.tile.danger=danger;c.tile.defenders=3;
  bool safe=danger==0||(!u.human&&u.domain==DOMAIN_SEA&&danger<0)||(danger<here&&danger<6);
  assert(u.accept(&c,pass,here)==(pass>0||(u.domain!=DOMAIN_SEA&&u.g.defend)||safe));++cases;
 }
 }printf("PASS %d actual naval retreat conditions: negative/zero/positive danger, all port gates, land/human unchanged, emergency passes preserved\n",cases);}
'''.replace('ENTRY',entry).replace('FIRST',first)
compile_and_run(fixture,'negative_port_danger')
