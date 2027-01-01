"""Prepare only requested NIF/KFM pairs, outside the 32-bit game process."""
import argparse
import logging
import os
from pathlib import Path
import struct
import sys
import time

from MapModels import Assets
from UnitArt import cook, combat_keys, movement_keys, preview_origin, selection_art


REQUEST = struct.Struct('<256s256s')
MAX_BLOCK = 8 * 1024 * 1024


def read_request(data):
    name, kfm = (field.split(b'\0', 1)[0].decode('ascii') for field in REQUEST.unpack(data))
    if not name.endswith('.nif') or (kfm and not kfm.endswith('.kfm')):
        raise ValueError('Expected NIF and optional KFM')
    for path in (name, kfm):
        if path.startswith('/') or ':' in path or '\\' in path or '..' in path.split('/'):
            raise ValueError('Invalid relative path')
    return name, kfm


def publish(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_bytes(data)
    os.replace(tmp, path)


def serve(assets, root, once):
    try:
        from MapFlags import medallions
        publish(root/'medallions.rng', medallions(assets))
    except Exception as exc:
        print('Unit medallions unavailable:', exc, file=sys.stderr, flush=True)
    # Per-session failures do not poison the next attempt after art changes.
    failed = set()
    # .evt and .sie omitted reaction, fade or secondary sound keys. Re-read
    # only the KF events for existing meshes, with a single combat stream.
    sidecars = {'.battle': '.fight', '.keys': '.evt', '.steps': '.run', '.actions': '.act', '.salvo': '.sie', '.work': '.wrk',
                '.stride': '.gait'}
    while True:
        jobs = sorted(root.glob('*.req'), key=lambda f: f.stat().st_mtime_ns)
        jobs.extend(root.glob('*.pivot'))
        jobs.extend(root.glob('*.battle'))
        jobs.extend(root.glob('*.salvo'))
        jobs.extend(root.glob('*.actions'))
        jobs.extend(root.glob('*.steps'))
        jobs.extend(root.glob('*.stride'))
        jobs.extend(root.glob('*.work'))
        jobs.extend(root.glob('*.keys'))
        for job in jobs:
            if job.name in failed:
                continue
            try:
                data = job.read_bytes()
                if job.suffix == '.pivot':
                    if len(data) != REQUEST.size + 36:
                        continue
                    name, kfm = read_request(data[:REQUEST.size])
                    offset = preview_origin(assets, name, kfm, data[REQUEST.size:])
                    publish(job.with_suffix('.origin'), b'UOR1' + data + struct.pack('<3f', *offset))
                    job.unlink(missing_ok=True)
                    continue
                if len(data) != REQUEST.size:
                    continue
                name, kfm = read_request(data)
                if job.suffix in sidecars:
                    # The key sidecar also works with pre-existing UNT packs.
                    # A missing attachment must never disable a usable rig.
                    records = (movement_keys(assets, kfm, job.suffix == '.work')
                               if job.suffix in ('.steps', '.work', '.stride') else
                               combat_keys(assets, name, kfm, mission=job.suffix == '.actions'))
                    if job.suffix == '.stride':
                        try:
                            records += combat_keys(assets, name, kfm, movement=True)
                        except Exception as exc:
                            print('Movement audio only', name, str(exc), file=sys.stderr, flush=True)
                        records = records[:512 * struct.calcsize('<If3f96s')]
                    publish(job.with_suffix(sidecars[job.suffix]), b'UEV1' + data + records)
                    job.unlink(missing_ok=True)
                    continue
                started = time.monotonic()
                block = cook(assets, name, kfm)
                if not block or len(block) > MAX_BLOCK:
                    raise ValueError('Unsupported mesh or pose atlas size')
                publish(job.with_suffix('.unt'), b'UNS2' + data + block)
                print('Ready', name, len(block), round(time.monotonic()-started, 3), flush=True)
            except PermissionError:
                continue  # The renderer may still be publishing this request.
            except Exception as exc:
                failed.add(job.name)
                if job.suffix == '.pivot':
                    print('Using map origin', job.name, str(exc), file=sys.stderr, flush=True)
                    job.unlink(missing_ok=True)
                    continue
                if job.suffix in sidecars:
                    print('No animation keys', job.name, name, str(exc), file=sys.stderr, flush=True)
                    publish(job.with_suffix(sidecars[job.suffix]), b'UEV1' + data)
                    job.unlink(missing_ok=True)
                    continue
                print('Native', job.name, str(exc), file=sys.stderr, flush=True)
                publish(job.with_suffix('.miss'), b'')
            job.unlink(missing_ok=True)
            (root/'changed').touch()
        if once:
            return
        time.sleep(.25)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bts', type=Path, required=True)
    parser.add_argument('--mod', type=Path, help='Mod Assets directory')
    parser.add_argument('--cache', type=Path, default=os.environ.get('C2C_UNIT_CACHE'))
    parser.add_argument('--once', action='store_true', help='Process the queued models and exit')
    args = parser.parse_args()
    if sys.maxsize <= 2**32:
        parser.error('Use a 64-bit Python installation')
    mod = args.mod or args.bts/'Mods/Caveman2Cosmos/Assets'
    if not (args.bts/'Assets').is_dir() or not mod.is_dir():
        parser.error('Check the BtS and mod asset directories')
    logging.basicConfig(level=logging.ERROR)
    root = args.cache or args.bts/'d3d9.unitcache'
    root.mkdir(parents=True, exist_ok=True)
    assets = Assets(args.bts, mod)
    try:
        publish(root/'selection.rng', selection_art(assets))
    except Exception as exc:
        print('Native unit markers:', exc, file=sys.stderr, flush=True)
    try:
        from UnitEffects import unit_effects
        publish(root/'effects.ufx', unit_effects(assets))
    except Exception as exc:
        print('Unit effect assets unavailable:', exc, file=sys.stderr, flush=True)
    serve(assets, root, args.once)


if __name__ == '__main__':
    main()
