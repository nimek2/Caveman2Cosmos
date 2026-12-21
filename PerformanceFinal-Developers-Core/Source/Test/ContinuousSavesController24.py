"""Production controller under Python 2.4 with fake engine/file boundaries."""
import sys
import _codecs
import struct as real_struct
def lookup_encoding(name):
    if name in ('utf-8','utf_8'):
        return (_codecs.utf_8_encode,_codecs.utf_8_decode,None,None)
    if name == 'ascii':
        return (_codecs.ascii_encode,_codecs.ascii_decode,None,None)
_codecs.register(lookup_encoding)

def module(name):
    result = type(sys)(name)
    return result

fs = module('os')
fs.environ = {}
fs.folders = []
fs.files = {}
class Paths:
    def join(self, *parts): return '/'.join(parts)
    def dirname(self, value): return value.rsplit('/', 1)[0]
    def basename(self, value): return value.rsplit('/', 1)[-1]
    def abspath(self, value): return value
    def isdir(self, value): return value in fs.folders
    def isfile(self, value): return value in fs.files
fs.path = Paths()
fs.mkdir = lambda path: fs.folders.append(path)
fs.makedirs = fs.mkdir
clock = module('time')
clock.now = 0
clock.strftime = lambda value: '20261118-120000'
def tick():
    clock.now += 1
    return clock.now
clock.clock = tick
clock.sleep = lambda value: None
binary = real_struct
processes = module('subprocess')
processes.CREATE_NO_WINDOW = 0
bridge = module('bridge')
bridge.process_id = lambda: 1234
bridge.capture_begin = lambda tag, turn: True
bridge.capture_end = lambda: True
bridge.module_directory = lambda: 'mod/Assets/Python/Contrib'
system = module('SystemPaths')
system.userDir = u'test-profile'
class Worker:
    def poll(self): return None
class Output:
    def __init__(self, name): self.name = name
    def write(self, value): fs.files[self.name] = value
    def close(self): pass
def output(name, mode):
    assert name.startswith('test-profile/')
    return Output(name)
class Game:
    def __init__(self): self.saved = []; self.multi = False; self.fail = False
    def saveGame(self, path):
        if self.fail: raise RuntimeError('injected engine write failure')
        self.saved.append(path)
        fs.files[path] = 'native shell'
    def isGameMultiPlayer(self): return self.multi
game = Game()
engine = module('CvPythonExtensions')
class Context:
    def getGame(self): return game
engine.CyGlobalContext = Context
class Text:
    def getTimeStr(self, turn, save): return u'BC-12345'
engine.CyGameTextMgr = Text
game.getGameTurn = lambda: 320
options = module('BugCore')
class AutoSave:
    enabled = True
    v5 = True
    def isContinuousSave(self): return self.enabled
    def isUseV5Format(self): return self.v5
class Options:
    AutoSave = AutoSave()
options.game = Options()
for name, value in [('os',fs),('struct',binary),('subprocess',processes),('time',clock),('SystemPaths',system),('CvPythonExtensions',engine),('BugCore',options)]:
    sys.modules[name] = value
code = open('Assets/Python/Contrib/ContinuousSaves.py','rb').read().replace('\r\n','\n')
controller = {'__name__':'ControllerUnderTest'}
exec compile(code, 'ContinuousSaves.py', 'exec') in controller
controller['open'] = output
controller['_bridge'] = bridge
controller['_launch'] = lambda args, log: Worker()
controller['_wait_file'] = lambda path, worker, timeout: None
errors = []
controller['_report'] = errors.append
files = []
controller['_auto_settings'] = lambda: (u'test-profile', 0, 0)
# V5 is opt-in and controls both background producers. No worker or snapshot
# is started while it is disabled, even with Continuous Saves checked.
options.game.AutoSave.v5 = False
assert controller['autoSave'](True) is False
assert controller['autoSave'](False) is False
assert not game.saved and controller['_worker'] is None
options.game.AutoSave.v5 = True
for turn in range(303, 320):
    game.getGameTurn = lambda: turn
    assert controller['autoSave'](False) is True
    files.append(controller['_archive'])
