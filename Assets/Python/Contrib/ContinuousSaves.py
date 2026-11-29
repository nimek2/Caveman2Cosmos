"""Default-on eight-turn continuous saves for the native x86 engine."""
import os
import struct
import subprocess
import time

_bridge = None
_worker = None
_session = None
_tag = None
_archive = None
_archive_count = 0
_archive_sequence = 0
_last_turn = None
_load_workers = []
_pending_load = None
_ini_cache = None
_footer_format = '<16sQ'
_footer_size = struct.calcsize(_footer_format)
_record_format = '<II'
_record_size = struct.calcsize(_record_format)
_footer_magic = 'C2C-CONTINUOUS\x05\0'
_archive_magic = 'C2C-RAW-SAVE\0\x05\r\n'


def _report(message):
    print 'Continuous Saves: ' + str(message)
    try:
        from CvPythonExtensions import CyInterface
        CyInterface().addImmediateMessage(unicode(message), '')
    except:
        pass


def install():
    global _bridge
    if _bridge is not None:
        return
    try:
        import imp
        import SystemPaths
        if not hasattr(SystemPaths, 'modDir'):
            SystemPaths.init()
        _c2c_continuous = imp.load_dynamic('_c2c_continuous', os.path.join(
            SystemPaths.modDir, 'Assets', 'Python', 'Contrib', '_c2c_continuous.pyd'))
        _c2c_continuous.install()
        _bridge = _c2c_continuous
    except Exception, error:
        _report('Continuous saving is unavailable. ' + str(error))


def init():
    install()
    import CvEventInterface
    manager = CvEventInterface.getEventManager()
    manager.addEventHandler('OnLoad', onLoad)


def _runtime():
    return os.path.abspath(os.path.join(_bridge.module_directory(), '..', '..', 'ContinuousSave'))


def _launch(arguments, log):
    runtime = _runtime()
    env = os.environ.copy()
    env['BTS_C2C_ZSTD'] = os.path.join(runtime, 'zstd.exe').encode('mbcs')
    output = open(log, 'ab')
    input_file = open(os.devnull, 'rb')
    try:
        return subprocess.Popen([os.path.join(runtime, 'Python', 'python.exe'), '-I',
            os.path.join(runtime, 'SharedSave.py')] + arguments, env=env,
            stdin=input_file, stdout=output, stderr=output, creationflags=0x08004000)
    finally:
        output.close()
        input_file.close()


def _wait_file(path, process, seconds):
    deadline = time.clock() + seconds
    while not os.path.isfile(path):
        if process.poll() is not None:
            raise RuntimeError('The continuous save worker stopped. Check its worker.log.')
        if time.clock() >= deadline:
            raise RuntimeError('The continuous save worker timed out.')
        time.sleep(0.004)


def _start_worker():
    global _worker, _session, _tag, _archive, _archive_count, _last_turn
    import SystemPaths
    user_dir = SystemPaths.userDir
    if not isinstance(user_dir, unicode):
        user_dir = user_dir.decode('utf-8')
    output = os.path.join(user_dir, 'Saves', 'single', 'continuous')
    pending = os.path.join(output, '.pending')
    if not os.path.isdir(pending):
        os.makedirs(pending)
    stamp = time.strftime('%Y%m%d-%H%M%S') + '-%d-%d' % (_bridge.process_id(), int(time.clock()*1000))
    _session = os.path.join(pending, stamp)
    os.mkdir(_session)
    _tag = 'Local\\C2CContinuous-' + stamp
    _worker = _launch(['game-worker', _session, _tag, str(_bridge.process_id())],
                      os.path.join(_session, 'worker.log'))
    _wait_file(os.path.join(_session, 'ready'), _worker, 15)
    _archive = None
    _archive_count = 0
    _last_turn = None


def onLoad(argsList):
    global _archive, _archive_count, _last_turn
    # A loaded turn starts a new archive, including when resuming an older turn.
    _archive = None
    _archive_count = 0
    _last_turn = None



