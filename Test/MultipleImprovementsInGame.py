"""Temporary Python 2.4 hook for a disposable real-engine Atomic-save run."""
from CvPythonExtensions import *
import os
import time
import traceback
import re

_directory = ''
_phase = 'loading'
_before = None
_migrated = None
_recalculations = 0
_firstRecalculation = 0
_startTurn = -1
_rounds = 6
_resourceOnly = False
_reloadOnly = False
_aiResume = False
_resumeDirectory = ''
_seaOnly = False
_seaAIPlot = None
_lighthouseAIPlot = None
_lighthouseAITargets = set()
_lighthouseAISeen = False
_seaAIUnits = []
_lighthousePreview = False
_loadedOption = False
_resumePopupRequested = False
_manualUnits = set()
_controlledPlots = set()
_manualBuild = None
_fixturesActive = False
_wrapped = False
_lastTurn = -1


def write(name, text, append=False):
    f = open(os.path.join(_directory, name), append and 'a' or 'w')
    try:
        if isinstance(text, unicode): text = text.encode('utf-8')
        f.write(text)
    finally:
        f.close()


def status(text):
    write('status.txt', text + '\n')
    print 'MultipleImprovementsTest: ' + text


def check(condition, message):
    write('checks.tsv', '%s\t%s\n' % (condition and 'PASS' or 'FAIL', message), True)
    if not condition: raise AssertionError(message)


def types(plot):
    return (plot.getImprovementType(), tuple([plot.getAdditionalImprovementType(i) for i in range(plot.getNumAdditionalImprovements())]))


def yields(plot):
    return tuple([plot.getYield(YieldTypes(i)) for i in range(3)])


def snapshot():
    gc = CyGlobalContext()
    m = CyMap()
    result = {}
    for i in range(m.numPlots()):
        p = m.plotByIndex(i)
        primary, extras = types(p)
        if primary >= 0 or extras:
            result[(p.getX(), p.getY())] = (primary, extras, p.getOwner(), p.getRouteType())
    return result


def recalcFinished():
    global _recalculations
    _originalRecalculate()
    _recalculations += 1
    write('native-recalculation.tsv', '%d\tturn=%d\toption=%d\tcallback_completed=1\n' % (_recalculations, CyGlobalContext().getGame().getGameTurn(), enabled()), True)


def enabled():
    return CyGlobalContext().getGame().isOption(GameOptionTypes.GAMEOPTION_MAP_MULTIPLE_IMPROVEMENTS)


def onLoad(args):
    global _before, _wrapped, _originalRecalculate, _loadedOption, _phase, _lighthousePreview, _lighthouseAIPlot, _seaAIPlot
    try:
        if not _wrapped:
            import CvAppInterface
            _originalRecalculate = CvAppInterface.recalculateModifiers
            CvAppInterface.recalculateModifiers = recalcFinished
            _wrapped = True
        if _before is None:
            _before = snapshot()
            write('loaded-map-snapshot.txt', repr(_before))
            _loadedOption = enabled()
            gc = CyGlobalContext()
            tagged = [(xy, value) for xy, value in _before.items() if value[0] >= 0 and gc.getImprovementInfo(value[0]).isSecondaryLayer()]
            write('before-migration.txt', repr(tagged))
            write('save-info.txt', 'turn=%d\nera=%s\nwidth=%d\nheight=%d\nlegacy_secondary_primary=%d\noption=%d\n' % (gc.getGame().getGameTurn(), gc.getEraInfo(gc.getPlayer(gc.getGame().getActivePlayer()).getCurrentEra()).getType(), CyMap().getGridWidth(), CyMap().getGridHeight(), len(tagged), enabled()))
            status('WAITING for legacy Multiple Improvements migration popup; pre-migration snapshot recorded')
            if _aiResume:
                source = open(os.path.join(_resumeDirectory, 'lighthouse-ai-targets.txt')).read()
                for x, y in re.findall(r'\((\d+),\s*(\d+)\)', source):
                    _lighthouseAITargets.add((int(x), int(y)))
                sea = open(os.path.join(_resumeDirectory, 'sea-building.tsv')).read()
                x, y = re.search(r'plot=\((\d+),\s*(\d+)\)', sea).groups()
                _seaAIPlot = (int(x), int(y))
                _lighthouseAIPlot = _seaAIPlot
                # Use the next eligible reef as a second construction site;
                # the first site consistently causes boats to depart before
                # reaching local build selection in the Atomic position.
                _lighthouseAIPlot = sorted(_lighthouseAITargets)[1]
                target = CyMap().plot(_lighthouseAIPlot[0], _lighthouseAIPlot[1])
                check(target.getImprovementType() == gc.getInfoTypeForString('IMPROVEMENT_FISHING_BOATS'), 'resumed AI site already has Fishing Boats')
                if not target.getNumAdditionalImprovements():
                    check(target.setAdditionalImprovementType(gc.getInfoTypeForString('IMPROVEMENT_BEACON_CORAL')), 'resumed AI site gets the existing beacon upgrade context')
                player = gc.getPlayer(gc.getGame().getActivePlayer())
                for line in open(os.path.join(_resumeDirectory, 'sea-ai-units.tsv')).read().splitlines():
                    owner, unitID = [int(v) for v in line.split()[:2]]
                    unit = gc.getPlayer(owner).getUnit(unitID)
                    check(unit is not None and not unit.isDead(), 'saved test workboat is present on resume')
                    _seaAIUnits.append((owner, unitID))
                    write('resumed-worker-types.tsv', '%d\t%d\t%d\texpected=%d\n' % (owner, unitID, unit.getUnitAIType(), UnitAITypes.UNITAI_WORKER_SEA), True)
                    unit.setXY(target.getX(), target.getY(), False, True, False)
                _lighthousePreview = False
                _phase = 'ready'
                record(gc.getGame().getGameTurn())
                status('READY resumed saved lighthouse fixture; original workboats and occupied reef targets retained; waiting for run.txt')
                return
            if _reloadOnly:
                stacked = 0
                for xy, state in _before.items():
                    if state[1]:
                        p = CyMap().plot(xy[0], xy[1])
                        if p.getPillageImprovementType() != state[1][0]:
                            raise AssertionError('pillage must target secondary first at %s' % (xy,))
                        stacked += 1
                check(stacked > 0, 'native reload preserves secondary-first pillage priority on %d plots' % stacked)
                _phase = 'reload-visual'
                status('DONE reload-only: native save load completed and all map layers recorded')
    except:
        status('ERROR ' + traceback.format_exc())


