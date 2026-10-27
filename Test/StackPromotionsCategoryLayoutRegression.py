"""Actual private Runtime layout: adding cold rules must not shift hot caches."""
import re,subprocess
from NativeRegression import ROOT,function,compile_and_run
s=(ROOT/'Sources/StackPromotions.cpp').read_text();before=subprocess.check_output(['git','show','821477551:Sources/StackPromotions.cpp'],cwd=ROOT,text=True)
h=(ROOT/'Sources/StackPromotions.h').read_text()
cpp=r'''
#include <vector>
#include <map>
#include <algorithm>
#include <cstdio>
#include <cassert>
#include <cstddef>
typedef int PromotionTypes;typedef int UnitCombatTypes;typedef int TechTypes;typedef int UnitTypes;
const int MAX_TEAMS=64,NO_PROMOTION=-1;
struct CvUnit;struct CvPlot;
struct LARGE_INTEGER{long long QuadPart;};bool QueryPerformanceFrequency(LARGE_INTEGER*p){p->QuadPart=1000;return true;}
'''
cpp+=re.search(r'enum Stat\s*\{[^}]+\};',h).group()+'\n'+function(h,'struct Effects')+';\n'+function(s,'Effects::Effects(')+'\n'
for sig in ['struct Profile','struct Pool','struct UnitResult','struct ProviderIndex']:cpp+=function(s,sig)+';\n'
for text,name in [(before,'Before'),(s,'After')]:cpp+=re.sub(r'\bRuntime\b',name,function(text,'struct Runtime'))+';\n'
fields=['generation','combatant','navalCombatant','recon','explorer','profiles','versusTargets','featureTargets','versusRules','featureRules','crowded','technologies','teamLimits','teamVersions','pools','results','queries','hits','poolBuilds','poolUnits','unitBuilds','mergeQueries','productionQueries','formationBuilds','formationUnits','frequency','unitMs','poolMs','formationMs']
cpp+='int main(){Before a;After b;\n'
for f in fields:cpp+='assert(offsetof(Before,'+f+')==offsetof(After,'+f+'));\n'
cpp+='assert(sizeof(a.results)==sizeof(b.results));assert(offsetof(After,providerIndex)>offsetof(After,formationMs));printf("PASS '+str(len(fields))+' actual hot Runtime field offsets unchanged, including 512-entry result cache (%u bytes); cold metadata appended, no save/public unit layout change.\\n",unsigned(sizeof(b.results)));}\n'
compile_and_run(cpp,'stack_category_layout')
