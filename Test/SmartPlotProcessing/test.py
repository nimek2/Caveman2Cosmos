"""Exercise the actual plot algorithms with deterministic game adapters."""
from pathlib import Path
import sys
import os, shlex, subprocess, tempfile
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
from PerformanceIntegration.switches import boundary as switch_call, module

root = here.parents[1]
assets, src = root/'Assets', root/'Sources'
key = 'MainInterface__SmartPlotProcessing'
opt, = ET.parse(assets/'Config/BUG Main Interface.xml').findall(
    "./options[@id='MainInterface']/section[@id='Main']/option[@id='SmartPlotProcessing']")
assert opt.get('default')=='False' and opt.get('get')=='isSmartPlotProcessing'
labels = ET.parse(assets/'XML/GameText/SmartPlotProcessing_CIV4GameText.xml')
for suffix in ('TEXT','HOVER'):
    entry, = [e for e in labels.getroot() if e[0].text=='TXT_KEY_BUG_OPT_'+key.upper()+'_'+suffix]
    for lang in ('English','Polish'):
        assert entry.findtext('{http://www.firaxis.com}'+lang)

def source(name):
    return (src/name).read_text('latin1')

def method(name, cls='CvPlot'):
    text = source(cls+'.cpp')
    start = text.index(cls+'::'+name+'(')
    return text[text.rindex('\n',0,start)+1:text.index('\n}',start)+2]+'\n'

guard = switch_call('SmartPlots::', key)
for condition in ['isFinalInitialized()', '!isGameMultiPlayer()', '!isMPOption(', '!isSimultaneousTeamTurns()',
                  'getCurrentMap() == MAP_EARTH', '!gDLL->GetWorldBuilderMode()', '!isInAdvancedStart()', key]:
    assert condition in guard
assert module.count('SmartPlots::reset();')==1 and 'PerformanceOptions::resetMap();' in source('CvMap.cpp')
for function in ('setPlotType','setCulture','setBombarded','changeDefenseDamage',
                 'setImprovementType','setPlotCity','addUnit','setClaimingOwner','setInCultureRangeOfCityByPlayer'):
    assert 'SmartPlots::wake' in method(function)
assert 'SmartPlots::turnMask' in method('doTurn','CvMap')
for function, hook in [('setFeatureType','featureChanged'),('setArea','topology'),('setRevealed','landscape'),
                       ('setTerrainType','landscape'),('setOwner','ownerChanged'),('setPlotType','topology')]:
    assert 'SmartPlots::'+hook in method(function)
events = (assets/'Python/EntryPoints/CvRandomEventInterface.py').read_text('latin1')
scope = {'xrange': range}
exec(events[events.index('_OWNED, _FRONTIER'):events.index('def isLocalHumanPlayer')], scope)
class Old:
    def numPlots(self): return 100
    def plots(self): return list(range(100))
class New(Old):
    def hasPlotIndex(self): return True
    def eventPlotIndices(self,player,kind): return [2,4,17,93]
    def plotByIndex(self,index): return index
for name in ('_eventIDs','_eventPlots'):
    assert list(scope[name](Old(), 3, 1))==list(range(100))
    assert list(scope[name](New(), 3, 1))==[2,4,17,93]
assert events.count('.getUnownedBorderPlotIndices(') >= 6
assert events.count(', _FRONTIER):') + events.count('.getUnownedBorderPlotIndices(') >= 40
for binding in ('hasPlotIndex','eventPlotIndices'):
    assert '.def("'+binding+'", &CyMap::'+binding+')' in source('CyMapInterface.cpp')

with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    body=method('doTurn')+method('doBonusDiscovery')+method('doFeature')+method('findHighestCulturePlayer')+method('doCulture')
    body+=method('AI_updateCitySites','CvPlayerAI')+method('rebuildSight')
    (folder/'methods.inc').write_text(body)
    exe=folder/'plots'
    subprocess.run([os.getenv('CXX','g++'),'-std=c++14','-O2','-Wall','-Wextra','-Werror',
                    '-Wno-parentheses','-Wno-unused-parameter',*shlex.split(os.getenv('CXXFLAGS','')),
                    '-I'+str(src),'-I'+tmp,str(here/'plots.cpp'),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