def capture(turn, autosave=None, keep=0):
    global _archive, _archive_count, _archive_sequence, _last_turn
    from CvPythonExtensions import CyGlobalContext
    if turn == _last_turn:
        if autosave is not None:
            _submit(turn, autosave, 'autosave', keep)
        return
    if _worker is None or _worker.poll() is not None:
        _start_worker()
    if _archive_count >= 8 or _last_turn is None or turn != _last_turn + 1:
        _archive_sequence += 1
        _archive = os.path.join(os.path.dirname(os.path.dirname(_session)),
            'Continuous-%s-%d-T%d.CivBeyondSwordSave' % (os.path.basename(_session), _archive_sequence, turn))
        _archive_count = 0
    if autosave is None:
        _submit(turn, _archive, 'continuous', 0)
    else:
        _submit(turn, _archive, 'combined', keep, autosave)
    _archive_count += 1
    _last_turn = turn


def _submit(turn, archive, kind, keep, autosave=None):
    from CvPythonExtensions import CyGlobalContext
    shell = os.path.join(_session, 'snapshot.CivBeyondSwordSave')
    deadline = time.clock() + 10
    while not _bridge.capture_begin(_tag, turn):
        if _worker.poll() is not None or time.clock() >= deadline:
            raise RuntimeError('The previous continuous save has not completed.')
        time.sleep(0.004)
    complete = False
    try:
        CyGlobalContext().getGame().saveGame(shell.encode('utf-8'))
        if not os.path.isfile(shell):
            raise RuntimeError('The engine did not write the continuous save header.')
        request = open(os.path.join(_session, 'request'), 'wb')
        try:
            body = '%d\n%s\n%s\n%s\n%d\n' % (turn, shell, archive, kind, keep)
            if autosave is not None:
                body += autosave + u'\n'
            request.write(body.encode('utf-8'))
        finally:
            request.close()
        complete = True
    finally:
        published = _bridge.capture_end()
    if not complete or not published:
        raise RuntimeError('The engine did not complete the continuous snapshot.')


def _auto_settings():
    # Read the actual native settings; a missing/malformed file falls back to
    # the engine rather than inventing a different autosave policy.
    global _ini_cache
    import ConfigParser
    import SystemPaths
    user = SystemPaths.userDir
    if not isinstance(user, unicode):
        user = user.decode('utf-8')
    path = os.path.join(user, 'CivilizationIV.ini')
    stamp = os.path.getmtime(path)
    if _ini_cache is None or _ini_cache[:2] != (path, stamp):
        config = ConfigParser.ConfigParser()
        config.read(path)
        section = None
        for name in config.sections():
            if config.has_option(name, 'AutoSaveInterval') and config.has_option(name, 'MaxAutoSaves'):
                section = name
                break
        if section is None:
            raise RuntimeError('Native autosave settings were not found')
        _ini_cache = (path, stamp, config.getint(section, 'AutoSaveInterval'),
                      config.getint(section, 'MaxAutoSaves'))
    return user, _ini_cache[2], _ini_cache[3]


