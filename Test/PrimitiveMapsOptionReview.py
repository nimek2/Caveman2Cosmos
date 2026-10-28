import sys

class Options:
    GAMEOPTION_MAP_PRIMITIVE_MAPS = 57

class Game:
    enabled = False
    def isOption(self, option):
        assert option == Options.GAMEOPTION_MAP_PRIMITIVE_MAPS
        return self.enabled
    def setOption(self, option, enabled):
        assert option == Options.GAMEOPTION_MAP_PRIMITIVE_MAPS
        self.enabled = enabled

class Plot:
    visible = True
    revealed = True
    def getX(self): return 3
    def getY(self): return 4
    def isCity(self): return False
    def getFeatureType(self): return -1
    def getPlotType(self): return 0
    def isRiver(self): return False
    def isOwned(self): return False
    def isWater(self): return False
    def getBonusType(self, team): return -1
    def isVisible(self, team, debug): return self.visible
    def isRevealed(self, team, debug): return self.revealed
    def setRevealed(self, team, value, terrainOnly, fromTeam):
        assert team == 0
        self.revealed = value

class Team:
    cartography = False
    def isHasTech(self, tech): return tech == 1 and self.cartography
    def isAlive(self): return True

class Player:
    def __init__(self, team, human=True, alive=True):
        self.team = team
        self.human = human
        self.alive = alive
    def getTeam(self): return self.team
    def isHuman(self): return self.human
    def isAlive(self): return self.alive
players = [Player(0), Player(1), Player(0, False), Player(1, True, False)]

class Map:
    def plot(self, x, y):
        assert (x, y) == (3, 4)
        return plot
    def numPlots(self): return len(migrationPlots)
    def plotByIndex(self, index): return migrationPlots[index]

class Context:
    def getGame(self): return game
    def getMAX_TEAMS(self): return 2
    def getTeam(self, team): return teams[team]
    def getPlayer(self, player): return players[player]
    def getMAX_PLAYERS(self): return len(players)
    def getMap(self): return Map()
    def getInfoTypeForString(self, name):
        if name == 'TECH_CARTOGRAPHY': return 1
        return -1

game = Game()
plot = Plot()
teams = [Team(), Team()]
data = {}
extensions = type(sys)('CvPythonExtensions')
extensions.CyGlobalContext = Context
extensions.GameOptionTypes = Options
class PlotTypes:
    PLOT_PEAK = 2
extensions.PlotTypes = PlotTypes
sys.modules['CvPythonExtensions'] = extensions
bug = type(sys)('BugData')
def getTable(name):
    assert name == 'PrimitiveMaps'
    return data
bug.getTable = getTable
sys.modules['BugData'] = bug
module = type(sys)('PrimitiveMaps')
execfile('Assets/Python/PrimitiveMaps/PrimitiveMaps.py', module.__dict__)

# Disabled: no queue or visibility changes.
module.onPlotRevealed((plot, 0))
module.onBeginPlayerTurn((1, 0))
assert data == {} and plot.revealed

# Enabled: queue discovery, keep visible plots, forget after leaving sight.
game.enabled = True
module.onPlotRevealed((plot, 0))
module.onPlotRevealed((plot, 0))
assert data['plotsToForget'] == [(3, 4, 0)]
module.onBeginPlayerTurn((1, 0))
assert plot.revealed and data['plotsToForget'] == [(3, 4, 0)]
plot.visible = False
module.onBeginPlayerTurn((2, 0))
assert not plot.revealed and data['plotsToForget'] == []

# Save-loaded queue follows the option; another team's entries survive.
plot.revealed = True
data['plotsToForget'] = [(3, 4, 0), (3, 4, 1)]
game.enabled = False
module.onBeginPlayerTurn((3, 0))
assert plot.revealed and len(data['plotsToForget']) == 2
game.enabled = True
module.onBeginPlayerTurn((4, 0))
assert not plot.revealed and data['plotsToForget'] == [(3, 4, 1)]

# Cartography preserves queued and newly explored plots without restoring fog.
data['plotsToForget'] = [(3, 4, 0)]
plot.revealed = True
teams[0].cartography = True
module.onBeginPlayerTurn((5, 0))
module.onPlotRevealed((plot, 0))
assert plot.revealed and data['plotsToForget'] == []
plot.revealed = False
module.onBeginPlayerTurn((6, 0))
assert not plot.revealed

# Legacy activation scans old discoveries; it must not hide anything immediately.
class MigrationPlot(Plot):
    def __init__(self, x, visible, revealed):
        self.x = x
        self.visible = visible
        self.revealed = revealed
    def getX(self): return self.x

hidden = MigrationPlot(10, False, True)
inSight = MigrationPlot(11, True, True)
unexplored = MigrationPlot(12, False, False)
migrationPlots = [hidden, inSight, unexplored]
teams[0].cartography = False
teams[1].cartography = True
game.enabled = False
module.enableFromLegacySave()
assert game.enabled
assert data['plotsToForget'] == [(10, 4, 0), (11, 4, 0)]
assert hidden.revealed and inSight.revealed and not unexplored.revealed

# Queue rebuilding is idempotent, and normal turns use the existing rules.
module.enableFromLegacySave()
assert len(data['plotsToForget']) == 2
def migrationPlotAt(self, x, y):
    for item in migrationPlots:
        if item.getX() == x and item.getY() == y: return item
    return None