assert not errors, errors
assert len(set(files[:8])) == 1
assert len(set(files[8:16])) == 1 and files[0] != files[8]
assert files[16] != files[8]
assert '/Saves/single/continuous/Continuous-' in files[0]
assert controller['_archive_count'] == 1 and len(game.saved) == 17
controller['capture'](319)
assert len(game.saved) == 17
options.game.AutoSave.enabled = False
controller['autoSave'](False)
assert len(game.saved) == 17
options.game.AutoSave.enabled = True
game.multi = True
controller['autoSave'](False)
assert len(game.saved) == 17
game.multi = False
controller['onLoad'](())
controller['capture'](304)
assert controller['_archive_count'] == 1 and controller['_archive'] not in files
old_turn = controller['_last_turn']
game.fail = True
try:
    controller['capture'](305)
except RuntimeError:
    pass
else:
    assert False
assert controller['_last_turn'] == old_turn and controller['_archive_count'] == 1
class Input:
    def __init__(self, data): self.data = data; self.cursor = 0
    def seek(self, offset, origin=0):
        base = 0
        if origin == 2: base = len(self.data)
        elif origin == 1: base = self.cursor
        self.cursor = base + offset
    def tell(self): return self.cursor
    def read(self, count):
        data = self.data[self.cursor:self.cursor+count]; self.cursor += len(data); return data
    def close(self): pass
for count in (4,6,8):
    image = 'A'*64 + controller['_archive_magic']
    for turn in range(303,303+count): image += real_struct.pack('<II',turn,1) + 'x'
    image += real_struct.pack('<16sQ',controller['_footer_magic'],64)
    controller['open'] = lambda name, mode: Input(image)
    assert controller['listTurns']('test') == range(302+count,302,-1)
print 'PASS production Python 2.4 controller: 8+8+1 rotation, exact folder, duplicate events, toggle, multiplayer, load branching, failed capture and real four/six/eight-turn picker parsing'

# Autosave stays enabled independently of the continuous checkbox, routes only
# due turns, preserves initial saves and uses the same worker/IPC publication.
controller['open'] = output
controller['_auto_settings'] = lambda: (u'test-profile', 4, 5)
game.fail = False
options.game.AutoSave.enabled = False
game.getGameTurn = lambda: 320
before = len(game.saved)
old_archive = controller['_archive']
assert controller['autoSave'](False) is True
assert len(game.saved) == before+1 and controller['_archive'] == old_archive
request = fs.files[controller['_session']+'/request'].splitlines()
assert request[2] == 'test-profile/Saves/single/auto/AutoSave_320 - BC-12345.CivBeyondSwordSave'
assert request[3:] == ['autosave','5']
game.getGameTurn = lambda: 321
assert controller['autoSave'](False) is True and len(game.saved) == before+1
assert controller['autoSave'](True) is True and len(game.saved) == before+2
assert 'AutoSave_Initial_321' in fs.files[controller['_session']+'/request']
controller['_auto_settings'] = lambda: (u'test-profile', 0, 5)
assert controller['autoSave'](False) is True and len(game.saved) == before+2
controller['_auto_settings'] = lambda: (u'test-profile', 1, 0)
assert controller['autoSave'](True) is True and len(game.saved) == before+2
controller['_auto_settings'] = lambda: (u'test-profile', 1, 5)
game.multi = True
assert controller['autoSave'](False) is False
game.multi = False
game.fail = True
assert controller['autoSave'](False) is False and errors[-1].startswith('Background autosave failed')
print 'PASS actual Python 2.4 autosave: shared worker, independent toggle, interval/disable/initial, retention request, multiplayer and native failure fallback'

game.fail = False
game.getGameTurn = lambda: 324
options.game.AutoSave.enabled = True
controller['onLoad'](())
before = len(game.saved)
assert controller['autoSave'](False) is True
assert len(game.saved) == before+1, 'Due autosave and continuous must share one serialization'
request = fs.files[controller['_session']+'/request'].splitlines()
assert request[3] == 'combined' and request[5].endswith('AutoSave_324 - BC-12345.CivBeyondSwordSave')
print 'PASS end-of-round capture: continuous + due autosave share one immutable snapshot'

before = len(game.saved)
worker = controller['_worker']
options.game.AutoSave.v5 = False
assert controller['autoSave'](True) is False
assert controller['autoSave'](False) is False
assert len(game.saved) == before and controller['_worker'] is worker
assert controller['_bridge'] is bridge, 'Disabling new V5 writes must retain existing V5 loading'
options.game.AutoSave.v5 = True
game.getGameTurn = lambda: 325
assert controller['autoSave'](False) is True and len(game.saved) == before+1
print 'PASS Use V5 format: native fallback while off, no worker startup, live off/on toggle, load bridge retained'