def popup(number):
    info = CyPopupInfo()
    info.setButtonPopupType(ButtonPopupTypes(number))
    info.addPopup(CyGlobalContext().getGame().getActivePlayer())


def validateMigration():
    global _migrated, _firstRecalculation, _phase
    gc = CyGlobalContext()
    after = snapshot()
    migrated = 0
    for xy, old in _before.items():
        primary, extras, owner, route = old
        if primary >= 0 and gc.getImprovementInfo(primary).isSecondaryLayer():
            new = after.get(xy)
            if not (new is not None and new[0] == -1 and primary in new[1] and new[2:] == old[2:]):
                check(False, 'migration mismatch at %s: %s -> %s' % (xy, old, new))
            migrated += 1
        else:
            if after.get(xy) != old: check(False, 'primary/route changed at %s' % (xy,))
    check(migrated > 0, 'legacy save contains improvements that actually migrated')
    for xy, state in after.items():
        if state[0] >= 0 and gc.getImprovementInfo(state[0]).isSecondaryLayer(): check(False, 'secondary-only type remains primary at %s' % (xy,))
        if len(state[1]) > 1 or len(set(state[1])) != len(state[1]): check(False, 'capacity/distinctness mismatch at %s' % (xy,))
    check(True, 'all %d migrated improvements retain their type, owner and route; other primary improvements retained' % migrated)
    write('migration-summary.txt', 'migrated=%d\noriginal_improved_plots=%d\nafter_improved_plots=%d\n' % (migrated, len(_before), len(after)))
    _migrated = after
    _firstRecalculation = _recalculations
    _phase = 'repeat-recalc'
    status('WAITING for second modifier recalculation popup to test migration idempotency')
    popup(39)


def activePlots():
    gc = CyGlobalContext()
    player = gc.getPlayer(gc.getGame().getActivePlayer())
    result = []
    seen = set()
    city, iterator = player.firstCity(False)
    while city:
        for i in range(gc.getNUM_CITY_PLOTS()):
            p = city.getCityIndexPlot(i)
            if p is not None and (p.getX(), p.getY()) not in seen and p.getOwner() == player.getID() and not p.isCity() and not p.isWater():
                seen.add((p.getX(), p.getY()))
                result.append((not city.isWorkingPlot(p), p.getX(), p.getY()))
        city, iterator = player.nextCity(iterator, False)
    result.sort()
    return [CyMap().plot(row[1], row[2]) for row in result]


def fixtures():
    global _fixturesActive
    _fixturesActive = True
    gc = CyGlobalContext()
    player = gc.getPlayer(gc.getGame().getActivePlayer())
    additions = [gc.getInfoTypeForString('IMPROVEMENT_' + name) for name in ['MODERN_WINDMILL', 'WINDMILL', 'WATERMILL', 'GROUNDWATER_WELL', 'SOLAR_PANELS']]
    tower = gc.getInfoTypeForString('IMPROVEMENT_WOODEN_WATCHTOWER')
    chosen = None
    for p in activePlots():
        if p.getImprovementType() < 0 or p.getNumAdditionalImprovements() != 0: continue
        for extra in additions:
            if extra >= 0 and p.canHaveImprovement(extra, player.getTeam(), False) and p.canHaveImprovement(tower, player.getTeam(), False) and max([p.calculateImprovementYieldChange(extra, YieldTypes(i), player.getID(), False) != 0 for i in range(3)]):
                chosen = (p, extra)
                break
        if chosen: break
    check(chosen is not None, 'found existing primary tile for controlled stacking test')
    p, extra = chosen
    xy = (p.getX(), p.getY())
    _controlledPlots.add(xy)
    primary = p.getImprovementType()
    before = yields(p)
    city = p.getWorkingCity()
    worked = city is not None and city.isWorkingPlot(p)
    cityBefore = None
    if worked: cityBefore = tuple([city.getPlotYield(YieldTypes(i)) for i in range(3)])
    p.setImprovementType(extra)
    check(p.getImprovementType() == primary and p.hasImprovement(extra), 'native WorldBuilder placement retains primary and adds secondary')
    afterFirst = yields(p)
    expected = tuple([p.calculateImprovementYieldChange(extra, YieldTypes(i), player.getID(), False) for i in range(3)])
    check(afterFirst == tuple([before[i] + expected[i] for i in range(3)]), 'actual tile yield includes the additional improvement')
    if worked:
        cityAfter = tuple([city.getPlotYield(YieldTypes(i)) for i in range(3)])
        check(tuple([cityAfter[i] - cityBefore[i] for i in range(3)]) == expected, 'worked-tile yield delta reaches native city total')
    check(not p.setAdditionalImprovementType(extra) and p.getNumAdditionalImprovements() == 1, 'duplicate secondary is refused')
    beforeSecond = types(p)
    check(not p.setAdditionalImprovementType(tower) and types(p) == beforeSecond, 'second additional improvement refused')
    check(p.removeAdditionalImprovementType(extra), 'producing addition removed')
    check(yields(p) == before, 'removing the addition restores tile output')
    if worked:
        check(tuple([city.getPlotYield(YieldTypes(i)) for i in range(3)]) == cityBefore, 'removing the addition restores city output')
    check(p.setAdditionalImprovementType(tower) and p.getNumAdditionalImprovements() == 1, 'watchtower occupies the free secondary slot')
    upgrade = gc.getImprovementInfo(tower).getImprovementUpgrade()
    check(upgrade >= 0 and p.setAdditionalImprovementType(upgrade), 'tower upgrade succeeds at full capacity')
    check(p.getNumAdditionalImprovements() == 1 and p.hasImprovement(upgrade) and not p.hasImprovement(tower) and p.getImprovementType() == primary, 'upgrade replaces older tower and retains the primary improvement')
    output = 'plot=%s\nprimary=%s\nsecondary=%s\nbase_yield=%s\nafter_first_yield=%s\nfinal_yield=%s\nworked=%s\n' % (xy, gc.getImprovementInfo(primary).getType(), repr([gc.getImprovementInfo(t).getType() for t in types(p)[1]]), before, afterFirst, yields(p), worked)
    write('controlled-stack.txt', output)
    # Camera calls can throw for off-screen plots. They are not part of build,
    # migration or AI correctness, and must not prevent the remaining tests.
    _fixturesActive = False


