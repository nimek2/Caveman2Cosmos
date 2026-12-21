"""Exercise the browser-compatible v5 archive and atomic eight-turn updates."""
import argparse
from io import BytesIO
import mmap
from pathlib import Path
import struct
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'Tools/SharedSave'))
import ContinuousArchive as archive
import SharedSave as shared


def shell_for(turn):
    # Minimal native header and compressed-body marker accepted by the worker.
    shell = bytearray(52+len(shared.MARKER))
    struct.pack_into('<I', shell, 0, 302)
    struct.pack_into('<I', shell, 44, len(shared.MARKER))
    shell[48:48+len(shared.MARKER)] = shared.MARKER
    shell.extend(struct.pack('<I', turn))
    shared.validate_shell(shell)
    return bytes(shell)


def verify(path, expected, scratch, requested=None):
    with mmap.mmap(-1, shared.HEADER_BYTES+shared.CAPACITY) as mapping:
        with path.open('rb') as source:
            result = archive.load(source, requested, scratch, shared.read_snapshot, mapping)
        turn, size, shell, _ = result
        assert shell == shell_for(turn)
        assert mapping[shared.HEADER_BYTES:shared.HEADER_BYTES+size] == expected[turn]
        return turn


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--zstd', type=Path, required=True)
    args = parser.parse_args()
    archive.ZSTD = str(args.zstd.resolve())
    with tempfile.TemporaryDirectory(prefix='c2c-continuous-regression-') as folder:
        work = Path(folder)
        target = work/'Continuous.CivBeyondSwordSave'
        writer = archive.Writer(target, work, native_browser=True)
        payloads = {}
        for turn in range(743, 751):
            payloads[turn] = bytes(range(256))*128 + struct.pack('<I', turn)
            writer.append(turn, shared.snapshot_parts(shell_for(turn), payloads[turn], turn))
            with target.open('rb') as source:
                assert source.read(len(shell_for(turn))) == shell_for(turn)
                assert [row[0] for row in archive.index(source)] == list(range(743, turn+1))
            assert verify(target, payloads, work) == turn
            # The outer native shell and the archive share one atomic file.
            mapped_shell = work/f'load-{turn}.native'
            with mmap.mmap(-1, shared.HEADER_BYTES+shared.CAPACITY) as mapping:
                assert shared.load(target, mapping, mapped_shell)[0] == turn
        for turn in payloads:
            assert verify(target, payloads, work, turn) == turn
        complete = target.read_bytes()
        # Eight complete turns fill a file; the controller must rotate before
        # attempting the ninth. Refusing it preserves the completed archive.
        try:
            writer.append(751, shared.snapshot_parts(shell_for(749), b'overflow', 749))
        except ValueError:
            pass
        else:
            raise AssertionError('A ninth turn was appended to the same file')
        assert target.read_bytes() == complete
        legacy = work/'LegacyFourTurns.CivBeyondSwordSave'
        old_writer = archive.Writer(legacy, work, native_browser=True)
        for turn in range(743, 747):
            old_writer.append(turn, shared.snapshot_parts(shell_for(turn), payloads[turn], turn))
        assert verify(legacy, payloads, work) == 746

        with target.open('rb') as source:
            rows = archive.index(source)
        corrupted = bytearray(complete)
        corrupted[rows[-1][1]] ^= 0xff
        target.write_bytes(corrupted)
        assert verify(target, payloads, work) == 749
        try:
            verify(target, payloads, work, 750)
        except ValueError:
            pass
        else:
            raise AssertionError('A corrupt explicitly selected turn was accepted')
        footer = complete[-archive.FOOTER.size:]
        target.write_bytes(complete[:rows[-1][1]+4]+footer)
        assert verify(target, payloads, work) == 749
        target.write_bytes(complete)
        interrupted = work/'Interrupted.CivBeyondSwordSave'
        atomic = archive.Writer(interrupted, work, native_browser=True)
        atomic.append(743, shared.snapshot_parts(shell_for(743), payloads[743], 743))
        old = interrupted.read_bytes()
        with patch.object(archive.os, 'replace', side_effect=OSError('injected publication failure')):
            try:
                atomic.append(744, shared.snapshot_parts(shell_for(744), payloads[744], 744))
            except OSError:
                pass
            else:
                raise AssertionError('Expected publication failure')
        assert interrupted.read_bytes() == old
        assert verify(interrupted, payloads, work) == 743
        atomic.append(744, shared.snapshot_parts(shell_for(744), payloads[744], 744))
        assert verify(interrupted, payloads, work) == 744
        assert not list(work.glob('*.tmp'))
    print('PASS actual continuous v5 archives: eight-turn limit, all eight loads, legacy four-turn files, corruption fallback, explicit selection and atomic publication recovery')


if __name__ == '__main__':
    main()
