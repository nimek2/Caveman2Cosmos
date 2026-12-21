"""Execute the real pillager decision prefix and the shared generic property policy."""
from NativeRegression import ROOT, function, compile_and_run
from PropertyStationingRegression import fixture as property_fixture

s = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
f = function(s, 'void CvUnitAI::AI_pillageMove()')
prefix = f[:f.index('\tbool bCity = plot()->isCity();')]
fixture = property_fixture[:property_fixture.index('int main(){')]
fixture = fixture.replace('MISSIONAI_INVESTIGATOR_MAINTAIN=7',
    'MISSIONAI_INVESTIGATOR_MAINTAIN=7,MISSIONAI_INFILTRATOR_MAINTAIN,MISSION_SKIP')
fixture = fixture.replace('struct Group {', '''struct Group {
 int holds;
 void pushMission(int m,int,int,int,bool,bool,int ai,const CvPlot* p){assert(m==MISSION_SKIP&&ai==MISSIONAI_INFILTRATOR_MAINTAIN&&p->city);++holds;}
''')
fixture = fixture.replace('bool buildup,wanted;', '''bool human;int urgent,visited,planned;
 bool isHuman()const{return human;}
 bool AI_selectStatus(bool){visited|=1;return urgent==1;}
 bool AI_heal(int,int){visited|=2;return urgent==2;}
 bool AI_cityAttack(int,int){visited|=4;return urgent==3;}
 bool AI_anyAttack(int,int){visited|=8;return urgent==4;}
 Group* getGroup(){return &group;}
 void AI_pillageMove();
 bool buildup,wanted;''')
fixture += '\n#define PROFILE_FUNC()\n'+prefix+'\n ++planned;\n}\n'
fixture += r'''
int main(){
 GC.properties.resize(2);GC.properties[0].weight=-100;GC.properties[1].weight=100;
 CvCity city;city.owner=1;CvPropertySourceConstant effect;
 effect.type=PROPERTYSOURCE_CONSTANT;effect.object=GAMEOBJECT_CITY;effect.property=0;effect.amount=25;
 int cases=0;
 for(int bits=0;bits<64;++bits)for(int urgent=0;urgent<=4;++urgent){
  CvUnitAI u;u.owner=u.ownTeam=0;u.tile.team=1;u.tile.city=(bits&1)?NULL:&city;
  u.buildup=!(bits&2);u.wanted=(bits&4)!=0;u.group.hidden=!(bits&8);
  u.human=(bits&16)!=0;team.attitude=(bits&32)?0:-50;
  u.info.effects.sources.push_back(&effect);u.urgent=urgent;u.visited=u.planned=u.group.holds=0;
  u.AI_pillageMove();
  const bool hold=bits==0&&urgent==0;
  assert(u.group.holds==(hold?1:0));assert(u.planned==(urgent==0&&!hold));
  assert(u.visited==(urgent==1?1:urgent==2?3:urgent==3?7:15));++cases;
 }
 puts("PASS 320 actual pillager decision prefixes: harmful hidden foreign-city BuildUp held; healing/attacks/status first; humans, wanted, visibility, diplomacy and outside-city movement preserved");
}
'''
if __name__ == '__main__':
    assert f.index('AI_anyAttack(') < f.index('infiltratorWorkingLocally(') < f.index('AI_paradrop(') < f.index('AI_pillageRange(')
    compile_and_run(fixture, 'pillage_buildup')