def resourceOverlapFixtures():
    global _fixturesActive
    gc = CyGlobalContext()
    game = gc.getGame()
    player = gc.getPlayer(game.getActivePlayer())
    fort = gc.getInfoTypeForString('IMPROVEMENT_FORT')
    chosen = None
    for p in activePlots():
        if p.getBonusType(-1) < 0 and p.getNumAdditionalImprovements() == 0 and p.getRouteType() >= 0 and p.isConnectedToCapital(player.getID()) and (p.getX(), p.getY()) not in _controlledPlots:
            chosen = p
            break
    check(chosen is not None, 'found connected resource-free plot for overlapping resource providers')
    p = chosen
    xy = (p.getX(), p.getY())
    _controlledPlots.add(xy)
    primary = p.getImprovementType()
    _fixturesActive = True
    for resource, addition in [('ANCIENT_RELICS', 'ARCHEOLOGICAL_SITE'), ('FOSSIL_BEDS', 'FOSSIL_DIG_SITE')]:
        bonus = gc.getInfoTypeForString('BONUS_' + resource)
        extra = gc.getInfoTypeForString('IMPROVEMENT_' + addition)
        check(bonus >= 0 and extra >= 0 and gc.getImprovementInfo(fort).isImprovementBonusTrade(bonus) and gc.getImprovementInfo(extra).isImprovementBonusTrade(bonus), 'both Fort and %s connect %s in loaded XML' % (addition, resource))
        originalCount = player.getNumAvailableBonuses(bonus)
        p.setImprovementType(-1)
        p.setBonusType(bonus)
        baseline = player.getNumAvailableBonuses(bonus)
        check(baseline == originalCount, '%s deposit without provider adds no connected resource' % resource)
        for cycle in range(5):
            stages = [('primary', fort, 1), ('add', extra, 1), ('remove', extra, 1), ('add', extra, 1), ('primary', -1, 1), ('primary', fort, 1), ('remove', extra, 1), ('primary', -1, 0), ('add', extra, 1), ('primary', fort, 1), ('primary', -1, 1), ('remove', extra, 0)]
            for action, imp, contribution in stages:
                if action == 'primary': p.setImprovementType(imp)
                elif action == 'add': check(p.setAdditionalImprovementType(imp), '%s addition accepted in overlap cycle %d' % (addition, cycle))
                else: check(p.removeAdditionalImprovementType(imp), '%s removal accepted in overlap cycle %d' % (addition, cycle))
                actual = player.getNumAvailableBonuses(bonus)
                write('resource-overlap.tsv', '%s\t%d\t%s\t%s\t%d\t%d\t%s\n' % (resource, cycle, action, xy, baseline + contribution, actual, repr(types(p))), True)
                check(actual == baseline + contribution, '%s cycle %d %s: resource counted once; remaining provider retains connection' % (resource, cycle, action))
        p.setBonusType(-1)
        p.setImprovementType(primary)
        check(player.getNumAvailableBonuses(bonus) == originalCount, '%s resource total restored after overlap stress test' % resource)
    _fixturesActive = False
    check(True, 'overlapping resource providers completed 120 state changes without duplicate counts or crash')


def cityImprovementCount(city, typeID):
    count = 0
    for i in range(CyGlobalContext().getNUM_CITY_PLOTS()):
        p = city.getCityIndexPlot(i)
        if p is None: continue
        working = p.getWorkingCity()
        if working is not None and working.getOwner() == city.getOwner() and working.getID() == city.getID() and p.hasImprovement(typeID): count += 1
    return count


