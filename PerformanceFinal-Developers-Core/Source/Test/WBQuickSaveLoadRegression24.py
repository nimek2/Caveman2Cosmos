# Executes with the game's actual Python 2.4 runtime. No game files are written.
import os, sys, types

root = os.environ.get('C2C_WB_TEST_ROOT')
if not root:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
extensions = types.ModuleType('CvPythonExtensions')
extensions.CyGlobalContext = lambda: object()
sys.modules['CvPythonExtensions'] = extensions
desc = types.ModuleType('CvWBDesc')
class Writer:
    def __init__(self): self.calls = []; self.result = object(); self.error = None
    def write(self, name):
        self.calls.append(name)
        if self.error is not None: raise self.error
        return self.result
desc.CvWBDesc = Writer
sys.modules['CvWBDesc'] = desc
module = types.ModuleType('CvWBInterface')
execfile(os.path.join(root, 'Assets/Python/EntryPoints/CvWBInterface.py'), module.__dict__)
sys.modules['CvWBInterface'] = module
writer = module.WBDesc
auto = 'C:/private/Profile/Saves/WorldBuilder/WBQuickSave'

assert module.writeDesc([auto]) is writer.result # New games retain engine baseline.
module.setLoadedGame(True)
manual = auto + '.CivBeyondSwordWBSave'
assert module.writeDesc([manual]) is writer.result
assert len(writer.calls) == 2 # An explicit request must not consume load suppression.
assert module.writeDesc([auto]) == 0
assert len(writer.calls) == 2 # No writer/file access on the suppressed path.
assert module.writeDesc([auto]) is writer.result # Only one implicit request.
module.setLoadedGame(True)
assert module.writeDesc(['C:/exports/WorldBuilder/WBQuickSave']) is writer.result
assert module.writeDesc(['C:/private/Profile/Saves/WorldBuilder/Other']) is writer.result
assert module.writeDesc(['C:/private/Profile/Saves/WorldBuilder/WBQuickSave.bak']) is writer.result
assert module.writeDesc([u'C:\\private\\Saves\\WorldBuilder\\..\\WorldBuilder\\wbQUICKsave']) == 0
module.setLoadedGame(True)
module.setLoadedGame(False)
assert module.writeDesc([auto]) is writer.result

# Exercise the real event callback bodies, not replicas of their reset logic.
source = open(os.path.join(root, 'Assets/Python/CvEventManager.py'), 'r').read().replace('\r\n', '\n')
def callback(name):
    prefix = '\tdef ' + name + '(self, argsList):\n'
    start = source.index(prefix)
    end = source.index('\n\tdef ', start + len(prefix))
    body = source[start:end]
    lines = []
    for line in body.split('\n'):
        if line.startswith('\t'): line = line[1:]
        lines.append(line)
    body = '\n'.join(lines)
    namespace = {'GAME': game, 'CyInterface': lambda: interface}
    exec compile(body, name, 'exec') in namespace
    return namespace[name]
class Game:
    def getGameTurn(self): return 633
    def getStartTurn(self): return 0
class Interface:
    def setSoundSelectionReady(self, ready): assert ready
class Manager:
    def __init__(self): self.starts=[]
    def gameStart(self, new): self.starts.append(new)
game=Game(); interface=Interface(); manager=Manager()
callback('onLoadGame')(manager, [])
assert module.writeDesc([auto]) == 0
callback('onLoadGame')(manager, [])
callback('onGameStart')(manager, [])
assert module.writeDesc([auto]) is writer.result
assert manager.starts == [False, False, True]
writer.result = -1
assert module.writeDesc([manual]) == -1
writer.error = ValueError('original exporter error')
try:
    module.writeDesc([manual])
    raise AssertionError('Exporter exception swallowed')
except ValueError:
    assert str(sys.exc_info()[1]) == 'original exporter error'
print 'PASS actual Python 2.4 WB writer, lifecycle, one-shot suppression, paths, returns and exceptions'
