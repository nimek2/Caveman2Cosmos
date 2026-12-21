"""Actual New World callbacks; run with the game's Python 2.4 interpreter."""
import sys
try:
	TEST_SOURCE
except NameError:
	TEST_SOURCE, TEST_BASELINE = sys.argv[1:3]
try:
	xrange
except NameError:
	xrange = range

def read(path):
	f = open(path, 'r')
	try:
		return f.read().replace('\r', '')
	finally:
		f.close()

def functions(source):
	start = source.index('def canDoNewWorldTrigger(')
	end = source.index('\ndef canTriggerNewWorldCities3(', start)
	return source[start:end]

class Constants:
	DOMAIN_LAND = 0
	UNITAI_CITY_DEFENSE = 7
	DIRECTION_NORTH = 0

class City:
	def __init__(self, plot, population):
		self.plot, self.population = plot, population
		self.buildings, self.religions = [], []
	def getPopulation(self): return self.population
	def changePopulation(self, amount): self.population += amount
	def getX(self): return self.plot.getX()
	def getY(self): return self.plot.getY()
	def setHasReligion(self, religion, a, b, c):
		assert (a, b, c) == (True, True, True)
		self.religions.append(religion)
	def canTrain(self, unit, continuing, visible, ignoreCost, ignoreUpgrades):
		assert not (continuing or visible or ignoreCost or ignoreUpgrades)
		return unit != 2
	def changeHasBuilding(self, building, present):
		assert present
		self.buildings.append(building)

class Plot:
	def __init__(self, x, value, allowed=True, water=False, coastal=True):
		self.x, self.value, self.allowed = x, value, allowed
		self.water, self.coastal, self.city = water, coastal, None
	def getX(self): return self.x
	def getY(self): return 0
	def isWater(self): return self.water
	def isCoastal(self): return self.coastal
	def getFoundValue(self, player):
		assert player == 0
		return self.value
	def getPlotCity(self): return self.city

class Player:
	def __init__(self, plots):
		self.plots, self.units, self.founded = plots, [], []
		self.rejectFounding = False
		self.oldCities = [City(Plot(-100-i, 0), n) for i, n in enumerate([4, 5, 9, 10, 20])]
		self.towns = self.oldCities[:]
	def cities(self): return iter(self.towns)
	def canFound(self, x, y):
		assert y == 0
		p = [p for p in self.plots if p.x == x][0]
		if not p.allowed or p.water or not p.coastal or p.city is not None: return False
		for city in self.towns:
			if abs(city.getX()-x) <= 2: return False
		return True
	def found(self, x, y):
		assert self.canFound(x, y)
		if self.rejectFounding: return
		p = [p for p in self.plots if p.x == x][0]
		p.city = City(p, 1)
		self.towns.append(p.city)
		self.founded.append(x)
	def getStateReligion(self): return 11
	def initUnit(self, unit, x, y, ai, direction):
		assert unit == 0 and ai == 7 and direction == 0
		self.units.append((unit, x, y, ai, direction))

class UnitInfo:
	def __init__(self, index): self.index = index
	def getMaxGlobalInstances(self):
		if self.index == 1: return 1
		return -1
	def getMaxPlayerInstances(self): return -1
	def getDomainType(self): return 0
	def getCombat(self): return [5, 50, 10][self.index]

class Map:
	def __init__(self, plots): self.items = plots
	def plots(self): return iter(self.items)
	def numPlots(self): return len(self.items)
	def plotByIndex(self, index): return self.items[index]

class Context:
	def __init__(self, plots):
		self.player, self.map = Player(plots), Map(plots)
		self.warnings = []
	def warn(self, message, *args): self.warnings.append(message % args)
	def getPlayer(self, owner):
		assert owner == 0
		return self.player
	def getMap(self): return self.map
	def getNumUnitInfos(self): return 3
	def getUnitInfo(self, index): return UnitInfo(index)
	def getInfoTypeForString(self, name):
		if name == 'EVENT_NEW_WORLD_2': return 2
		return name

class Data:
	ePlayer = 0