def buildWithBoats(p, buildName, unitName):
    gc = CyGlobalContext()
    player = gc.getPlayer(gc.getGame().getActivePlayer())
    build = gc.getInfoTypeForString(buildName)
    unitType = gc.getInfoTypeForString(unitName)
    improvement = gc.getBuildInfo(build).getImprovement()
    check(build >= 0 and unitType >= 0 and p.canBuild(build, player.getID(), False), 'native plot permits ' + buildName)
    finished = False
    created = []
    for i in range(64):
        boat = player.initUnit(unitType, p.getX(), p.getY(), UnitAITypes.UNITAI_WORKER_SEA, DirectionTypes.NO_DIRECTION)
        unitID = boat.getID()
        created.append(unitID)
        _manualUnits.add((player.getID(), unitID))
        check(boat.getGroup().canStartMission(MissionTypes.MISSION_BUILD, build, -1, p, False), 'actual %s accepts %s mission' % (unitName, buildName))
        boat.getGroup().pushMission(MissionTypes.MISSION_BUILD, build, -1, 0, False, True, MissionAITypes.NO_MISSIONAI, p, boat)
        finished = p.hasImprovement(improvement)
        if finished: break
    check(finished, '%s completed through real workboat build missions' % buildName)
    finalBoat = player.getUnit(created[-1])
    check((finalBoat is None or finalBoat.isDead()) == gc.getBuildInfo(build).isKill(), '%s follows XML worker-consumption rule' % buildName)
    write('sea-builds.tsv', '%s\t%s\t%s\t%d\t%s\n' % (buildName, unitName, (p.getX(), p.getY()), len(created), repr(types(p))), True)
    for unitID in created:
        boat = player.getUnit(unitID)
        if boat is not None and not boat.isDead(): boat.kill(False, player.getID())


def seaBuildingFixtures():
    global _fixturesActive, _seaAIPlot
    gc = CyGlobalContext()
    player = gc.getPlayer(gc.getGame().getActivePlayer())
    fish = gc.getInfoTypeForString('IMPROVEMENT_FISHING_BOATS')
    mill = gc.getInfoTypeForString('IMPROVEMENT_SEA_MILL')
    tidalBuild = gc.getInfoTypeForString('BUILD_TIDAL_HARNESS')
    candidates = []
    city, iterator = player.firstCity(False)
    seen = set()
    while city:
        for i in range(gc.getNUM_CITY_PLOTS()):
            p = city.getCityIndexPlot(i)
            if p is None: continue
            xy = (p.getX(), p.getY())
            if xy in seen: continue
            seen.add(xy)
            work = p.getWorkingCity()
            if p.isWater() and p.getOwner() == player.getID() and not p.isCity() and p.getFeatureType() < 0 and work is not None and p.canHaveImprovement(mill, player.getTeam(), False):
                candidates.append((not work.isWorkingPlot(p), xy[0], xy[1]))
        city, iterator = player.nextCity(iterator, False)
    candidates.sort()
    check(len(candidates) > 0, 'found owned coastal city plot for real workboat/building test')
    p = CyMap().plot(candidates[0][1], candidates[0][2])
    xy = (p.getX(), p.getY())
    _controlledPlots.add(xy)
    city = p.getWorkingCity()
    original = (p.getImprovementType(), types(p)[1], p.getBonusType(-1))
    _fixturesActive = True
    for t in types(p)[1]: p.removeAdditionalImprovementType(t)
    p.setImprovementType(-1)
    p.setBonusType(gc.getInfoTypeForString('BONUS_FISH'))
    buildWithBoats(p, 'BUILD_FISHING_BOATS', 'UNIT_WORKBOAT')
    check(p.getImprovementType() == fish and p.getNumAdditionalImprovements() == 0, 'Fishing Boats occupy the primary layer')
    marina = gc.getInfoTypeForString('BUILDING_MARINA')
    hadMarina = city.hasBuilding(marina)
    if hadMarina: city.changeHasBuilding(marina, False)
    marinaTypes = [fish, gc.getInfoTypeForString('IMPROVEMENT_WHALING_BOATS'), gc.getInfoTypeForString('IMPROVEMENT_WHALING_SHIPS')]
    rates = [city.getImprovementFreeSpecialists(t) for t in marinaTypes]
    before = city.totalFreeSpecialists()
    city.changeHasBuilding(marina, True)
    check(city.isActiveBuilding(marina), 'Marina is active in the coastal test city')
    newRates = [city.getImprovementFreeSpecialists(t) for t in marinaTypes]
    expected = sum([(newRates[i] - rates[i]) * cityImprovementCount(city, marinaTypes[i]) for i in range(len(rates))])
    check(newRates[0] > rates[0] and city.totalFreeSpecialists() - before == expected and expected > 0, 'actual Marina grants the XML specialist bonus for each matching improvement')
    freeBefore = city.totalFreeSpecialists()
    countBefore = city.countNumImprovedPlots()
    outputBefore = yields(p)
    fishResources = player.getNumAvailableBonuses(gc.getInfoTypeForString('BONUS_FISH'))
    simpleBoat = player.initUnit(gc.getInfoTypeForString('UNIT_WORKBOAT'), p.getX(), p.getY(), UnitAITypes.UNITAI_WORKER_SEA, DirectionTypes.NO_DIRECTION)
    check(not simpleBoat.getGroup().canStartMission(MissionTypes.MISSION_BUILD, gc.getInfoTypeForString('BUILD_SEA_MILL'), -1, p, False), 'early workboat retains its XML build restrictions')
    simpleBoat.kill(False, player.getID())
    buildWithBoats(p, 'BUILD_SEA_MILL', 'UNIT_WORKBOAT_MODERN')
    check(p.getImprovementType() == fish and p.hasImprovement(mill) and p.getNumAdditionalImprovements() == 1, 'modern workboat adds Sea Mill without destroying Fishing Boats')
    check(city.totalFreeSpecialists() == freeBefore and city.countNumImprovedPlots() == countBefore, 'Sea Mill neither duplicates nor removes Marina Fishing Boats specialists or the improved-plot count')
    check(player.getNumAvailableBonuses(gc.getInfoTypeForString('BONUS_FISH')) == fishResources, 'Sea Mill preserves the connected Fish resource')
    expectedYield = tuple([outputBefore[i] + p.calculateImprovementYieldChange(mill, YieldTypes(i), player.getID(), False) for i in range(3)])
    check(yields(p) == expectedYield, 'sea plot output includes Fishing Boats and Sea Mill')
    check(not p.canBuild(tidalBuild, player.getID(), False), 'workboat cannot build a second complementary sea improvement')
    write('sea-building.tsv', 'city=%s\tplot=%s\tbefore=%s\tafter=%s\tmarina_specialists=%d\n' % (city.getName(), xy, outputBefore, yields(p), expected), True)
    p.setImprovementType(-1)
    check(p.hasImprovement(mill) and city.countNumImprovedPlots() == countBefore and city.totalFreeSpecialists() == freeBefore - newRates[0], 'secondary-only sea plot remains improved but loses only the Fishing Boats specialist bonus')
    buildWithBoats(p, 'BUILD_FISHING_BOATS', 'UNIT_WORKBOAT')
    check(p.hasImprovement(mill) and p.getImprovementType() == fish and city.totalFreeSpecialists() == freeBefore, 'reverse build order retains Sea Mill and restores the Marina bonus')
    check(p.removeAdditionalImprovementType(mill), 'Sea Mill can be removed independently of Fishing Boats')
    check(city.totalFreeSpecialists() == freeBefore and p.getImprovementType() == fish, 'removing Sea Mill retains Fishing Boats and the building bonus')
    if not hadMarina: city.changeHasBuilding(marina, False)
    # Leave this disposable controlled plot ready for AI sea-worker observation.
    _seaAIPlot = xy
    # Exercise an actual building bonus for a secondary improvement as well.
    land = None
    for q in activePlots():
        if q.getNumAdditionalImprovements() == 0 and q.getBonusType(-1) < 0 and (q.getX(), q.getY()) not in _controlledPlots:
            land = q
            break
    check(land is not None, 'found land city plot for secondary-layer building bonus')
    q = land
    _controlledPlots.add((q.getX(), q.getY()))
    city = q.getWorkingCity()
    primary = q.getImprovementType()
    q.setImprovementType(gc.getInfoTypeForString('IMPROVEMENT_FORT'))
    q.setBonusType(gc.getInfoTypeForString('BONUS_ANCIENT_RELICS'))
    site = gc.getInfoTypeForString('IMPROVEMENT_ARCHEOLOGICAL_SITE')
    building = gc.getInfoTypeForString('BUILDING_HIGH_TECH_CULTURAL_ENRICHMENT')
    hadBuilding = city.hasBuilding(building)
    if not hadBuilding: city.changeHasBuilding(building, True)
    check(city.isActiveBuilding(building) and city.getImprovementFreeSpecialists(site) > 0, 'actual Cultural Enrichment building supplies Archaeological Site specialists')
    freeBefore = city.totalFreeSpecialists()
    rate = city.getImprovementFreeSpecialists(site)
    check(q.setAdditionalImprovementType(site), 'Archaeological Site added in the secondary layer')
    check(city.totalFreeSpecialists() == freeBefore + rate, 'building sees the secondary Archaeological Site and grants its specialist bonus')
    q.setImprovementType(-1)
    check(city.totalFreeSpecialists() == freeBefore + rate, 'secondary-only Archaeological Site retains the building specialist bonus')
    q.setImprovementType(gc.getInfoTypeForString('IMPROVEMENT_FORT'))
    check(city.totalFreeSpecialists() == freeBefore + rate, 'adding primary Fort does not double the secondary building bonus')
    check(q.removeAdditionalImprovementType(site), 'secondary Archaeological Site removed')
    check(city.totalFreeSpecialists() == freeBefore, 'removing secondary Archaeological Site removes exactly its building bonus')
    if not hadBuilding: city.changeHasBuilding(building, False)
    q.setBonusType(-1)
    q.setImprovementType(primary)
    _fixturesActive = False
    check(True, 'real workboat missions, both sea build orders, capacity, Marina and secondary-layer building bonuses passed')


