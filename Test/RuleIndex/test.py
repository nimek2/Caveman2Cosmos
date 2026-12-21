"""Compare production candidate lists with full scans, optionally using base XML."""
import argparse
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
root = here.parents[1]
args = argparse.ArgumentParser()
args.add_argument('--before', help='git revision to extract the previous scoring code from')
args.add_argument('--xml', action='store_true', help='load base XML from HEAD even on a sparse checkout')


def git(*cmd):
    return subprocess.check_output(['git', *cmd], cwd=root)


def inputs():
    if not opts.xml:
        return '0\n'
    paths = git('ls-tree', '-r', '--name-only', 'HEAD', 'Assets/XML').decode().splitlines()

    def items(name):
        for path in paths:
            if path.endswith('CIV4' + name + 'Infos.xml'):
                tree = ET.fromstring(git('show', 'HEAD:' + path))
                for node in tree.iter():
                    node.tag = node.tag.split('}')[-1]
                yield from tree[0]

    def index(name):
        return {e.findtext('Type'): i for i, e in enumerate(items(name))}

    tech, feature = index('Tech'), index('Feature')
    special = list(items('SpecialBuilding'))
    buildings, units, builds = (list(items(name)) for name in ('Building', 'Unit', 'Build'))
    assert all((tech, feature, special, buildings, units, builds))
    lines = ['%d %d %d %d %d %d' % (len(tech), len(feature), len(special), len(buildings), len(units), len(builds))]
    specials = {e.findtext('Type'): i for i, e in enumerate(special)}
    for e in special:
        lines.append(str(tech.get(e.findtext('TechPrereq'), -1)))
    building_ids = {b.findtext('Type'): i for i, b in enumerate(buildings)}
    bonuses = {}

    def bonus(name):
        return bonuses.setdefault(name, len(bonuses)) if name else -1

    for e in buildings + units:
        free = [bonus(t.text) for t in e.findall('ExtraFreeBonuses/*/FreeBonus')]
        req = [building_ids[t.text] for t in e.findall('PrereqAndBuildings/*') if t.text in building_ids]
        required = [bonus(t.text) for t in e.findall('PrereqAndBonuses/*')]
        choices = [bonus(t.text) for t in e.findall('PrereqBonuses/*')]
        extra = [tech[t.text] for t in e.findall('TechTypes/*') if t.text in tech]
        changes = [tech[t.text] for tag in ('TechYieldChanges', 'TechYieldModifiers', 'TechCommerceChanges',
                                            'TechCommerceModifiers', 'TechSpecialistChanges')
                   for t in e.findall(tag + '//*') if t.text in tech]
        lines.append(' '.join(map(str, [tech.get(e.findtext('PrereqTech'), -1),
                                         specials.get(e.findtext('SpecialBuildingType'), -1),
                                         len(extra), *extra, len(changes), *changes,
                                         len(free), *free, len(req), *req, len(choices), *choices, len(required), *required,
                                         bonus(e.findtext('Bonus' if e in buildings else 'BonusType')), int(e.find('TrainCondition') is not None)])))
    for e in builds:
        pairs = [(feature[f.findtext('FeatureType')], tech[f.findtext('PrereqTech')])
                 for f in e.findall('FeatureStructs/FeatureStruct')
                 if f.findtext('FeatureType') in feature and f.findtext('PrereqTech') in tech]
        lines.append(str(len(pairs)) + ''.join(' %d %d' % p for p in pairs))
    return '\n'.join(lines) + '\n'


def property_function(text, name):
    start = text.index('int CvCityAI::getPropertySourceValue(')
    return text[start:text.index('\n}', start)+2].replace('CvCityAI::getPropertySourceValue', name)


def civic_function(text, name):
    start = text.index('bool CvPlayer::hasValidCivics(')
    return text[start:text.index('\n}', start)+2].replace('CvPlayer::hasValidCivics', name)


with tempfile.TemporaryDirectory() as tmp:
    opts = args.parse_args()
    tmp = Path(tmp)
    current = (root / 'Sources/CvCityAI.cpp').read_text(encoding='latin1')
    methods = property_function(current, 'score')
    methods += '\n' + civic_function((root/'Sources/CvPlayer.cpp').read_text(encoding='latin1'), 'valid')
    prerequisites = ''
    if opts.before:
        utils = git('show', opts.before + ':Sources/CvGameCoreUtils.cpp').decode('latin1')
        for name in ('Unit', 'Building'):
            start = utils.index('bool isTechRequiredFor' + name + '(')
            prerequisites += utils[start:utils.index('\n}', start)+2] + '\n'
        old = git('show', opts.before + ':Sources/CvCityAI.cpp').decode('latin1')
        methods += '\n' + property_function(old, 'baseline')
        methods += '\n' + civic_function(git('show', opts.before + ':Sources/CvPlayer.cpp').decode('latin1'), 'validBefore')
        block = old.split('int CvCityAI::AI_buildingValueThresholdOriginalUncached(', 1)[1]
        start = block.index('for (int iI = 0; iI < GC.getNumUnitCombatInfos(); iI++)')
        defense = block[start:block.index('iValue += -kBuilding.getAirModifier()', start)]
        methods += '\n#define HAVE_BASELINE\nint combat(const Info& kBuilding) { int iValue=0;\n' + defense + '\nreturn iValue; }'
    (tmp/'methods.inc').write_text(methods)
    (tmp/'prerequisites.inc').write_text(prerequisites)
    binary = tmp/'catalogue'
    subprocess.run([os.getenv('CXX', 'g++'), '-std=c++14', '-Wall', '-Wextra', '-Werror',
                    *shlex.split(os.getenv('CXXFLAGS', '-O2')), '-I'+str(tmp), '-I'+str(root/'Sources'),
                    str(here/'catalogue.cpp'), '-o', str(binary)], check=True)
    subprocess.run([binary], input='0\n', text=True, check=True)
    if opts.xml:
        subprocess.run([binary], input=inputs(), text=True, check=True)
