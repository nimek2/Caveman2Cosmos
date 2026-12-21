"""Isolate this campaign's pruning from earlier worker optimizations."""
import ast
import re
import subprocess
from CityBuildingStatsRegression import ROOT, function, compile_and_run

tree=ast.parse((ROOT/'Test/WorkerSelectionOptimizationRegression.py').read_text())
fixture=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='relocation' for t in n.targets) and isinstance(n.value,ast.Constant))
old=subprocess.check_output(['git','show','8001c4c89:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
current=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
def prefix(text,name):
    f=function(text,'bool CvUnitAI::AI_nextCityToImprove(')
    f=f[:f.index('\n\tif (pBestPlot != NULL && pBestCity != NULL)')]
    f=f.replace('CvUnitAI::AI_nextCityToImprove','CvUnitAI::'+name)
    f=re.sub(r'foreach_\(const CvCity \* pLoopCity, GET_PLAYER\(getOwner\(\)\).cities\(\)\)\s*\{',
             'for(size_t ci=0;ci<player.cities().size();++ci){const CvCity* pLoopCity=player.cities()[ci];',f)
    return f+'\nresultPlot=pBestPlot;resultCity=pBestCity;resultBuild=eBestBuild;return pBestPlot!=NULL||pBestCity!=NULL;\n}\n'
fixture=fixture.replace('WORKER_HEADER',str(ROOT/'Sources/WorkerImprovementPathLimit.h').replace('\\','/'))
fixture=fixture.replace('assert(x==y&&a.resultPlot==b.resultPlot&&a.resultBuild==b.resultBuild);', 'assert(a.resultPlot==b.resultPlot&&a.resultBuild==b.resultBuild);if(a.human||a.resultPlot)assert(x==y);else assert(!y&&b.resultCity==NULL);')
fixture=fixture.replace('if(a.resultPlot==NULL)assert(a.resultCity==b.resultCity);','if(a.human&&a.resultPlot==NULL)assert(a.resultCity==b.resultCity);')
fixture=fixture.replace('FUNCTIONS',prefix(old,'before')+'\n'+prefix(current,'after'))
if __name__=='__main__':compile_and_run(fixture,'worker_relocation_incumbent')
