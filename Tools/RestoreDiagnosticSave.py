"""Extract a selected V5 turn from a local C2C Diagnostic Saves archive."""
import argparse
import os
from pathlib import Path
import shutil
import struct
import tempfile
import zipfile


def restore(bundle, turn, destination):
    path = Path(destination)
    if path.exists():
        raise FileExistsError(path)
    name = 'Turn_%d.CivBeyondSwordSave' % turn
    with zipfile.ZipFile(bundle) as z, tempfile.TemporaryFile(dir=path.parent) as scratch:
        if name in z.namelist():
            with z.open(name) as full:
                shutil.copyfileobj(full, scratch)
        else:
            with z.open('Turn_%d.delta' % turn) as patch:
                magic, base = struct.unpack('<4si', patch.read(8))
                if magic != b'DS01' or not turn < base < turn + 8:
                    raise ValueError('Invalid delta header')
                with z.open('Turn_%d.CivBeyondSwordSave' % base) as original:
                    while True:
                        raw = patch.read(4)
                        if not raw:
                            break
                        token, = struct.unpack('<I', raw)
                        n = token & 0x7fffffff
                        if not 0 < n <= 4096:
                            raise ValueError('Invalid block')
                        old = original.read(n)
                        data = old if token != n else patch.read(n)
                        if len(data) != n:
                            raise ValueError('Truncated block')
                        scratch.write(data)
                    while original.read(65536):
                        pass  # Check ZIP CRC even if the older turn was shorter.
        if not 0 < scratch.tell() < 2**32:
            raise ValueError('Invalid save length')
        scratch.seek(0)
        with path.open('xb') as output:
            try:
                shutil.copyfileobj(scratch, output)
                output.flush()
            except Exception:
                output.close()
                os.unlink(path)
                raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive')
    parser.add_argument('turn', type=int)
    parser.add_argument('output', nargs='?')
    args = parser.parse_args()
    restore(args.archive, args.turn, args.output or 'Turn_%d.CivBeyondSwordSave' % args.turn)
