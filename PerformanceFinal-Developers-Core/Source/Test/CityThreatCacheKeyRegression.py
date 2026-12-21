"""Run the complete city threat function across generic/targeted query order."""
from CityThreatPressureRegression import fixture, body, compile_and_run
from NativeRegression import function

old_block = '\tm_iCityThreat = iValue;\n\tm_iCityThreatModifier = iModifier;'
new_block = function(body, 'if (eTargetTeam == NO_TEAM)')
assert new_block.count('m_iCityThreat = iValue;') == 1
assert new_block.count('m_iCityThreatModifier = iModifier;') == 1
old = body.replace(new_block, old_block).replace('CvCityAI::AI_cityThreat(', 'CvCityAI::brokenKey(')
prefix = fixture[:fixture.index('int main()')]
prefix = prefix.replace('int reference(TeamTypes,int* =NULL);',
                        'int reference(TeamTypes,int* =NULL);int brokenKey(TeamTypes,int* =NULL);')
main = r'''
int main(){int cases=0;
 for(flags=0;flags<64;++flags)for(danger=-10;danger<=10;++danger){
  CvCityAI fresh;int genericModifier,teamModifier;
  int expected=fresh.AI_cityThreat(NO_TEAM,&genericModifier);
  for(int target=98;target<=100;++target){
   CvCityAI targetReference;int expectedTargetModifier=-999;
   int expectedTarget=targetReference.brokenKey(target,&expectedTargetModifier);
   CvCityAI firstTarget;assert(firstTarget.AI_cityThreat(target,&teamModifier)==expectedTarget);
   assert(teamModifier==expectedTargetModifier);
   assert(firstTarget.m_iCityThreat==-1);
   int actualModifier=-999;
   assert(firstTarget.AI_cityThreat(NO_TEAM,&actualModifier)==expected);
   assert(actualModifier==genericModifier);
   CvCityAI firstGeneric;assert(firstGeneric.AI_cityThreat(NO_TEAM)==expected);
   assert(firstGeneric.AI_cityThreat(target,&teamModifier)==expectedTarget);
   assert(teamModifier==expectedTargetModifier);
   int calls=queries;
   assert(firstGeneric.AI_cityThreat(NO_TEAM,&actualModifier)==expected);
   assert(queries==calls&&actualModifier==genericModifier);
   ++cases;
  }
 }
 flags=32;danger=0;CvCityAI broken,good;
 int modifier=-1;int expected=good.AI_cityThreat(NO_TEAM,&modifier);
 assert(modifier==7);
 broken.brokenKey(98);assert(broken.AI_cityThreat(NO_TEAM)!=expected);
 good.AI_cityThreat(98);assert(good.AI_cityThreat(NO_TEAM,&modifier)==expected&&modifier==7);
 printf("PASS %d complete city-threat cache sequences: targeted-first, generic-first, 3 teams, score/modifier isolation, generic cache hits and targeted return modifiers retained; old key contamination reproduced\n",cases);
}
'''
compile_and_run(prefix + old + main, 'city_threat_cache_key')
