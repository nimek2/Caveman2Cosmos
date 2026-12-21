"""Support missions must execute their selected safe path with the same flags."""
from NativeRegression import ROOT, function, compile_and_run

source = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
helper = function(source, 'bool CvUnitAI::generateSafePathforVulnerable(')
assert 'generatePath(pToPlot, MOVE_WITH_CAUTION, true, piPathTurns)' in helper
fixtures = []
for name, mission in [('AI_fulfillPropertyControlNeed', 'MISSIONAI_PROPERTY_CONTROL_RESPONSE'),
                      ('AI_fulfillCityHealerNeed', 'MISSIONAI_HEAL_SUPPORT')]:
    body = function(source, 'bool CvUnitAI::'+name+'(')
    start = body.index('return getGroup()->pushMissionInternal(MISSION_MOVE_TO, endTurnPlot->getX()')
    end = body.index(';', start)+1
    dispatch = body[start:end]
    assert mission in dispatch
    fixtures.append('bool '+name+'(Plot* endTurnPlot, Plot* bestCity){'+dispatch+'}')

fixture = r'''
#include <cassert>
#include <cstdio>
enum{MOVE_WITH_CAUTION=8,MOVE_IGNORE_DANGER=4,MISSION_MOVE_TO=3,
 MISSIONAI_PROPERTY_CONTROL_RESPONSE=31,MISSIONAI_HEAL_SUPPORT=32};
struct Plot{int x,y;int getX(){return x;}int getY(){return y;}Plot* plot(){return this;}};
struct Group{int calls,flags,mission;Plot* target;bool accepted;
 bool pushMissionInternal(int m,int x,int y,int f,bool a,bool b,int ai,Plot* goal){
  assert(m==MISSION_MOVE_TO&&x==8&&y==9&&!a&&!b);++calls;flags=f;mission=ai;target=goal;return accepted;
 }};
struct Unit{Group g;Group* getGroup(){return &g;}DISPATCH};
int main(){int cases=0;Plot next={8,9},city={77,15};
 for(int repeat=0;repeat<10000;++repeat)for(int success=0;success<2;++success){
  Unit u;u.g.calls=0;u.g.accepted=success!=0;
  assert(u.AI_fulfillPropertyControlNeed(&next,&city)==(success!=0));
  assert(u.g.flags==MOVE_WITH_CAUTION&&u.g.mission==MISSIONAI_PROPERTY_CONTROL_RESPONSE&&u.g.target==&city);
  assert(u.AI_fulfillCityHealerNeed(&next,&city)==(success!=0));
  assert(u.g.flags==MOVE_WITH_CAUTION&&u.g.mission==MISSIONAI_HEAL_SUPPORT&&u.g.target==&city);
  assert(u.g.calls==2);cases+=2;
 }
 printf("PASS %d actual support dispatches: safe flags, end-turn coordinates, final city, mission identity, failure propagation, one order each\n",cases);
}
'''.replace('DISPATCH', '\n'.join(fixtures))
compile_and_run(fixture, 'support_mission_safety')
