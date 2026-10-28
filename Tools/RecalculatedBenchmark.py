# Temporary benchmark hook, compatible with the game's Python 2.4.
# The launcher adds the two BUG events only for the duration of a test.
from CvPythonExtensions import CyGlobalContext, CyGInterfaceScreen, CyMap
import os
import md5
import time

_started = False
_starting = False
_startTurn = -1
_endTurn = -1
_player = -1
_lastTurnTime = None
_directory = "" # Filled by the launcher in its temporary copy.
_rounds = 8 # Filled by the launcher in its temporary copy.
_seed_override = None # Optimized run inherits the baseline's starting seeds.
_populationDiagnostics = os.environ.get('C2C_POPULATION_DIAGNOSTICS', '') == '1'

def status(text):
	if _directory:
		f = open(os.path.join(_directory, "status.txt"), "w")
		try:
			f.write(text + "\n")
		finally:
			f.close()

def onLoad(argsList):
	try:
		start(argsList)
	except:
		import traceback
		status('ERROR ' + traceback.format_exc())
		raise

def start(argsList):
	global _started, _starting, _startTurn, _endTurn, _player, _lastTurnTime
	if not _directory or _started or _starting:
		return
	# OnLoad runs before native interface widgets are constructed. Changing the
	# human/autoplay state there can interfere with that initialization.
	from CvScreenEnums import MAIN_INTERFACE
	if not CyGInterfaceScreen("MainInterface", MAIN_INTERFACE).isActive():
		status("WAITING for main interface")
		return
	game = CyGlobalContext().getGame()
	if game.isNetworkMultiPlayer():
		status("ERROR multiplayer save is not supported")
		return
	if not game.isFinalInitialized():
		return
	_starting = True
	status("RECALCULATING full DLL modifiers; no turn measurement has started")
	beginRecalculation = time.clock()
	if not hasattr(game, 'recalculateModifiersForBenchmark'):
		raise RuntimeError('DLL lacks mandatory full recalculation benchmark entry point')
	if not game.recalculateModifiersForBenchmark():
		raise RuntimeError('Full DLL recalculation refused; benchmark cannot start')
	f = open(os.path.join(_directory, 'recalculation.tsv'), 'w')
	try:
		f.write('completed\t1\nseconds\t%.6f\n' % (time.clock() - beginRecalculation))
	finally:
		f.close()
	_player = game.getActivePlayer()
	_startTurn = game.getGameTurn()
	_endTurn = _startTurn + _rounds
	_started = True
	_starting = False

	gc = CyGlobalContext()
	m = CyMap()
	active = gc.getPlayer(_player)
	rows = [('activeEra', gc.getEraInfo(active.getCurrentEra()).getType()),
	        ('worldSize', gc.getWorldInfo(m.getWorldSize()).getType()),
	        ('width', m.getGridWidth()), ('height', m.getGridHeight()),
	        ('mapScript', m.getMapScriptName()), ('activeCities', active.getNumCities()),
	        ('activeUnits', active.getNumUnits()), ('buildingTypes', gc.getNumBuildingInfos()),
	        ('resourceTypes', gc.getNumBonusInfos())]
	totalCities = 0
	totalUnits = 0
	for i in range(gc.getMAX_PLAYERS()):
		p = gc.getPlayer(i)
		if p.isAlive():
			totalCities += p.getNumCities()
			totalUnits += p.getNumUnits()
			rows.append(('player%dEra' % i, gc.getEraInfo(p.getCurrentEra()).getType()))
	rows.extend([('totalCities', totalCities), ('totalUnits', totalUnits)])
	f = open(os.path.join(_directory, 'save-info.tsv'), 'w')
	try:
		for key, value in rows:
			f.write(('%s\t%s\n' % (key, value)).encode('utf-8'))
	finally:
		f.close()
	if _seed_override is not None:
		game.getMapRand().init(_seed_override[0])
		game.getSorenRand().init(_seed_override[1])
	f = open(os.path.join(_directory, 'seeds.tsv'), 'w')
	try:
		f.write('%d\t%d\n' % (game.getMapRand().getSeed(), game.getSorenRand().getSeed()))
	finally:
		f.close()
	status("RUNNING startTurn=%d endTurn=%d" % (_startTurn, _endTurn))
	# Extra turn avoids the AIAutoPlay last-turn handler altering the measured
	# player status. The launcher stops its own process after the last full log.
	# Other load handlers shorten ordinary AIAutoPlay to one turn when they
	# restore a disabled human player. Forced autoplay preserves this test run.
	game.setForcedAIAutoPlay(_player, _rounds + 2, True)
	fingerprint(_startTurn)
	_lastTurnTime = time.clock()

def onUpdate(argsList):
	# BUG may initialize its event list during the OnLoad event itself.
	# Start from the first subsequent game update if OnLoad was already passed.
	if not _started and _directory and CyGlobalContext().getGame().isFinalInitialized():
		onLoad([])

