# Run with the game's Python 2.4 interpreter via NativePromotionsRegression.ps1.
import sys


class Options:
	GAMEOPTION_PROMOTIONS_NATIVE = 112


class Game:
	def __init__(self):
		self.enabled = False
		self.network = False
		self.changes = 0
		self.refreshes = 0
		self.final = False

	def refreshNativePromotionBuildings(self):
		self.refreshes += 1

	def isFinalInitialized(self):
		return self.final

	def isOption(self, option):
		assert option == Options.GAMEOPTION_PROMOTIONS_NATIVE
		return self.enabled

	def setOption(self, option, enabled):
		assert option == Options.GAMEOPTION_PROMOTIONS_NATIVE
		self.enabled = enabled
		self.changes += 1

	def isNetworkMultiPlayer(self):
		return self.network


game = Game()
extension = type(sys)('CvPythonExtensions')
extension.CyGame = lambda: game
extension.GameOptionTypes = Options
sys.modules['CvPythonExtensions'] = extension
sys.path.insert(0, 'Assets/Python/NativePromotions')
sys.path.insert(0, 'Assets/Python/EntryPoints')
import NativePromotions
import CvAppInterface

# Loading before final initialization waits; refreshing never grants unit origins.
assert not NativePromotions.isEnabled()
NativePromotions.onUnitBuilt((object(), object()))
NativePromotions.onLoad(())
assert game.refreshes == 0
NativePromotions.recalculateModifiers()
assert game.changes == 0 and game.refreshes == 1
game.final = True
NativePromotions.onLoad(())
assert game.refreshes == 2

# Exercise the actual entry point, including the recalculation hook after opt-in.
recalculations = []
original = NativePromotions.recalculateModifiers
def recordRecalculation():
	recalculations.append(game.enabled)
	original()
NativePromotions.recalculateModifiers = recordRecalculation
CvAppInterface.enableNativePromotionsFromLegacySave()
assert game.enabled and game.changes == 1
assert recalculations == [True]
NativePromotions.onUnitBuilt((object(), object()))
assert game.changes == 1
CvAppInterface.enableNativePromotionsFromLegacySave()
assert game.changes == 1 and len(recalculations) == 1

# A local popup must never change a network game's option.
game.enabled = False
game.network = True
CvAppInterface.enableNativePromotionsFromLegacySave()
assert not game.enabled and game.changes == 1
assert len(recalculations) == 1

# Normal modifier recalculation still runs the existing callback before ours.
events = type(sys)('CvRandomEventInterface')
events.recalculateModifiers = lambda: recalculations.append('events')
sys.modules['CvRandomEventInterface'] = events
game.network = False
CvAppInterface.recalculateModifiers()
assert recalculations[-2:] == ['events', False]
game.enabled = True
CvAppInterface.recalculateModifiers()
assert recalculations[-2:] == ['events', True]
assert game.changes == 1
assert game.refreshes == 5

# The Civilopedia tree includes the origin edge only while the option is on.
class PromotionInfo:
	def __init__(self, native, previous):
		self.native, self.previous = native, previous
	def getNativePrereqPromotion(self): return self.native
	def getPrereqPromotion(self): return self.previous
	def getPrereqOrPromotion1(self): return -1
	def getPrereqOrPromotion2(self): return -1
class Globals:
	def getGame(self): return game
	def getPromotionInfo(self, value): return infos[value]
infos = [PromotionInfo(-1, -1), PromotionInfo(0, -1), PromotionInfo(-1, 1)]
extension.CyGlobalContext = Globals
sys.path.insert(0, 'Assets/Python/Contrib')
import UnitUpgradesGraph
graph = UnitUpgradesGraph.PromotionsGraph(None, None)
edges = []
graph.addUpgradePath = lambda mapping, source, target: edges.append((source, target))
game.enabled = True
graph.getGraphEdges(dict([(n, None) for n in xrange(3)]))
assert (0, 1) in edges and (1, 2) in edges
edges[:] = []
game.enabled = False
graph.getGraphEdges(dict([(n, None) for n in xrange(3)]))
assert (0, 1) not in edges and (1, 2) in edges
print 'Native Promotions Python 2.4 behavior checks passed.'
