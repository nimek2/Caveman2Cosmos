"""Named-buffer quicksave worker and loader for the isolated native engine prototype."""
import argparse
from hashlib import sha256
import json
import mmap
import os
from pathlib import Path
from struct import Struct, unpack_from
import subprocess as sp
import tempfile
from ctypes import WinDLL, byref, c_int64, c_uint32
from time import monotonic, perf_counter, sleep

import ContinuousArchive as continuous_archive

ZSTD = continuous_archive.ZSTD
CAPACITY = 256 * 1024 * 1024
HEADER_BYTES = 64
SHARED_MAGIC = 0x31575243
FREE, WRITING, READY, CONSUMED, FAILED = range(5)
SLOT = Struct('<6I')
MAGIC = b'C2C-RAW-SAVE\0\1\r\n'
ENTRY = Struct('<3I32s32s')  # Turn, native shell length, raw byte count, both digests.
QPC = WinDLL('kernel32', use_last_error=True).QueryPerformanceCounter
MARKER = bytes.fromhex('7801000f00f0ff4332432d5241572d534156452d5631000000ffff')


def validate_shell(shell):
    if len(shell) < 44 or unpack_from('<I', shell)[0] != 302:
        raise ValueError('Invalid native save shell')
    header = 36 + unpack_from('<I', shell, 4)[0]
    if header + 8 > len(shell):
        raise ValueError('Invalid native save header offset')
    payload = header + unpack_from('<I', shell, header)[0] + 8
    if payload + 8 + len(MARKER) > len(shell):
        raise ValueError('Incomplete native shell blocks')
    n = unpack_from('<I', shell, payload)[0]
    if n != len(MARKER) or shell[payload+4:payload+4+n] != MARKER:
        raise ValueError('Missing native shell marker')
    if unpack_from('<I', shell, payload+4+n)[0] != 0:
        raise ValueError('The save shell contains unexpected body blocks')


def make_slot(tag):
    mapping = mmap.mmap(-1, HEADER_BYTES + CAPACITY, tagname=tag)
    if any(mapping[:HEADER_BYTES]):
        mapping.close()
        raise ValueError('Shared save name is already in use')
    SLOT.pack_into(mapping, 0, SHARED_MAGIC, FREE, 0, 0, 0, 0)
    return mapping


def snapshot_parts(shell, raw, turn):
    validate_shell(shell)
    if not 0 < len(raw) <= CAPACITY:
        raise ValueError('Invalid raw payload size')
    return ENTRY.pack(turn, len(shell), len(raw), sha256(shell).digest(), sha256(raw).digest()), shell, raw


def publish(path, shell, raw, turn):
    parts = snapshot_parts(shell, raw, turn)
    descriptor, name = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(descriptor, 'wb') as output:
            output.write(MAGIC)
            output.flush()
            args = [str(ZSTD), '-q', '-12', '--single-thread', '-c']
            with sp.Popen(args, stdin=sp.PIPE, stdout=output, creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS) as compressor:
                try:
                    for part in parts:
                        compressor.stdin.write(part)
                    compressor.stdin.close()
                    if compressor.wait() != 0:
                        raise RuntimeError('Zstd failed to compress the save')
                finally:
                    if compressor.poll() is None:
                        compressor.kill()
            os.fsync(output.fileno())
        os.replace(temp, path)
    except BaseException:
        if temp.exists():
            temp.unlink()
        raise


def read_exact(pipe, size):
    result = pipe.read(size)
    if len(result) != size:
        raise ValueError('Truncated archive record')
    return result


def read_snapshot(stream, mapping=None, *, expected_turn=None, mirror=None):
    header = read_exact(stream, ENTRY.size)
    turn, shell_bytes, raw_bytes, shell_hash, raw_hash = ENTRY.unpack(header)
    if (expected_turn is not None and turn != expected_turn or
            not 0 < shell_bytes <= 2 * 1024 * 1024 or not 0 < raw_bytes <= CAPACITY):
        raise ValueError('Invalid save snapshot metadata')
    shell = read_exact(stream, shell_bytes)
    if sha256(shell).digest() != shell_hash:
        raise ValueError('Native shell checksum mismatch')
    validate_shell(shell)
    if mirror is not None:
        mirror.write(header)
        mirror.write(shell)
    digest = sha256()
    remaining = raw_bytes
    while remaining:
        chunk = read_exact(stream, min(remaining, 256 * 1024))
        if mapping is not None:
            offset = HEADER_BYTES + raw_bytes - remaining
            mapping[offset:offset + len(chunk)] = chunk
        if mirror is not None:
            mirror.write(chunk)
        digest.update(chunk)
        remaining -= len(chunk)
    if digest.digest() != raw_hash:
        raise ValueError('Raw save checksum mismatch')
    return turn, raw_bytes, shell, raw_hash.hex()


