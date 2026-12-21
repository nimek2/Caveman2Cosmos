"""Exercise the BUG tab, callbacks, legacy profiles and DLL option mask with a mock tab control."""
from pathlib import Path
import sys
from types import SimpleNamespace as Obj
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[2]
assets = root/'Assets'
py = assets/'Python'
sys.path[:0] = [str(py/'BUG'), str(py/'BUG/Tabs'), str(py/'EntryPoints')]
xml = ET.parse(assets/'Config/BUG Main Interface.xml')
labels = ET.parse(assets/'XML/GameText/PerformanceOptions_CIV4GameText.xml')
strings = {entry[0].text: entry[1].text for entry in labels.getroot()}
assert len(strings) == 9 and all(entry[1].text and entry[2].text for entry in labels.getroot())
sys.modules['BugUtil'] = Obj(getPlainText=strings.get, ConfigError=KeyError)


class Option:
    def __init__(self, name, checked=False):
        self.name, self.value = name, checked

    def getTitle(self): return self.name
    def getTooltip(self): return self.name + ' help'
    def isEnabled(self): return True
    def getIndex(self): return 0
    def getDisplayValues(self): return ['0']
    def getRealValue(self): return self.value
    def getValue(self): return self.value
    def setValue(self, value): self.value = value


class Options(dict):
    writes = 0

    def getOption(self, name):
        return self.setdefault(name, Option(name))

    def write(self):
        self.writes += 1


options = Options()
sys.modules['BugOptions'] = Obj(getOptions=lambda:options)
import PerformanceOptions as perf
import BUG_OptionsCB_IF as callbacks
from BugGeneralOptionsTab import BugGeneralOptionsTab

entry = (py/'EntryPoints/CvGameInterface.py').read_text('latin1')
exec(entry[entry.index('def performancePlayerMask'):entry.index('def turnRuleMask')])
prefix = 'MainInterface__'
parts = []
for key in perf.KEYS:
    item, = xml.findall("./options[@id='MainInterface']/section[@id='Main']/option[@id='%s']" % key)
    assert item.get('type') == 'boolean' and item.get('key') == key
    options[prefix+key] = Option(key, item.get('default')=='True')
    parts.append(options[prefix+key])
assert [p.name for p in parts if p.value] == ['LimitSceneRedraw']
assert [group for group, numbers in perf.GROUPS] == [
    'LimitSceneRedraw','SmartTurnProcessing','PersistentAIPlans','AdaptiveAIManagement',
    'SmartUnitProcessing','SmartMapProcessing','SmartTaskManagement','SmartPathfinding','SmartPythonProcessing','FluidEndTurn']
assert [ids for group, ids in perf.GROUPS] == [(1,),(2,),(3,),(4,5),(6,),(7,12),(8,10,11),(9,),(13,),(14,)]
module = (root/'Sources/PerformanceOptions.inl').read_text()
for number in range(3,13):
    assert 'options.on(%d, "MainInterface__%s")' % (number, parts[number-1].name) in module
assert 'MainInterface__'+parts[12].name in module


class Screen:
    def __init__(self):
        self.states, self.handlers, self.help = {}, {}, {}
        self.button = None

    def attachCheckBox(self, panel, control, title, iface, fn, data, checked):
        assert data not in [prefix + key for key in perf.KEYS]
        if fn == 'handlePerformanceCheckbox':
            assert iface == 'BUG_OptionsCB_IF' and title and control not in self.states
            self.states[control] = checked
            self.handlers[control] = (getattr(callbacks, fn), data)

    def attachButton(self, panel, control, title, iface, fn, data):
        if fn == 'handleEnableAllPerformance':
            assert title == 'Enable All Performance Optimizations' and self.button is None
            self.button = lambda: getattr(callbacks, fn)([data])

    def setToolTip(self, control, helpText):
        self.help[control] = helpText

    def setValue(self, control, checked):
        # Even if the engine echoes programmatic changes, save only once.
        self.states[control] = checked
        fn, data = self.handlers[control]
        fn([checked, data])

    def __getattr__(self, name):
        assert name.startswith(('attach','setLayout','setControl','setStyle'))
        return lambda *args: None


def profile():
    return sum(1<<i for i,p in enumerate(parts) if p.value)


tab = BugGeneralOptionsTab(None)
tab.setOptions(options)
screen = Screen()
sys.modules['BugOptionsScreen'] = Obj(g_screen=Obj(pTabControl=screen))
tab.create(screen)
assert len(screen.states)==10 and sum(screen.states.values())==1 and screen.button
assert options.writes==0
for bits in range(16384):
    for i, part in enumerate(parts):
        part.value = bool(bits & (1<<i))
    assert performancePlayerMask()==bits & 0xffc
    for name, ids in perf.GROUPS:
        title, helpText, checked = perf._display(options,name,ids)
        count = sum(parts[n-1].value for n in ids)
        assert checked == (count==len(ids))
        assert ('Partially enabled' in helpText) == (0<count<len(ids))
    assert profile()==bits and options.writes==0

other = {'Autolog__ProfilePythonTurns':False, 'MainInterface__MinimizeAITurnSlices':True}
for key,value in other.items():
    options.getOption(key).setValue(value)
for state in range(1024):
    expected = 0
    for i,(name,ids) in enumerate(perf.GROUPS):
        checked = bool(state & (1<<i))
        screen.setValue(perf._control(name),checked)
        if checked:
            expected |= sum(1<<(n-1) for n in ids)
    assert profile()==expected
    before = options.writes
    screen.button()
    assert options.writes==before+1 and profile()==16383 and all(screen.states.values())
    assert all(options[key].value==value for key,value in other.items())

# A mixed INI survives reopening and a change to another checkbox.
parts[9].value=False
screen=Screen()
sys.modules['BugOptionsScreen'].g_screen.pTabControl=screen
tab.create(screen)
tasks = perf._control('SmartTaskManagement')
assert not screen.states[tasks] and 'Partially enabled' in screen.help[tasks]
screen.setValue(perf._control('SmartUnitProcessing'),False)
assert profile()==16383-512-32
screen.button()
assert 'Partially enabled' not in screen.help[tasks] and profile()==16383
print('PASS BUG General, 10 controls, 1024 settings, 16384 raw profiles, mixed INI, single-write enable all')
