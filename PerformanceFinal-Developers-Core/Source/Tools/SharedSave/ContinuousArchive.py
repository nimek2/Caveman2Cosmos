"""Eight-turn archive of shared-memory snapshots, with all deltas against its base."""
from contextlib import contextmanager
import os
from pathlib import Path
from struct import Struct
import subprocess as sp
import tempfile

MAGIC = b'C2C-RAW-SAVE\0\x10\r\n'
RELEASE_MAGIC = b'C2C-RAW-SAVE\0\x05\r\n'
READABLE_MAGICS = (MAGIC, b'C2C-RAW-SAVE\0\2\r\n', RELEASE_MAGIC)
# Release files begin with the latest native save header so the stock Load Game
# screen can list them. The footer locates the archive after that native shell.
FOOTER_MAGIC = b'C2C-CONTINUOUS\x05\0'
FOOTER = Struct('<16sQ')
RECORD = Struct('<II')
TURNS_PER_ARCHIVE = 8
# The saved body fits in a 256 MiB slot, plus at most 2 MiB of engine metadata.
MAX_FRAME_BYTES = 260 * 1024 * 1024
ZSTD = os.environ.get('BTS_C2C_ZSTD', 'zstd')


def compress(output, parts, base=None):
    args = [str(ZSTD), '-q', '-12', '--single-thread',
            f'--stream-size={sum(map(len, parts))}']
    if base is not None:
        args.append(f'--patch-from={base}')
    with sp.Popen([*args, '-c'], stdin=sp.PIPE, stdout=output,
                  creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS | sp.CREATE_NO_WINDOW) as codec:
        try:
            for part in parts:
                codec.stdin.write(part)
            codec.stdin.close()
            if codec.wait() != 0:
                raise RuntimeError('Zstd failed to compress the save')
        finally:
            if codec.poll() is None:
                codec.kill()


class Writer:
    def __init__(self, path, working_directory, native_browser=False, replace_existing=False):
        self.path = path
        self.base = working_directory/'base.raw'
        self.native_browser = native_browser
        self.replace_existing = replace_existing
        self.archive_offset = 0
        self.archive_size = 0
        self.next_turn = None
        self.count = 0

    def append(self, turn, parts):
        initial = self.count == 0
        if self.count >= TURNS_PER_ARCHIVE or (not initial and turn != self.next_turn):
            raise ValueError('Expected a consecutive turn within a eight-turn archive')
        if initial:
            if self.path.exists() and not self.replace_existing:
                raise FileExistsError(self.path)
            with self.base.open('wb') as reference:
                for part in parts:
                    reference.write(part)
        fd, name = tempfile.mkstemp(prefix=self.path.name + '.', suffix='.tmp', dir=self.path.parent)
        temp = Path(name)
        try:
            with os.fdopen(fd, 'w+b') as output:
                shell = parts[1] if self.native_browser else b''
                output.write(shell)
                if initial:
                    output.write(RELEASE_MAGIC if self.native_browser else MAGIC)
                else:
                    with self.path.open('rb') as previous:
                        previous.seek(self.archive_offset)
                        copy_bytes(previous, output, self.archive_size)
                header = output.tell()
                output.write(RECORD.pack(turn, 0))
                output.flush()
                # The codec writes to the inherited file handle. The header is
                # filled in once its complete output is available.
                compress(output, parts, None if initial else self.base)
                end = os.fstat(output.fileno()).st_size
                size = end - header - RECORD.size
                if not 0 < size <= MAX_FRAME_BYTES:
                    raise ValueError('Invalid compressed save frame size')
                output.seek(header)
                output.write(RECORD.pack(turn, size))
                if self.native_browser:
                    output.seek(end)
                    output.write(FOOTER.pack(FOOTER_MAGIC, len(shell)))
                output.flush()
                os.fsync(output.fileno())
            os.replace(temp, self.path)
        finally:
            temp.unlink(missing_ok=True)
        self.next_turn = turn + 1
        self.count += 1
        self.archive_offset = len(shell)
        self.archive_size = end - len(shell)
        return size + RECORD.size, end + (FOOTER.size if self.native_browser else 0)


def archive_bounds(source):
    end = os.fstat(source.fileno()).st_size
    if end < FOOTER.size:
        return 0, end
    source.seek(end - FOOTER.size)
    marker, start = FOOTER.unpack(source.read(FOOTER.size))
    if marker != FOOTER_MAGIC:
        return 0, end
    if not 44 <= start <= min(2 * 1024 * 1024, end - FOOTER.size - len(RELEASE_MAGIC)):
        raise ValueError('Invalid offset in continuous save footer')
    return start, end - FOOTER.size


def index(source):
    start, end = archive_bounds(source)
    source.seek(start)
    if source.read(len(MAGIC)) not in READABLE_MAGICS:
        raise ValueError('Unsupported continuous save format')
    entries = []
    while len(entries) < TURNS_PER_ARCHIVE:
        header = source.read(RECORD.size)
        if len(header) != RECORD.size:
            break
        turn, length = RECORD.unpack(header)
        offset = source.tell()
        if (entries and turn != entries[-1][0] + 1) or not 0 < length <= min(MAX_FRAME_BYTES, end-offset):
            break
        entries.append((turn, offset, length))
        source.seek(length, os.SEEK_CUR)
    if not entries:
        raise ValueError('No complete saves in the continuous archive')
    return entries


@contextmanager
def decoder(source, dictionary=None):
    args = [str(ZSTD), '-q', '-d', '-c']
    if dictionary is not None:
        args.append(f'--patch-from={dictionary}')
    with sp.Popen(args, stdin=source, stdout=sp.PIPE, creationflags=sp.CREATE_NO_WINDOW) as codec:
        try:
            yield codec.stdout
            if codec.stdout.read(1) or codec.wait() != 0:
                raise ValueError('Invalid end of Zstd save frame')
        finally:
            if codec.poll() is None:
                codec.kill()


def run_entry(source, entry, scratch, decode_entry, dictionary=None):
    turn, offset, length = entry
    with tempfile.TemporaryFile(dir=scratch) as frame:
        source.seek(offset)
        copy_bytes(source, frame, length)
        frame.seek(0)
        with decoder(frame, dictionary) as payload:
            return decode_entry(payload, turn)


def copy_bytes(source, target, remaining):
    while remaining:
        chunk = source.read(min(remaining, 256 * 1024))
        if not chunk:
            raise ValueError('Truncated compressed frame')
        target.write(chunk)
        remaining -= len(chunk)


def load(source, requested, scratch, read_snapshot, mapping):
    entries = index(source)
    candidates = [e for e in entries if e[0] == requested] if requested is not None else list(reversed(entries))
    if not candidates:
        raise ValueError(f'Turn {requested} is unavailable in the continuous save')
    with tempfile.TemporaryDirectory(dir=scratch, prefix='c2c-raw-load-') as folder:
        work = Path(folder)
        reference = None
        if candidates[0] != entries[0]:
            reference = work/'base.raw'
            with reference.open('xb') as out:
                def validate_and_copy(payload, base_turn):
                    return read_snapshot(payload, expected_turn=base_turn, mirror=out)
                run_entry(source, entries[0], work, validate_and_copy)
        for entry in candidates:
            try:
                def restored(payload, turn):
                    return read_snapshot(payload, mapping=mapping, expected_turn=turn)
                return run_entry(source, entry, work, restored, None if entry == entries[0] else reference)
            except (ValueError, sp.CalledProcessError):
                if requested is not None or entry == entries[0]:
                    raise
    raise ValueError('No valid turns in the continuous archive')