def fingerprint(turn):
	gc = CyGlobalContext()
	game = gc.getGame()
	rows = [('rng', game.getMapRand().getSeed(), game.getSorenRand().getSeed())]
	economy = []
	populationBenefits = []
	for index in range(gc.getMAX_PLAYERS()):
		player = gc.getPlayer(index)
		if not player.isAlive():
			continue
		rows.append((index, player.getGold(), player.getTotalPopulation(), player.getNumCities(), player.getNumUnits()))
		city, iterator = player.firstCity(False)
		while city:
			rows.append((index, 'city', city.getID(), city.getX(), city.getY(), city.getPopulation(), city.getFood(), city.getProductionProgress()))
			if _populationDiagnostics:
				populationBenefits.append(populationBenefitRow(gc, player, city))
			# This bridge only reads the settled snapshot; it cannot allocate goods.
			if hasattr(city, 'getResourceEconomySnapshot'):
				economy.append((index, city.getID(), city.getResourceEconomySnapshot()))
			city, iterator = player.nextCity(iterator, False)
		unit, iterator = player.firstUnit(False)
		while unit:
			rows.append((index, 'unit', unit.getID(), unit.getUnitType(), unit.getX(), unit.getY(), unit.getDamage(), unit.getExperience(), unit.getLevel()))
			unit, iterator = player.nextUnit(iterator, False)
	digest = md5.new(repr(rows)).hexdigest()
	if _populationDiagnostics:
		populationFile = 'population-benefits-%d.tsv' % turn
		if _lastTurnTime is None:
			populationFile = 'population-benefits-initial.tsv'
		f = open(os.path.join(_directory, populationFile), 'w')
		try:
			f.write('player\tcity\tpopulation\thappiness\thealth\thappinessLoss\thealthLoss\n')
			for row in populationBenefits:
				f.write('\t'.join([str(value) for value in row]) + '\n')
		finally:
			f.close()
	if economy:
		f = open(os.path.join(_directory, 'economy-state.tsv'), 'a')
		try:
			f.write('%d\t%s\n' % (turn, md5.new(repr(economy)).hexdigest()))
		finally:
			f.close()
		f = open(os.path.join(_directory, 'economy-%d.txt' % turn), 'w')
		try:
			f.write('\n'.join([repr(row) for row in economy]))
		finally:
			f.close()
	f = open(os.path.join(_directory, 'state-%d.txt' % turn), 'w')
	try:
		f.write('\n'.join([repr(row) for row in rows]))
	finally:
		f.close()
	f = open(os.path.join(_directory, 'state.tsv'), 'a')
	try:
		f.write('%d\t%s\n' % (turn, digest))
	finally:
		f.close()

def populationBenefitRow(gc, player, city):
	# Optional read-only validation outside the measured turn interval. All APIs
	# below are exposed by C2C's Python 2.4 bridge, including the reference DLL.
	population = max(1, city.getPopulation())
	fullHappy = fullHealth = happyNumerator = healthNumerator = 0
	team = gc.getTeam(player.getTeam())
	culture = gc.getInfoTypeForString('BONUSCLASS_CULTURE')
	genmods = gc.getInfoTypeForString('BONUSCLASS_GENMODS')
	for bonus in range(gc.getNumBonusInfos()):
		info = gc.getBonusInfo(bonus)
		if info.isAbstractResource() or info.getBonusClassType() in (culture, genmods):
			continue
		obsolete = info.getTechObsolete()
		if obsolete >= 0 and team.isHasTech(obsolete):
			continue
		happy, health = max(0, info.getHappiness()), max(0, info.getHealth())
		if happy == 0 and health == 0:
			continue
		copies = city.getNumBonuses(bonus)
		if copies <= 0:
			continue
		covered = min(population, copies * 10)
		fullHappy += happy
		fullHealth += health
		happyNumerator += happy * covered
		healthNumerator += health * covered
	happyLoss = fullHappy - (happyNumerator + population // 2) // population
	healthLoss = fullHealth - (healthNumerator + population // 2) // population
	return (player.getID(), city.getID(), population, city.happyLevel(), city.goodHealth(), happyLoss, healthLoss)

def onBeginTurn(argsList):
	global _lastTurnTime
	if not _started:
		return
	turn = argsList[0]
	now = time.clock()
	if _lastTurnTime is not None:
		f = open(os.path.join(_directory, 'turn-times.tsv'), 'a')
		try:
			f.write('%d\t%.6f\n' % (turn, now - _lastTurnTime))
		finally:
			f.close()
	fingerprint(turn)
	status("RUNNING startTurn=%d endTurn=%d currentTurn=%d" % (_startTurn, _endTurn, turn))
	_lastTurnTime = time.clock()
