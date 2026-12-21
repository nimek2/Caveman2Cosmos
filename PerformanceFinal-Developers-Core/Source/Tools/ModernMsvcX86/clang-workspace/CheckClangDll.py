"""Check the Clang DLL against the engine's delay imports and the MSVC build."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess


lab = Path(__file__).resolve().parent
build = lab.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--mode', choices=('no-lto', 'lto', 'train', 'pgo'), default='lto')
variant = lab / 'variants' / f'clang-{parser.parse_args().mode}'
dll = variant / 'CvGameCoreDLL.dll'
reference = build / 'MinimalAIDrawing/variants/current-viewport20-pgo/CvGameCoreDLL.dll'
dumpbin = build / 'CrossCompilerDeterminism/msvc/bin/Hostx64/x86/dumpbin.exe'
delay = (build / 'ModernMsvcX86Abi/civ4-imports.txt').read_text(encoding='utf-8-sig')
imports = set(re.findall(r'^\s+[0-9A-F]{8}\s+[0-9A-F]{8}\s+[0-9A-F]+\s+(\S+)', delay, re.M))
assert len(imports) > 100
export_pattern = re.compile(r'^\s+\d+\s+[0-9A-F]+\s+(?:[0-9A-F]{8}\s+)?(\?\S+|[A-Za-z_]\w+)', re.M)


def inspect(option, path):
    return subprocess.check_output([dumpbin, option, path], text=True, encoding='cp1252')


symbols = inspect('/exports', dll)
headers = inspect('/headers', dll)
runtime = inspect('/dependents', dll)
(variant / 'exports.txt').write_text(symbols, encoding='utf-8')
(variant / 'headers.txt').write_text(headers, encoding='utf-8')
(variant / 'runtime.txt').write_text(runtime, encoding='utf-8')
exports = set(export_pattern.findall(symbols))
missing = imports - exports
reference_missing = imports - set(export_pattern.findall(inspect('/exports', reference)))
assert '14C machine (x86)' in headers and 'Application can handle large (>2GB) addresses' in headers
assert 'msvcp71.dll' in runtime.lower() and 'msvcr71.dll' in runtime.lower()
report = {'dllSha256': sha256(dll.read_bytes()).hexdigest().upper(), 'engineDelayImports': len(imports),
          'exports': len(exports), 'engineImportsMissing': sorted(missing),
          'newlyMissingAgainstMsvc': sorted(missing - reference_missing)}
(variant / 'abi-report.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
if report['newlyMissingAgainstMsvc']:
    raise SystemExit(1)