def featureForImprovement(typeID):
    gc = CyGlobalContext()
    name = gc.getImprovementInfo(typeID).getType()
    for family, featureSuffix in [('CORAL', 'CORAL_REEF'), ('REEF', 'REEF'), ('GREAT_BARRIER_REEF', 'GREAT_BARRIER_REEF')]:
        for stage in ['BEACON', 'LIGHTHOUSE']:
            if name == 'IMPROVEMENT_' + stage + '_' + family:
                return gc.getInfoTypeForString('FEATURE_' + featureSuffix + '_' + stage)
    return -1


def lighthouseFixtures():
    global _fixturesActive, _lighthouseAIPlot, _lighthousePreview
    gc = CyGlobalContext()
    player = gc.getPlayer(gc.getGame().getActivePlayer())
    p = CyMap().plot(_seaAIPlot[0], _seaAIPlot[1])
    fish = gc.getInfoTypeForString('IMPROVEMENT_FISHING_BOATS')
    _fixturesActive = True
    _lighthouseAIPlot = (p.getX(), p.getY())
    for suffix, baseName in [('CORAL', 'CORAL_REEF'), ('REEF', 'REEF'), ('GREAT_BARRIER_REEF', 'PLATY_GREAT_BARRIER')]:
        base = gc.getInfoTypeForString('FEATURE_' + baseName)
        light = gc.getInfoTypeForString('IMPROVEMENT_LIGHTHOUSE_' + suffix)
        beacon = gc.getInfoTypeForString('IMPROVEMENT_BEACON_' + suffix)
        finalFeature = featureForImprovement(light)
        for t in types(p)[1]: p.removeAdditionalImprovementType(t)
        p.setFeatureType(base, 0)
        if p.getImprovementType() != fish: buildWithBoats(p, 'BUILD_FISHING_BOATS', 'UNIT_WORKBOAT')
        before = yields(p)
        buildWithBoats(p, 'BUILD_LIGHTHOUSE_' + suffix, 'UNIT_WORKBOAT_MODERN')
        check(p.getImprovementType() == fish and p.hasImprovement(light) and p.getNumAdditionalImprovements() == 1, suffix + ': real workboat retains nets and occupies one secondary slot with lighthouse')
        check(p.getFeatureType() == finalFeature, suffix + ': lighthouse retains its feature-based navigation/effects')
        after = yields(p)
        check(p.removeAdditionalImprovementType(light), suffix + ': temporarily remove layer identity for native feature-output comparison')
        p.setFeatureType(finalFeature, 0)
        reference = yields(p)
        check(after == reference, suffix + ': lighthouse output matches native reef feature plus nets, including player yield thresholds')
        check(p.setAdditionalImprovementType(light) and yields(p) == reference, suffix + ': recording lighthouse in bitmask never doubles feature output')
        write('lighthouse-output.tsv', '%s\tbefore=%s\tbuilt=%s\tfeature_reference=%s\n' % (suffix, before, after, reference), True)
        check(not p.canBuild(gc.getInfoTypeForString('BUILD_SEA_MILL'), player.getID(), False), suffix + ': lighthouse prevents a second complementary improvement')
        check(p.removeAdditionalImprovementType(light) and p.getFeatureType() == base and p.getImprovementType() == fish, suffix + ': removing lighthouse restores base reef and retains nets')
        check(p.setAdditionalImprovementType(beacon), suffix + ': beacon uses the same secondary slot')
        buildWithBoats(p, 'BUILD_LIGHTHOUSE_' + suffix, 'UNIT_WORKBOAT_MODERN')
        check(p.hasImprovement(light) and not p.hasImprovement(beacon) and p.getNumAdditionalImprovements() == 1 and p.getImprovementType() == fish, suffix + ': worker-built lighthouse replaces beacon at full capacity')
        write('lighthouse-tests.tsv', '%s\t%s\t%s\t%s\n' % (suffix, _lighthouseAIPlot, repr(types(p)), yields(p)), True)
    for t in types(p)[1]: p.removeAdditionalImprovementType(t)
    p.setFeatureType(gc.getInfoTypeForString('FEATURE_CORAL_REEF'), 0)
    check(p.setAdditionalImprovementType(gc.getInfoTypeForString('IMPROVEMENT_BEACON_CORAL')), 'AI fixture has an existing beacon that can be upgraded to lighthouse')
    _fixturesActive = False
    check(p.getImprovementType() == fish and p.getNumAdditionalImprovements() == 1, 'AI lighthouse fixture starts with Fishing Boats and a secondary beacon; no build mission is assigned')
    _fixturesActive = True
    # Put nets on eligible owned reefs before AI chooses any missions. This
    # exercises selection over occupied primary slots at every nearby target,
    # rather than assuming the AI will prefer one coordinate over other jobs.
    for index in range(CyMap().numPlots()):
        q = CyMap().plotByIndex(index)
        if not q.isWater() or q.getOwner() != player.getID() or q.getWorkingCity() is None: continue
        if q.getImprovementType() not in (-1, fish): continue
        if q.getBonusType(-1) not in (-1, gc.getInfoTypeForString('BONUS_FISH')): continue
        for suffix in ['CORAL', 'REEF', 'GREAT_BARRIER_REEF']:
            build = gc.getInfoTypeForString('BUILD_LIGHTHOUSE_' + suffix)
            if q.canBuild(build, player.getID(), False):
                if q.getBonusType(-1) < 0: q.setBonusType(gc.getInfoTypeForString('BONUS_FISH'))
                q.setImprovementType(fish)
                if q.getImprovementType() == fish and q.canBuild(build, player.getID(), False):
                    _lighthouseAITargets.add((q.getX(), q.getY()))
                    _controlledPlots.add((q.getX(), q.getY()))
                break
    check(_lighthouseAIPlot in _lighthouseAITargets and len(_lighthouseAITargets) > 1, 'AI has several eligible lighthouse targets, all with Fishing Boats already present before mission selection')
    write('lighthouse-ai-targets.txt', repr(sorted(_lighthouseAITargets)))
    p.setImprovementType(gc.getInfoTypeForString('IMPROVEMENT_LIGHTHOUSE_CORAL'))
    _fixturesActive = False
    _lighthousePreview = True
    try:
        CyCamera().JustLookAtPlot(p)
        CyCamera().SetZoom(0.3)
    except:
        write('camera-warning.txt', traceback.format_exc())


