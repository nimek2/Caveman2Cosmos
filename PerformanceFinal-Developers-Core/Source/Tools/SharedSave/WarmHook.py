# Appended to the Snofru benchmark hook by RunSharedSave.ps1.
from CvPythonExtensions import ControlTypes

_warmRequest = os.path.join(_directory, 'warm-request.tsv')
_warmProof = os.path.join(_directory, 'warm-redirected')
_warmSourceTurn = int(os.environ['BTS_C2C_WARM_SOURCE_TURN'])
_warmTargetTurn = int(os.environ['BTS_C2C_WARM_TARGET_TURN'])

def _writeWarmTiming(name, turn):
    qpc, frequency, unused, privateBytes, workingSet, available = _saveProbe.snapshot()
    f = open(os.path.join(_directory, name), 'w')
    try:
        f.write('%d\t%d\t%d\t%d\t%d\t%d\n' %
                (turn, qpc, frequency, privateBytes, workingSet, available))
    finally:
        f.close()

def onLoad(argsList):
    game = CyGlobalContext().getGame()
    if game.getGameTurn() == _warmTargetTurn and os.path.isfile(_warmRequest):
        _writeWarmTiming('warm-onload.tsv', _warmTargetTurn)

def onUpdate(argsList):
    global _finished
    if _finished or not _ready:
        return
    game = CyGlobalContext().getGame()
    if not game.isFinalInitialized():
        return
    turn = game.getGameTurn()
    if not os.path.isfile(_warmRequest):
        if turn != _warmSourceTurn:
            raise RuntimeError('Warm-load source checkpoint is incorrect')
        if game.getForcedAIAutoPlay(game.getActivePlayer()):
            game.setForcedAIAutoPlay(game.getActivePlayer(), 0, True)
        _saveProbe.arm_warm_load(os.environ['BTS_C2C_WARM_TARGET'], _warmProof)
        _writeWarmTiming('warm-request.tsv', turn)
        game.doControl(ControlTypes.CONTROL_QUICK_LOAD)
    elif turn == _warmTargetTurn:
        if not os.path.isfile(_warmProof):
            raise RuntimeError('Native QuickLoad did not use the prepared checkpoint')
        _writeWarmTiming('warm-ready.tsv', turn)
        _finished = True
        recordState(turn)
        status('STATE_COMPLETE startTurn=%d endTurn=%d currentTurn=%d phase=warm-load' %
               (_warmSourceTurn, turn, turn))
