"""Build the opt-in AI policy tests using the DLL implementation and small maps."""
import os, shlex, subprocess, tempfile
from pathlib import Path
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
root = here.parents[1]
src = root / 'Sources'
assets = root / 'Assets'
config = ET.parse(assets / 'Config/BUG Main Interface.xml')
tab = (assets / 'Python/BUG/Tabs/BugGeneralOptionsTab.py').read_text()
game = (src / 'CvGame.cpp').read_text('latin1')
suites = [('paths', 'SmartPathfinding', 'SmartPath'), ('garrison','SmartGarrisonManagement','Garrison'), ('transport','SmartTransportManagement','Rescue')]
with tempfile.TemporaryDirectory() as tmp:
    for name, key, ns in suites:
        opt, = config.findall(f".//option[@id='{key}']")
        assert opt.get('default') == 'False' and opt.get('get') == 'is'+key
        assert tab.count('MainInterface__'+key) == 1
        labels = ET.parse(assets / f'XML/GameText/{key}_CIV4GameText.xml')
        for suffix in ('_TEXT','_HOVER'):
            label, = [e for e in labels.getroot() if e[0].text == 'TXT_KEY_BUG_OPT_MAININTERFACE__'+key.upper()+suffix]
            for lang in ('English','Polish'):
                assert label.findtext('{http://www.firaxis.com}'+lang)
        guard = game.split(ns+'::beginRound(',1)[1].split(';',1)[0]
        for condition in ('!isGameMultiPlayer()', 'MAP_EARTH', '!isInAdvancedStart()', '!gDLL->GetWorldBuilderMode()', 'MainInterface__'+key):
            assert condition in guard
        assert game.count(ns+'::reset();') == 3 and ns+'::reset();' in (src/'CvMap.cpp').read_text('latin1')
        exe = Path(tmp)/name
        subprocess.run([os.getenv('CXX','g++'),'-std=c++14','-Wall','-Wextra','-Werror','-O2',
                        *shlex.split(os.getenv('CXXFLAGS','')),'-I'+str(src),str(here/(name+'.cpp')),'-o',str(exe)],check=True)
        subprocess.run([str(exe)],check=True)
