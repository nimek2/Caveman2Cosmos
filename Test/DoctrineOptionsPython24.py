# Execute with the real game Python 2.4 interpreter.
import sys


class Game:
    final = True
    network = False
    enabled = False
    changes = []

    def isFinalInitialized(self):
        return self.final

    def isNetworkMultiPlayer(self):
        return self.network

    def isOption(self, identifier):
        assert identifier == 123
        return self.enabled

    def setOption(self, identifier, enabled):
        assert identifier == 123 and not self.network and self.final
        self.enabled = bool(enabled)
        self.changes.append(self.enabled)


class Types:
    GAMEOPTION_COMBAT_MILITARY_DOCTRINES = 123


class Options:
    value = True
    writes = 0

    def setEnabled(self, value):
        self.writes += 1
        assert self.writes < 100
        self.value = bool(value)
        # The real generated BUG setter invokes the change callback.
        DoctrineOptions.onChanged(None, self.value)


class Root:
    pass


game = Game()
options = Options()
extension = type(sys)('CvPythonExtensions')
extension.CyGame = lambda: game
extension.GameOptionTypes = Types
sys.modules['CvPythonExtensions'] = extension
core = type(sys)('BugCore')
core.game = Root()
core.game.MilitaryDoctrines = options
sys.modules['BugCore'] = core
sys.path.insert(0, 'Assets/Python/DoctrinePromotions')
import DoctrineOptions

# A saved OFF beats a stale/default ON UI preference, without changing rules.
DoctrineOptions.onLoad(())
assert not options.value and not game.enabled and not game.changes
game.enabled = True
options.value = False
DoctrineOptions.onLoad(())
assert options.value and not game.changes

assert DoctrineOptions.canChange()
DoctrineOptions.onChanged(None, False)
assert not game.enabled and not options.value and game.changes == [False]
DoctrineOptions.onChanged(None, False)
assert game.changes == [False]
DoctrineOptions.onChanged(None, True)
assert game.enabled and options.value and game.changes == [False, True]

# A new saved game replaces the UI mirror rather than taking its preference.
game.enabled = False
DoctrineOptions.sync()
assert not options.value and game.changes == [False, True]

# Network clients and hosts cannot change global rules through local BUG state.
game.network = True
assert not DoctrineOptions.canChange()
DoctrineOptions.onChanged(None, True)
assert not game.enabled and not options.value and game.changes == [False, True]
game.network = False
game.final = False
assert not DoctrineOptions.canChange()
DoctrineOptions.onChanged(None, True)
DoctrineOptions.onLoad(())
assert not game.enabled and game.changes == [False, True]
assert not DoctrineOptions._syncing
print 'PASS: production BUG module in Python 2.4; saved ON/OFF authority, repeated toggles, callback recursion, save changes, pre-initialization and multiplayer rejection.'
