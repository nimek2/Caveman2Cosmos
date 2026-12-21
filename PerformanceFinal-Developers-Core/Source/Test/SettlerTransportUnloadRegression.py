"""Execute actual obsolete-transport fallback: unloading commits to a real change.
No reconstructed selector, game process or synthetic timing claim.
"""
import subprocess
from NativeRegression import ROOT,compile_and_run
before=subprocess.check_output(['git','show','65736a33f:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1').replace('\r\n','\n')
after=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1').replace('\r\n','\n')
def block(source):
 start=source.index('// Carracks cause problems for transport upgrades')
 end=source.index('\n\tif (AI_retreatToCity(true))',start)
 return source[start:end]
fixture=r'''
#include <cassert>
#include <cstdio>
#include <vector>
enum {NO_UNIT=-1,UNITAI_SETTLER_SEA=29,UNITAI_EXPLORE_SEA=0,UNITAI_SPY_SEA=1,UNITAI_MISSIONARY_SEA=2,UNITAI_ATTACK_SEA=3};
typedef int UnitTypes;typedef int UnitAITypes;
#define GET_PLAYER(x) player
#define FAssert(x)
struct CvArea{};
struct CvPlot {bool city,water;int owner;CvArea region;
 bool isCity()const{return city;}int getOwner()const{return owner;}CvArea* waterArea(){return water?&region:NULL;}};
struct Player {int best,impassable,bestImpassable,counts[4],values[4];
 void AI_bestCityUnitAIValue(int role,void*,int* type){assert(role==UNITAI_SETTLER_SEA);*type=best;}
 int AI_unitImpassableCount(int type){return type==0?impassable:bestImpassable;}
 int AI_totalUnitAIs(int role){return counts[role];}
 int AI_unitValue(int,int role,CvArea*){return values[role];}}player;
struct Group {int cargo,unloads;std::vector<int> events;
 void unloadAll(){++unloads;cargo=0;events.push_back(0);}};
struct CvUnitAI {CvPlot tile;Group group;int role,dispatch,scraps;bool upgrade;
 CvPlot* plot(){return &tile;}CvArea* area(){return &tile.region;}int getOwner()const{return 0;}
 int getUnitType()const{return 0;}int AI_getUnitAIType()const{return role;}Group* getGroup(){return &group;}
 bool upgradeAvailable(int,int)const{return upgrade;}
 void AI_setUnitAIType(int x){role=x;group.events.push_back(1);}
 void go(int x){dispatch=x;group.events.push_back(2);}
 void AI_exploreSeaMove(){go(0);}void AI_spySeaMove(){go(1);}void AI_missionarySeaMove(){go(2);}void AI_attackSeaMove(){go(3);}
 void scrap(){++scraps;group.events.push_back(3);}
 void legacy();void updated();};
'''
fixture+='void CvUnitAI::legacy(){'+block(before)+'}\n'
fixture+='void CvUnitAI::updated(){'+block(after)+'}\n'
fixture+=r'''
CvUnitAI make(int cargo,bool city,int owner,bool water,bool upgrade){CvUnitAI u;u.tile.city=city;u.tile.owner=owner;u.tile.water=water;
 u.group.cargo=cargo;u.group.unloads=0;u.role=UNITAI_SETTLER_SEA;u.dispatch=-1;u.scraps=0;u.upgrade=upgrade;return u;}
int main(){int tested=0,repaired=0;
 for(int mask=0;mask<256;++mask)for(int cargo=0;cargo<3;++cargo)for(int city=0;city<2;++city)
 for(int owner=0;owner<2;++owner)for(int water=0;water<2;++water)for(int upgrade=0;upgrade<2;++upgrade)
 for(int oldImp=0;oldImp<2;++oldImp)for(int bestImp=0;bestImp<2;++bestImp)for(int best=-1;best<=1;++best){
  player.best=best;player.impassable=oldImp;player.bestImpassable=bestImp;
  for(int i=0;i<4;++i){player.counts[i]=(mask>>i)&1;player.values[i]=(mask>>(4+i))&1;}
  CvUnitAI a=make(cargo,city!=0,owner,water!=0,upgrade!=0),b=a;
  bool obsolete=city&&owner==0&&best==1&&!bestImp&&!upgrade;
  int expected=-1;if(obsolete&&!oldImp&&water){
   for(int i=0;i<4;++i)if(player.values[i]&&(i==3||!player.counts[i])){expected=i;break;}}
  bool committed=obsolete&&(oldImp||expected>=0);
  a.legacy();b.updated();
  assert(b.group.unloads==(committed?1:0));assert(b.group.cargo==(committed?0:cargo));
  assert(b.scraps==(obsolete&&oldImp?1:0));assert(b.dispatch==expected);
  assert(b.role==(expected>=0?expected:UNITAI_SETTLER_SEA));
  assert(a.scraps==b.scraps&&a.dispatch==b.dispatch&&a.role==b.role);
  if(committed||!obsolete){assert(a.group.unloads==b.group.unloads&&a.group.cargo==b.group.cargo&&a.group.events==b.group.events);}
  else {assert(a.group.unloads==1&&b.group.unloads==0);if(cargo)++repaired;}
  // No stale cargo survives a real role switch; ordering remains unload, change, dispatch.
  if(expected>=0){assert(b.group.events.size()==3&&b.group.events[0]==0&&b.group.events[1]==1&&b.group.events[2]==2);}
  ++tested;
 }
 // Repeated visits to the fallback cannot evict a valid ship's passengers.
 player.best=1;player.impassable=player.bestImpassable=0;
 for(int i=0;i<4;++i){player.counts[i]=1;player.values[i]=0;}
 CvUnitAI retained=make(8,true,0,true,false);for(int turn=0;turn<30;++turn)retained.updated();
 assert(retained.group.cargo==8&&retained.group.unloads==0&&retained.role==UNITAI_SETTLER_SEA);
 printf("PASS %d actual old/new fallback cases, %d loaded no-change cases repaired; 30 repeated decisions retain passengers. Role priority, scrap, real conversions, upgrade, foreign ports, missing water area and group cargo preserved.\n",tested,repaired);
}
'''
compile_and_run(fixture,'settler_transport_unload')