def load(path, mapping, shell_path, requested=None):
    with path.open('rb', buffering=0) as source:
        archive_start, _ = continuous_archive.archive_bounds(source)
        source.seek(0)
        magic = source.read(len(MAGIC))
        if magic == MAGIC:
            with continuous_archive.decoder(source) as archive:
                turn, raw_bytes, shell, digest = read_snapshot(archive, mapping, expected_turn=requested)
        elif archive_start or magic in continuous_archive.READABLE_MAGICS:
            source.seek(0)
            turn, raw_bytes, shell, digest = continuous_archive.load(
                source, requested, shell_path.parent, read_snapshot, mapping)
        else:
            raise ValueError('Unsupported raw save archive version')
    with shell_path.open('xb') as file:
        file.write(shell)
    SLOT.pack_into(mapping, 0, SHARED_MAGIC, READY, turn, raw_bytes, 0, 0)
    return turn, raw_bytes, len(shell), digest


def prune_autosaves(directory, keep):
    import re
    # Only native periodic autosaves, never manual/initial/continuous saves.
    pattern = re.compile(r'^AutoSave_[0-9]+(?: - [^/\\]*)?\.CivBeyondSwordSave$')
    files = [p for p in directory.iterdir() if p.is_file() and pattern.fullmatch(p.name)]
    files.sort(key=lambda p: (p.stat().st_mtime_ns, p.name), reverse=True)
    for path in files[max(1, keep):]:
        path.unlink()