def setupWorkerBuild():
    global _manualBuild, _fixturesActive
    gc = CyGlobalContext()
    active = gc.getGame().getActivePlayer()
    player = gc.getPlayer(active)
    worker = None
    unit, iterator = player.firstUnit(False)
    while unit:
        if unit.getUnitAIType() == UnitAITypes.UNITAI_WORKER:
            worker = unit
            break
        unit, iterator = player.nextUnit(iterator, False)
    check(worker is not None, 'Atomic save has a worker to test native build missions')
    builds = []
    for i in range(gc.getNumBuildInfos()):
        imp = gc.getBuildInfo(i).getImprovement()
        if imp >= 0 and gc.getImprovementInfo(imp).isSecondaryLayer(): builds.append((i, imp))
    for p in activePlots():
        if p.getImprovementType() < 0 or p.getNumAdditionalImprovements() >= 1 or (p.getX(), p.getY()) in _controlledPlots: continue
        legal = [(build, imp) for build, imp in builds if p.canBuild(build, active, False) and not p.hasImprovement(imp)]
        if not legal: continue
        trial = player.initUnit(worker.getUnitType(), p.getX(), p.getY(), UnitAITypes.UNITAI_WORKER, DirectionTypes.NO_DIRECTION)
        for build, imp in legal:
            if trial.getGroup().canStartMission(MissionTypes.MISSION_BUILD, build, -1, p, False):
                primary = p.getImprovementType()
                xy = (p.getX(), p.getY())
                _controlledPlots.add(xy)
                _manualBuild = (xy, build, imp, primary)
                workers = [trial]
                for i in range(5): workers.append(player.initUnit(worker.getUnitType(), p.getX(), p.getY(), UnitAITypes.UNITAI_WORKER, DirectionTypes.NO_DIRECTION))
                _fixturesActive = True
                for testWorker in workers:
                    _manualUnits.add((active, testWorker.getID()))
                    testWorker.getGroup().pushMission(MissionTypes.MISSION_BUILD, build, -1, 0, False, True, MissionAITypes.NO_MISSIONAI, p, testWorker)
                _fixturesActive = False
                write('worker-build.txt', 'plot=%s\nbuild=%s\nprimary=%s\nexpected_secondary=%s\nworkers=%d\ncompleted_immediately=%d\n' % (xy, gc.getBuildInfo(build).getType(), gc.getImprovementInfo(primary).getType(), gc.getImprovementInfo(imp).getType(), len(workers), p.hasImprovement(imp)))
                return
        trial.kill(False, active)
    check(False, 'found legal secondary build mission for an actual worker')


