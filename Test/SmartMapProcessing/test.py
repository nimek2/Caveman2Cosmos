"""Compile actual map filters, cache accessors, sight and local danger methods."""
from pathlib import Path
import os, shlex, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
from PerformanceIntegration.switches import boundary as switch_call

root = here.parents[1]
assets = root/'Assets'
src = root/'Sources'
key = 'MainInterface__SmartMapProcessing'
opt, = ET.parse(assets/'Config/BUG Main Interface.xml').findall(
    "./options[@id='MainInterface']/section[@id='Main']/option[@id='SmartMapProcessing']")
assert opt.get('type')=='boolean' and opt.get('default')=='False' and opt.get('get')=='isSmartMapProcessing'
labels = ET.parse(assets/'XML/GameText/SmartMapProcessing_CIV4GameText.xml')
for suffix in ('TEXT','HOVER'):
    entry, = [e for e in labels.getroot() if e[0].text == 'TXT_KEY_BUG_OPT_'+key.upper()+'_'+suffix]
    for lang in ('English','Polish'):
        assert entry.findtext('{http://www.firaxis.com}'+lang)


def source(path):
    return (src/path).read_text(encoding='latin1')


def method(cls, name):
    body = source(cls+'.cpp')
    i = body.index(cls+'::'+name+'(')
    return body[body.rindex('\n',0,i)+1:body.index('\n}',i)+2]+'\n'


guard = switch_call('TurnIndexes::', key)
plot = source('CvPlot.h')
fields = plot[plot.index('inline void syncActiveDanger'):plot.index('void invalidateBorderDangerCache')]
fields += plot[plot.index('mutable unsigned long long m_activeDangerEpoch'):plot.index('// Super Forts begin *culture*',plot.index('m_cachedPathValidityEntity;'))]
ai = source('CvPlayerAI.h')
lru = ai[ai.index('struct plotDangerCacheEntry'):ai.index('\n};', ai.index('class plotDangerCache\n'))+3]
methods = ''.join(method('CvPlot',n) for n in ('changeAdjacentSight','HaveCachedPathValidityResult',
    'CachePathValidityResult','NextCachePathEpoch','invalidateActivePlayerPlotCache'))
methods += method('CvMap','invalidateActivePlayerPlotCache')
methods += ''.join(method('CvPlayerAI',n) for n in ('AI_getAnyPlotDanger','AI_getPlotDangerInternal','AI_getPlotDanger'))
for n in ('changeVisibilityCount','changeStolenVisibilityCount'):
    assert 'TurnIndexes::visibility' in method('CvPlot',n)
assert 'SmartPlots::ownerChanged(*this, eOldOwner)' in method('CvPlot','setOwner')
assert 'TurnIndexes::ownership(p, oldOwner)' in source('SmartPlots.inl').split('void ownerChanged(',1)[1].split('\n\t}',1)[0]
for n,hook in [('setBonusType','bonus'),('changePlayerCityRadiusCount','radius'),
               ('clearVisibilityCounts','clearSight'),('setRevealed','revealed')]:
    assert 'TurnIndexes::'+hook in method('CvPlot',n)
assert 'TurnIndexes::teamsChanged' in method('CvPlayer','updateTeamType')
assert method('CvTeam','setHasTech').count('TurnIndexes::TECH_AFFECTS')==2
assert 'TurnIndexes::TECH_REVEALS' in method('CvTeam','setHasTech')
assert 'TurnIndexes::TECH_REVEALS' in method('CvTeam','processTech')
assert method('CvTeam','setForceRevealedBonus').count('TurnIndexes::SINGLE_BONUS')==3
assert 'TurnIndexes::bonus(*this, eOldBonus)' in method('CvPlot','setBonusType')
assert 'VISIBLE_UNITS' in method('CvPlayerAI','AI_doEnemyUnitData')
assert 'OWNED_BONUSES' in method('CvPlayer','doTurnUnits')
assert 'REVEALED_TILES' in method('CvPlayerAI','AI_updateCitySites')
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    for name,body in [('guard',guard),('fields',fields),('methods',methods),('lru','#define PLOT_DANGER_CACHING\n'+lru)]:
        (folder/(name+'.inc')).write_text(body)
    for name in ('cache','map'):
        exe=folder/name
        subprocess.run([os.getenv('CXX','g++'),'-std=c++14','-O2','-Wall','-Wextra','-Werror','-Wno-unused-variable',
                        *shlex.split(os.getenv('CXXFLAGS','')),'-I'+str(src),'-I'+tmp,str(here/(name+'.cpp')),'-o',str(exe)],check=True)
        subprocess.run([str(exe),*(sys.argv[1:] if name=='map' else [])],check=True)

subprocess.run([sys.executable, '-B', str(here/'bonuses.py')], check=True)