Map.plot = migrationPlotAt
module.onBeginPlayerTurn((7, 0))
assert not hidden.revealed and inSight.revealed and not unexplored.revealed
assert data['plotsToForget'] == [(11, 4, 0)]
inSight.visible = False
module.onBeginPlayerTurn((8, 0))
assert not inSight.revealed and data['plotsToForget'] == []

# Exercise the actual C++ entry-point target and its Python import.
sys.modules['PrimitiveMaps'] = module
app = type(sys)('CvAppInterface')
execfile('Assets/Python/EntryPoints/CvAppInterface.py', app.__dict__)
game.enabled = False
hidden.revealed = True
app.enablePrimitiveMapsFromLegacySave()
assert game.enabled and data['plotsToForget'] == [(10, 4, 0)]

# A scan error must leave both the option and the previous saved queue alone.
game.enabled = False
oldQueue = data['plotsToForget'][:]
originalRules = module.shouldForgetPlot
def failedRules(pPlot, iTeam): raise RuntimeError('scan failure')
module.shouldForgetPlot = failedRules
try:
    module.enableFromLegacySave()
    assert False, 'Scan should have failed'
except RuntimeError:
    pass
assert not game.enabled and data['plotsToForget'] == oldQueue
module.shouldForgetPlot = originalRules

# Conversion must honor every mapping technology, using the production rules.
class RulesPlot(MigrationPlot):
    city = False
    feature = -1
    peak = False
    river = False
    water = False
    bonus = -1
    foreign = False
    def isCity(self): return self.city
    def getFeatureType(self): return self.feature
    def getPlotType(self):
        if self.peak: return PlotTypes.PLOT_PEAK
        return 0
    def isRiver(self): return self.river
    def isWater(self): return self.water
    def getBonusType(self, team): return self.bonus
    def isOwned(self): return self.foreign
    def getOwner(self): return 0
    def adjacent(self): return [Plot()]
class FeatureInfo:
    def __init__(self, value): self.value = value
    def getType(self): return self.value
class BonusInfo:
    def getBonusClassType(self): return 8
def featureInfo(self, feature):
    if feature == 1: return FeatureInfo('FEATURE_PLATY_TEST')
    return FeatureInfo('FEATURE_VOLCANO_TEST')
Context.getFeatureInfo = featureInfo
Context.getBonusInfo = lambda self, bonus: BonusInfo()
oldTypeLookup = Context.getInfoTypeForString
def typeLookup(self, name):
    if name == 'BONUSCLASS_STRATEGIC': return 8
    return oldTypeLookup(self, name)
Context.getInfoTypeForString = typeLookup
oldTechCheck = module.hasTeamTech
unlocked = []
module.hasTeamTech = lambda team, tech: tech in unlocked
for attribute, value, tech in [
    ('city', True, 'TECH_PETROGLYPHS'),
    ('feature', 1, 'TECH_PETROGLYPHS'),
    ('peak', True, 'TECH_PICTOGRAPHS'),
    ('feature', 2, 'TECH_PICTOGRAPHS'),
    ('river', True, 'TECH_IDEOGRAMS'),
    ('foreign', True, 'TECH_WRITING'),
    ('water', True, 'TECH_COMPASS'),
    ('bonus', 0, 'TECH_SURVEYING')]:
    candidate = RulesPlot(20, False, True)
    setattr(candidate, attribute, value)
    unlocked[:] = []
    assert module.shouldForgetPlot(candidate, 1), tech
    unlocked[:] = [tech]
    assert not module.shouldForgetPlot(candidate, 1), tech
    unlocked[:] = ['TECH_CARTOGRAPHY']
    assert not module.shouldForgetPlot(candidate, 1), tech
module.hasTeamTech = oldTechCheck
print 'Primitive Maps option checks passed (Python 2.4).'

# AI-only teams never queue discoveries or hide old queued plots.
players[1].human = False
teams[1].cartography = False
teams[0].cartography = False
game.enabled = True
hidden.revealed = True
data['plotsToForget'] = []
module.onPlotRevealed((hidden, 1))
assert data['plotsToForget'] == []
module.onPlotRevealed((hidden, 0))
assert data['plotsToForget'] == [(10, 4, 0)]
data['plotsToForget'].append((10, 4, 1))
module.onBeginPlayerTurn((9, 1))
assert hidden.revealed and data['plotsToForget'] == [(10, 4, 0)]
module.onBeginPlayerTurn((9, 0))
assert not hidden.revealed and data['plotsToForget'] == []

# Migration excludes AI and dead humans even without mapping technologies.
hidden.revealed = True
inSight.revealed = True
inSight.visible = True
module.enableFromLegacySave()
assert data['plotsToForget'] == [(10, 4, 0), (11, 4, 0)]
assert hidden.revealed and inSight.revealed

# A shared human/AI team shares visibility; another human team is eligible too.
assert module.isHumanTeam(0) and not module.isHumanTeam(1)
module.onBeginPlayerTurn((10, 2))
assert not hidden.revealed and inSight.revealed
players[1].human = True
assert module.isHumanTeam(1)
players[1].human = False

# Losing the last living human clears queued plots without altering visibility.
players[0].alive = False
assert not module.isHumanTeam(0)
inSight.visible = False
module.onBeginPlayerTurn((11, 2))
assert inSight.revealed and data['plotsToForget'] == []
module.enableFromLegacySave()
assert data['plotsToForget'] == []
players[0].alive = True
print 'Human-only discovery, migration, stale queue, and shared-team checks passed.'