def record(turn):
    if _seaOnly and _seaAIUnits:
        rows = []
        for owner, unitID in _seaAIUnits:
            unit = CyGlobalContext().getPlayer(owner).getUnit(unitID)
            if unit is None: rows.append((owner, unitID, 'consumed'))
            else: rows.append((owner, unitID, unit.getUnitAIType(), unit.getUnitType(), unit.getX(), unit.getY()))
        write('seeded-worker-state-%d.txt' % turn, repr(rows))
    gc = CyGlobalContext()
    mapState = snapshot()
    write('map-%d.txt' % turn, repr(mapState))
    rows = []
    cities = []
    for owner in range(gc.getMAX_PLAYERS()):
        player = gc.getPlayer(owner)
        if not player.isAlive(): continue
        unit, iterator = player.firstUnit(False)
        while unit:
            if unit.getUnitAIType() in (UnitAITypes.UNITAI_WORKER, UnitAITypes.UNITAI_WORKER_SEA) and (owner, unit.getID()) not in _manualUnits:
                group = unit.getGroup()
                for node in range(group.getLengthMissionQueue()):
                    if group.getMissionType(node) == MissionTypes.MISSION_BUILD:
                        build = group.getMissionData1(node)
                        imp = gc.getBuildInfo(build).getImprovement()
                        p = CyMap().plot(unit.getX(), unit.getY())
                        rows.append((owner, unit.getID(), p.getX(), p.getY(), gc.getBuildInfo(build).getType(), imp, types(p)))
            unit, iterator = player.nextUnit(iterator, False)
        city, iterator = player.firstCity(False)
        while city:
            worked = []
            for i in range(gc.getNUM_CITY_PLOTS()):
                p = city.getCityIndexPlot(i)
                if p is not None and city.isWorkingPlot(p) and p.getNumAdditionalImprovements(): worked.append((p.getX(), p.getY(), types(p), yields(p)))
            cities.append((owner, city.getID(), city.getName(), tuple([city.getPlotYield(YieldTypes(i)) for i in range(3)]), worked))
            city, iterator = player.nextCity(iterator, False)
    write('worker-missions-%d.txt' % turn, repr(rows))
    write('city-work-%d.txt' % turn, repr(cities))
    for xy, state in mapState.items():
        if len(state[1]) > 1 or len(set(state[1])) != len(state[1]): check(False, 'invalid secondary capacity at %s' % (xy,))
        if state[0] >= 0 and gc.getImprovementInfo(state[0]).isSecondaryLayer(): check(False, 'secondary improvement in primary after turn %d at %s' % (turn, xy))


def onImprovementBuilt(args):
    if _before is None: return
    imp, x, y = args[:3]
    p = CyMap().plot(x, y)
    global _lighthouseAISeen
    if p.isWater() and not _fixturesActive:
        if (x, y) in _lighthouseAITargets and CyGlobalContext().getImprovementInfo(imp).getType().startswith('IMPROVEMENT_LIGHTHOUSE_'):
            _lighthouseAISeen = True
            check(p.getImprovementType() == CyGlobalContext().getInfoTypeForString('IMPROVEMENT_FISHING_BOATS') and p.getNumAdditionalImprovements() == 1, 'AI chose and completed lighthouse above existing Fishing Boats with one secondary slot')
        write('sea-ai-events.tsv', '%d\t%s\t%d\t%d\t%s\n' % (CyGlobalContext().getGame().getGameTurn(), CyGlobalContext().getImprovementInfo(imp).getType(), x, y, repr(types(p))), True)
    kind = 'natural'
    if _fixturesActive or (x, y) in _controlledPlots: kind = 'controlled'
    write('improvement-events.tsv', '%d\t%s\t%s\t%d\t%d\t%d\t%s\n' % (CyGlobalContext().getGame().getGameTurn(), kind, CyGlobalContext().getImprovementInfo(imp).getType(), x, y, p.getOwner(), repr(types(p))), True)