def game_worker(session, tag, parent_pid):
    """Own snapshots independently of the Fluid worker; drain accepted jobs on exit.

    The IPC receiver releases the game slot after copying, BEFORE compression.
    A bounded FIFO and one compression consumer avoid simultaneous save jobs.
    """
    import queue
    import threading
    kernel = WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.restype = __import__('ctypes').c_void_p
    kernel.WaitForSingleObject.argtypes = (__import__('ctypes').c_void_p, c_uint32)
    kernel.CloseHandle.argtypes = (__import__('ctypes').c_void_p,)
    parent = kernel.OpenProcess(0x100000, False, parent_pid)
    if not parent:
        raise OSError('Could not observe the game process')
    jobs = queue.Queue(maxsize=4)
    failures = []
    stop = threading.Event()
    writer = None
    continuous_work = session/'continuous-work'
    continuous_work.mkdir(exist_ok=True)

    def consume():
        nonlocal writer
        try:
            while not stop.is_set():
                try:
                    job = jobs.get(timeout=.05)
                except queue.Empty:
                    continue
                try:
                    if job is None:
                        return
                    turn, shell, payload, output, kind, keep, accepted, autosave = job
                    started = perf_counter()
                    parts = snapshot_parts(shell, payload, turn)
                    if kind in ('autosave', 'combined'):
                        auto_output = autosave if kind == 'combined' else output
                        with tempfile.TemporaryDirectory(dir=session, prefix='auto-') as folder:
                            single = continuous_archive.Writer(auto_output, Path(folder), native_browser=True,
                                                               replace_existing=True)
                            single.append(turn, parts)
                        prune_autosaves(auto_output.parent, keep)
                    if kind in ('continuous', 'combined'):
                        if writer is None or writer.path != output:
                            writer = continuous_archive.Writer(output, continuous_work, native_browser=True)
                        writer.append(turn, parts)
                        if writer.count == continuous_archive.TURNS_PER_ARCHIVE:
                            writer.base.unlink(missing_ok=True)
                    print(json.dumps({'event': 'published', 'turn': turn, 'kind': kind,
                                      'pid': os.getpid(), 'thread': threading.get_ident(),
                                      'queueSeconds': started-accepted, 'workerSeconds': perf_counter()-started,
                                      'rawBytes': len(payload), 'path': str(output)}), flush=True)
                finally:
                    jobs.task_done()
        except BaseException as error:
            failures.append(error)
            stop.set()

    consumer = threading.Thread(target=consume, name='C2CSaveCompression')
    consumer.start()

    def enqueue(job):
        while True:
            if failures:
                raise failures[0]
            try:
                jobs.put(job, timeout=.02)
                return
            except queue.Full:
                pass

    try:
        with make_slot(tag) as mapping:
            (session/'ready').write_text(json.dumps({'tag': tag, 'pid': os.getpid(), 'parent': parent_pid,
                                                     'queueCapacity': 4, 'compressionThreads': 1})+'\n')
            while True:
                if failures:
                    raise failures[0]
                magic, state, turn, length, _, _ = SLOT.unpack_from(mapping)
                if state == READY:
                    if magic != SHARED_MAGIC or not 0 < length <= CAPACITY:
                        raise ValueError('Invalid shared continuous snapshot')
                    request = (session/'request').read_text('utf-8').splitlines()
                    if len(request) not in (3, 5, 6) or int(request[0]) != turn:
                        raise ValueError('Mismatched save request')
                    shell_path, output = map(Path, request[1:3])
                    kind, keep = (request[3], int(request[4])) if len(request) >= 5 else ('continuous', 0)
                    directory = session.parent.parent
                    autosave = None
                    if kind == 'combined':
                        if len(request) != 6 or keep <= 0:
                            raise ValueError('Invalid combined save request')
                        autosave = Path(request[5])
                        if (autosave.parent.resolve() != (directory.parent/'auto').resolve()
                            or not autosave.name.startswith('AutoSave_') or autosave.suffix != '.CivBeyondSwordSave'):
                            raise ValueError('Combined autosave escaped its output directory')
                    if kind == 'autosave':
                        directory = directory.parent/'auto'
                        if not output.name.startswith('AutoSave_') or keep <= 0:
                            raise ValueError('Invalid autosave destination or retention')
                    elif kind not in ('continuous', 'combined'):
                        raise ValueError('Unknown save kind')
                    if output.parent.resolve() != directory.resolve() or output.suffix != '.CivBeyondSwordSave':
                        raise ValueError('Save escaped its output directory')
                    if shell_path.resolve() != (session/'snapshot.CivBeyondSwordSave').resolve():
                        raise ValueError('Unexpected native shell path')
                    shell = read_with_retry(shell_path, monotonic()+10)
                    validate_shell(shell)
                    payload = bytes(mapping[HEADER_BYTES:HEADER_BYTES+length])
                    accepted = perf_counter()
                    enqueue((turn, shell, payload, output, kind, keep, accepted, autosave))
                    shell_path.unlink()
                    (session/'request').unlink()
                    c_uint32.from_buffer(mapping, 4).value = FREE
                    print(json.dumps({'event': 'received', 'turn': turn, 'kind': kind, 'pid': os.getpid(),
                                      'thread': threading.get_ident(), 'rawBytes': length}), flush=True)
                elif state == FAILED:
                    raise RuntimeError('Game failed to serialize checkpoint: owner,deflate,flush,error,streams,bytes,marker,end = '+str(unpack_from('<8I', mapping, 24)))
                elif kernel.WaitForSingleObject(parent, 0) == 0:
                    break
                sleep(0.004)
        enqueue(None)
        consumer.join()
        if failures:
            raise failures[0]
    except BaseException as error:
        (session/'error.txt').write_text(str(error), encoding='utf-8')
        raise
    finally:
        stop.set()
        consumer.join()
        kernel.CloseHandle(parent)
        (continuous_work/'base.raw').unlink(missing_ok=True)


def read_with_retry(path, deadline):
    while True:
        try:
            return path.read_bytes()
        except (PermissionError, FileNotFoundError):
            if monotonic() >= deadline:
                raise
            sleep(0.005)