def autoSave(initial):
    # Called on the engine thread by both serial and Fluid finalization. No
    # world/Fluid worker ever performs compression or writes the archive.
    from CvPythonExtensions import CyGlobalContext, CyGameTextMgr
    game = CyGlobalContext().getGame()
    if _bridge is None or game.isGameMultiPlayer():
        return False
    try:
        import BugCore
        if not BugCore.game.AutoSave.isUseV5Format():
            # Leave initial/periodic autosaves to the native V4 path. Keep the
            # load bridge installed so existing V5 files remain readable.
            return False
        continuous = BugCore.game.AutoSave.isContinuousSave() and not os.environ.get('C2C_AI_BENCH_OUTPUT')
        user, interval, keep = _auto_settings()
        turn = game.getGameTurn()
        archive = None
        if interval > 0 and keep > 0 and (initial or not turn % interval):
            directory = os.path.join(user, 'Saves', 'single', 'auto')
            if not os.path.isdir(directory):
                os.makedirs(directory)
            prefix = 'AutoSave_'
            if initial:
                prefix += 'Initial_'
            date = CyGameTextMgr().getTimeStr(turn, True)
            for char in u'<>:"/\\|?*\r\n':
                date = date.replace(char, u'_')
            archive = os.path.join(directory, prefix + unicode(turn) + u' - ' + date + u'.CivBeyondSwordSave')
        # This callback is invoked only at the native end-of-round boundary:
        # after the Fluid simulation task has finished, before COMPLETE.
        if continuous:
            capture(turn, archive, keep)
        elif archive is not None:
            if _worker is None or _worker.poll() is not None:
                _start_worker()
            _submit(turn, archive, 'autosave', keep)
        return True
    except Exception, error:
        _report('Background autosave failed; using the native save. ' + str(error))
        return False


def listTurns(path):
    source = open(path, 'rb')
    try:
        source.seek(-_footer_size, 2)
        magic, offset = struct.unpack(_footer_format, source.read(_footer_size))
        if magic != _footer_magic:
            raise ValueError('Unsupported continuous save version')
        end = source.tell() - _footer_size
        if not 44 <= offset <= min(2*1024*1024, end-len(_archive_magic)):
            raise ValueError('Invalid continuous save header')
        source.seek(offset)
        if source.read(len(_archive_magic)) != _archive_magic:
            raise ValueError('Invalid continuous save archive')
        turns = []
        while len(turns) < 8:
            header = source.read(_record_size)
            if len(header) != _record_size:
                break
            turn, length = struct.unpack(_record_format, header)
            if (turns and turn != turns[-1]+1) or not 0 < length <= min(260*1024*1024, end-source.tell()):
                break
            turns.append(turn)
            source.seek(length, 1)
        if not turns:
            raise ValueError('No complete turns in the continuous save')
        turns.reverse()
        return turns
    finally:
        source.close()


def prepareLoad(path):
    """Called by the standard Load Game dispatcher after selecting a file."""
    global _load_workers, _pending_load
    if _pending_load is not None:
        previous, prepared, process = _pending_load
        if os.path.normcase(previous) == os.path.normcase(path) and process.poll() is None:
            return prepared
    turns = listTurns(path)
    labels = [u'Turn %d' % turn for turn in turns]
    labels[0] += u' (Recommended)'
    selected = 0
    if len(turns) > 1:
        selected = _bridge.choose_turn(labels)
    if selected < 0:
        return None
    # Startup loading can precede SystemPaths.init(). Keep scratch beside the
    # archive and use the helper module's location to find the bundled runtime.
    folder = os.path.join(os.path.dirname(path), '.pending')
    if not os.path.isdir(folder):
        os.makedirs(folder)
    stamp = 'load-%d-%d' % (_bridge.process_id(), int(time.clock()*1000))
    session = os.path.join(folder, stamp)
    os.mkdir(session)
    tag = 'Local\\C2CContinuous-' + stamp
    shell = os.path.join(session, 'load.CivBeyondSwordSave')
    ready = os.path.join(session, 'ready')
    outcome = os.path.join(session, 'consumed.json')
    arguments = ['prepare-loader', path, tag, shell, ready, outcome, '--parent-pid', str(_bridge.process_id())]
    if selected:
        arguments += ['--turn', str(turns[selected])]
    worker = _launch(arguments,
                     os.path.join(session, 'worker.log'))
    _wait_file(ready, worker, 30)
    _load_workers = [item for item in _load_workers if item.poll() is None]
    _load_workers.append(worker)
    os.environ['BTS_C2C_RAW_LOAD_TAG'] = tag
    _pending_load = (path, shell, worker)
    return shell