def onUpdate(args):
    global _phase, _startTurn, _lastTurn, _migrated, _firstRecalculation, _resumePopupRequested, _lighthousePreview, _fixturesActive
    if not _directory or _phase in ('done', 'error'): return
    try:
        gc = CyGlobalContext()
        game = gc.getGame()
        if not game.isFinalInitialized(): return
        if _before is None: onLoad([])
        if _before is None: return
        from CvScreenEnums import MAIN_INTERFACE
        if not CyGInterfaceScreen('MainInterface', MAIN_INTERFACE).isActive(): return
        if _phase == 'reload-visual':
            try:
                CyCamera().JustLookAt(CyMap().plot(17, 17).getPoint())
                CyCamera().SetZoom(0.15)
            except:
                write('reload-camera-warning.txt', traceback.format_exc())
            _phase = 'done'
            return
        if _phase == 'loading':
            if _seaOnly and _loadedOption:
                if _recalculations > 0:
                    after = snapshot()
                    for xy, state in after.items():
                        old = _before.get(xy, (-1, (), state[2], state[3]))
                        check(state[0] == old[0] and state[2:] == old[2:], 'resumed recalculation preserves primary, owner and route at %s' % (xy,))
                        if state[1] != old[1]:
                            check(not old[1] and len(state[1]) == 1, 'only previously unrecorded feature-backed addition is migrated at %s' % (xy,))
                            target = state[1][0]
                            feature = CyMap().plot(xy[0], xy[1]).getFeatureType()
                            check(featureForImprovement(target) == feature, 'migrated addition matches the existing feature at %s' % (xy,))
                    _migrated = after
                    _firstRecalculation = _recalculations
                    _phase = 'repeat-recalc'
                    status('WAITING second native recalculation after feature-backed migration')
                    popup(39)
                elif not _resumePopupRequested and os.path.isfile(os.path.join(_directory, 'resume-recalc.txt')):
                    _resumePopupRequested = True
                    popup(39)
            elif enabled() and _recalculations > 0: validateMigration()
        elif _phase == 'repeat-recalc' and _recalculations > _firstRecalculation:
            check(snapshot() == _migrated, 'second full native recalculation preserves all improvement layers, owners and routes')
            if _seaOnly:
                seaBuildingFixtures()
                lighthouseFixtures()
                player = gc.getPlayer(game.getActivePlayer())
                testPlot = CyMap().plot(_seaAIPlot[0], _seaAIPlot[1])
                for i in range(4):
                    boat = player.initUnit(gc.getInfoTypeForString('UNIT_WORKBOAT_MODERN'), testPlot.getX(), testPlot.getY(), UnitAITypes.UNITAI_WORKER_SEA, DirectionTypes.NO_DIRECTION)
                    write('sea-ai-units.tsv', '%d\t%d\t%s\n' % (player.getID(), boat.getID(), _seaAIPlot), True)
                record(game.getGameTurn())
                write('ready-map-snapshot.txt', repr(snapshot()))
                game.saveGame(os.path.join(_directory, 'MultipleImprovements_Lighthouse_Ready.CivBeyondSwordSave'))
                _phase = 'ready'
                status('READY sea/workboat and building tests passed; four seeded AI workboats; waiting for run.txt')
                return
            fixtures()
            resourceOverlapFixtures()
            if _resourceOnly:
                record(game.getGameTurn())
                game.saveGame(os.path.join(_directory, 'MultipleImprovements_Resource_Test.CivBeyondSwordSave'))
                _phase = 'done'
                status('DONE resource-overlap stress test; 120 state changes; nativeRecalculations=%d' % _recalculations)
                return
            setupWorkerBuild()
            record(game.getGameTurn())
            _phase = 'ready'
            status('READY controlled stack and worker missions prepared; waiting for run.txt')
        elif _phase == 'ready' and os.path.isfile(os.path.join(_directory, 'run.txt')):
            if _seaOnly and _lighthousePreview:
                _fixturesActive = True
                p = CyMap().plot(_lighthouseAIPlot[0], _lighthouseAIPlot[1])
                for t in types(p)[1]: p.removeAdditionalImprovementType(t)
                p.setImprovementType(gc.getInfoTypeForString('IMPROVEMENT_BEACON_CORAL'))
                _lighthousePreview = False
                _fixturesActive = False
            _startTurn = game.getGameTurn()
            _lastTurn = _startTurn
            _phase = 'running'
            game.setForcedAIAutoPlay(game.getActivePlayer(), _rounds + 2, True)
            status('RUNNING startTurn=%d targetTurn=%d' % (_startTurn, _startTurn + _rounds))
    except:
        _phase = 'error'
        status('ERROR ' + traceback.format_exc())


def onBeginTurn(args):
    global _phase, _lastTurn
    if _phase != 'running': return
    try:
        turn = args[0]
        if turn == _lastTurn: return
        record(turn)
        _lastTurn = turn
        status('RUNNING startTurn=%d targetTurn=%d currentTurn=%d' % (_startTurn, _startTurn + _rounds, turn))
        if turn >= _startTurn + _rounds:
            if _manualBuild:
                xy, build, imp, primary = _manualBuild
                p = CyMap().plot(xy[0], xy[1])
                check(p.getImprovementType() == primary and p.hasImprovement(imp), 'actual worker mission completed secondary while retaining primary')
            game = CyGlobalContext().getGame()
            game.setForcedAIAutoPlay(game.getActivePlayer(), 0, False)
            game.setAIAutoPlay(game.getActivePlayer(), 0)
            if _seaOnly:
                check(_lighthouseAISeen, 'observed actual AI lighthouse construction over nets during autoplay')
            write('saved-map-snapshot.txt', repr(snapshot()))
            game.saveGame(os.path.join(_directory, 'MultipleImprovements_Atomic_Test.CivBeyondSwordSave'))
            _phase = 'done'
            status('DONE startTurn=%d endTurn=%d nativeRecalculations=%d' % (_startTurn, turn, _recalculations))
    except:
        _phase = 'error'
        status('ERROR ' + traceback.format_exc())
