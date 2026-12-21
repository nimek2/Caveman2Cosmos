# Original Civ4 engine; full native recalculation; preserve options and natural RNG.
# The launcher replaces only these two literals in its protected installed copy.
import os
import time
import thread
from CvPythonExtensions import CyGlobalContext, CyUserProfile, GraphicOptionTypes, GameOptionTypes

_directory = "" # Filled by the launcher in its temporary copy.
_rounds = 8 # Filled by the launcher in its temporary copy.
_ready = False
_started = False
_finished = False
_start = _last = -1
_lastClock = _lastCpu = 0

def status(message):
    target = open(os.path.join(_directory,'status.txt'),'w')
    target.write(message+'\n')
    target.close()

def onInterfaceReady():
    global _ready
    _ready = True

def onLoad(argsList):
    pass

def cpuTime():
    values = os.times() # Actual Windows process user+kernel CPU, not wall time.
    return values[0]+values[1]

def recordCity(event,city,oldOwner=-1,conquest=0,trade=0,autoRaze=0,owner=None):
    if not _started or _finished:
        return
    if owner is None:
        owner = city.getOwner()
    target = open(os.path.join(_directory,'city-events.tsv'),'a')
    target.write('%d\t%s\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n' %
        (CyGlobalContext().getGame().getGameTurn(),event,oldOwner,owner,
        city.getID(),city.getX(),city.getY(),city.getGameTurnFounded(),conquest,trade,autoRaze))
    target.close()

def cityBuilt(argsList):
    city,settler = argsList
    recordCity('BUILT',city)

def cityAcquired(argsList):
    oldOwner,newOwner,city,conquest,trade,autoRaze = argsList
    # CvPlayer::acquireCity reports pOldCity before ownership migration/raze.
    recordCity('ACQUIRED',city,oldOwner,int(conquest),int(trade),int(autoRaze),newOwner)

def cityRazed(argsList):
    city,razer = argsList
    recordCity('RAZED',city,razer)

def recordLoss(event, unit, otherOwner):
    turn = CyGlobalContext().getGame().getGameTurn()
    if not _started or _finished or turn < 832:
        return
    target = open(os.path.join(_directory, 'combat-events.tsv'), 'a')
    target.write('%d\t%s\t%d\t%d\t%d\t%d\t%d\t%d\n' %
        (turn,event,unit.getOwner(),otherOwner,unit.getID(),unit.getUnitType(),unit.getX(),unit.getY()))
    target.close()

def combatResult(argsList):
    winner,loser = argsList
    recordLoss('COMBAT', loser, winner.getOwner())

def unitKilled(argsList):
    unit,attacker = argsList
    recordLoss('KILLED', unit, attacker)

def recordState(turn):
    gc = CyGlobalContext()
    game = gc.getGame()
    stackOption = GameOptionTypes.GAMEOPTION_COMBAT_STACK_PROMOTIONS
    if game.isOption(stackOption):
        raise RuntimeError('Stack Promotions was enabled during the final benchmark')
    witness = open(os.path.join(_directory, 'stack-promotions.tsv'), 'a')
    witness.write('%d\t0\n' % turn)
    witness.close()
    players = []
    for owner in xrange(gc.getMAX_PLAYERS()):
        player = gc.getPlayer(owner)
        if player.isAlive():
            players.append((owner,player.getNumCities(),player.getNumUnits(),player.getTotalPopulation(),player.getGold()))
    target = open(os.path.join(_directory,'timing-state.tsv'),'a')
    target.write('%d\t%d\t%d\t%r\n' % (turn,game.getMapRand().getSeed(),game.getSorenRand().getSeed(),players))
    target.close()

