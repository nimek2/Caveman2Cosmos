"""Committed merge/asset consistency; no Civ4 or shared benchmark writes."""
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BASE = 'e9ee87bcf'
MASTER = 'd2a45437b625248b60a0d323a33266ca0e5f75a8'


def git(*args):
    return subprocess.check_output(['git'] + list(args), cwd=ROOT)


subprocess.run(['git', 'merge-base', '--is-ancestor', MASTER, 'HEAD'], cwd=ROOT, check=True)
enum = git('show', 'HEAD:Sources/CvEnums.h').decode('latin1')
enum = enum[enum.index('enum GameOptionTypes'):]
enum = enum[:enum.index('};')]
enum = re.sub(r'//[^\n]*|/\*.*?\*/', '', enum, flags=re.S)
names = re.findall(r'\bGAMEOPTION_[A-Z0-9_]+\b', enum)
options = ET.fromstring(git('show', 'HEAD:Assets/XML/GameInfo/CIV4GameOptionInfos.xml'))
xml_names = [e.text for e in options.iter() if e.tag.rsplit('}', 1)[-1] == 'Type']
assert names == xml_names, (names, xml_names)
assert 'GAMEOPTION_NOMADIC_START' in names

changed = git('diff', '--name-only', '--diff-filter=ACMR', BASE, 'HEAD', '--', '*.xml').decode().splitlines()
for name in changed:
    ET.fromstring(git('show', 'HEAD:' + name))

# Already ported ship work must survive the master merge; do not import the
# same changes again simply because routeRev used different commit IDs.
naval_ports = {
    '42755d889': 'pickup incumbent bound',
    'c45594968': 'bombard arrival horizon',
    '5a87ad34f': 'bombard city-footprint preflight',
    'ed7c42ade': 'empty-port supply preflight',
    '34fd58514': 'ferry escort danger preflight',
}
for commit in naval_ports:
    subprocess.run(['git', 'merge-base', '--is-ancestor', commit, 'HEAD'], cwd=ROOT, check=True)
prop = git('show', 'HEAD:Sources/CvPropertyPropagator.cpp')
assert b'#include "CvGameAI.h"' in prop
print('PASS master ancestry, %d ordered GameOption enum/XML entries, %d merged XML files, '
      '%d existing naval ports and explicit Nomadic Start game-type include' %
      (len(names), len(changed), len(naval_ports)))