def load(source, context):
	namespace = dict(GC=context, BugUtil=context, DomainTypes=Constants, UnitAITypes=Constants,
		DirectionTypes=Constants, xrange=xrange)
	eval(compile(functions(source), 'actual-new-world-callbacks', 'exec'), namespace)
	return namespace

def snapshot(context):
	p = context.player
	return (p.founded, [c.population for c in p.oldCities],
		[(c.getX(), c.population, c.buildings, c.religions) for c in p.towns[5:]], p.units)

current, baseline = read(TEST_SOURCE), read(TEST_BASELINE)
compile(current, TEST_SOURCE, 'exec')
checks = 0
for event in (2, 3):
	# The old trigger permits three legal coast plots, then its callback fails
	# solely because every cached AI score is zero. Reproduce the real defect.
	old = Context([Plot(x, 0) for x in (0, 10, 20)])
	n = load(baseline, old)
	assert n['canDoNewWorldTrigger']([Data()])
	failed = False
	try: n['triggerNewWorldCities']((event, Data()))
	except: failed = True
	assert failed and old.player.founded == []
	fixed = Context([Plot(x, 0) for x in (0, 10, 20)])
	load(current, fixed)['triggerNewWorldCities']((event, Data()))
	count = 1
	if event == 3: count = 3
	assert fixed.player.founded == [0, 10, 20][:count]
	assert [c.population for c in fixed.player.towns[5:]] == [1 + (event == 2 and 1 or 3)]*count
	assert len(fixed.player.units) == count*(event == 2 and 2 or 5)
	assert not fixed.warnings
	checks += 1
	# Successful positive-score behavior, ties, population cost, defenders,
	# religion and all granted buildings must remain exactly identical.
	for scores in ((1, 3, 2), (4, 4, 4), (10, 1, 7)):
		old = Context([Plot(x, v) for x, v in zip((0, 10, 20), scores)])
		fixed = Context([Plot(x, v) for x, v in zip((0, 10, 20), scores)])
		load(baseline, old)['triggerNewWorldCities']((event, Data()))
		load(current, fixed)['triggerNewWorldCities']((event, Data()))
		assert snapshot(old) == snapshot(fixed)
		assert not fixed.warnings
		checks += 1
	# Re-check current canFound after each birth; adjacent zero-score sites
	# must not prevent three other, mutually separated legal sites being used.
	fixed = Context([Plot(0, 5), Plot(1, 0), Plot(10, 0), Plot(20, 0),
		Plot(30, 999, water=True), Plot(40, 999, coastal=False), Plot(50, 999, allowed=False)])
	load(current, fixed)['triggerNewWorldCities']((event, Data()))
	assert fixed.player.founded == [0, 10, 20][:count]
	checks += 1
	# Site eligibility can change before this callback runs.
	empty = Context([Plot(0, 0, allowed=False)])
	n = load(current, empty)
	assert not n['canDoNewWorldTrigger']([Data()])
	n['triggerNewWorldCities']((event, Data()))
	assert not empty.player.founded and not empty.player.units
	assert len(empty.warnings) == 1 and 'no legal coastal site' in empty.warnings[0]
	checks += 1

	# The native found call returns void and can leave the plot empty.
	rejected = Context([Plot(x, 0) for x in (0, 10, 20)])
	rejected.player.rejectFounding = True
	load(current, rejected)['triggerNewWorldCities']((event, Data()))
	assert not rejected.player.founded and not rejected.player.units
	assert len(rejected.warnings) == 1 and '(0, 0)' in rejected.warnings[0]
	checks += 1

# The first city makes the two remaining candidates too close to settle.
crowded = Context([Plot(0, 10), Plot(1, 9), Plot(2, 8)])
n = load(current, crowded)
assert n['canDoNewWorldTrigger']([Data()])
n['triggerNewWorldCities']((3, Data()))
assert crowded.player.founded == [0] and len(crowded.player.units) == 5
assert crowded.player.towns[-1].population == 4
assert len(crowded.warnings) == 1 and '2 cities left' in crowded.warnings[0]
checks += 1

assert '.isNone(' not in functions(current)
print('PASS %d actual New World regression scenarios on Python %s: zero-score sites, successful effects, live spacing, and logged early exits for unavailable sites or rejected founding' % (checks, sys.version.split()[0]))