def capture_worker(run, tag, ready, first=742, last=746, continuous=False):
    report = {}
    with make_slot(tag) as mapping, tempfile.TemporaryDirectory(dir=ready.parent, prefix='c2c-raw-save-') as work:
        writer = continuous_archive.Writer(run/f'Snofru-T{first+1}.c2cstream', Path(work)) if continuous else None
        ready.write_text('ready\n')
        deadline = monotonic() + 720
        for turn in range(first, last+1):
            while True:
                magic, state, actual, length, calls, _ = SLOT.unpack_from(mapping)
                if state == READY:
                    break
                if state == FAILED or monotonic() >= deadline:
                    raise RuntimeError(f'Game did not publish the shared buffer at T{turn}')
                sleep(0.004)
            if magic != SHARED_MAGIC or actual != turn or not 0 < length <= CAPACITY:
                raise ValueError('Unexpected shared save metadata')
            start = perf_counter()
            shell = read_with_retry(run/f'BenchmarkCheckpoint_T{turn}.CivBeyondSwordSave', deadline)
            with memoryview(mapping)[HEADER_BYTES:HEADER_BYTES+length] as payload:
                if writer is not None and turn > first:
                    parts = snapshot_parts(shell, payload, turn)
                    member, archive_size = writer.append(turn, parts)
                    raw_hash = ENTRY.unpack(parts[0])[-1].hex()
                    del parts
                else:
                    path = run/f'Snofru-T{turn}.c2cstream'
                    publish(path, shell, payload, turn)
                    archive_size = member = path.stat().st_size
                    raw_hash = sha256(payload).hexdigest()
            end = perf_counter()
            ready_qpc = c_int64()
            if not QPC(byref(ready_qpc)):
                raise OSError('Could not timestamp archive publication')
            report[turn] = {
                'rawBytes': length, 'shellBytes': len(shell), 'archiveBytes': archive_size, 'memberBytes': member,
                'callsFromEngine': calls, 'workerSeconds': end-start, 'rawSha256': raw_hash,
                'archiveReadyQpc': ready_qpc.value,
            }
            print(json.dumps({'turn': turn, **report[turn]}), flush=True)
            # Release only the aligned state word. The producer may already be claiming it.
            c_uint32.from_buffer(mapping, 4).value = FREE
    (run/'shared-save-worker.json').write_text(json.dumps(report, indent=2) + '\n')


def prepare_loader(source, tag, shell_path, ready, outcome, requested=None, parent_pid=None):
    start = perf_counter()
    with make_slot(tag) as mapping:
        turn, raw_bytes, shell_bytes, digest = load(source, mapping, shell_path, requested)
        info = {'turn': turn, 'rawBytes': raw_bytes, 'shellBytes': shell_bytes, 'sha256': digest,
                'preparationSeconds': perf_counter()-start}
        ready.write_text(json.dumps(info) + '\n')
        deadline = monotonic() + 720
        parent = None
        if parent_pid is not None:
            from ctypes import c_void_p
            kernel = WinDLL('kernel32', use_last_error=True)
            kernel.OpenProcess.restype = c_void_p
            kernel.WaitForSingleObject.argtypes = (c_void_p, c_uint32)
            kernel.CloseHandle.argtypes = (c_void_p,)
            parent = kernel.OpenProcess(0x100000, False, parent_pid)
            if not parent:
                return
        while monotonic() < deadline:
            _, state, _, _, _, consumed = SLOT.unpack_from(mapping)
            if state in (CONSUMED, FAILED):
                info['nativeBytesConsumed'] = consumed
                info['nativeVerified'] = state == CONSUMED and consumed == raw_bytes
                outcome.write_text(json.dumps(info, indent=2) + '\n')
                if not info['nativeVerified']:
                    raise RuntimeError('Native engine did not consume the complete raw snapshot')
                if parent:
                    kernel.CloseHandle(parent)
                return
            if parent and kernel.WaitForSingleObject(parent, 0) == 0:
                kernel.CloseHandle(parent)
                return
            sleep(0.01)
        raise TimeoutError('Native loader did not consume the raw snapshot')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode',required=True)
    cap = modes.add_parser('capture-worker')
    cap.add_argument('run',type=Path)
    cap.add_argument('tag')
    cap.add_argument('ready',type=Path)
    cap.add_argument('--continuous',action='store_true')
    game = modes.add_parser('game-worker')
    game.add_argument('session', type=Path)
    game.add_argument('tag')
    game.add_argument('parent_pid', type=int)
    open_raw = modes.add_parser('prepare-loader')
    open_raw.add_argument('archive',type=Path)
    open_raw.add_argument('tag')
    open_raw.add_argument('shell',type=Path)
    open_raw.add_argument('ready',type=Path)
    open_raw.add_argument('outcome',type=Path)
    open_raw.add_argument('--turn',type=int)
    open_raw.add_argument('--parent-pid',type=int)
    args=parser.parse_args()
    if args.mode=='capture-worker':
        capture_worker(args.run,args.tag,args.ready,continuous=args.continuous)
    elif args.mode=='game-worker':
        game_worker(args.session, args.tag, args.parent_pid)
    else:
        prepare_loader(args.archive,args.tag,args.shell,args.ready,args.outcome,args.turn,args.parent_pid)
