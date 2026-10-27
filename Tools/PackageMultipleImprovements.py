"""Package the changed runtime assets and built DLL as an overlay for master."""
from pathlib import Path
import argparse
import hashlib
import subprocess
import zipfile

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('output', type=Path)
args = parser.parse_args()
if args.output.exists():
    raise SystemExit('Output already exists; choose a new package filename.')
dll = root / 'Build/Release/CvGameCoreDLL.dll'
if not dll.is_file():
    raise SystemExit('Build the Release DLL first.')
changed = subprocess.check_output(['git', 'diff', '--name-only', 'master', '--', 'Assets'], cwd=root, text=True).splitlines()
untracked = subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard', '--', 'Assets'], cwd=root, text=True).splitlines()
files = [(name, root / name) for name in sorted(set(changed + untracked))
         if (root / name).is_file() and not name.endswith(('.pyproj', '.pyc')) and '__pycache__' not in name]
required_models = {'Assets/Art/Structures/Improvements/Nets/Nets_Above_Reef_%s.nif' % era
                   for era in ('Ancient', 'Medieval', 'Renaissance', 'Industrial', 'Modern')}
assert {name.lower() for name in required_models} <= {name.lower() for name, path in files}, 'Reef net models missing from runtime assets'
files.append(('Assets/CvGameCoreDLL.dll', dll))
files.append(('MultipleImprovements_README.md', root / 'DevExtras/MultipleImprovements_README.md'))
files.append(('docs/MultipleImprovements_Implementation.md', root / 'DevExtras/MultipleImprovements.md'))
assert len({name for name, path in files}) == len(files)
manifest = '\n'.join(hashlib.sha256(path.read_bytes()).hexdigest() + '  ' + name for name, path in files) + '\n'
args.output.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(args.output, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
    for name, path in files:
        archive.write(path, name)
    archive.writestr('SHA256SUMS.txt', manifest)
with zipfile.ZipFile(args.output) as archive:
    assert archive.testzip() is None
    for line in archive.read('SHA256SUMS.txt').decode().splitlines():
        digest, name = line.split('  ', 1)
        assert hashlib.sha256(archive.read(name)).hexdigest() == digest, name
print('Created and verified: %s (%d runtime/document files, %.1f MiB)' % (args.output, len(files), args.output.stat().st_size / 1048576.0))
