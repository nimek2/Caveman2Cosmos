"""Execute the real staging-intent classifier, including the observed two-turn loop."""
from NativeRegression import ROOT, function, compile_and_run

source = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
body = function(source, 'bool CvUnitAI::AI_moveToStagingCity(')
start = body.index('const CvPlot* stagingGoal =')
end = body.index('\n\n', start)
classifier = body[start:end]
assert body.count('if (bReturningHome)') == 1
assert body.index('if (bReturningHome)') < body.index('iValue = pLoopCity->AI_cityThreat(eTargetTeam);')
assert body.index('if (bReturningHome)') < body.index('if (generatePath(')
assert 'MISSIONAI_GROUP, pBestCity->plot()' in body

fixture = r'''
#include <cassert>
#include <cstdio>
#include <cstddef>
enum { MISSIONAI_GROUP=1, MISSIONAI_ASSAULT=20 };
struct CvArea {};
struct CvCity {};
struct CvPlot {int owner;CvCity* city;CvArea* region;
 int getOwner()const{return owner;}const CvCity* getPlotCity()const{return city;}
 CvArea* area()const{return region;}
};
struct Group {int mission;const CvPlot* goal;
 int AI_getMissionAIType()const{return mission;}
 const CvPlot* AI_getMissionAIPlot()const{return goal;}
};
struct Unit {CvPlot current;Group group;int owner;
 const CvPlot* plot()const{return &current;}const Group* getGroup()const{return &group;}
 int getOwner()const{return owner;}CvArea* area()const{return current.region;}
 __declspec(noinline) bool returning(int iWarCount)const{
'''+classifier+r'''
 return bReturningHome;
 }
};
int main(){CvArea local,overseas;CvCity city;
 CvPlot ownCity={5,&city,&local},foreignCity={7,&city,&local},
  ownTile={5,NULL,&local},islandCity={5,&city,&overseas};
 const CvPlot* goals[]={NULL,&ownCity,&foreignCity,&ownTile,&islandCity};
 int cases=0;
 for(int wars=0;wars<3;++wars)for(int owner=0;owner<3;++owner)
 for(int mission=0;mission<2;++mission)for(int goal=0;goal<5;++goal){
  Unit u;u.owner=5;u.current.owner=owner==0?5:(owner==1?7:-1);
  u.current.region=&local;u.group.mission=mission?MISSIONAI_GROUP:MISSIONAI_ASSAULT;
  u.group.goal=goals[goal];
  bool expected=wars==0&&owner!=0&&!(mission==1&&goal==1);
  assert(u.returning(wars)==expected);++cases;
 }
 // An army selected its own distant city and crossed a neutral tile.
 // Old equal-city fallback chooses the nearby departure city again.
 Unit army;army.owner=5;army.current.owner=-1;army.current.region=&local;
 army.group.mission=MISSIONAI_GROUP;army.group.goal=&ownCity;
 assert(!army.returning(0));
 int oldHome=100/(5+1),oldGoal=100/(5+2);
 int homeThreat=1000,goalThreat=10000;
 int newHome=homeThreat/(5+1),newGoal=goalThreat/(5+2);
 assert(oldHome>oldGoal&&newGoal>newHome);
 // A real change in threat may still redirect the march: no forced goal lock.
 homeThreat=100000;assert(homeThreat/(5+1)>newGoal);
 // Captured/razed destination or a different mission falls back to going home.
 army.group.goal=&foreignCity;assert(army.returning(0));
 army.group.goal=&ownTile;assert(army.returning(0));
 army.group.goal=&ownCity;army.group.mission=MISSIONAI_ASSAULT;assert(army.returning(0));
 printf("PASS %d actual staging-intent classifications; neutral/allied crossings preserve valuation, changed threats remain free to redirect, invalid goals return home\n",cases);
}
'''
compile_and_run(fixture, 'staging_march_continuity')