def onUpdate(argsList):
    global _started,_finished,_start,_last,_lastClock,_lastCpu
    if _finished or not _ready:
        return
    game = CyGlobalContext().getGame()
    if not _started:
        if not game.isFinalInitialized():
            return
        CyUserProfile().setGraphicOption(GraphicOptionTypes.GRAPHICOPTION_NO_MOVIES,True)
        assert CyUserProfile().getGraphicOption(GraphicOptionTypes.GRAPHICOPTION_NO_MOVIES)
        status('RECALCULATING native modifiers and shared road cache')
        gc = CyGlobalContext()
        if game.getGameTurn() != 742:
            raise RuntimeError('Expected historical Snofru T742')
        stackOption = GameOptionTypes.GAMEOPTION_COMBAT_STACK_PROMOTIONS
        if game.isOption(stackOption):
            game.setOption(stackOption, False)
        initialOptions = [int(game.isOption(i)) for i in xrange(gc.getNumGameOptionInfos())]
        beforeRecalc = time.clock()
        if not game.recalculateModifiersForBenchmark():
            raise RuntimeError('Native full recalculation refused')
        if initialOptions != [int(game.isOption(i)) for i in xrange(gc.getNumGameOptionInfos())]:
            raise RuntimeError('Game options changed during full recalculation')
        target = open(os.path.join(_directory,'all-options.tsv'),'w')
        for i in xrange(gc.getNumGameOptionInfos()):
            target.write('%s\t%d\n' % (gc.getGameOptionInfo(i).getType(), initialOptions[i]))
        target.close()
        target = open(os.path.join(_directory,'recalculation.tsv'),'w')
        target.write('completed\t1\nseconds\t%.6f\n' % (time.clock()-beforeRecalc))
        target.close()
        _start = _last = game.getGameTurn()
        target = open(os.path.join(_directory,'native-turn-times.csv'),'w')
        target.write('fromTurn,boundary,seconds,cpuSeconds,callbackThreadId,utcSeconds\n')
        target.close()
        recordState(_last)
        target = open(os.path.join(_directory,'city-events.tsv'),'w')
        target.write('turn\tevent\toldOwnerOrRazer\towner\tcityID\tx\ty\tfoundedTurn\tconquest\ttrade\tautoRaze\n')
        target.close()
        import CvEventInterface
        events = CvEventInterface.getEventManager()
        events.addEventHandler('cityBuilt',cityBuilt)
        events.addEventHandler('cityAcquired',cityAcquired)
        events.addEventHandler('cityRazed',cityRazed)
        events.addEventHandler('combatResult',combatResult)
        events.addEventHandler('unitKilled',unitKilled)
        _lastClock,_lastCpu = time.clock(),cpuTime()
        _started = True
        game.setForcedAIAutoPlay(game.getActivePlayer(),_rounds+3,True)
        status('RUNNING startTurn=%d endTurn=%d currentTurn=%d' % (_start,_start+_rounds-3,_last))
        return
    turn = game.getGameTurn()
    if turn <= _last:
        return
    if turn != _last+1:
        status('ERROR non-contiguous native turn boundary')
        raise RuntimeError('Non-contiguous timing boundary')
    now,cpu = time.clock(),cpuTime()
    target = open(os.path.join(_directory,'native-turn-times.csv'),'a')
    target.write('%d,%d,%.6f,%.6f,%d,%.6f\n' % (_last,turn,now-_lastClock,cpu-_lastCpu,thread.get_ident(),time.time()))
    target.close()
    recordState(turn)
    _last,_lastClock,_lastCpu = turn,now,cpu

    if turn >= _start+_rounds-3:
        game.setForcedAIAutoPlay(game.getActivePlayer(),0,True)
        _finished = True
    status('RUNNING startTurn=%d endTurn=%d currentTurn=%d' % (_start,_start+_rounds-3,turn))

def onBeginTurn(argsList):
    # C2C emits this before incrementGameTurn; never use it as a timing boundary.
    pass

_recordTimingState = recordState

def recordState(turn):
    _recordTimingState(turn)
    if turn not in (742, 862):
        return
    gc = CyGlobalContext()
    rows = []
    for owner in xrange(gc.getMAX_PLAYERS()):
        player = gc.getPlayer(owner)
        if not player.isAlive():
            continue
        city, cursor = player.firstCity(False)
        while city:
            rows.append(('C', owner, city.getID(), city.getX(), city.getY(), city.getPopulation(),
                city.getFood(), city.getNumBuildings(), city.getProductionUnit(), city.getProductionBuilding(),
                city.getProductionProject(), city.getProductionProcess(), city.getProductionProgress()))
            city, cursor = player.nextCity(cursor, False)
        groups = {}
        unit, cursor = player.firstUnit(False)
        while unit:
            groupId = unit.getGroupID()
            rows.append(('U', owner, unit.getID(), unit.getX(), unit.getY(), unit.getUnitType(),
                unit.getUnitAIType(), groupId, unit.getDamage(), unit.getMoves(),
                unit.getFortifyTurns(), int(unit.isMadeAttack()), unit.getLevel(), int(unit.isCargo())))
            if groupId >= 0 and groupId not in groups:
                group = unit.getGroup()
                head = group.getHeadUnit()
                headId = -1
                if head:
                    headId = head.getID()
                queue = tuple([(group.getMissionType(i), group.getMissionData1(i))
                    for i in xrange(group.getLengthMissionQueue())])
                groups[groupId] = 1
                rows.append(('G', owner, groupId, headId, group.getActivityType(),
                    group.getAutomateType(), group.getNumUnits(), queue))
            unit, cursor = player.nextUnit(cursor, False)
    rows.sort()
    target = open(os.path.join(_directory, 'decision-state-T%d.txt' % turn), 'wb')
    try:
        target.write('\n'.join(map(repr, rows)) + '\n')
    finally:
        target.close()
