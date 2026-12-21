"""Execute actual early refuge action, including escort release and general exception."""
from NativeRegression import ROOT, function, compile_and_run

body = function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),
                'bool CvUnitAI::AI_retreatToCity(')
action = body[body.index('const bool aiUnit ='):body.index('const int iSearchRange =')]
fixture = r'''
#include <cassert>
#include <cstdio>
enum {MISSION_SKIP=1,UNITAI_GENERAL=2};
struct Unit;
struct Plot{bool enemy;bool isVisibleEnemyUnit(Unit*){return enemy;}};
struct City{Plot tile;int owner,airlift;bool primary;City* area(){return this;}
 Plot* plot(){return &tile;}int getOwner(){return owner;}int getMaxAirlift(){return airlift;}};
struct Player{bool AI_isPrimaryArea(City* c){return c->primary;}} player;
#define GET_PLAYER(x) player
struct Group{bool defend;int orders;bool canDefend(){return defend;}
 void pushMission(int mission){assert(mission==MISSION_SKIP);++orders;}};
struct Unit{bool human,defend;int role,detached;Group group;
 bool isHuman(){return human;}bool canDefend(){return defend;}int getOwner(){return 0;}
 int AI_getUnitAIType(){return role;}Group* getGroup(){return &group;}
 void joinGroup(void*){++detached;}
 bool hold(City* pCity,int iCurrentDanger,bool bPrimary,bool bAirlift){ACTION return false;}
};
int main(){int cases=0;
 for(int bits=0;bits<1024;++bits)for(int danger=-3;danger<=3;++danger){
 Unit u;u.human=(bits&1)!=0;u.defend=(bits&2)!=0;u.group.defend=(bits&4)!=0;
 u.role=(bits&8)?UNITAI_GENERAL:0;u.detached=u.group.orders=0;
 City c;c.owner=(bits&16)?1:0;c.primary=(bits&32)!=0;c.airlift=(bits&64)?1:0;
 c.tile.enemy=(bits&128)!=0;bool primary=(bits&256)!=0,air=(bits&512)!=0;
 bool expected=(danger==0||(!u.human&&danger<0))&&c.owner==0&&(!primary||c.primary)&&(!air||c.airlift>0)&&!c.tile.enemy;
 assert(u.hold(&c,danger,primary,air)==expected);
 assert(u.group.orders==(expected?1:0));
 assert(u.detached==(expected&&!u.defend&&u.group.defend&&u.role!=UNITAI_GENERAL?1:0));
 Unit none=u;none.detached=none.group.orders=0;assert(!none.hold(0,danger,primary,air));
 assert(none.detached==0&&none.group.orders==0);++cases;
 }
 printf("PASS %d actual refuge actions: one SKIP, escort release only after arrival, general escorts retained, all ownership/airlift/primary/enemy gates, no extra commands\n",cases);
}
'''.replace('ACTION', action)
compile_and_run(fixture, 'signed_refuge_action')
