"""Production worker selector before/after cached-proposal ordering."""
import ast,subprocess
from NativeRegression import ROOT,function,compile_and_run
t=ast.parse((ROOT/'Test/WorkerSelectionOptimizationRegression.py').read_text())
fixture=next(ast.literal_eval(n.value)for n in t.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='fixture'for t in n.targets))
old=subprocess.check_output(['git','show','6678cbde6:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
b=function(old,'bool CvUnitAI::AI_bestCityBuild(')
functions='\n'.join([b.replace('CvUnitAI::AI_bestCityBuild','CvUnitAI::before'),b.replace('CvUnitAI::AI_bestCityBuild','CvUnitAI::corrected'),function(new,'bool CvUnitAI::AI_bestCityBuild(').replace('CvUnitAI::AI_bestCityBuild','CvUnitAI::after')])
fixture=fixture.replace('WORKER_HEADER','WorkerImprovementPathLimit.h').replace('FUNCTIONS',functions)
fixture=fixture.replace('assert(got==ref);','if(!(got==ref)){printf("FAIL trial %d got %d:%d ref %d:%d\\n",trial,got.ok,got.ok?got.plot->id:-1,ref.ok,ref.ok?ref.plot->id:-1);fflush(stdout);}assert(got==ref);',1)
compile_and_run(fixture,'worker_fallback_order')
