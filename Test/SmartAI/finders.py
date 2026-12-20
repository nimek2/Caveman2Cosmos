"""Compile the eight DLL finders with the old FAStar rules and a portable graph adapter."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

here = Path(__file__).resolve().parent
src = here.parents[1] / 'Sources'

def read(name):
    return (src / (name+'.cpp')).read_text('latin1')

def function(text, signature):
    pos = text.index(signature)
    return text[pos:text.index('\n}',pos)+2]+'\n'

def between(text, first, last):
    pos = text.index(first)
    return text[pos:text.index(last,pos)]

rules = read('CvGameCoreUtils')
plot = read('CvPlot')
maps = read('CvMap')
callbacks = ''.join(function(rules, 'int '+name+'(') for name in (
    'potentialIrrigation','checkFreshWater','changeIrrigated','stepDestValid','stepHeuristic',
    'stepCost','stepValid','teamStepValid','stepAdd','routeValid','borderValid','areaValid',
    'joinArea','plotGroupValid','countRegion','countPlotGroup'))
methods = between(plot, 'namespace\n{\n\t// One source and one diplomatic policy', 'bool CvPlot::isHasPathToEnemyCity(')
methods += function(plot, 'int CvPlot::calculatePathDistanceToPlot(')
methods += function(plot, 'int CvPlot::countRegionPlots(')
methods += function(plot, 'void CvPlot::updateIrrigated(')
methods += function(maps, 'int CvMap::calculatePathDistance(')
methods += function(maps, 'void CvMap::resetPathDistance(')
for setter in ('setArea','setPlotType','setTerrainType','setFeatureType'):
    body = function(plot, 'void CvPlot::'+setter+'(')
    assert 'SmartPath::clearStepDistances()' in body
    if setter in ('setTerrainType','setFeatureType'):
        assert 'wasImpassable != isImpassable()' in body
plunder = function(read('CvUnit'), 'void CvUnit::updatePlunder(')
methods += plunder
# Reuse the complete side-effect loop with the previous per-tile A* call.
methods += plunder.replace('::updatePlunder(', '::previousPlunder(').replace(
    between(plunder, 'const int iPathDist =', ';'), 'const int iPathDist = GC.getMap().calculatePathDistance(plot(),pLoopPlot)').replace(
    between(plunder, 'SmartPath::Finder blockade', 'foreach_'), '')
methods += 'void assignArea(CvMap* map, CvPlot* pLoopPlot, int iArea){\n'
area = between(maps, 'pLoopPlot->setArea(iArea);','\n\t\t}')
methods += area.replace('this ==','map ==').replace('plotByIndex(', 'map->plotByIndex(')+'\n}\n'
methods += 'void scanGroup(CvPlot* pPlot, int eOwner, plotGroupCheckInfo& checkInfo){\n'
methods += between(read('CvPlotGroup'), '//\tIf they are then there is no material change', 'if (checkInfo.hashInfo.allNodesHash ==')+'}\n'
for cls,fn,token in [('CvCityAI','AI_updateRouteToCity','routes.reaches'),('CvPlayer','countUnimprovedBonuses','borders.reaches'),
                     ('CvUnitAI','AI_solveBlockageProblem','SmartPath::StepPath'),('CvPlayerAI','AI_advancedStartDoRoute','SmartPath::StepPath'),
                     ('CvPlot','isHasPathToEnemyCity','paths.reaches'),('CvPlot','isHasPathToPlayerCity','paths.reaches')]:
    body = function(read(cls),cls+'::'+fn+'(')
    assert token in body and (fn!='countUnimprovedBonuses' or body.count(token)==2)
assert 'getInterfacePathFinder()' in read('CvGameInterface')
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder/'callbacks.inc').write_text(callbacks)
    (folder/'methods.inc').write_text(methods)
    exe = folder/'finders'
    subprocess.run([os.getenv('CXX','g++'),'-std=c++14','-O2','-Wall','-Wextra','-Werror',
                    '-Wno-unused-parameter','-Wno-parentheses',*shlex.split(os.getenv('CXXFLAGS','')),
                    '-I'+str(src),'-I'+tmp,str(here/'finders.cpp'),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
