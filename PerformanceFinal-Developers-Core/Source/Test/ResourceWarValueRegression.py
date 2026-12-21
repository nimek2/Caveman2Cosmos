"""Actual indexed war values vs old full-map formulas and declared reveal policy."""
from NativeRegression import ROOT, function, compile_and_run
from GlobalBonusIndexRegression import source as resource_fixture
import subprocess

current=(ROOT/'Sources/CvTeamAI.cpp').read_text('latin1')
previous=subprocess.check_output(['git','show','9a782e912:Sources/CvTeamAI.cpp'],cwd=ROOT).decode('latin1')
source=resource_fixture[:resource_fixture.index('unsigned seed=123;')]
source=source.replace('struct Bonus{int reveal;', 'struct Bonus{int objective;int getAIObjective()const{return objective;}int reveal;')
source=source.replace('bool tech[5],force[12];', 'bool tech[5],force[12],obsolete[12];bool isBonusObsolete(int b)const{return obsolete[b];}')
source=source.replace('struct CvPlot{','struct CvCity;struct CvPlot{bool water,adjacent[4];CvCity*working;')
source=source.replace('int getX()const', '''bool isWater()const{return water;}int getTeam()const{return owner;}
 bool isAdjacentTeam(int t,bool)const{return adjacent[t];}CvCity*getWorkingCity()const{return working;}
 int getNonObsoleteBonusType(int t)const{return m_eBonusType<0||teams[t].isBonusObsolete(m_eBonusType)?NO_BONUS:m_eBonusType;}
 int knownNonObsoleteBonusType(int t)const{return getBonusType(t)<0?NO_BONUS:getNonObsoleteBonusType(t);}
 int getX()const''')
source=source.replace('struct CvCity{int owner,culture;', 'struct CvCity{int close[4];int AI_playerCloseness(int p)const{return close[p];}int owner,culture;')
source+=r'''
#define PROFILE_EXTRA_FUNC()
#define FAssert assert
#define MAX_PC_PLAYERS MAX_PLAYERS
typedef int PlayerTypes;
struct WarPlayer{int id,values[12];bool isAliveAndTeam(int t)const{return id==t;}int AI_bonusVal(int b)const{return values[b];}}players[4];
#define GET_PLAYER(x) players[x]
struct WarState{int id;int getID()const{return id;}int getAliveCount()const{return 1;}
 bool isBonusObsolete(int b)const{return teams[id].obsolete[b];}
 int AI_calculateAdjacentLandPlots(int t)const{int n=0;for(const CvPlot&p:GC.map.tiles)if(p.owner==t&&!p.water&&p.adjacent[id])++n;return n;}};
struct WarBefore:WarState{int AI_calculatePlotWarValue(int)const;int AI_calculateBonusWarValue(int)const;};
struct WarAfter:WarState{int AI_calculatePlotWarValue(int)const;int AI_calculateBonusWarValue(int)const;};
struct WarExpected:WarState{int AI_calculateBonusWarValue(int)const;};
'''
for signature in ('int CvTeamAI::AI_calculatePlotWarValue(', 'int CvTeamAI::AI_calculateBonusWarValue('):
    source+=function(previous,signature).replace('CvTeamAI::','WarBefore::')+'\n'
    source+=function(current,signature).replace('CvTeamAI::','WarAfter::')+'\n'
source+=function(previous,'int CvTeamAI::AI_calculateBonusWarValue(').replace('CvTeamAI::','WarExpected::').replace(
    'getNonObsoleteBonusType(getID())','knownNonObsoleteBonusType(getID())')+'\n'
source+=r'''
unsigned seed=171;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
int main(){GC.map.tiles.resize(97);CvCity cities[4];
 for(int b=0;b<12;++b){GC.bonus[b].reveal=b%6-1;GC.bonus[b].objective=rnd(8);}
 for(int i=0;i<97;++i){CvPlot&p=GC.map.tiles[i];p.id=i;p.owner=rnd(5)-1;p.m_eBonusType=rnd(13)-1;}
 GC.map.rebuildOwnedResourcePlotCache();long checks=0,policyChanges=0;
 for(int event=0;event<5000;++event){CvPlot&p=GC.map.tiles[rnd(97)];int old=p.m_eBonusType;p.m_eBonusType=rnd(13)-1;GC.map.updateBonusPlot(p,old);
  for(CvPlot&x:GC.map.tiles){x.owner=rnd(5)-1;x.water=rnd(2);x.working=rnd(2)?&cities[rnd(4)]:0;for(bool&v:x.adjacent)v=rnd(2);}
  for(int t=0;t<4;++t){players[t].id=t;for(int b=0;b<12;++b){players[t].values[b]=rnd(71);teams[t].force[b]=rnd(7)==0;teams[t].obsolete[b]=rnd(5)==0;}
   for(bool&v:teams[t].tech)v=event%2==0||rnd(2);for(int&v:cities[t].close)v=rnd(3)-1;
  }
  for(int a=0;a<4;++a)for(int b=-1;b<4;++b)if(a!=b){WarBefore before;WarAfter after;WarExpected expected;before.id=after.id=expected.id=a;
   assert(before.AI_calculatePlotWarValue(b)==after.AI_calculatePlotWarValue(b));++checks;
   int value=after.AI_calculateBonusWarValue(b);assert(value==expected.AI_calculateBonusWarValue(b));++checks;
   if(event%2==0)assert(value==before.AI_calculateBonusWarValue(b));
   else if(value!=before.AI_calculateBonusWarValue(b))++policyChanges;
  }
 }
 assert(policyChanges>0);assert(GC.map.builds==1);
 printf("PASS resource war values: %ld actual indexed/full-map formula comparisons, 5000 resource and owner events; native plot objective unchanged; reveal-policy differences explicit in %ld cases\n",checks,policyChanges);
}
'''
if __name__=='__main__':compile_and_run(source,'resource_war_values')
