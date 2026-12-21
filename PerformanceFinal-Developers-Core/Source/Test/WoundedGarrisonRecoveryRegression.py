"""Actual optional recovery branch; preserve urgent defense and mixed groups."""
from NativeRegression import ROOT,function,compile_and_run
s=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),'void CvUnitAI::AI_cityDefenseMove(')
block=function(s[s.index('// Safe-city garrisons'):],'if (!bDanger')
assert s.index('if (bDanger)')<s.index('AI_guardCityBestDefender()')<s.index('// Safe-city garrisons')<s.index('AI_travelToUpgradeCity()')<s.index('AI_guardCity(true)')
fixture=r'''
#include <cassert>
#include <cstdio>
enum{DOMAIN_LAND,DOMAIN_SEA,MISSION_HEAL};
struct Group{int size,orders;int getNumUnits(){return size;}void pushMission(int m){assert(m==MISSION_HEAL);++orders;}};
struct Plot{bool city,own,hazard;int* getPlotCity(){return city?(int*)this:0;}int getOwner(){return own?0:1;}int getTotalTurnDamage(Group*){return hazard?1:0;}};
struct Unit{bool human,always,healable,cargo;int domain,damage,maxhp;Group g;Plot p;
 bool isHuman(){return human;}bool isCargo(){return cargo;}int getDomainType(){return domain;}Group* getGroup(){return &g;}int getDamage(){return damage;}int getMaxHP(){return maxhp;}
 bool isAlwaysHeal(){return always;}Plot* plot(){return &p;}int getOwner(){return 0;}bool canHeal(Plot*){return healable;}
 void update(bool bDanger){BLOCK}
};
int main(){int cases=0,holds=0;
 for(int flags=0;flags<512;++flags)for(int hp=50;hp<=200;hp+=50)for(int damage=0;damage<hp;++damage){
 Unit u;u.cargo=(flags&256)!=0;u.human=(flags&1)!=0;u.domain=(flags&2)?DOMAIN_SEA:DOMAIN_LAND;u.g.size=(flags&4)?2:1;u.g.orders=0;
 u.always=(flags&8)!=0;u.p.city=(flags&16)==0;u.p.own=(flags&32)==0;u.p.hazard=(flags&64)!=0;u.healable=(flags&128)==0;u.damage=damage;u.maxhp=hp;
 for(int danger=0;danger<2;++danger){u.g.orders=0;u.update(danger!=0);
 bool expected=flags==0&&danger==0&&damage*4>=hp;
 assert(u.g.orders==(expected?1:0));++cases;if(expected)++holds;
 }
 }assert(holds>0);printf("PASS %d actual wounded-garrison branches: proportional HP, urgent defense, humans, domains, mixed groups, always-heal, own cities, hazards and canHeal; no path/cache\n",cases);
}
'''.replace('BLOCK',block)
compile_and_run(fixture,'wounded_garrison_recovery')
