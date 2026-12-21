"""Compile both AI implementations and compare ordered results for all 16 settings."""
import argparse
import os
from pathlib import Path
import re
import shlex
from statistics import median
import subprocess as sp
import sys
import tempfile
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
src = here.parents[1] / 'Sources'
parser = argparse.ArgumentParser()
parser.add_argument('--before', default='ba626a5', help='revision with the corrected siege valuation')
parser.add_argument('--xml', action='store_true', help='also replay base XML modifiers and defender lists')
parser.add_argument('--bench', action='store_true', help='time seven cold runs per version')
args = parser.parse_args()


def git(*cmd):
    return sp.check_output(['git', *cmd], cwd=src.parent)


def xml_data():
    paths = git('ls-tree', '-r', '--name-only', 'HEAD', 'Assets/XML/Units').decode().splitlines()

    def infos(name):
        for path in paths:
            if path.endswith('CIV4' + name + 'Infos.xml'):
                root = ET.fromstring(git('show', 'HEAD:' + path))
                for node in root.iter():
                    node.tag = node.tag.split('}')[-1]
                yield from root[0]

    units = list(infos('Unit'))
    types = {u.findtext('Type'): i for i,u in enumerate(units)}
    combat = list(infos('UnitCombat'))
    classes = {c.findtext('Type'): i for i,c in enumerate(combat)}
    assert len(units) == len(types) and classes
    records = [(0,5,i,1) for i,c in enumerate(combat) if c.findtext('bHealsAs')=='1']
    for i, unit in enumerate(units):
        for k, (parent, key, val) in enumerate([
                ('UnitCombatMods', 'UnitCombatType', 'iUnitCombatMod'),
                ('UnitCombatTargets', 'UnitCombatTargetType', 'bUnitCombatTarget'),
                ('UnitCombatDefenders', 'UnitCombatDefenderType', 'bUnitCombatDefender')]):
            for entry in unit.findall(parent+'/*'):
                if entry.findtext(key) in classes:
                    records.append((i,k,classes[entry.findtext(key)],int(entry.findtext(val))))
        for entry in unit.findall('DefendAgainstUnit/*'):
            if entry.text in types:
                records.append((i,3,types[entry.text],1))
        records.append((i,4,classes.get(unit.findtext('Combat'),-1),0))
    return '%d %d\n' % (len(units),len(classes)) + ''.join('%d %d %d %d\n' % r for r in records)


def method(text, signature):
    start = text.index(signature)
    return text[start:text.index('\n}',start)+2]+'\n'


def build(folder, rev):
    def source(name):
        return (git('show',rev+':Sources/'+name) if rev else (src/name).read_bytes()).decode('latin1')
    ai, player, unit = map(source, ['CvPlayerAI.cpp','CvPlayer.cpp','CvUnit.cpp'])
    methods = ''.join(method(ai,'int CvPlayerAI::'+name+'(') for name in
                      ['AI_unitHealerValue','AI_unitPropertyValue','AI_unitValue','AI_bestCityUnitAIValue','AI_calculateTotalBombard'])
    methods += method(player,'void CvPlayer::changeUnitCount(') + method(player,'int CvPlayer::getUnitCount(')
    methods += method(unit,'CvCity* CvUnit::searchUpgrades(')
    methods += method(source('CvUnitAI.cpp'),'bool CvUnitAI::AI_isNegativePropertyUnit(')
    methods += method(source('CvCityAI.cpp'),'bool CvCityAI::AI_isNegativePropertyUnit(')
    if "static int attackComparisonModifiers(" in source("CvSelectionGroupAI.cpp"):
        methods += "#define HAS_STRENGTH_CACHE\n" + method(source("CvSelectionGroupAI.cpp"),"static int attackComparisonModifiers(")
    methods += method(source('CvSelectionGroupAI.cpp'),'static bool isClearlySuperior(')
    methods += method(unit,'UnitCombatTypes CvUnit::getBestHealingType(')
    methods += method(unit,'UnitCombatTypes CvUnit::getBestHealingTypeConst(')
    if not rev:
        helpers = source('SmartSupport.inl')
        methods = ('namespace Support {\n'+helpers[helpers.index('    int healingCount('):helpers.index('    static int crime=')]+
                   '}\n'+methods)
    prior = bool(rev and 'UnitValuation.inl' in ai)
    if not rev or prior:
        (folder/'valuation.inc').write_text(source('UnitValuation.inl'))
        methods += method(player,'const UnitValuation::Army& CvPlayer::siegeArmy(')
        role = source('RuleIndex.inl').split('const IDs& role(',1)[1].split('\n\t}',1)[0]
        methods += 'namespace RuleIndex { const IDs& role('+role+'\n} }\n'
    methods = methods.replace('int iUnitCount = getUnitCount(eLoopUnit);',
                              '++calls.counts; int iUnitCount = getUnitCount(eLoopUnit);')
    roles = sorted(set(re.findall(r'\bUNITAI_[A-Z_]+',methods)))
    (folder/'roles.inc').write_text('enum { '+','.join(roles)+', NUM_UNITAI_TYPES };\n')
    (folder/'methods.inc').write_text(methods)
    exe = folder/('before' if rev else 'current')
    sp.run([os.getenv('CXX','g++'),'-std=c++14','-O2','-Wall','-Wextra','-Werror',
            '-Wno-unused-parameter','-Wno-parentheses','-Wno-implicit-fallthrough',
            '-I',src,'-I',folder,'-DBATTLEWORN', *shlex.split(os.getenv('CXXFLAGS','')),
            '-DPRIOR='+str(int(prior)), '-DBEFORE='+str(int(bool(rev))),here/'fixture.cpp','-o',exe],check=True)
    return exe,prior


sp.run([sys.executable,'-B',here/'siege.py'],check=True)
sp.run([sys.executable,'-B',here/'modifier.py'] + (['--xml'] if args.xml else []),check=True)
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    before, prior = build(tmp,args.before)
    current, _ = build(tmp,None)
    for label,data in [('synthetic','1105 738\n')]+([('XML',xml_data())] if args.xml else []):
        def run(exe):
            return sp.check_output([exe],input=data,text=True,cwd=tmp).splitlines()
        reference, optimized = run(before), run(current)
        assert len(reference)==1 and len(optimized)==16
        print(label, 'before',reference[0], 'all on', optimized[0])
        def counters(line):
            return {k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',line)}
        base, on = counters(reference[0]), counters(optimized[0])
        for key in (('class','upgrades','healsAs') if prior else ('class','reverse','roster','upgrades','heal','checks','escort','healsAs')):
            assert on[key]<base[key],key
        assert on['property']<base['property']
        assert on['dynamic']==base['dynamic']>0
        for mask in range(16):
            assert (tmp/'baseline.bin').read_bytes()==(tmp/(str(mask)+'.bin')).read_bytes(), mask
        print('PASS 16 profiles, exact scores, production and upgrade destinations')

        if args.bench:
            times = {before: [], current: []}
            sums = set()
            for n in range(7):
                for exe in ((before,current) if n%2==0 else (current,before)):
                    ms, total = sp.check_output([exe,'bench'], input=data, text=True, cwd=tmp).split()
                    times[exe].append(float(ms))
                    sums.add(total)
            assert len(sums)==1
            print(label, 'median of 7 cold runs (ms)', median(times[before]), '->', median(times[current]))
