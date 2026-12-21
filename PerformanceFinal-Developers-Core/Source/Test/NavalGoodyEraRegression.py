"""Compile the shared era guard; verify hut/island search work is skipped."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from NativeRegression import function, compile_and_run

root = Path(__file__).resolve().parents[1]
text = (root/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
body = function(text, 'bool CvUnitAI::AI_goody(int iRange)')
guard = re.search(r'const int industrialEra = GC\.getInfoTypeForString\("C2C_ERA_INDUSTRIAL"\);\s*if \(industrialEra >= 0 && GET_PLAYER\(getOwner\(\)\).getCurrentEra\(\) >= industrialEra\)\s*\{\s*return false;\s*\}', body)
assert guard, 'Shared era guard must precede expensive search and instrumentation'
assert guard.end() < body.index('NAVAL_DIAG_PHASE') < body.index('CvReachablePlotSet')
era_xml = ET.parse(root/'Assets/XML/GameInfo/CIV4EraInfos.xml')
eras = [next(c.text for c in node if c.tag.split('}')[-1] == 'Type')
        for node in era_xml.iter() if node.tag.split('}')[-1] == 'EraInfo']
industrial = eras.index('C2C_ERA_INDUSTRIAL')
assert eras.index('C2C_ERA_RENAISSANCE') == industrial - 1
# The ship caller uses the same shared entry point as scouts and explorers.
assert text.count('AI_goody(2)') == 1
fixture = r'''
#include <cassert>
#include <cstring>
#include <cstdio>
int era=0, cutoff=0, calls=0, after=0;bool success=false;
struct Globals {int getInfoTypeForString(const char* name){assert(!strcmp(name,"C2C_ERA_INDUSTRIAL"));return cutoff;}} GC;
struct Player {int getCurrentEra(){return era;}} player;
#define GET_PLAYER(owner) player
int getOwner(){return 3;}
bool AI_goody(int range){assert(range==2);GUARD ++calls;return success;}
void decide(){if(AI_goody(2))return;++after;}
int main(){
 for(era=-1;era<@ERA_COUNT@;++era)for(int win=0;win<2;++win){
  cutoff=@INDUSTRIAL@;calls=after=0;success=win!=0;decide();
  assert(calls==(era<cutoff?1:0));
  assert(after==((era<cutoff&&success)?0:1));
 }
 cutoff=-1;era=@ERA_COUNT@;calls=after=0;success=false;decide();assert(calls==1&&after==1);
 puts("PASS actual shared guard: all XML eras, Renaissance/Industrial boundary, no late hut/island search work, return/fallthrough and missing-era fallback");
}
'''.replace('GUARD', guard.group(0)).replace('@ERA_COUNT@', str(len(eras))).replace('@INDUSTRIAL@', str(industrial))
compile_and_run(fixture, 'naval_goody_era')
